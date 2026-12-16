"""
Backend of the web app: feature layers, feature computation, model, grid maps.

Everything runs locally from files stored in the repository. No Google Earth
Engine, Google Maps or other online service is called while the app runs.

The feature definitions are the same as in src/features.py (step 3) and
src/value_map.py (step 6):
  * remote-sensing features = mean of each raster inside a 200 m circle
    (computed once for the whole grid as a focal mean, then read at any point)
  * accessibility features  = straight-line distance to the nearest feature of
    each vector layer, and to Kızılay and the Gölbaşı town centre.
"""
from __future__ import annotations

import json
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio import features as rio_features
from rasterio.warp import reproject, Resampling, calculate_default_transform, transform_bounds
from scipy.signal import fftconvolve
from shapely import STRtree
import lightgbm as lgb
import streamlit as st

from . import config as C

sys.path.insert(0, str(C.ROOT / "src"))
if not (C.ROOT / "src" / "features.py").exists() or not (C.RASTER_DIR / "ndvi.tif").exists():
    st.error("The app must be started from the complete GIS-ParcelScope repository: the folders "
             "`data/`, `src/`, `models/` and `results/` are missing next to `app/`. Download the whole "
             "repository (GitHub: Code → Download ZIP) and run `run.bat` in its root folder.")
    st.stop()
import features as F  # noqa: E402  (src/features.py: band names, OSM layers, centres)

warnings.filterwarnings("ignore", category=UserWarning)

BAND_NAMES = F.BAND_NAMES
OSM_LAYERS = list(F.OSM_LAYERS)
CENTRES = F.CENTRES
BUFFER_M = F.BUFFER_M


# ---------------------------------------------------------------------------
# Static data
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def model_info_v1() -> dict:
    return json.loads((C.MODELS_DIR / "model_info.json").read_text(encoding="utf-8"))


def feature_names() -> list[str]:
    return model_info_v1()["features"]


@st.cache_data(show_spinner=False)
def base_dataset() -> pd.DataFrame:
    """Regression dataset of step 4 (304 listings, anonymised)."""
    df = pd.read_csv(C.DATA / "regression_dataset.csv", encoding="utf-8")
    vp = pd.read_csv(C.DATA / "value_points.csv", encoding="utf-8")[["listing_id", "kimden"]]
    df = df.merge(vp, on="listing_id", how="left")
    raw_g = pd.read_csv(C.DATA / "value_points.csv", encoding="utf-8")[["listing_id", "gabari"]]
    df = df.merge(raw_g.rename(columns={"gabari": "gabari_raw"}), on="listing_id", how="left")
    df["source"] = "collected"
    return df


@st.cache_data(show_spinner=False)
def boundary_wgs84():
    district = gpd.read_file(C.BOUNDARY_DIR / "golbasi_district.gpkg").to_crs(C.CRS_WGS84)
    mapped = gpd.read_file(C.BOUNDARY_DIR / "mapped_area.gpkg").to_crs(C.CRS_WGS84)
    return district, mapped


@st.cache_resource(show_spinner=False)
def mapped_area_utm():
    return gpd.read_file(C.BOUNDARY_DIR / "mapped_area.gpkg").to_crs(C.CRS_UTM).union_all()


@st.cache_resource(show_spinner=False)
def grid_profile() -> dict:
    with rasterio.open(C.RASTER_DIR / f"{BAND_NAMES[0]}.tif") as src:
        return src.profile.copy()


# ---------------------------------------------------------------------------
# Raster features: focal means (200 m circle) for the whole 30 m grid
# ---------------------------------------------------------------------------
def _circle_kernel(px: float, radius_m: float = BUFFER_M) -> np.ndarray:
    r = int(np.ceil(radius_m / px))
    dr, dc = np.mgrid[-r:r + 1, -r:r + 1]
    return (((dr * px) ** 2 + (dc * px) ** 2) <= radius_m ** 2).astype("float64")


@st.cache_resource(show_spinner="Loading raster feature layers ...")
def focal_layers() -> dict[str, np.ndarray]:
    """Mean of every raster inside a 200 m circle around every 30 m cell."""
    out = {}
    for name in BAND_NAMES:
        with rasterio.open(C.RASTER_DIR / f"{name}.tif") as src:
            arr = src.read(1).astype("float64")
            nod = src.nodata if src.nodata is not None else C.NODATA
            px = abs(src.transform.a)
        arr[arr == nod] = np.nan
        k = _circle_kernel(px)
        valid = ~np.isnan(arr)
        s = fftconvolve(np.where(valid, arr, 0.0), k, mode="same")
        n = np.rint(fftconvolve(valid.astype("float64"), k, mode="same"))
        with np.errstate(invalid="ignore", divide="ignore"):
            m = np.where(n > 0, s / np.maximum(n, 1), np.nan)
        out[name] = m.astype("float32")
    return out


def rowcol(x, y):
    t = grid_profile()["transform"]
    cols = np.floor((np.asarray(x) - t.c) / t.a).astype(int)
    rows = np.floor((np.asarray(y) - t.f) / t.e).astype(int)
    return rows, cols


def raster_features(x, y) -> pd.DataFrame:
    layers = focal_layers()
    rows, cols = rowcol(x, y)
    h, w = next(iter(layers.values())).shape
    ok = (rows >= 0) & (rows < h) & (cols >= 0) & (cols < w)
    out = {}
    for name, arr in layers.items():
        v = np.full(len(rows), np.nan, dtype="float64")
        v[ok] = arr[rows[ok], cols[ok]]
        out[name] = v
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# Vector layers (OSM / Overture) and distances
# ---------------------------------------------------------------------------
def uploaded_features_path() -> Path:
    return C.UPLOAD_DIR / "feature_layers_uploaded.geojson"


def layers_version() -> str:
    """Changes whenever uploaded feature data changes (used as a cache key)."""
    p = uploaded_features_path()
    return f"{p.stat().st_mtime_ns}" if p.exists() else "base"


@st.cache_resource(show_spinner="Loading vector feature layers ...")
def vector_layers(version: str) -> dict[str, np.ndarray]:
    """Geometries (UTM) of every vector layer, base + uploaded features."""
    out = {}
    up = None
    if uploaded_features_path().exists():
        up = gpd.read_file(uploaded_features_path()).to_crs(C.CRS_UTM)
    for name in OSM_LAYERS:
        g = gpd.read_file(C.OSM_DIR / f"{name}.gpkg").to_crs(C.CRS_UTM).geometry
        if up is not None and len(up):
            g = pd.concat([g, up.loc[up["layer"] == name].geometry], ignore_index=True)
        out[name] = g[~g.is_empty & g.notna()].to_numpy()
    return out


@st.cache_resource(show_spinner=False)
def _trees(version: str) -> dict[str, STRtree]:
    return {k: STRtree(v) for k, v in vector_layers(version).items()}


def distance_features(x, y, extra: dict[str, list[tuple[float, float]]] | None = None) -> pd.DataFrame:
    """Distance (m) to the nearest feature of every layer (+ optional new facilities)."""
    x, y = np.asarray(x, dtype="float64"), np.asarray(y, dtype="float64")
    pts = gpd.points_from_xy(x, y)
    out = {}
    for name, tree in _trees(layers_version()).items():
        idx, dist = tree.query_nearest(pts, return_distance=True, all_matches=False)
        d = np.full(len(x), np.nan)
        d[idx[0]] = dist
        for fx, fy in (extra or {}).get(name, []):
            d = np.minimum(d, np.hypot(x - fx, y - fy))
        out[f"dist_{name}"] = d
    for col, (lon, lat) in CENTRES.items():
        cx, cy = to_utm([lon], [lat])
        out[col] = np.hypot(x - cx[0], y - cy[0])
    return pd.DataFrame(out)


def to_utm(lon, lat):
    s = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=C.CRS_WGS84).to_crs(C.CRS_UTM)
    return s.x.to_numpy(), s.y.to_numpy()


def to_wgs84(x, y):
    s = gpd.GeoSeries(gpd.points_from_xy(x, y), crs=C.CRS_UTM).to_crs(C.CRS_WGS84)
    return s.y.to_numpy(), s.x.to_numpy()   # lat, lon


def inside_study_area(lon, lat) -> np.ndarray:
    x, y = to_utm(lon, lat)
    area = mapped_area_utm()
    return np.array([area.contains(p) for p in gpd.points_from_xy(x, y)])


# ---------------------------------------------------------------------------
# Ad details -> model columns
# ---------------------------------------------------------------------------
def encode_ad(imar: str, m2: float, emsal=None, gabari=None, tapu="Müstakil Tapulu",
              kimden="Emlak Ofisinden") -> dict:
    g_raw = "" if gabari is None or (isinstance(gabari, float) and np.isnan(gabari)) else str(gabari).strip()
    serbest = g_raw.lower() == "serbest"
    try:
        g_num = float(g_raw.replace(",", ".")) if g_raw and not serbest else np.nan
    except ValueError:
        g_num = np.nan
    e = np.nan if emsal is None or (isinstance(emsal, float) and np.isnan(emsal)) else float(emsal)
    group = C.IMAR_GROUPS[imar]
    row = {"log_m2": float(np.log(m2)), "emsal": e, "emsal_missing": int(np.isnan(e)),
           "gabari": g_num, "gabari_serbest": int(serbest)}
    for gname in ["villa", "konut", "toplu_konut", "ticari", "sanayi"]:
        row[f"imar_{gname}"] = int(group == gname)
    row["tapu_hisseli"] = int(tapu != "Müstakil Tapulu")
    row["kimden_sahibinden"] = int(kimden == "Sahibinden")
    return row


def point_features(lat: float, lon: float, ad: dict, extra=None) -> pd.DataFrame:
    x, y = to_utm([lon], [lat])
    df = pd.DataFrame([ad])
    df = pd.concat([df, raster_features(x, y), distance_features(x, y, extra)], axis=1)
    df["x"], df["y"] = x, y
    return df


def listing_features(df: pd.DataFrame) -> pd.DataFrame:
    """Compute every model column for a table of listings (ad details + lat/lon)."""
    x, y = to_utm(df["longitude"].to_numpy(), df["latitude"].to_numpy())
    ads = pd.DataFrame([encode_ad(r.imar_durumu, r.m2, r.emsal, r.gabari, r.tapu_durumu, r.kimden)
                        for r in df.itertuples()])
    out = df.reset_index(drop=True).copy()
    for c in ads.columns:
        out[c] = ads[c].values
    rs = raster_features(x, y)
    ds = distance_features(x, y)
    for c in rs.columns:
        out[c] = rs[c].values
    for c in ds.columns:
        out[c] = ds[c].values
    out["x"], out["y"] = np.round(x, 2), np.round(y, 2)
    return out


# ---------------------------------------------------------------------------
# Model versions
# ---------------------------------------------------------------------------
def list_versions() -> list[dict]:
    """All model versions: 1.0 (shipped) + retrained versions in app_runtime/models."""
    v1 = model_info_v1()
    out = [{"version": "1.0", "date": v1["trained_on"], "n_listings": v1["n_listings"],
            "r2": v1["spatial_cv"]["r2"], "rmse": v1["spatial_cv"]["rmse_tl_m2"],
            "mae": v1["spatial_cv"]["mae_tl_m2"], "path": "models/lgbm_model_v1.0.txt",
            "note": "Step 5 model (LightGBM, tuned with spatial CV)"}]
    if C.VERSIONS_DIR.exists():
        for p in sorted(C.VERSIONS_DIR.glob("v*/info.json")):
            out.append(json.loads(p.read_text(encoding="utf-8")))
    return out


def active_version() -> dict:
    vs = list_versions()
    p = C.RUNTIME / "active_model.json"
    if p.exists():
        want = json.loads(p.read_text(encoding="utf-8")).get("version")
        for v in vs:
            if v["version"] == want:
                return v
    return vs[0]


def set_active_version(version: str):
    C.RUNTIME.mkdir(parents=True, exist_ok=True)
    (C.RUNTIME / "active_model.json").write_text(json.dumps({"version": version}), encoding="utf-8")


@st.cache_resource(show_spinner=False)
def _load_booster(path: str, mtime: float) -> lgb.Booster:
    p = Path(path)
    if not p.exists() and p.name == "lgbm_model_v1.0.txt":
        # Fallback: rebuild the text model from the step 5 joblib file
        import joblib
        joblib.load(C.MODELS_DIR / "best_model.joblib").booster_.save_model(str(p))
    return lgb.Booster(model_file=str(p))


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else C.ROOT / p


def booster(version: dict | None = None) -> lgb.Booster:
    v = version or active_version()
    p = resolve(v["path"])
    return _load_booster(str(p), p.stat().st_mtime if p.exists() else 0.0)


def predict_tl(X: pd.DataFrame, version: dict | None = None) -> np.ndarray:
    """Predicted TL/m² (model target is log TL/m²)."""
    cols = feature_names()
    return np.exp(booster(version).predict(X[cols].astype("float64")))


# ---------------------------------------------------------------------------
# Grid (90 m) used for maps that change in the app
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Preparing the 90 m prediction grid ...")
def grid_cells(version: str) -> pd.DataFrame:
    """Cell centres (every 3rd 30 m cell inside the mapped area) with all location features."""
    prof = grid_profile()
    mask = rio_features.rasterize(
        [(mapped_area_utm(), 1)], out_shape=(prof["height"], prof["width"]),
        transform=prof["transform"], fill=0, dtype="uint8").astype(bool)
    sub = np.zeros_like(mask)
    sub[C.GRID_STEP // 2::C.GRID_STEP, C.GRID_STEP // 2::C.GRID_STEP] = True
    rows, cols = np.nonzero(mask & sub)
    t = prof["transform"]
    x = t.c + (cols + 0.5) * t.a
    y = t.f + (rows + 0.5) * t.e
    df = pd.DataFrame({"row": rows // C.GRID_STEP, "col": cols // C.GRID_STEP, "x": x, "y": y})
    layers = focal_layers()
    for name, arr in layers.items():
        df[name] = arr[rows, cols]
    d = distance_features(x, y)
    for c in d.columns:
        df[c] = d[c].values.astype("float32")
    rs_ok = df[BAND_NAMES].notna().all(axis=1)
    return df.loc[rs_ok].reset_index(drop=True)


def grid_shape() -> tuple[int, int]:
    prof = grid_profile()
    s = C.GRID_STEP
    return (prof["height"] - s // 2 + s - 1) // s, (prof["width"] - s // 2 + s - 1) // s


def grid_transform():
    t = grid_profile()["transform"]
    from affine import Affine
    s = C.GRID_STEP
    return Affine(t.a * s, 0, t.c, 0, t.e * s, t.f)


def predict_grid(reference: dict, version: dict | None = None, extra=None) -> np.ndarray:
    """2-D array of predicted TL/m² on the 90 m grid (NaN outside the area)."""
    cells = grid_cells(layers_version())
    X = cells.copy()
    ad = encode_ad(**reference)
    for k, v in ad.items():
        X[k] = v
    if extra:
        d = distance_features(cells["x"].to_numpy(), cells["y"].to_numpy(), extra)
        for c in d.columns:
            X[c] = d[c].values
    pred = predict_tl(X, version)
    out = np.full(grid_shape(), np.nan, dtype="float32")
    out[cells["row"].to_numpy(), cells["col"].to_numpy()] = pred
    return out


@st.cache_data(show_spinner="Predicting the value map ...", max_entries=8)
def value_grid(reference_items: tuple, version_key: str, layers_key: str) -> np.ndarray:
    ref = dict(reference_items)
    v = next(v for v in list_versions() if v["version"] == version_key)
    return predict_grid(ref, v)


def current_value_grid(reference: dict | None = None, version: dict | None = None) -> np.ndarray:
    ref = reference or C.REFERENCE
    v = version or active_version()
    return value_grid(tuple(sorted(ref.items())), v["version"], layers_version())


def index_of(values: np.ndarray, grid: np.ndarray) -> np.ndarray:
    return 100.0 * values / np.nanmedian(grid)


def grid_to_geotiff_bytes(arr: np.ndarray, description: str) -> bytes:
    from rasterio.io import MemoryFile
    prof = grid_profile().copy()
    h, w = arr.shape
    prof.update(height=h, width=w, transform=grid_transform(), dtype="float32", count=1,
                nodata=C.NODATA, compress="deflate", tiled=False)
    prof.pop("blockxsize", None)
    prof.pop("blockysize", None)
    with MemoryFile() as mem:
        with mem.open(**prof) as dst:
            dst.write(np.where(np.isnan(arr), C.NODATA, arr).astype("float32"), 1)
            dst.set_band_description(1, description)
        return mem.read()


def grid_to_web(arr: np.ndarray):
    """Reproject a grid array to Web Mercator for display; returns (array, [[s, w], [n, e]])."""
    h, w = arr.shape
    src_t = grid_transform()
    dst_t, dw, dh = calculate_default_transform(C.CRS_UTM, "EPSG:3857", w, h,
                                                *rasterio.transform.array_bounds(h, w, src_t))
    dst = np.full((dh, dw), np.nan, dtype="float32")
    reproject(arr, dst, src_transform=src_t, src_crs=C.CRS_UTM, dst_transform=dst_t,
              dst_crs="EPSG:3857", resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
    b = rasterio.transform.array_bounds(dh, dw, dst_t)
    wb, sb, eb, nb = transform_bounds("EPSG:3857", C.CRS_WGS84, *b)
    return dst, [[sb, wb], [nb, eb]]


# ---------------------------------------------------------------------------
# Listings with predictions
# ---------------------------------------------------------------------------
def uploaded_listings_path() -> Path:
    return C.UPLOAD_DIR / "listings_uploaded.csv"


def uploaded_listings() -> pd.DataFrame:
    p = uploaded_listings_path()
    if not p.exists():
        return pd.DataFrame()
    return pd.read_csv(p, encoding="utf-8", dtype={"gabari": str, "listing_id": str})


def all_listings() -> pd.DataFrame:
    """Collected + uploaded listings with the model columns."""
    base = base_dataset().copy()
    if layers_version() != "base":
        base = listing_features(base.assign(gabari=base["gabari_raw"]))
    up = uploaded_listings()
    if len(up):
        up = listing_features(up)
        up["unit_tl_m2"] = up["fiyat_tl"] / up["m2"]
        up["log_unit_tl_m2"] = np.log(up["unit_tl_m2"])
        up["source"] = "uploaded"
        up["gabari_raw"] = up["gabari"]
        base = pd.concat([base, up], ignore_index=True)
    return base


@st.cache_data(show_spinner=False)
def oof_v1() -> pd.DataFrame:
    return pd.read_csv(C.RESULTS_DIR / "oof_predictions.csv")[["listing_id", "pred_LightGBM"]]


def listings_with_predictions(version: dict | None = None) -> pd.DataFrame:
    """Listings + predicted TL/m² + fair-price label.

    For the collected listings the prediction is the out-of-fold prediction of
    spatial cross-validation (the listing's own price was not used to predict it).
    """
    v = version or active_version()
    df = all_listings()
    df["pred_fit_tl_m2"] = predict_tl(df, v)
    oof_path = resolve(v["oof_path"]) if v.get("oof_path") else None
    if v["version"] == "1.0":
        oof = oof_v1().rename(columns={"pred_LightGBM": "pred_oof"})
    elif oof_path and oof_path.exists():
        oof = pd.read_csv(oof_path)[["listing_id", "pred_oof"]]
    else:
        oof = pd.DataFrame(columns=["listing_id", "pred_oof"])
    df = df.merge(oof, on="listing_id", how="left")
    df["pred_tl_m2"] = df["pred_oof"].fillna(df["pred_fit_tl_m2"])
    grid = current_value_grid(version=v)
    df["value_index"] = index_of(df["pred_tl_m2"].to_numpy(), grid)
    df["price_ratio"] = df["unit_tl_m2"] / df["pred_tl_m2"]
    df["fair_label"] = df["price_ratio"].map(fair_label)
    df["value_class"] = df["value_index"].map(value_class)
    return df


def fair_label(ratio: float, band: float = C.FAIR_BAND) -> str:
    if ratio < 1 - band:
        return "Underpriced"
    if ratio > 1 + band:
        return "Overpriced"
    return "Fair"


def value_class(index: float) -> str:
    for name, (lo, hi) in C.VALUE_CLASSES.items():
        if lo <= index < hi:
            return name
    return list(C.VALUE_CLASSES)[-1]


# ---------------------------------------------------------------------------
# Retraining
# ---------------------------------------------------------------------------
def spatial_folds(df: pd.DataFrame, n_folds: int = 5, size: float = 3000) -> np.ndarray:
    from sklearn.model_selection import GroupKFold
    groups = (np.floor(df["x"] / size).astype(int).astype(str) + "_" +
              np.floor(df["y"] / size).astype(int).astype(str))
    folds = np.zeros(len(df), dtype=int)
    for k, (_, te) in enumerate(GroupKFold(n_splits=n_folds).split(df, groups=groups)):
        folds[te] = k
    return folds


def metrics(obs, pred) -> dict:
    from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
    return {"r2": float(r2_score(obs, pred)),
            "rmse": float(np.sqrt(mean_squared_error(obs, pred))),
            "mae": float(mean_absolute_error(obs, pred))}


def _lgbm(params):
    return lgb.LGBMRegressor(random_state=42, n_jobs=-1, verbose=-1, **params)


def retrain(df: pd.DataFrame, note: str = "", log=print) -> dict:
    """Spatial CV + final fit on df; saves a new model version and returns its info."""
    params = model_info_v1()["params"]
    cols = feature_names()
    X, y = df[cols].astype("float64"), df["log_unit_tl_m2"].to_numpy()
    folds = spatial_folds(df)
    oof = np.zeros(len(df))
    for k in np.unique(folds):
        tr, te = folds != k, folds == k
        oof[te] = _lgbm(params).fit(X[tr], y[tr]).predict(X[te])
        log(f"fold {k + 1}/5 done")
    oof_tl = np.exp(oof)
    m = metrics(df["unit_tl_m2"].to_numpy(), oof_tl)
    final = _lgbm(params).fit(X, y)
    vs = list_versions()
    major_minor = [tuple(int(p) for p in v["version"].split(".")) for v in vs]
    new = f"{max(major_minor)[0]}.{max(major_minor)[1] + 1}"
    stamp = datetime.now()
    d = C.VERSIONS_DIR / f"v{new}"
    d.mkdir(parents=True, exist_ok=True)
    final.booster_.save_model(str(d / "model.txt"))
    pd.DataFrame({"listing_id": df["listing_id"], "fold": folds,
                  "observed_tl_m2": df["unit_tl_m2"], "pred_oof": np.round(oof_tl, 1)}
                 ).to_csv(d / "oof.csv", index=False)
    info = {"version": new, "date": stamp.strftime("%Y-%m-%d %H:%M"), "n_listings": int(len(df)),
            "n_uploaded": int((df["source"] == "uploaded").sum()),
            "r2": round(m["r2"], 4), "rmse": round(m["rmse"], 1), "mae": round(m["mae"], 1),
            "path": (d / "model.txt").relative_to(C.ROOT).as_posix(),
            "oof_path": (d / "oof.csv").relative_to(C.ROOT).as_posix(),
            "params": params, "note": note or "Retrained in the web app with uploaded data"}
    (d / "info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info
