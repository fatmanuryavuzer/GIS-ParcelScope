# Web decision support system (step 7)

**GIS-ParcelScope** is the web GIS application of the project. It is built with
[Streamlit](https://streamlit.io) and [Folium](https://python-visualization.github.io/folium/) (Leaflet).

* Code: `app/` (entry point `app/streamlit_app.py`)
* Group members: Fatma Nur Yavuzer (2210213059), Afra Ataman (2210213038), Simen Arslan (2210213270)
* Supervisor: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab
* The project title, the group members and the supervisor are shown at the top of every page.

## Run it on your own computer

### Windows (easiest)

1. Install **Python 3.12 or 3.13** from <https://www.python.org/downloads/windows/>.
   During the installation tick **"Add python.exe to PATH"**.
2. Download the repository: on GitHub click **Code → Download ZIP** and unzip it
   (or `git clone https://github.com/fatmanuryavuzer/GIS-ParcelScope`).
3. Double-click **`run.bat`** in the repository folder.
   * First run: it creates a local Python environment (`.venv`) and installs the packages
     (internet needed once, about 3–10 minutes, ~1 GB).
   * Then the app opens in the browser at <http://localhost:8501>.
     The first page load takes about 30 seconds while the feature layers are prepared.
4. Keep the black window open while you use the app. Close it to stop the app.
   Later runs start in a few seconds.

### macOS / Linux

```bash
bash run.sh
```

### Manual commands (any system)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install --only-binary=:all: -r app/requirements.txt
streamlit run app/streamlit_app.py
```

Run the commands in the repository root (the folder that contains `run.bat`), so that the
settings in `.streamlit/config.toml` are used.

## Standalone backend

All processing runs on the app's own backend from files stored in the repository.
**No Google Earth Engine, Google Maps or other third-party API is called while the app runs.**

| What | Stored in | Used for |
|---|---|---|
| 14 raster feature layers (Sentinel-2 indices, VIIRS, SRTM, WorldCover, Dynamic World), 30 m, EPSG:32636 | `data/rasters/*.tif` | remote-sensing features of any location (mean in a 200 m circle) |
| 8 vector layers (roads, transit, schools, hospitals, parks, lakes, rivers, shops) | `data/osm/*.gpkg` | distance features of any location |
| District boundary and mapped area | `data/boundary/*.gpkg` | study-area check, map extent |
| Listings and features | `data/regression_dataset.csv`, `data/value_points.csv` | listings, labels, retraining |
| Model v1.0 (LightGBM, step 5) | `models/lgbm_model_v1.0.txt`, `models/model_info.json` | predictions |
| Spatial-CV predictions of step 5 | `results/oof_predictions.csv` | fair-price labels of the collected listings |
| Sentinel-2 RGB image 2026-10-09 (35 m PNG) and listing thumbnails | `app/assets/` | offline background map, listing cards |
| Leaflet, jQuery, Bootstrap, Font Awesome | `app/static/` | maps work without a CDN |

The online background maps (Esri light gray, OpenStreetMap, Esri satellite) are optional and can be switched
in the map's layer control. The app also works without them: choose the
*Sentinel-2 image (offline)* layer, or open the app with `?basemap=offline`
(e.g. <http://localhost:8501/?basemap=offline>).

### How a value is computed for any location

1. The point is converted to UTM 36N (EPSG:32636) and checked against the mapped area.
2. Raster features: focal mean of every raster in a 200 m circle (computed once for the whole
   30 m grid with an FFT convolution, then read at the point). This is the same definition as
   `src/features.py` (step 3) and `src/value_map.py` (step 6).
3. Distance features: nearest-feature distance to every vector layer (STRtree) and to Kızılay and
   the Gölbaşı town centre.
4. Ad details (imar, m², emsal, gabari, tapu, seller) come from the user or the listing.
5. The LightGBM model predicts log(TL/m²); the app shows exp(prediction).

The maps in the app use a 90 m grid (every third cell of the 30 m feature grid, 199 634 cells),
so that scenario and retrained maps are recomputed in a few seconds. The full 30 m map of step 6
can be downloaded on the *Download results* page.

## Pages and assignment requirements

| Requirement | Page |
|---|---|
| Click any location or select a listing point: predicted value and listing details | **Value at any location** (also listing pop-ups on every map) |
| Fair-price check: enter or select a listing, compare asking price with the prediction, underpriced / fair / overpriced (±15 %, adjustable) | **Fair-price check** |
| Search by budget, area (m²) and imar durumu, best-value options on the map | **Find land** (start page: filters, listing cards sorted by best value, price labels on the map) |
| Filter and visualise listings and predictions by imar durumu and value class | **Filter & visualise** |
| Scenarios: change emsal, add a new metro station or park, see the change in predicted values | **Scenarios** |
| Land price index map, study-area median = 100, clear legend | **Price index map** |
| Upload new listings (labels) and feature data as CSV or GeoJSON, template, column and coordinate validation, clear error messages | **Upload data** |
| Retrain with uploaded data, predict again, show new maps, price index and accuracy before/after with model version and date | **Update model** |
| Download valuation results | **Download results** |
| Guidance-only note | footer of every page |
| Project title, group members, supervisor | top of every page |

Extra: **Compare listings** (up to 4 listings side by side) and **Method & team**
(workflow, model comparison, SHAP, Moran's I, LISA).

### Fair-price labels

For the 304 collected listings the prediction is the **out-of-fold prediction of the spatial
block cross-validation** (step 5), so a listing's own price is not used to predict it.
For a new parcel the model trained on all listings is used.
`ratio = asking TL/m² / predicted TL/m²`: below 0.85 *underpriced*, above 1.15 *overpriced*, otherwise *fair*.

### Upload templates

Templates can be downloaded on the *Upload data* page (`app/templates/`).

* **Listings** (CSV or GeoJSON points): `listing_id, ilan_tarihi, mahalle, imar_durumu, m2, fiyat_tl, emsal,
  gabari, tapu_durumu, kimden, latitude, longitude`. Required: `imar_durumu, m2, fiyat_tl, latitude, longitude`.
  Checks: allowed imar / tapu / seller values, positive numbers, emsal 0–5, gabari number or *Serbest*,
  WGS 84 coordinates inside the study area (swapped latitude/longitude is detected), plausible unit price.
  Columns such as `ilan_no`, `url` or seller details are dropped and never stored.
* **Feature data** (CSV points or GeoJSON of any geometry): `layer, name, latitude, longitude`, where `layer` is
  one of `main_roads, public_transport, schools, hospitals, parks, lakes, rivers, shops`. The objects are added
  to the stored vector layers, and the distance features of all listings and grid cells are recomputed.

Uploaded files are stored in `app_runtime/uploads/` (not part of the repository).

### Retraining

*Update model* retrains LightGBM with the tuned parameters of step 5 on the collected + uploaded listings,
evaluates it with the same spatial block cross-validation (3 km blocks, 5 folds), saves it as a new version
(`app_runtime/models/v1.1/` …, with date, number of listings, R², RMSE, MAE) and sets it active.
The page shows accuracy, map median and price index maps before and after the update.
Any version, including the original v1.0, can be made active again.

On a hosted server (Streamlit Community Cloud) the uploaded data and retrained models are kept until the
app restarts.

## Hosting (Streamlit Community Cloud)

1. Sign in at <https://share.streamlit.io> with GitHub.
2. **Create app → Deploy a public app from GitHub**:
   repository `fatmanuryavuzer/GIS-ParcelScope`, branch `main`, main file path `app/streamlit_app.py`.
3. **Advanced settings → Python version 3.12**. Deploy.
   The packages in `app/requirements.txt` are installed automatically.
4. Put the public URL in the root `README.md`.
