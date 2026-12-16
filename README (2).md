# GIS-ParcelScope

**A GIS and ML-Based Land Parcel Valuation System for Decision Support**
Study area: Gölbaşı district, Ankara, Türkiye

CME434 Geographic Information Systems, Department of Computer Engineering, Karabük University

**Group members**

| Name | Student number |
|---|---|
| Fatma Nur Yavuzer | 2210213059 |
| Afra Ataman | 2210213038 |
| Simen Arslan | 2210213270 |

**Supervisor: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab**

Hosted system: https://gis-parcelscope-golbasi.streamlit.app  
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25287667.svg)](https://doi.org/10.5281/zenodo.25287667)

Zenodo DOI: https://doi.org/10.5281/zenodo.25287667

## About

A web GIS project that uses machine learning to estimate land asking prices per square metre (TL/m²) in Gölbaşı, Ankara, and helps buyers compare listings with model estimates.

## Web application (decision support system)

The interactive web GIS app (Streamlit + Folium) lets buyers, appraisers, municipalities and planners
value any location, check whether an asking price is fair, search and compare listings, run scenarios
(emsal, new metro station or park), view the land price index map, upload new data, retrain the model
and download the results. It runs fully on its own backend from the layers stored in this repository
(no Google Earth Engine or Google Maps calls at run time).

**Run it locally on Windows:** install Python 3.12 or 3.13 (tick "Add python.exe to PATH"), download this
repository, then double-click `run.bat`. The app opens at http://localhost:8501.
macOS/Linux: `bash run.sh`. Details: [docs/web_app.md](docs/web_app.md).

![Find land page of the web app](figures/web_app_find_land.png)

## Data

- 304 "Satılık Arsa" listings collected manually from publicly visible listings between 8 November and 4 December 2026. No scraping tools were used.
- Only the variables the model needs are published. Listing numbers and URLs are kept in the private report appendix.
- Outliers were flagged, not removed.

## Repository structure

| Folder | Content |
|---|---|
| `data/` | Listing points (`value_points`), features, regression dataset, raster and vector feature layers, data dictionary |
| `gee/` | Google Earth Engine scripts (Sentinel-2 RGB image, feature layers) |
| `notebooks/` | Colab notebooks for features, dataset and analysis |
| `src/` | Python source code |
| `app/` | Web application (Streamlit): `streamlit_app.py`, pages in `views/`, backend in `parcelscope/` |
| `models/` | Trained model (LightGBM v1.0) and its settings |
| `docs/` | Feature documentation and spatial autocorrelation results |
| `figures/`, `results/` | Maps, plots and result tables |

## Disclaimer

The results are guidance only and are not an official appraisal by a licensed valuation expert.
