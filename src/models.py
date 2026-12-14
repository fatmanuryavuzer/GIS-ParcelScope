"""
Step 5: model development, tuning and spatial cross-validation (Gölbaşı, Ankara).

Models: Random Forest, XGBoost, LightGBM.
Target: log(unit_tl_m2); all metrics are reported in TL/m² after back-transform.
Validation: spatial block cross-validation (square blocks, GroupKFold), plus
random K-fold only for comparison.
"""
from __future__ import annotations

import itertools
import json
import time
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold, KFold
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor

SEED = 42
N_FOLDS = 5
BLOCK_M = 3000      # spatial block size (m); Moran's I stays high up to ~3 km

TARGET = "log_unit_tl_m2"
LABEL = "unit_tl_m2"

# Model features (x, y are not used, location enters through the distance features)
FEATURES = [
    # ad details
    "log_m2", "emsal", "emsal_missing", "gabari", "gabari_serbest",
    "imar_villa", "imar_konut", "imar_toplu_konut", "imar_ticari", "imar_sanayi",
    "tapu_hisseli", "kimden_sahibinden",
    # remote sensing
    "ndvi", "ndbi", "mndwi", "viirs", "elevation", "slope",
    "lc_tree", "lc_grass", "lc_crop", "lc_built", "lc_bare", "lc_water",
    "built_2026", "built_change",
    # accessibility
    "dist_main_roads", "dist_public_transport", "dist_schools", "dist_hospitals",
    "dist_parks", "dist_lakes", "dist_rivers", "dist_shops",
    "dist_ankara_centre", "dist_golbasi_centre",
]


def make_model(name: str, params: dict):
    if name == "RandomForest":
        # sklearn RF: fill missing emsal/gabari with the median
        return make_pipeline(SimpleImputer(strategy="median"),
                             RandomForestRegressor(random_state=SEED, n_jobs=-1, **params))
    if name == "XGBoost":
        return XGBRegressor(random_state=SEED, n_jobs=-1, **params)
    if name == "LightGBM":
        return LGBMRegressor(random_state=SEED, n_jobs=-1, verbose=-1, **params)
    raise ValueError(name)


# Hyper-parameter grids (each combination is trained and scored with spatial CV)
PARAM_GRIDS = {
    "RandomForest": {
        "n_estimators": [300, 600],
        "max_depth": [None, 12],
        "min_samples_leaf": [1, 3, 5],
        "max_features": [0.33, 0.6],
    },
    "XGBoost": {
        "n_estimators": [300, 600],
        "learning_rate": [0.03, 0.06],
        "max_depth": [3, 5],
        "subsample": [0.8],
        "colsample_bytree": [0.6, 0.9],
        "min_child_weight": [1, 5],
    },
    "LightGBM": {
        "n_estimators": [300, 600],
        "learning_rate": [0.03, 0.06],
        "num_leaves": [7, 15],
        "min_child_samples": [5, 15],
        "subsample": [0.8],
        "subsample_freq": [1],
        "colsample_bytree": [0.6, 0.9],
    },
}


def spatial_blocks(df: pd.DataFrame, size: float = BLOCK_M) -> pd.Series:
    """Id of the square block (size x size m) that contains each point."""
    bx = np.floor(df["x"] / size).astype(int)
    by = np.floor(df["y"] / size).astype(int)
    return bx.astype(str) + "_" + by.astype(str)


def spatial_folds(df: pd.DataFrame, n_folds: int = N_FOLDS, size: float = BLOCK_M) -> np.ndarray:
    """Fold number (0..n_folds-1) per row; all points of a block share one fold."""
    folds = np.zeros(len(df), dtype=int)
    for k, (_, test) in enumerate(GroupKFold(n_splits=n_folds).split(df, groups=spatial_blocks(df, size))):
        folds[test] = k
    return folds


def random_folds(df: pd.DataFrame, n_folds: int = N_FOLDS) -> np.ndarray:
    folds = np.zeros(len(df), dtype=int)
    for k, (_, test) in enumerate(KFold(n_folds, shuffle=True, random_state=SEED).split(df)):
        folds[test] = k
    return folds


def metrics(y_true_tl, y_pred_tl) -> dict:
    return {
        "r2": r2_score(y_true_tl, y_pred_tl),
        "rmse_tl_m2": float(np.sqrt(mean_squared_error(y_true_tl, y_pred_tl))),
        "mae_tl_m2": mean_absolute_error(y_true_tl, y_pred_tl),
        "r2_log": r2_score(np.log(y_true_tl), np.log(y_pred_tl)),
    }


def cross_validate(df: pd.DataFrame, name: str, params: dict, folds: np.ndarray):
    """Out-of-fold predictions (TL/m²) and metrics."""
    X, y = df[FEATURES], df[TARGET]
    pred = np.zeros(len(df))
    for k in np.unique(folds):
        tr, te = folds != k, folds == k
        m = make_model(name, params).fit(X[tr], y[tr])
        pred[te] = m.predict(X[te])
    pred_tl = np.exp(pred)
    return pred_tl, metrics(df[LABEL].values, pred_tl)


def tune(df: pd.DataFrame, folds: np.ndarray, grids: dict = PARAM_GRIDS, log=print) -> pd.DataFrame:
    """Try every parameter combination of every model with spatial CV."""
    rows = []
    for name, grid in grids.items():
        keys = list(grid)
        combos = list(itertools.product(*grid.values()))
        t0 = time.time()
        for values in combos:
            params = dict(zip(keys, values))
            _, m = cross_validate(df, name, params, folds)
            rows.append({"model": name, "params": json.dumps(params), **m})
        log(f"{name}: {len(combos)} settings in {time.time() - t0:.0f} s")
    return pd.DataFrame(rows).round(4)


def best_settings(tuning: pd.DataFrame) -> dict:
    """Best parameters per model (lowest spatial-CV RMSE in TL/m²)."""
    best = tuning.sort_values("rmse_tl_m2").groupby("model").head(1)
    return {r.model: json.loads(r.params) for r in best.itertuples()}


def default_params(name: str) -> dict:
    return {k: v[0] for k, v in PARAM_GRIDS[name].items()}


def compare(df: pd.DataFrame, best: dict, sp_folds: np.ndarray, rnd_folds: np.ndarray):
    """Comparison table: default vs tuned, spatial CV vs random CV. Returns table and OOF predictions."""
    rows, oof = [], {}
    # Baseline: median of the training folds
    pred = np.zeros(len(df))
    for k in np.unique(sp_folds):
        pred[sp_folds == k] = np.exp(df.loc[sp_folds != k, TARGET].median())
    rows.append({"model": "Baseline (median)", "setting": "-", "cv": "spatial", **metrics(df[LABEL].values, pred)})
    for name, params in best.items():
        for setting, p in [("default", default_params(name)), ("tuned", params)]:
            pred_tl, m = cross_validate(df, name, p, sp_folds)
            rows.append({"model": name, "setting": setting, "cv": "spatial", **m})
            if setting == "tuned":
                oof[name] = pred_tl
        _, m = cross_validate(df, name, params, rnd_folds)
        rows.append({"model": name, "setting": "tuned", "cv": "random", **m})
    return pd.DataFrame(rows).round(4), oof


def fit_final(df: pd.DataFrame, name: str, params: dict):
    """Train the chosen model on all 304 listings."""
    return make_model(name, params).fit(df[FEATURES], df[TARGET])
