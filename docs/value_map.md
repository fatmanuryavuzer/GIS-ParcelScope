# Land value map (TL/m²) – Gölbaşı, Ankara

Code: `src/value_map.py`, run in `notebooks/05_value_map.ipynb`.

## Method

* **Model:** the best model of step 5 (LightGBM, parameters in `models/model_info.json`), trained on all 304 listings.
* **Grid:** the 30 m grid of the feature rasters (`data/rasters/`, EPSG:32636); every cell centre is one prediction point.
* **Mapped area** (`data/boundary/mapped_area.gpkg`): the Gölbaşı district boundary
  (`data/boundary/golbasi_district.gpkg`, Overture Maps divisions 2026-11-18.0, OSM-based, built with
  `src/build_boundary_overture.py`) plus the convex hull of all listings with a 1 km margin. The hull is added because
  27 listings that the ads place in Gölbaşı neighbourhoods (İncek, Kızılcaşar, Taşpınar, Tulumtaş …) lie up to 3.5 km
  outside the official boundary. Cells outside the feature rasters (lon 32.44–33.00, lat 39.33–39.90) are not mapped:
  this cuts the far south and a thin strip in the east of the district, where there are no listings.
  Result: 1 795 844 cells, 1 616 km².
* **Features per cell:** exactly the same as for the listings (`src/features.py`): raster mean inside a 200 m circle
  (computed as a focal mean with the same circle) and straight-line distance to the nearest feature of each vector layer.
  At the 304 listing locations the grid raster features equal the listing features; distances differ by < 21 m
  (cell centre vs. point).
* **Reference parcel:** the ad details cannot be known for an empty cell, so they are fixed to the most common listing
  type: Villa zoning, 1 000 m², emsal 0.20, gabari 6.5 m, single-owner title (Müstakil Tapulu), sold by an office.
  The map therefore shows how **location** changes the value of the same parcel. The web app lets the user change these.
* **Price index:** predicted TL/m² divided by the study-area median, × 100 (median = 100).

## Outputs

| File | Content |
|---|---|
| `results/value_map_tl_m2.tif` | Predicted TL/m², float32, 30 m, EPSG:32636, nodata −9999 |
| `results/price_index.tif` | Price index (study-area median = 100) |
| `results/value_map_summary.csv` | Statistics of the predicted values |
| `figures/value_map.png`, `figures/price_index_map.png` | Maps for the report |

## Result

| | TL/m² |
|---|---|
| 5th percentile | 1 234 |
| 25th percentile | 1 606 |
| **Median (index = 100)** | **2 182** |
| 75th percentile | 5 322 |
| 95th percentile | 13 203 |
| Maximum | 28 647 |

The highest values are in the north, next to Ankara (İncek, Kızılcaşar, Taşpınar, Karşıyaka) and along the Gölbaşı
town centre and Lake Mogan; values fall steadily towards the rural south. This agrees with the LISA hot and cold spots
(`docs/spatial_autocorrelation.md`). The map median is lower than the listing median (9 750 TL/m²) because most of the
district area is rural, while most listings are in the urban north.

Predictions far from any listing (the south-west and the far south) rely on few training points and are less reliable.
The results are guidance only and not an official appraisal by a licensed valuation expert.
