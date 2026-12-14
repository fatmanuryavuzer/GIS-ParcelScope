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

Hosted system: _link will be added_
Zenodo DOI: _badge will be added_

## About

A web GIS project that uses machine learning to estimate land asking prices per square metre (TL/m²) in Gölbaşı, Ankara, and helps buyers compare listings with model estimates.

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
| `docs/` | Feature documentation and spatial autocorrelation results |
| `figures/`, `results/` | Maps, plots and result tables |

## Disclaimer

The results are guidance only and are not an official appraisal by a licensed valuation expert.
