"""Validation of uploaded listings and feature data (CSV or GeoJSON)."""
from __future__ import annotations

import io
import json

import numpy as np
import pandas as pd
import geopandas as gpd

from . import config as C
from . import engine as E

LISTING_COLUMNS = ["listing_id", "ilan_tarihi", "mahalle", "imar_durumu", "m2", "fiyat_tl", "emsal", "gabari",
                   "tapu_durumu", "kimden", "latitude", "longitude"]
LISTING_REQUIRED = ["imar_durumu", "m2", "fiyat_tl", "latitude", "longitude"]
FEATURE_COLUMNS = ["layer", "name", "latitude", "longitude"]
PRIVATE_COLUMNS = ["ilan_no", "url", "link", "telefon", "phone", "satici", "seller", "ad_soyad"]


def read_table(file) -> tuple[pd.DataFrame | None, gpd.GeoDataFrame | None, str | None]:
    """Read an uploaded CSV or GeoJSON. Returns (table, geodataframe or None, error)."""
    name = file.name.lower()
    raw = file.getvalue()
    try:
        if name.endswith(".csv"):
            for enc in ("utf-8-sig", "cp1254", "latin-1"):
                try:
                    text = raw.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            sep = ";" if text.splitlines()[0].count(";") > text.splitlines()[0].count(",") else ","
            df = pd.read_csv(io.StringIO(text), sep=sep, dtype=str, keep_default_na=False)
            df.columns = [c.strip().lower() for c in df.columns]
            return df, None, None
        if name.endswith((".geojson", ".json")):
            gdf = gpd.read_file(io.BytesIO(raw))
            if gdf.crs is None:
                gdf = gdf.set_crs(C.CRS_WGS84)
            gdf = gdf.to_crs(C.CRS_WGS84)
            gdf.columns = [c.strip().lower() if c != "geometry" else c for c in gdf.columns]
            return pd.DataFrame(gdf.drop(columns="geometry")).astype(str), gdf, None
    except Exception as exc:  # noqa: BLE001
        return None, None, f"The file could not be read ({type(exc).__name__}: {exc}). Use the template."
    return None, None, "Unsupported file type. Upload a .csv or .geojson file."


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.strip().str.replace(" ", "").str.replace(",", "."), errors="coerce")


def validate_listings(df: pd.DataFrame, gdf: gpd.GeoDataFrame | None):
    """Return (clean valid rows, table of errors, list of general messages)."""
    msgs, errors = [], []
    df = df.copy()
    if gdf is not None:
        if not (gdf.geom_type == "Point").all():
            return None, None, ["GeoJSON listings must be Point features (one point per parcel)."]
        df["longitude"] = gdf.geometry.x.astype(str).values
        df["latitude"] = gdf.geometry.y.astype(str).values
    priv = [c for c in df.columns if c in PRIVATE_COLUMNS]
    if priv:
        df = df.drop(columns=priv)
        msgs.append(f"Private columns removed and not stored: {', '.join(priv)} (listing numbers, URLs and "
                    "seller details are never stored in the app).")
    missing = [c for c in LISTING_REQUIRED if c not in df.columns]
    if missing:
        return None, None, [f"Missing required column(s): {', '.join(missing)}. "
                            f"Expected columns: {', '.join(LISTING_COLUMNS)}."]
    for c in LISTING_COLUMNS:
        if c not in df.columns:
            df[c] = ""
    out = pd.DataFrame({"row": np.arange(2, len(df) + 2)})
    out["listing_id"] = df["listing_id"].str.strip().values
    out["ilan_tarihi"] = pd.to_datetime(df["ilan_tarihi"].str.strip(), errors="coerce").values
    out["mahalle"] = df["mahalle"].str.strip().values
    out["imar_durumu"] = df["imar_durumu"].str.strip().values
    out["m2"] = _num(df["m2"]).values
    out["fiyat_tl"] = _num(df["fiyat_tl"]).values
    out["emsal"] = _num(df["emsal"]).values
    out["gabari"] = df["gabari"].str.strip().values
    out["tapu_durumu"] = df["tapu_durumu"].str.strip().replace("", "Müstakil Tapulu").values
    out["kimden"] = df["kimden"].str.strip().replace("", "Emlak Ofisinden").values
    out["latitude"] = _num(df["latitude"]).values
    out["longitude"] = _num(df["longitude"]).values

    def err(i, col, text):
        errors.append({"row": int(out.row[i]), "column": col, "problem": text})

    inside = np.zeros(len(out), dtype=bool)
    ok_coord = out.latitude.between(-90, 90) & out.longitude.between(-180, 180)
    if ok_coord.any():
        inside[ok_coord.to_numpy()] = E.inside_study_area(out.longitude[ok_coord].to_numpy(),
                                                          out.latitude[ok_coord].to_numpy())
    for i, r in out.iterrows():
        if r.imar_durumu not in C.IMAR_OPTIONS:
            err(i, "imar_durumu", f"'{r.imar_durumu}' is not allowed. Use one of: {', '.join(C.IMAR_OPTIONS)}")
        if not (r.m2 > 0):
            err(i, "m2", "must be a positive number (parcel area in m²)")
        if not (r.fiyat_tl > 0):
            err(i, "fiyat_tl", "must be a positive number (total asking price in TL)")
        if pd.notna(r.emsal) and not (0 < r.emsal <= 5):
            err(i, "emsal", "must be between 0 and 5, or empty")
        elif pd.isna(r.emsal) and str(df["emsal"].iloc[i]).strip() not in ("", "nan", "None"):
            err(i, "emsal", f"'{df['emsal'].iloc[i]}' is not a number")
        g = str(r.gabari).strip()
        if g not in ("", "nan", "None") and g.lower() != "serbest" and pd.isna(_num(pd.Series([g]))[0]):
            err(i, "gabari", f"'{g}' must be a number in metres, 'Serbest' or empty")
        if r.tapu_durumu not in C.TAPU_OPTIONS:
            err(i, "tapu_durumu", f"'{r.tapu_durumu}' is not allowed. Use one of: {', '.join(C.TAPU_OPTIONS)}")
        if r.kimden not in C.KIMDEN_OPTIONS:
            err(i, "kimden", f"'{r.kimden}' is not allowed. Use one of: {', '.join(C.KIMDEN_OPTIONS)}")
        if pd.isna(r.latitude) or pd.isna(r.longitude):
            err(i, "latitude/longitude", "coordinates are missing or not numbers (use decimal degrees, WGS 84)")
        elif not ok_coord[i]:
            err(i, "latitude/longitude", "coordinates are out of range (latitude −90…90, longitude −180…180)")
        elif not inside[i]:
            hint = " (latitude and longitude may be swapped)" if E.inside_study_area([r.latitude], [r.longitude])[0] \
                else ""
            err(i, "latitude/longitude", f"point {r.latitude:.5f}, {r.longitude:.5f} is outside the study "
                                         f"area (Gölbaşı){hint}")
        if pd.notna(r.m2) and pd.notna(r.fiyat_tl) and r.m2 > 0 and r.fiyat_tl > 0:
            u = r.fiyat_tl / r.m2
            if u < 100 or u > 500_000:
                err(i, "fiyat_tl", f"unit price {u:,.0f} TL/m² is not plausible (check price and m²)")
    err_df = pd.DataFrame(errors, columns=["row", "column", "problem"])
    bad = set(err_df.row)
    valid = out[~out.row.isin(bad)].copy()
    existing = set(E.base_dataset().listing_id) | set(E.uploaded_listings().get("listing_id", pd.Series(dtype=str)))
    n0 = len(existing)
    ids = []
    k = 1
    for lid in valid.listing_id:
        if lid and lid not in existing and lid not in ids:
            ids.append(lid)
        else:
            while f"UPL{k:04d}" in existing or f"UPL{k:04d}" in ids:
                k += 1
            ids.append(f"UPL{k:04d}")
            k += 1
    valid["listing_id"] = ids
    valid["ilan_tarihi"] = pd.to_datetime(valid["ilan_tarihi"]).dt.strftime("%Y-%m-%d")
    valid["gabari"] = valid["gabari"].replace({"nan": "", "None": ""})
    return valid.drop(columns="row"), err_df, msgs


def validate_features(df: pd.DataFrame, gdf: gpd.GeoDataFrame | None):
    """Feature data: new points/lines/polygons for the vector layers."""
    msgs, errors = [], []
    if "layer" not in df.columns:
        return None, None, [f"Missing column 'layer'. Allowed layers: {', '.join(C.FACILITY_LAYERS)}, "
                            "lakes, rivers."]
    if gdf is None:
        miss = [c for c in ["latitude", "longitude"] if c not in df.columns]
        if miss:
            return None, None, [f"Missing column(s): {', '.join(miss)}. Expected: {', '.join(FEATURE_COLUMNS)}."]
        lat, lon = _num(df["latitude"]), _num(df["longitude"])
        geom = gpd.points_from_xy(lon.fillna(0), lat.fillna(0))
        gdf = gpd.GeoDataFrame(df.copy(), geometry=geom, crs=C.CRS_WGS84)
        bad_xy = lat.isna() | lon.isna()
    else:
        bad_xy = pd.Series(False, index=gdf.index)
    gdf = gdf.reset_index(drop=True)
    allowed = list(E.OSM_LAYERS)
    area = E.mapped_area_utm()
    utm = gdf.to_crs(C.CRS_UTM).geometry
    for i in range(len(gdf)):
        row = i + 2
        layer = str(gdf["layer"].iloc[i]).strip()
        if layer not in allowed:
            errors.append({"row": row, "column": "layer", "problem": f"'{layer}' is not allowed. Use one of: "
                                                                    f"{', '.join(allowed)}"})
        if bad_xy.iloc[i]:
            errors.append({"row": row, "column": "latitude/longitude", "problem": "missing or not a number"})
        elif utm.iloc[i] is None or utm.iloc[i].is_empty or not utm.iloc[i].is_valid:
            errors.append({"row": row, "column": "geometry", "problem": "empty or invalid geometry"})
        elif not utm.iloc[i].intersects(area):
            errors.append({"row": row, "column": "geometry", "problem": "outside the study area (Gölbaşı)"})
    err_df = pd.DataFrame(errors, columns=["row", "column", "problem"])
    keep = ~pd.Series(np.arange(2, len(gdf) + 2)).isin(set(err_df.row)).to_numpy()
    valid = gdf.loc[keep, ["layer", "geometry"]].copy()
    valid["layer"] = valid["layer"].astype(str).str.strip()
    valid["name"] = gdf.loc[keep, "name"].astype(str).values if "name" in gdf.columns else ""
    return valid, err_df, msgs


def save_listings(valid: pd.DataFrame):
    C.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    old = E.uploaded_listings()
    cols = [c for c in LISTING_COLUMNS]
    new = pd.concat([old, valid[cols]], ignore_index=True) if len(old) else valid[cols]
    new.to_csv(E.uploaded_listings_path(), index=False, encoding="utf-8")


def save_features(valid: gpd.GeoDataFrame):
    C.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    p = E.uploaded_features_path()
    if p.exists():
        old = gpd.read_file(p)
        valid = pd.concat([old, valid.to_crs(C.CRS_WGS84)], ignore_index=True)
    gpd.GeoDataFrame(valid, geometry="geometry", crs=C.CRS_WGS84).to_file(p, driver="GeoJSON")
