"""
Step 4: spatial regression dataset and spatial autocorrelation (Gölbaşı, Ankara).

build_dataset(features_csv)            one row per listing, label + all features
save_value_points(features_csv, dir)   step 2 layer: value_points.csv + value_points.geojson
save_outputs(df, out_dir)              value_points.gpkg/.shp + regression_dataset.csv
global_morans_i(gdf, column, k)        Global Moran's I with KNN weights
local_morans_i(gdf, column, k)         LISA (Local Moran's I) cluster labels
"""
from __future__ import annotations

import os
import numpy as np
import pandas as pd
import geopandas as gpd
from libpysal.weights import KNN, DistanceBand
from esda.moran import Moran, Moran_Local

CRS_WGS84 = "EPSG:4326"
CRS_UTM = "EPSG:32636"   # UTM zone 36N, metres
SEED = 42
PERMUTATIONS = 999

# Remote-sensing and distance features from step 3 (src/features.py)
RS_FEATURES = [
    "ndvi", "ndbi", "mndwi", "viirs", "elevation", "slope",
    "lc_tree", "lc_grass", "lc_crop", "lc_built", "lc_bare", "lc_water",
    "built_2026", "built_change",
]
DIST_FEATURES = [
    "dist_main_roads", "dist_public_transport", "dist_schools", "dist_hospitals",
    "dist_parks", "dist_lakes", "dist_rivers", "dist_shops",
    "dist_ankara_centre", "dist_golbasi_centre",
]

# Zoning groups used for the one-hot columns
IMAR_GROUPS = {
    "Villa": "villa",
    "Konut": "konut",
    "Toplu Konut": "toplu_konut",
    "Ticari": "ticari",
    "Ticari + Konut": "ticari",
    "Sanayi": "sanayi",
}

# Final column order of regression_dataset.csv
ID_COLS = ["listing_id", "latitude", "longitude", "x", "y"]
LABEL_COLS = ["unit_tl_m2", "log_unit_tl_m2"]
AD_FEATURES = [
    "m2", "log_m2", "emsal", "emsal_missing", "gabari", "gabari_serbest",
    "imar_durumu", "imar_villa", "imar_konut", "imar_toplu_konut", "imar_ticari", "imar_sanayi",
    "tapu_durumu", "tapu_hisseli", "kimden_sahibinden",
]
INFO_COLS = ["mahalle", "ilan_tarihi", "toplama_tarihi", "fiyat_tl", "outlier_flag"]

# Shapefile field names are limited to 10 characters
SHP_NAMES = {
    "listing_id": "listing_id", "unit_tl_m2": "unit_tl_m2", "log_unit_tl_m2": "log_unit",
    "emsal_missing": "emsal_miss", "gabari_serbest": "gabari_srb", "imar_durumu": "imar",
    "imar_toplu_konut": "imar_toplu", "imar_ticari": "imar_ticar", "imar_sanayi": "imar_sanay",
    "tapu_durumu": "tapu", "tapu_hisseli": "tapu_hisse", "kimden_sahibinden": "sahibinden",
    "ilan_tarihi": "ilan_tarih", "toplama_tarihi": "toplama_t", "outlier_flag": "outlier",
    "built_2026": "built_2026", "built_change": "built_chg",
    "dist_main_roads": "d_mainroad", "dist_public_transport": "d_transit",
    "dist_schools": "d_school", "dist_hospitals": "d_hospital", "dist_parks": "d_park",
    "dist_lakes": "d_lake", "dist_rivers": "d_river", "dist_shops": "d_shop",
    "dist_ankara_centre": "d_ankara", "dist_golbasi_centre": "d_golbasi",
}


def build_dataset(features_csv: str) -> pd.DataFrame:
    """Read the step 3 feature table and return the regression dataset."""
    f = pd.read_csv(features_csv, encoding="utf-8-sig")
    df = pd.DataFrame({"listing_id": f["id"]})
    for c in ["latitude", "longitude", "x", "y", "unit_tl_m2", "m2", "emsal", "imar_durumu", "tapu_durumu"]:
        df[c] = f[c]
    df["x"] = df["x"].round(2)
    df["y"] = df["y"].round(2)
    df["log_unit_tl_m2"] = np.log(df["unit_tl_m2"]).round(4)
    df["log_m2"] = np.log(df["m2"]).round(4)

    # Missing emsal kept as empty, with a flag (56 ads did not state it)
    df["emsal_missing"] = df["emsal"].isna().astype(int)

    # Gabari: number in metres, "Serbest" (free) becomes a flag
    g = f["gabari"].astype(str).str.strip()
    df["gabari_serbest"] = (g.str.lower() == "serbest").astype(int)
    df["gabari"] = pd.to_numeric(g.str.replace(",", "."), errors="coerce")

    # One-hot zoning groups
    groups = f["imar_durumu"].map(IMAR_GROUPS)
    unknown = f.loc[groups.isna(), "imar_durumu"].unique()
    if len(unknown):
        raise ValueError(f"Unknown imar_durumu values: {unknown}")
    for name in sorted(set(IMAR_GROUPS.values())):
        df[f"imar_{name}"] = (groups == name).astype(int)

    df["tapu_hisseli"] = (f["tapu_durumu"] != "Müstakil Tapulu").astype(int)
    df["kimden_sahibinden"] = (f["kimden"] == "Sahibinden").astype(int)

    for c in RS_FEATURES + DIST_FEATURES:
        df[c] = f[c]

    df["mahalle"] = f["mahalle"]
    df["ilan_tarihi"] = pd.to_datetime(f["ilan_tarihi"]).dt.strftime("%Y-%m-%d")
    df["toplama_tarihi"] = pd.to_datetime(f["toplama_tarihi"]).dt.strftime("%Y-%m-%d")
    df["fiyat_tl"] = f["fiyat_tl"]

    # Outliers are flagged, not removed: Tukey fences (1.5 IQR) on log unit price
    q1, q3 = df["log_unit_tl_m2"].quantile([0.25, 0.75])
    iqr = q3 - q1
    df["outlier_flag"] = ((df["log_unit_tl_m2"] < q1 - 1.5 * iqr) |
                          (df["log_unit_tl_m2"] > q3 + 1.5 * iqr)).astype(int)

    return df[ID_COLS + LABEL_COLS + AD_FEATURES + RS_FEATURES + DIST_FEATURES + INFO_COLS]


# Columns of the step 2 listing layer (ad details + coordinates)
VALUE_POINT_COLS = [
    "listing_id", "ilan_tarihi", "toplama_tarihi", "mahalle", "imar_durumu", "m2", "fiyat_tl",
    "unit_tl_m2", "emsal", "gabari", "tapu_durumu", "kimden", "latitude", "longitude",
    "koordinat_kaynagi", "x", "y",
]


def save_value_points(features_csv: str, out_dir: str) -> dict[str, str]:
    """Step 2 output: listings with ad details as value_points.csv and value_points.geojson (WGS 84)."""
    os.makedirs(out_dir, exist_ok=True)
    f = pd.read_csv(features_csv, encoding="utf-8-sig").rename(columns={"id": "listing_id"})
    for c in ["ilan_tarihi", "toplama_tarihi"]:
        f[c] = pd.to_datetime(f[c]).dt.strftime("%Y-%m-%d")
    vp = f[VALUE_POINT_COLS]
    paths = {"csv": os.path.join(out_dir, "value_points.csv"),
             "geojson": os.path.join(out_dir, "value_points.geojson")}
    vp.to_csv(paths["csv"], index=False, encoding="utf-8")
    g = gpd.GeoDataFrame(vp, geometry=gpd.points_from_xy(vp["longitude"], vp["latitude"]), crs=CRS_WGS84)
    if os.path.exists(paths["geojson"]):
        os.remove(paths["geojson"])
    g.to_file(paths["geojson"], driver="GeoJSON")
    return paths


def to_points(df: pd.DataFrame) -> gpd.GeoDataFrame:
    """Point layer in UTM 36N built from the projected x, y columns."""
    return gpd.GeoDataFrame(df.copy(), geometry=gpd.points_from_xy(df["x"], df["y"]), crs=CRS_UTM)


def save_outputs(df: pd.DataFrame, out_dir: str) -> dict[str, str]:
    """Write regression_dataset.csv, value_points.gpkg and value_points.shp."""
    os.makedirs(out_dir, exist_ok=True)
    paths = {
        "csv": os.path.join(out_dir, "regression_dataset.csv"),
        "gpkg": os.path.join(out_dir, "value_points.gpkg"),
        "shp": os.path.join(out_dir, "value_points.shp"),
    }
    df.to_csv(paths["csv"], index=False, encoding="utf-8")
    gdf = to_points(df)
    gdf.to_file(paths["gpkg"], layer="value_points", driver="GPKG")
    gdf.rename(columns=SHP_NAMES).to_file(paths["shp"], driver="ESRI Shapefile", encoding="utf-8")
    return paths


def knn_weights(gdf: gpd.GeoDataFrame, k: int = 8):
    w = KNN.from_dataframe(gdf, k=k)
    w.transform = "r"   # row-standardised
    return w


def global_morans_i(gdf: gpd.GeoDataFrame, column: str, w) -> dict:
    np.random.seed(SEED)   # reproducible permutation p-value
    m = Moran(gdf[column].values, w, permutations=PERMUTATIONS)
    return {
        "variable": column,
        "morans_i": round(float(m.I), 4),
        "expected_i": round(float(m.EI), 4),
        "z_score": round(float(m.z_sim), 3),
        "p_value_perm": round(float(m.p_sim), 4),
        "p_value_normal": float(f"{m.p_norm:.3g}"),
    }


def sensitivity_table(gdf: gpd.GeoDataFrame, column: str) -> pd.DataFrame:
    """Global Moran's I for several weight definitions."""
    rows = []
    for k in (4, 6, 8, 12):
        r = global_morans_i(gdf, column, knn_weights(gdf, k))
        rows.append({"weights": f"KNN k={k}", **r})
    for d in (1000, 2000, 3000):
        w = DistanceBand.from_dataframe(gdf, threshold=d, binary=True, silence_warnings=True)
        w.transform = "r"
        r = global_morans_i(gdf, column, w)
        rows.append({"weights": f"distance band {d} m ({len(w.islands)} isolated)", **r})
    return pd.DataFrame(rows)


def local_morans_i(gdf: gpd.GeoDataFrame, column: str, w, alpha: float = 0.05) -> gpd.GeoDataFrame:
    """LISA cluster labels (High-High, Low-Low, High-Low, Low-High, Not significant)."""
    lm = Moran_Local(gdf[column].values, w, permutations=PERMUTATIONS, seed=SEED)
    labels = {1: "High-High", 2: "Low-High", 3: "Low-Low", 4: "High-Low"}
    out = gdf[["listing_id", "imar_durumu", "unit_tl_m2", column, "geometry"]].copy()
    out["lisa_i"] = np.round(lm.Is, 4)
    out["lisa_p"] = np.round(lm.p_sim, 4)
    out["lisa_q"] = lm.q
    out["lisa_cluster"] = [labels[q] if p < alpha else "Not significant"
                           for q, p in zip(lm.q, lm.p_sim)]
    return out
