# Feature layers – Gölbaşı (Ankara)

All features are computed for each listing point by `src/features.py`
(run in `notebooks/02_features.ipynb`). The layers are stored in the
repository (`data/rasters/`, `data/osm/`), so the web app computes the same
features for any location **without Google Earth Engine or any online API**.

* Coordinate system for all calculations: **WGS 84 / UTM zone 36N (EPSG:32636)**
* Raster features: **mean inside a 200 m radius circle** around the point
* Distance features: straight-line distance (m) to the nearest feature.
  Vector layers come from **Overture Maps Foundation release 2026-11-18.0**
  (roads, transit stops, parks, water from OpenStreetMap; schools, hospitals and
  shops from Overture Places, confidence ≥ 0.5). The public Overpass API was
  rate-limited from Google Colab, so the layers were built with
  `src/build_vector_layers_overture.py` and stored in `data/osm/`.
* Study region exported: lon 32.44–33.00, lat 39.33–39.90 (Gölbaşı district + all listings + ~3 km margin)

| Column | Meaning | Unit | Source | Date | Resolution |
|---|---|---|---|---|---|
| imar_durumu | Zoning type | category | Listing | Dec 2026 | parcel |
| emsal | Floor area ratio (KAKS) | ratio | Listing | Dec 2026 | parcel |
| gabari | Max. building height | m | Listing | Dec 2026 | parcel |
| m2 | Parcel area | m² | Listing | Dec 2026 | parcel |
| tapu_durumu | Title deed type | category | Listing | Dec 2026 | parcel |
| ndvi | Vegetation index (B8−B4)/(B8+B4) | −1…1 | Sentinel-2 L2A (COPERNICUS/S2_SR_HARMONIZED), cloud-masked median | Jun–Oct 2026 | 10 m (exported 30 m) |
| ndbi | Built-up index (B11−B8)/(B11+B8) | −1…1 | Sentinel-2 L2A | Jun–Oct 2026 | 20 m (exported 30 m) |
| mndwi | Water index (B3−B11)/(B3+B11) | −1…1 | Sentinel-2 L2A | Jun–Oct 2026 | 20 m (exported 30 m) |
| viirs | Night-time light radiance | nW/cm²/sr | NOAA VIIRS DNB monthly VCMSLCFG, median of last 12 months | see GEE console | ~460 m |
| elevation | Elevation | m | SRTM 1 arc-second (USGS/SRTMGL1_003) | 2000 | 30 m |
| slope | Terrain slope | degrees | Derived from SRTM | 2000 | 30 m |
| lc_tree, lc_grass, lc_crop, lc_built, lc_bare, lc_water | Share of land cover class | 0–1 | ESA WorldCover v200 | 2021 | 10 m (shares at 30 m) |
| built_2026 | Built-up probability | 0–1 | Google Dynamic World V1 | Jun–Oct 2026 | 10 m (exported 30 m) |
| built_change | Built-up probability change 2019→2026 | −1…1 | Google Dynamic World V1 | 2019 vs 2026 | 10 m (exported 30 m) |
| dist_main_roads | Distance to motorway/trunk/primary/secondary road | m | Overture Maps (OSM-based) | release 2026-11-18 | vector |
| dist_public_transport | Distance to bus stop / station | m | Overture Maps (OSM-based) | release 2026-11-18 | vector |
| dist_schools | Distance to school / university | m | Overture Maps (OSM-based) | release 2026-11-18 | vector |
| dist_hospitals | Distance to hospital / clinic | m | Overture Maps (OSM-based) | release 2026-11-18 | vector |
| dist_parks | Distance to park / garden / playground | m | Overture Maps (OSM-based) | release 2026-11-18 | vector |
| dist_lakes | Distance to lake (Mogan, Eymir, …) | m | Overture Maps (OSM-based) | release 2026-11-18 | vector |
| dist_rivers | Distance to river / stream / canal | m | Overture Maps (OSM-based) | release 2026-11-18 | vector |
| dist_shops | Distance to supermarket / market | m | Overture Maps (OSM-based) | release 2026-11-18 | vector |
| dist_ankara_centre | Distance to Kızılay Square (32.8541 E, 39.9208 N) | m | Fixed point | – | – |
| dist_golbasi_centre | Distance to Gölbaşı town centre (32.8060 E, 39.7880 N) | m | Fixed point | – | – |
| x, y | Projected coordinates | m | EPSG:32636 | – | – |

Fill in the VIIRS months (printed in the GEE console) before submitting.

## How to reproduce

1. Run `gee/feature_layers_golbasi.js` in the GEE Code Editor and start the
   export task `Golbasi_features_30m` (Drive folder `CME434_GEE`).
2. Open `notebooks/02_features.ipynb` in Google Colab and run all cells.
3. Copy `rasters/*.tif` → `data/rasters/`, `osm/*.gpkg` → `data/osm/`,
   `features_golbasi.csv` → `data/`.
