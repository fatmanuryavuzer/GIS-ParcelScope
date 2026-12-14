# Spatial autocorrelation of land value – Gölbaşı, Ankara

Code: `src/dataset.py`, run in `notebooks/03_dataset_morans_i.ipynb` (PySAL `esda` / `libpysal`).

## Method

* Data: 304 listing points (`data/value_points.gpkg`, EPSG:32636).
* Variable: `log_unit_tl_m2` (natural log of asking price TL/m²). The raw TL/m² is strongly right-skewed
  (median 9 750, max 103 175), so the log is the main variable; the raw value is also reported.
* Spatial weights: 8 nearest neighbours (KNN, k = 8), row-standardised. KNN gives every listing the same number
  of neighbours, which suits points that are dense in the north and sparse in the south.
* Global Moran's I with 999 random permutations (pseudo p-value) and the normal approximation.
* LISA (Local Moran's I), 999 permutations, significance level p < 0.05.

## Global Moran's I (KNN k = 8)

| Variable | Moran's I | E[I] | z | p (999 perm.) |
|---|---|---|---|---|
| log_unit_tl_m2 | **0.629** | −0.003 | 23.8 | 0.001 |
| unit_tl_m2 | 0.491 | −0.003 | 19.8 | 0.001 |

Sensitivity (log_unit_tl_m2): KNN k = 4, 6, 12 → I = 0.630, 0.619, 0.607; distance bands 1, 2, 3 km → I = 0.616,
0.618, 0.606. All p = 0.001 (`results/morans_i_sensitivity.csv`).

**Interpretation.** Moran's I is strongly positive and significant for every weight definition: listings with a high
TL/m² are near other high-priced listings and cheap listings are near cheap ones. Land value in Gölbaşı is
spatially clustered, not random. This is why the models are evaluated with spatial (block) cross-validation:
random K-fold would put near-identical neighbours in both train and test sets and overstate accuracy.

## LISA clusters (p < 0.05)

| Cluster | Listings | Where |
|---|---|---|
| High-High (hot spot) | 73 | North, towards Ankara: Kızılcaşar (28), İncek (19), Karşıyaka (15), Taşpınar (6) |
| Low-Low (cold spot) | 46 | Rural south and east: Bezirhane (9), Oyaca Akarsu (7), Oyaca Yeşilçam (6), Karagedik Aydın (5), Karaali |
| Low-High (spatial outlier) | 10 | Cheap listings inside the northern hot spot (mostly Hacılar) |
| High-Low (spatial outlier) | 4 | Expensive listings in cheaper areas (Ballıkpınar, Gökçehüyük, Karaali, Oğulbey) |
| Not significant | 171 | Mostly the central Gölbaşı area around Lake Mogan |

Figures: `figures/unit_price_map.png`, `figures/moran_scatterplot.png`, `figures/lisa_cluster_map.png`.
Point layer with the LISA values: `results/lisa_clusters.gpkg` (columns `lisa_i`, `lisa_p`, `lisa_q`, `lisa_cluster`).
