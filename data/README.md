# Data (Step 1)
304 for-sale zoned land listings in Gölbaşı, Ankara, collected manually from sahibinden.com (December 2026).
Listing numbers and URLs were removed for privacy; each record is anonymised with a GLB id.
Outliers were flagged, not removed.

## Files
* `value_points_golbasi.csv` – step 1 listing table (anonymised)
* `value_points.csv`, `value_points.geojson` – step 2 point layer "value_points" (ad details + coordinates, WGS 84)
* `features_golbasi.csv` – step 3 features for every listing
* `regression_dataset.csv`, `value_points.gpkg`, `value_points.shp` – step 4 spatial regression dataset (all attributes, UTM 36N)
* `data_dictionary.md` – name, unit and source of every column
* `rasters/`, `osm/` – feature layers used by the app
