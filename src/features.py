"""
Feature engineering for the Gölbaşı (Ankara) land value model.

Everything here runs locally from files stored in the repository
(data/rasters/*.tif and data/osm/*.gpkg), so the web app can compute the
same features for ANY location without calling Google Earth Engine or
any online API.

Main entry points
-----------------
split_gee_stack(stack_tif, out_dir)          one-off: GEE stack -> one small .tif per layer
download_osm_layers(out_dir)                 one-off: OSM layers -> .gpkg via Overpass (needs internet)
compute_features(df, raster_dir, osm_dir)    adds all feature columns to a table of points
"""
from __future__ import annotations

import os
import warnings
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from shapely import STRtree
from shapely.geometry import box

CRS_WGS84 = "EPSG:4326"
CRS_UTM = "EPSG:32636"        # UTM zone 36N, metres
NODATA = -9999.0

# Export region used in gee/feature_layers_golbasi.js (lon/lat)
REGION_BBOX = (32.44, 39.33, 33.00, 39.90)

# Band order of Golbasi_features_30m.tif (must match the GEE script)
BAND_NAMES = [
    "ndvi", "ndbi", "mndwi", "viirs", "elevation", "slope",
    "lc_tree", "lc_grass", "lc_crop", "lc_built", "lc_bare", "lc_water",
    "built_2026", "built_change",
]

# Radius (m) of the circle around each point used for the raster means
BUFFER_M = 200

# Fixed reference points (WGS84 lon, lat)
CENTRES = {
    "dist_ankara_centre": (32.8541, 39.9208),   # Kızılay Square, Ankara
    "dist_golbasi_centre": (32.8060, 39.7880),  # Gölbaşı town centre (municipality area)
}

# OpenStreetMap layers: name -> {tag key: values} (downloaded via Overpass)
OSM_LAYERS = {
    "main_roads": {"highway": ["motorway", "motorway_link", "trunk", "trunk_link",
                               "primary", "primary_link", "secondary", "secondary_link"]},
    "public_transport": {"highway": "bus_stop",
                         "public_transport": ["platform", "stop_position", "station"],
                         "railway": ["station", "halt", "tram_stop", "subway_entrance"]},
    "schools": {"amenity": ["school", "kindergarten", "college", "university"]},
    "hospitals": {"amenity": ["hospital", "clinic"]},
    "parks": {"leisure": ["park", "garden", "playground"]},
    "lakes": {"natural": "water"},
    "rivers": {"waterway": ["river", "stream", "canal"]},
    "shops": {"shop": ["supermarket", "convenience", "mall"], "amenity": "marketplace"},
}


# --------------------------------------------------------------------------
# One-off preparation
# --------------------------------------------------------------------------
def split_gee_stack(stack_tif: str, out_dir: str, overwrite=False) -> list[str]:
    """Split the 14-band GEE export into one compressed GeoTIFF per layer."""
    os.makedirs(out_dir, exist_ok=True)
    done = [os.path.join(out_dir, f"{n}.tif") for n in BAND_NAMES]
    if not overwrite and all(os.path.exists(p) for p in done):
        print("Rasters already split, skipped")
        return done
    written = []
    with rasterio.open(stack_tif) as src:
        if src.count != len(BAND_NAMES):
            raise ValueError(f"{stack_tif} has {src.count} bands, expected {len(BAND_NAMES)}")
        profile = src.profile.copy()
        profile.update(count=1, dtype="float32", nodata=NODATA, compress="deflate",
                       predictor=3, zlevel=9, tiled=True, blockxsize=256, blockysize=256)
        profile.pop("photometric", None)
        for i, name in enumerate(BAND_NAMES, start=1):
            arr = src.read(i).astype("float32")
            path = os.path.join(out_dir, f"{name}.tif")
            with rasterio.open(path, "w", **profile) as dst:
                dst.write(arr, 1)
                dst.set_band_description(1, name)
            written.append(path)
    return written


OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]


def _overpass_query(tags: dict, bbox) -> str:
    w, s, e, n = bbox
    bb = f"({s},{w},{n},{e})"
    parts = []
    for key, vals in tags.items():
        vals = [vals] if isinstance(vals, str) else vals
        regex = "^(" + "|".join(vals) + ")$"
        for t in ("node", "way", "relation"):
            parts.append(f'{t}["{key}"~"{regex}"]{bb};')
    return "[out:json][timeout:300];(" + "".join(parts) + ");out geom;"


def _overpass_to_gdf(data: dict) -> gpd.GeoDataFrame:
    """Nodes -> points, ways and relations -> lines (enough for distances)."""
    from shapely.geometry import Point, LineString, MultiLineString
    rows = []
    for el in data.get("elements", []):
        geom = None
        if el["type"] == "node" and "lon" in el:
            geom = Point(el["lon"], el["lat"])
        elif el["type"] == "way" and len(el.get("geometry", [])) >= 2:
            geom = LineString([(g["lon"], g["lat"]) for g in el["geometry"]])
        elif el["type"] == "relation":
            lines = [LineString([(g["lon"], g["lat"]) for g in m["geometry"]])
                     for m in el.get("members", []) if len(m.get("geometry") or []) >= 2]
            if lines:
                geom = MultiLineString(lines)
        if geom is not None:
            rows.append({"osm_type": el["type"], "osm_id": str(el["id"]),
                         "name": el.get("tags", {}).get("name", ""), "geometry": geom})
    if not rows:
        return gpd.GeoDataFrame({"osm_type": [], "osm_id": [], "name": []},
                                geometry=gpd.GeoSeries([], crs=CRS_WGS84))
    return gpd.GeoDataFrame(rows, geometry="geometry", crs=CRS_WGS84)


def _layer_ok(path: str) -> int:
    """Number of features in a saved layer, 0 if missing/broken/empty."""
    try:
        return len(gpd.read_file(path)) if os.path.exists(path) else 0
    except Exception:
        return 0


def download_osm_layers(out_dir: str, bbox=REGION_BBOX, overwrite=False) -> dict[str, int]:
    """Download the OSM layers via the Overpass API and save them as .gpkg.

    One query per layer; 3 servers tried in turn, 3 rounds with a pause.
    Layers already saved (and readable, non-empty) are skipped, and a failed
    layer does not stop the others, so the cell can simply be run again.
    """
    import time, requests
    os.makedirs(out_dir, exist_ok=True)
    counts, failed = {}, []
    for name, tags in OSM_LAYERS.items():
        path = os.path.join(out_dir, f"{name}.gpkg")
        n_old = _layer_ok(path)
        if n_old > 0 and not overwrite:
            counts[name] = n_old
            print(f"{name}: already downloaded ({n_old} features), skipped", flush=True)
            continue
        print(f"{name}: downloading ...", flush=True)
        q = _overpass_query(tags, bbox)
        gdf, t0 = None, time.time()
        for attempt in range(3):
            for url in OVERPASS_URLS:
                try:
                    r = requests.post(url, data={"data": q}, timeout=200)
                    if r.status_code != 200:
                        print(f"  server {url.split('/')[2]} answered {r.status_code}", flush=True)
                        continue
                    data = r.json()
                    res = _overpass_to_gdf(data)
                    if len(res) == 0:
                        print(f"  server {url.split('/')[2]} returned no data "
                              f"({data.get('remark', 'empty')[:80]})", flush=True)
                        continue
                    gdf = res
                    break
                except Exception as exc:
                    print(f"  server {url.split('/')[2]} failed ({type(exc).__name__})", flush=True)
            if gdf is not None:
                break
            print("  waiting 30 s before trying again ...", flush=True)
            time.sleep(30)
        if gdf is None:
            failed.append(name)
            print(f"{name}: FAILED, will retry next time you run this cell", flush=True)
            continue
        if os.path.exists(path):
            os.remove(path)
        gdf.to_file(path, driver="GPKG")
        counts[name] = len(gdf)
        print(f"{name}: {len(gdf)} features in {time.time() - t0:.0f} s", flush=True)
    if failed:
        print("\nNot finished:", ", ".join(failed), "-> run this cell again in a few minutes.")
    else:
        print("\nAll OSM layers ready.")
    return counts


# --------------------------------------------------------------------------
# Feature computation
# --------------------------------------------------------------------------
def _to_utm(lon, lat):
    pts = gpd.GeoSeries(gpd.points_from_xy(lon, lat), crs=CRS_WGS84).to_crs(CRS_UTM)
    return pts.x.to_numpy(), pts.y.to_numpy()


def raster_buffer_means(x, y, raster_dir: str, radius_m: float = BUFFER_M) -> pd.DataFrame:
    """Mean of every raster layer inside a circle of radius_m around each point."""
    out = {}
    for name in BAND_NAMES:
        path = os.path.join(raster_dir, f"{name}.tif")
        with rasterio.open(path) as src:
            arr = src.read(1).astype("float64")
            nod = src.nodata if src.nodata is not None else NODATA
            arr[arr == nod] = np.nan
            if src.crs.to_string() != CRS_UTM:
                raise ValueError(f"{path} must be in {CRS_UTM}")
            inv = ~src.transform
            px = abs(src.transform.a)
        cols, rows = inv * (np.asarray(x), np.asarray(y))
        rows = np.floor(rows).astype(int)
        cols = np.floor(cols).astype(int)
        r = int(np.ceil(radius_m / px))
        offs = [(dr, dc) for dr in range(-r, r + 1) for dc in range(-r, r + 1)
                if (dr * px) ** 2 + (dc * px) ** 2 <= radius_m ** 2]
        h, w = arr.shape
        vals = np.full((len(rows), len(offs)), np.nan)
        for k, (dr, dc) in enumerate(offs):
            rr, cc = rows + dr, cols + dc
            ok = (rr >= 0) & (rr < h) & (cc >= 0) & (cc < w)
            vals[ok, k] = arr[rr[ok], cc[ok]]
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            out[name] = np.nanmean(vals, axis=1)
    return pd.DataFrame(out)


def osm_distances(x, y, osm_dir: str) -> pd.DataFrame:
    """Distance (m) from each point to the nearest feature of every OSM layer."""
    pts = gpd.points_from_xy(x, y)
    out = {}
    for name in OSM_LAYERS:
        path = os.path.join(osm_dir, f"{name}.gpkg")
        layer = gpd.read_file(path).to_crs(CRS_UTM)
        geoms = layer.geometry[~layer.geometry.is_empty & layer.geometry.notna()].to_numpy()
        tree = STRtree(geoms)
        idx, dist = tree.query_nearest(pts, return_distance=True, all_matches=False)
        d = np.full(len(pts), np.nan)
        d[idx[0]] = dist
        out[f"dist_{name}"] = d
    for col, (lon, lat) in CENTRES.items():
        cx, cy = _to_utm([lon], [lat])
        out[col] = np.hypot(np.asarray(x) - cx[0], np.asarray(y) - cy[0])
    return pd.DataFrame(out)


def compute_features(df: pd.DataFrame, raster_dir: str, osm_dir: str,
                     lon_col="longitude", lat_col="latitude") -> pd.DataFrame:
    """Return df + x, y (UTM 36N) + remote-sensing means + OSM distances."""
    x, y = _to_utm(df[lon_col].to_numpy(), df[lat_col].to_numpy())
    res = df.reset_index(drop=True).copy()
    res["x"], res["y"] = np.round(x, 2), np.round(y, 2)
    rs = raster_buffer_means(x, y, raster_dir)
    od = osm_distances(x, y, osm_dir)
    res = pd.concat([res, rs.round(4), od.round(1)], axis=1)
    return res
