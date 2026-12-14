# Data dictionary – `regression_dataset.csv` and `value_points` (Gölbaşı, Ankara)

One row = one land listing (parcel). 304 rows, 51 columns. Built by `src/dataset.py`
(run in `notebooks/03_dataset_morans_i.ipynb`) from `data/features_golbasi.csv`.

Files with the same rows and columns:

* `data/regression_dataset.csv` – table (UTF-8)
* `data/value_points.gpkg` – point layer `value_points`, CRS **EPSG:32636 (WGS 84 / UTM 36N)**
* `data/value_points.shp` (+ .shx .dbf .prj .cpg) – same layer; shapefile field names are cut to 10 characters (column *SHP name*)

Step 2 listing layer (ad details and coordinates only, no derived features):

* `data/value_points.csv` and `data/value_points.geojson` (WGS 84) – columns `listing_id`, `ilan_tarihi`, `toplama_tarihi`,
  `mahalle`, `imar_durumu`, `m2`, `fiyat_tl`, `unit_tl_m2`, `emsal`, `gabari` (as written in the ad, incl. "Serbest"),
  `tapu_durumu`, `kimden`, `latitude`, `longitude`, `koordinat_kaynagi` (where the coordinate was read), `x`, `y`.
  Meanings are the same as below.

**Privacy note.** The assignment asks for `ilan_no`. Listing numbers and URLs must not be published on GitHub,
so the public files use an anonymous id (`listing_id`, GLB0001…). A private copy of `regression_dataset.csv` with the
`ilan_no` and `url` columns is kept outside the repository, in the appendix of the report. Seller names and phone numbers were never recorded.

**Missing values.** `emsal` is empty for 56 listings (not stated in the ad, flagged by `emsal_missing`);
`gabari` is empty for 143 listings (139 not stated, 4 "Serbest", flagged by `gabari_serbest`).
**Outliers were flagged, not removed** (`outlier_flag`).

## Identifier and location

| Column | SHP name | Meaning | Unit | Source |
|---|---|---|---|---|
| listing_id | listing_id | Anonymous listing id (replaces İlan No) | – | Project |
| latitude | latitude | Parcel centroid latitude | degrees, WGS 84 | Listing map, read manually |
| longitude | longitude | Parcel centroid longitude | degrees, WGS 84 | Listing map, read manually |
| x | x | Projected easting | m, EPSG:32636 | Computed from lat/lon |
| y | y | Projected northing | m, EPSG:32636 | Computed from lat/lon |

## Label

| Column | SHP name | Meaning | Unit | Source |
|---|---|---|---|---|
| unit_tl_m2 | unit_tl_m2 | **Label.** Asking price per m² = fiyat_tl / m2 | TL/m² | Listing |
| log_unit_tl_m2 | log_unit | Natural log of unit_tl_m2 (used for Moran's I; option for the models) | ln(TL/m²) | Computed |

## Ad details (features)

| Column | SHP name | Meaning | Unit | Source |
|---|---|---|---|---|
| m2 | m2 | Parcel area | m² | Listing |
| log_m2 | log_m2 | Natural log of m2 | ln(m²) | Computed |
| emsal | emsal | Floor area ratio (KAKS / emsal) | ratio | Listing |
| emsal_missing | emsal_miss | 1 = emsal not stated in the ad | 0/1 | Computed |
| gabari | gabari | Maximum building height | m | Listing |
| gabari_serbest | gabari_srb | 1 = gabari "Serbest" (no limit) | 0/1 | Listing |
| imar_durumu | imar | Zoning type (Villa, Konut, Toplu Konut, Ticari, Ticari + Konut, Sanayi) | category | Listing |
| imar_villa | imar_villa | 1 = Villa zoning | 0/1 | Computed |
| imar_konut | imar_konut | 1 = Konut (residential) zoning | 0/1 | Computed |
| imar_toplu_konut | imar_toplu | 1 = Toplu Konut (mass housing) zoning | 0/1 | Computed |
| imar_ticari | imar_ticar | 1 = Ticari or Ticari + Konut (commercial) zoning | 0/1 | Computed |
| imar_sanayi | imar_sanay | 1 = Sanayi (industrial) zoning | 0/1 | Computed |
| tapu_durumu | tapu | Title deed type | category | Listing |
| tapu_hisseli | tapu_hisse | 1 = not a single-owner title (Hisseli, Kooperatif Hisseli, no title) | 0/1 | Computed |
| kimden_sahibinden | sahibinden | 1 = sold by owner, 0 = by real-estate office | 0/1 | Listing |

## Remote-sensing features (mean in a 200 m circle around the point)

| Column | SHP name | Meaning | Unit | Source (date, resolution) |
|---|---|---|---|---|
| ndvi | ndvi | Vegetation index | −1…1 | Sentinel-2 L2A median (Jun–Oct 2026, 10 m → 30 m) |
| ndbi | ndbi | Built-up index | −1…1 | Sentinel-2 L2A median (Jun–Oct 2026, 20 m → 30 m) |
| mndwi | mndwi | Modified water index | −1…1 | Sentinel-2 L2A median (Jun–Oct 2026, 20 m → 30 m) |
| viirs | viirs | Night-time lights | nW/cm²/sr | NOAA VIIRS DNB monthly, median 2025-10…2026-09 (~460 m) |
| elevation | elevation | Elevation | m | SRTM 1″ (2000, 30 m) |
| slope | slope | Terrain slope | degrees | Derived from SRTM (30 m) |
| lc_tree | lc_tree | Tree cover share | 0–1 | ESA WorldCover v200 (2021, 10 m) |
| lc_grass | lc_grass | Grassland share | 0–1 | ESA WorldCover v200 (2021, 10 m) |
| lc_crop | lc_crop | Cropland share | 0–1 | ESA WorldCover v200 (2021, 10 m) |
| lc_built | lc_built | Built-up share | 0–1 | ESA WorldCover v200 (2021, 10 m) |
| lc_bare | lc_bare | Bare / sparse vegetation share | 0–1 | ESA WorldCover v200 (2021, 10 m) |
| lc_water | lc_water | Water share | 0–1 | ESA WorldCover v200 (2021, 10 m) |
| built_2026 | built_2026 | Built-up probability | 0–1 | Dynamic World V1 (Jun–Oct 2026, 10 m) |
| built_change | built_chg | Built-up probability change 2019 → 2026 | −1…1 | Dynamic World V1 (10 m) |

## Accessibility features (straight-line distance to the nearest feature)

| Column | SHP name | Meaning | Unit | Source |
|---|---|---|---|---|
| dist_main_roads | d_mainroad | Motorway / trunk / primary / secondary road | m | Overture Maps 2026-11-18 (OSM) |
| dist_public_transport | d_transit | Bus stop / station | m | Overture Maps 2026-11-18 (OSM) |
| dist_schools | d_school | School / university | m | Overture Maps 2026-11-18 (Places) |
| dist_hospitals | d_hospital | Hospital / clinic | m | Overture Maps 2026-11-18 (Places) |
| dist_parks | d_park | Park / garden / playground | m | Overture Maps 2026-11-18 (OSM) |
| dist_lakes | d_lake | Lake (Mogan, Eymir, …) | m | Overture Maps 2026-11-18 (OSM) |
| dist_rivers | d_river | River / stream / canal | m | Overture Maps 2026-11-18 (OSM) |
| dist_shops | d_shop | Supermarket / market | m | Overture Maps 2026-11-18 (Places) |
| dist_ankara_centre | d_ankara | Kızılay Square (32.8541 E, 39.9208 N) | m | Fixed point |
| dist_golbasi_centre | d_golbasi | Gölbaşı town centre (32.8060 E, 39.7880 N) | m | Fixed point |

Details of every feature layer: `docs/features.md`.

## Other columns (not model features)

| Column | SHP name | Meaning | Unit | Source |
|---|---|---|---|---|
| mahalle | mahalle | Neighbourhood | text | Listing |
| ilan_tarihi | ilan_tarih | Listing date | YYYY-MM-DD | Listing |
| toplama_tarihi | toplama_t | Date the listing was recorded | YYYY-MM-DD | Project |
| fiyat_tl | fiyat_tl | Asking price (not a feature: the label is computed from it) | TL | Listing |
| outlier_flag | outlier | 1 = log unit price outside Tukey fences (Q1 − 1.5·IQR, Q3 + 1.5·IQR); 11 listings. Flagged, not removed | 0/1 | Computed |
