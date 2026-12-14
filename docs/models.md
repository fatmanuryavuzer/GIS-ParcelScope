# Model development and spatial cross-validation – Gölbaşı, Ankara

Code: `src/models.py`, run in `notebooks/04_models.ipynb`. Input: `data/regression_dataset.csv` (304 listings).

## Setup

* **Target:** `log(unit_tl_m2)`. Price per m² is right-skewed (median 9 750, max 103 175 TL/m²), so the models learn
  the log and predictions are converted back with `exp()`. R², RMSE and MAE are reported in **TL/m²**.
* **Features (36):** ad details (log m², emsal, gabari, zoning one-hot, tapu, kimden, missing-value flags), 14 remote-sensing
  features and 10 distance features (see `data/data_dictionary.md`). x and y are not used directly; location enters through
  the distance features. Missing emsal/gabari: XGBoost and LightGBM handle them natively, Random Forest uses the median.
* **Spatial block cross-validation:** the area is divided into 3 km × 3 km blocks (73 blocks contain listings) and the
  blocks are split into 5 folds (GroupKFold, ~61 listings per fold, `figures/cv_folds_map.png`). A listing is never tested
  by a model trained on its own block. 3 km was chosen because Moran's I is still about 0.6 at a 3 km distance band
  (`docs/spatial_autocorrelation.md`). Random 5-fold CV is shown only for comparison.
* **Tuning:** every model was trained again with each setting of a parameter grid (RF 24, XGBoost 32, LightGBM 32 settings,
  `results/model_tuning.csv`). The setting with the lowest spatial-CV RMSE was kept.
* **Outliers** (11 flagged listings) were kept in training and testing (flagged, not removed).

## Results (5-fold spatial block CV)

| Model | Setting | R² | RMSE (TL/m²) | MAE (TL/m²) | R² (log) |
|---|---|---|---|---|---|
| Baseline (median) | – | −0.12 | 15 028 | 8 755 | −0.06 |
| Random Forest | default | 0.43 | 10 740 | 5 622 | 0.63 |
| Random Forest | tuned | 0.44 | 10 590 | 5 438 | 0.63 |
| XGBoost | default | 0.46 | 10 393 | 5 359 | 0.64 |
| XGBoost | tuned | 0.49 | 10 136 | 5 377 | 0.63 |
| LightGBM | default | 0.46 | 10 472 | 5 415 | 0.63 |
| **LightGBM** | **tuned** | **0.51** | **9 909** | **5 120** | **0.65** |

With random 5-fold CV the tuned models score higher (R² 0.56–0.63), because neighbouring listings with similar prices
fall into both the training and the test set. The spatial CV scores are the honest estimate for new locations.

Best model: **LightGBM** (`n_estimators` 300, `learning_rate` 0.06, `num_leaves` 15, `min_child_samples` 15,
`subsample` 0.8, `colsample_bytree` 0.9), retrained on all 304 listings: `models/best_model.joblib`,
`models/model_info.json`.

Full table: `results/model_comparison.csv`. Out-of-fold predictions: `results/oof_predictions.csv`,
`figures/observed_vs_predicted.png`.

## SHAP explanation (best model)

Most important features (mean |SHAP|, `results/shap_importance.csv`, `figures/shap_summary.png`, `figures/shap_bar.png`):

1. `dist_hospitals` – listings far from hospitals are cheaper
2. `emsal` – higher floor area ratio → higher price
3. `dist_golbasi_centre` – far from the Gölbaşı centre → cheaper
4. `viirs` – brighter night lights (more urban) → higher price
5. then `dist_parks`, `dist_ankara_centre`, `log_m2` (larger parcels → lower price per m²), `dist_main_roads`, `elevation`, `dist_lakes`

The distance and night-light features mainly describe the north–south gradient seen in the LISA map: the urban north
near Ankara (İncek, Kızılcaşar) is expensive, the rural south is cheap.
