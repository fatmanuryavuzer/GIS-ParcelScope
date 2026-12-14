"""Gölbaşı district boundary from Overture Maps divisions (release 2026-11-18.0, OSM-based).
Writes data/boundary/golbasi_district.gpkg.  Run:  python src/build_boundary_overture.py
"""
import os
import pyarrow.fs as fs, pyarrow.dataset as ds
import geopandas as gpd, shapely

R = "overturemaps-us-west-2/release/2026-11-18.0"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "boundary", "golbasi_district.gpkg")
s3 = fs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY") or None)
W, S, E, N = 32.44, 39.33, 33.00, 39.90
flt = ((ds.field("bbox", "xmin") < E) & (ds.field("bbox", "xmax") > W) &
       (ds.field("bbox", "ymin") < N) & (ds.field("bbox", "ymax") > S) & (ds.field("subtype") == "county"))
d = ds.dataset(f"{R}/theme=divisions/type=division_area", filesystem=s3, format="parquet")
t = d.to_table(filter=flt, columns=["id", "names", "region", "geometry"]).to_pandas()
t["name"] = t["names"].apply(lambda n: n["primary"])
t = t[(t["name"] == "Gölbaşı") & (t["region"] == "TR-06")]
g = gpd.GeoDataFrame(t[["id", "name"]], geometry=shapely.from_wkb(t["geometry"]), crs=4326)
g["source"] = "Overture Maps divisions 2026-11-18.0"
os.makedirs(os.path.dirname(OUT), exist_ok=True)
g.to_file(OUT, driver="GPKG")
print(len(g), "polygon, area km2:", round(g.to_crs(32636).area.sum() / 1e6, 1))
