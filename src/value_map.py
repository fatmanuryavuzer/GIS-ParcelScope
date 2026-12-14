"""
Step 6: land value map (TL/m²) on a 30 m grid over the study area (Gölbaşı, Ankara).

The grid is the 30 m grid of data/rasters/*.tif (EPSG:32636). For every cell centre
the same features as for the listings are computed from the local layers
(raster mean in a 200 m circle, distances to the vector layers), the ad details are
set to a reference parcel, and the best model predicts TL/m².

study_area_mask(profile, boundary, points)   cells inside the mapped area
grid_features(mask, profile, raster_dir, osm_dir, reference)
predict_grid(model, feats, mask)             TL/m² array (NaN outside the area)
write_tif(path, arr, profile)
"""
from __future__ import annotations

import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio import features as rio_features
from scipy import ndimage
from shapely import STRtree

import features as F   # src/features.py (step 3)
import models as M     # src/models.py (step 5)

# Ad details of the reference parcel used for the map (most common listing type)
REFERENCE_PARCEL = {
    "log_m2": float(np.log(1000)),   # 1 000 m²
    "emsal": 0.20, "emsal_missing": 0,
    "gabari": 6.5, "gabari_serbest": 0,
    "imar_villa": 1, "imar_konut": 0, "imar_toplu_konut": 0, "imar_ticari": 0, "imar_sanayi": 0,
    "tapu_hisseli": 0, "kimden_sahibinden": 0,
}

# Mapped area = Gölbaşı district + convex hull of all listings (1 km margin)
HULL_BUFFER_M = 1000


def grid_profile(raster_dir: str) -> dict:
    with rasterio.open(os.path.join(raster_dir, f"{F.BAND_NAMES[0]}.tif")) as src:
        return src.profile.copy()


def study_area(boundary: gpd.GeoDataFrame, points: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Polygon of the mapped area in UTM 36N."""
    district = boundary.to_crs(F.CRS_UTM).union_all()
    hull = points.to_crs(F.CRS_UTM).union_all().convex_hull.buffer(HULL_BUFFER_M)
    return gpd.GeoDataFrame({"name": ["mapped area"]}, geometry=[district.union(hull)], crs=F.CRS_UTM)


def study_area_mask(profile: dict, area: gpd.GeoDataFrame) -> np.ndarray:
    """True for grid cells whose centre is inside the area."""
    return rio_features.rasterize(
        [(g, 1) for g in area.to_crs(F.CRS_UTM).geometry],
        out_shape=(profile["height"], profile["width"]), transform=profile["transform"],
        fill=0, dtype="uint8").astype(bool)


def _circle_kernel(px: float, radius_m: float = F.BUFFER_M) -> np.ndarray:
    r = int(np.ceil(radius_m / px))
    dr, dc = np.mgrid[-r:r + 1, -r:r + 1]
    return (((dr * px) ** 2 + (dc * px) ** 2) <= radius_m ** 2).astype("float64")


def focal_means(raster_dir: str) -> dict[str, np.ndarray]:
    """Mean of every layer in a 200 m circle around each cell centre.
    Same circle as F.raster_buffer_means, so grid and listing features match."""
    out = {}
    for name in F.BAND_NAMES:
        with rasterio.open(os.path.join(raster_dir, f"{name}.tif")) as src:
            arr = src.read(1).astype("float64")
            nod = src.nodata if src.nodata is not None else F.NODATA
            px = abs(src.transform.a)
        arr[arr == nod] = np.nan
        k = _circle_kernel(px)
        valid = ~np.isnan(arr)
        s = ndimage.convolve(np.where(valid, arr, 0.0), k, mode="constant", cval=0.0)
        n = ndimage.convolve(valid.astype("float64"), k, mode="constant", cval=0.0)
        with np.errstate(invalid="ignore", divide="ignore"):
            out[name] = (s / n).astype("float32")
    return out


def cell_centres(profile: dict, mask: np.ndarray):
    rows, cols = np.nonzero(mask)
    t = profile["transform"]
    x = t.c + (cols + 0.5) * t.a
    y = t.f + (rows + 0.5) * t.e
    return rows, cols, x, y


def grid_features(mask: np.ndarray, profile: dict, raster_dir: str, osm_dir: str,
                  reference: dict = REFERENCE_PARCEL, log=print) -> pd.DataFrame:
    """Model feature table, one row per cell inside the mask."""
    rows, cols, x, y = cell_centres(profile, mask)
    log(f"{len(x):,} grid cells")
    df = pd.DataFrame(index=np.arange(len(x)))
    for k, v in reference.items():
        df[k] = v
    for name, arr in focal_means(raster_dir).items():
        df[name] = arr[rows, cols]
    log("raster features done")
    pts = gpd.points_from_xy(x, y)
    for name in F.OSM_LAYERS:
        layer = gpd.read_file(os.path.join(osm_dir, f"{name}.gpkg")).to_crs(F.CRS_UTM)
        geoms = layer.geometry[~layer.geometry.is_empty & layer.geometry.notna()].to_numpy()
        idx, dist = STRtree(geoms).query_nearest(pts, return_distance=True, all_matches=False)
        d = np.full(len(x), np.nan, dtype="float32")
        d[idx[0]] = dist
        df[f"dist_{name}"] = d
        log(f"dist_{name} done")
    for col, (lon, lat) in F.CENTRES.items():
        cx, cy = F._to_utm([lon], [lat])
        df[col] = np.hypot(x - cx[0], y - cy[0]).astype("float32")
    df["row"], df["col"] = rows, cols
    return df


def predict_grid(model, feats: pd.DataFrame, shape) -> np.ndarray:
    """TL/m² for every cell (NaN outside the area or where a raster has no data)."""
    out = np.full(shape, np.nan, dtype="float32")
    X = feats[M.FEATURES]
    ok = X.drop(columns=["emsal", "gabari"]).notna().all(axis=1).to_numpy()
    pred = np.exp(model.predict(X[ok]))
    out[feats["row"].to_numpy()[ok], feats["col"].to_numpy()[ok]] = pred
    return out


def price_index(value: np.ndarray) -> np.ndarray:
    """Price index: study-area median = 100."""
    return (100 * value / np.nanmedian(value)).astype("float32")


def write_tif(path: str, arr: np.ndarray, profile: dict, nodata: float = -9999.0):
    p = profile.copy()
    p.update(dtype="float32", count=1, nodata=nodata, compress="deflate", predictor=3, tiled=True,
             blockxsize=256, blockysize=256)
    with rasterio.open(path, "w", **p) as dst:
        dst.write(np.where(np.isnan(arr), nodata, arr).astype("float32"), 1)
