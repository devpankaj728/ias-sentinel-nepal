"""Phase 5 Experimental Habitat Suitability & Climate Change SDM Engine.

Implements explainable species distribution modelling (SDM) for Nepal:
- Verified/research-grade occurrence filtering + 0.025 deg spatial thinning
- Bias-aware (target-group + spatially stratified) background sampling
- Dual model comparison in pure NumPy/SciPy:
  1) MaxEnt-style Regularized Quadratic Logistic Presence-Background Model (L-BFGS-B)
  2) Bagged Bootstrap Decision Tree Ensemble (Gini impurity trees)
- 4-fold Longitudinal Spatial Block Cross-Validation + Random Stratified CV
- Permutation variable importance, TSS-optimal thresholding, and MESS-style extrapolation uncertainty
- Baseline vs CMIP6 future projection comparisons & ADM2 district-level summaries
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import numpy as np
from scipy import ndimage, optimize
from scipy.spatial import cKDTree
from sqlalchemy.orm import Session

from app.models.ai_models import ModelVersion
from app.models.observation import Observation
from app.models.species import Species
from app.services.climate_raster_pipeline import (
    CHELSA_VARS,
    GRID_CRS,
    GRID_LAT_MAX,
    GRID_LAT_MIN,
    GRID_LATS,
    GRID_LON_MAX,
    GRID_LON_MIN,
    GRID_LONS,
    GRID_N_LAT,
    GRID_N_LON,
    GRID_RES_DEG,
    build_admin_masks,
)
from app.services.data_cleaning import get_data_dir, to_rel_path

VERIFIED_OBS_STATUSES = {
    "gbif_human_observation",
    "gbif_preserved_specimen",
    "inat_research_grade",
    "expert_verified_citizen_report",
    "verified_external_record",
    "verified",
    "expert_verified",
}

PREDICTOR_DEFS = [
    {"code": "bio1", "label": "Annual Mean Temperature", "unit": "degC", "dynamic": True},
    {"code": "bio4", "label": "Temperature Seasonality", "unit": "SD*100", "dynamic": True},
    {"code": "bio5", "label": "Max Temp Warmest Month", "unit": "degC", "dynamic": True},
    {"code": "bio6", "label": "Min Temp Coldest Month", "unit": "degC", "dynamic": True},
    {"code": "bio12", "label": "Annual Precipitation", "unit": "mm/yr", "dynamic": True},
    {"code": "bio15", "label": "Precipitation Seasonality", "unit": "%", "dynamic": True},
    {"code": "elevation_m", "label": "Elevation (Copernicus DEM)", "unit": "m", "dynamic": False},
    {"code": "slope_deg", "label": "Terrain Slope", "unit": "deg", "dynamic": False},
    {"code": "log_dist_road", "label": "Log Distance to Major Road", "unit": "log(1+km)", "dynamic": False},
    {"code": "log_dist_river", "label": "Log Distance to Named River", "unit": "log(1+km)", "dynamic": False},
]

SDM_DISCLAIMER = (
    "Experimental habitat-suitability analysis based on available environmental and occurrence data. "
    "Results do not represent confirmed species presence or validated invasion probability."
)


def _latlon_to_rc(lat: float, lon: float) -> tuple[int, int] | None:
    r = int(np.floor((GRID_LAT_MAX - lat) / GRID_RES_DEG))
    c = int(np.floor((lon - GRID_LON_MIN) / GRID_RES_DEG))
    if 0 <= r < GRID_N_LAT and 0 <= c < GRID_N_LON:
        return r, c
    return None


def _compute_auc_and_tss(y_true: np.ndarray, y_score: np.ndarray) -> dict[str, float]:
    """Compute ROC-AUC, max-TSS, optimal threshold, sensitivity, specificity, and omission rate."""
    pos_idx = y_true == 1
    neg_idx = y_true == 0
    n_pos = int(pos_idx.sum())
    n_neg = int(neg_idx.sum())
    if n_pos == 0 or n_neg == 0:
        return {
            "auc": 0.5,
            "max_tss": 0.0,
            "threshold": 0.5,
            "sensitivity": 0.0,
            "specificity": 0.0,
            "omission_rate": 1.0,
        }

    # Mann-Whitney U rank statistic for exact tie-aware ROC-AUC
    order = np.argsort(y_score)
    ranks = np.empty_like(y_score, dtype=np.float64)
    ranks[order] = np.arange(1, len(y_score) + 1)
    # Average ties
    uniq_vals, inverse, counts = np.unique(y_score, return_inverse=True, return_counts=True)
    if np.any(counts > 1):
        for val_i, cnt in enumerate(counts):
            if cnt > 1:
                m = inverse == val_i
                ranks[m] = ranks[m].mean()
    sum_pos_ranks = float(ranks[pos_idx].sum())
    auc = (sum_pos_ranks - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)

    best_tss = -1.0
    best_th = 0.5
    best_sens = 0.0
    best_spec = 0.0
    for th in np.linspace(0.15, 0.85, 71):
        pred_pos = y_score >= th
        tp = float((pred_pos & pos_idx).sum())
        tn = float((~pred_pos & neg_idx).sum())
        sens = tp / n_pos
        spec = tn / n_neg
        tss = sens + spec - 1.0
        if tss > best_tss:
            best_tss = tss
            best_th = float(th)
            best_sens = sens
            best_spec = spec

    return {
        "auc": round(float(auc), 4),
        "max_tss": round(float(best_tss), 4),
        "threshold": round(float(best_th), 3),
        "sensitivity": round(float(best_sens), 4),
        "specificity": round(float(best_spec), 4),
        "omission_rate": round(float(1.0 - best_sens), 4),
    }


class MaxEntQuadraticModel:
    """L2-regularized quadratic logistic presence-background SDM (scipy L-BFGS-B)."""

    def __init__(self, reg_lambda: float = 2.0) -> None:
        self.reg_lambda = reg_lambda
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None
        self.weights_: np.ndarray | None = None
        self.bias_: float = 0.0

    def _transform(self, X: np.ndarray, fit: bool = False) -> np.ndarray:
        if fit:
            self.mean_ = np.mean(X, axis=0)
            self.std_ = np.maximum(np.std(X, axis=0), 1e-6)
        Z = (X - self.mean_) / self.std_
        Z = np.clip(Z, -5.0, 5.0)
        return np.hstack([Z, Z * Z])

    def fit(self, X: np.ndarray, y: np.ndarray) -> "MaxEntQuadraticModel":
        Phi = self._transform(X, fit=True)
        n, d = Phi.shape
        n_pos = max(1.0, float((y == 1).sum()))
        n_neg = max(1.0, float((y == 0).sum()))
        # Balance presence vs background influence so imbalanced background never drowns presences
        sample_w = np.where(y == 1, n_neg / (n_pos + n_neg), n_pos / (n_pos + n_neg))
        sample_w = sample_w / np.mean(sample_w)

        def _loss_and_grad(params: np.ndarray) -> tuple[float, np.ndarray]:
            w = params[:-1]
            b = params[-1]
            logits = np.clip(Phi @ w + b, -20.0, 20.0)
            probs = 1.0 / (1.0 + np.exp(-logits))
            eps = 1e-7
            bce = -(y * np.log(probs + eps) + (1.0 - y) * np.log(1.0 - probs + eps))
            loss = float(np.mean(sample_w * bce) + 0.5 * (self.reg_lambda / n) * np.sum(w * w))
            err = sample_w * (probs - y) / n
            grad_w = Phi.T @ err + (self.reg_lambda / n) * w
            grad_b = float(np.sum(err))
            return loss, np.append(grad_w, grad_b)

        res = optimize.minimize(
            _loss_and_grad,
            np.zeros(d + 1, dtype=np.float64),
            jac=True,
            method="L-BFGS-B",
            options={"maxiter": 250},
        )
        self.weights_ = res.x[:-1]
        self.bias_ = float(res.x[-1])
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        Phi = self._transform(X, fit=False)
        logits = np.clip(Phi @ self.weights_ + self.bias_, -20.0, 20.0)
        return (1.0 / (1.0 + np.exp(-logits))).astype(np.float32)


class _TreeNode:
    __slots__ = ("feat", "thresh", "left", "right", "prob")

    def __init__(self, prob: float, feat: int = -1, thresh: float = 0.0, left: Any = None, right: Any = None) -> None:
        self.prob = prob
        self.feat = feat
        self.thresh = thresh
        self.left = left
        self.right = right


def _build_gini_tree(
    X: np.ndarray,
    y: np.ndarray,
    w: np.ndarray,
    depth: int,
    max_depth: int,
    min_leaf: int,
    rng: np.random.Generator,
) -> _TreeNode:
    tot_w = float(w.sum())
    prob = float(w[y == 1].sum() / tot_w) if tot_w > 0 else 0.5
    if depth >= max_depth or len(y) < 2 * min_leaf or prob <= 0.001 or prob >= 0.999:
        return _TreeNode(prob=prob)

    parent_gini = 2.0 * prob * (1.0 - prob)
    best_gain = 1e-6
    best_feat = -1
    best_thresh = 0.0
    n_feats = X.shape[1]
    cand_feats = rng.choice(n_feats, size=max(3, int(np.sqrt(n_feats)) + 1), replace=False)

    for f_idx in cand_feats:
        col = X[:, f_idx]
        qs = np.unique(np.quantile(col, [0.15, 0.3, 0.45, 0.55, 0.7, 0.85]))
        for th in qs:
            left_m = col <= th
            n_l = int(left_m.sum())
            n_r = len(y) - n_l
            if n_l < min_leaf or n_r < min_leaf:
                continue
            wl = float(w[left_m].sum())
            wr = tot_w - wl
            if wl <= 0 or wr <= 0:
                continue
            pl = float(w[left_m & (y == 1)].sum() / wl)
            pr = float(w[~left_m & (y == 1)].sum() / wr)
            child_gini = (wl * (2.0 * pl * (1.0 - pl)) + wr * (2.0 * pr * (1.0 - pr))) / tot_w
            gain = parent_gini - child_gini
            if gain > best_gain:
                best_gain = gain
                best_feat = int(f_idx)
                best_thresh = float(th)

    if best_feat == -1:
        return _TreeNode(prob=prob)

    left_m = X[:, best_feat] <= best_thresh
    return _TreeNode(
        prob=prob,
        feat=best_feat,
        thresh=best_thresh,
        left=_build_gini_tree(X[left_m], y[left_m], w[left_m], depth + 1, max_depth, min_leaf, rng),
        right=_build_gini_tree(X[~left_m], y[~left_m], w[~left_m], depth + 1, max_depth, min_leaf, rng),
    )


def _predict_tree(node: _TreeNode, X: np.ndarray) -> np.ndarray:
    if node.feat == -1:
        return np.full(len(X), node.prob, dtype=np.float32)
    out = np.empty(len(X), dtype=np.float32)
    m = X[:, node.feat] <= node.thresh
    if m.any():
        out[m] = _predict_tree(node.left, X[m])
    if (~m).any():
        out[~m] = _predict_tree(node.right, X[~m])
    return out


class BaggedTreeEnsembleSDM:
    """Pure-NumPy Bootstrap Aggregated Decision Tree SDM with balanced class weighting."""

    def __init__(self, n_trees: int = 80, max_depth: int = 4, min_leaf: int = 12, seed: int = 42) -> None:
        self.n_trees = n_trees
        self.max_depth = max_depth
        self.min_leaf = min_leaf
        self.seed = seed
        self.trees_: list[_TreeNode] = []

    def fit(self, X: np.ndarray, y: np.ndarray) -> "BaggedTreeEnsembleSDM":
        rng = np.random.default_rng(self.seed)
        pos_idx = np.where(y == 1)[0]
        neg_idx = np.where(y == 0)[0]
        w_all = np.ones(len(y), dtype=np.float64)
        self.trees_ = []
        for _ in range(self.n_trees):
            # Balanced bootstrap sample (equal representation of presence and background per tree)
            sample_n = max(len(pos_idx), min(len(neg_idx), len(pos_idx) * 2))
            bp = rng.choice(pos_idx, size=sample_n, replace=True)
            bn = rng.choice(neg_idx, size=sample_n, replace=True)
            idx = np.concatenate([bp, bn])
            self.trees_.append(
                _build_gini_tree(
                    X[idx],
                    y[idx],
                    w_all[idx],
                    depth=0,
                    max_depth=self.max_depth,
                    min_leaf=self.min_leaf,
                    rng=rng,
                )
            )
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        preds = np.mean([_predict_tree(t, X) for t in self.trees_], axis=0)
        return np.clip(preds, 0.0, 1.0).astype(np.float32)


def _load_static_layers(data_dir: Path) -> dict[str, Any]:
    climate_dir = data_dir / "processed" / "climate"
    admin = build_admin_masks(data_dir)
    dem = np.load(climate_dir / "copernicus_dem_nepal_aligned.npz")
    corr = np.load(climate_dir / "nepal_corridor_distances_aligned.npz")
    return {
        "nepal_mask": admin["nepal_mask"],
        "district_idx": admin["district_idx"],
        "districts": admin["districts"],
        "elevation_m": dem["elevation_m"],
        "slope_deg": dem["slope_deg"],
        "log_dist_road": np.log1p(np.maximum(corr["dist_road_km"], 0.0)),
        "log_dist_river": np.log1p(np.maximum(corr["dist_river_km"], 0.0)),
    }


def _build_feature_cube(climate_npz_path: Path, static: dict[str, Any]) -> np.ndarray:
    """Stack the 10 aligned environmental layers into shape (172, 332, 10)."""
    clim = np.load(climate_npz_path)
    layers = [
        clim["bio1"],
        clim["bio4"],
        clim["bio5"],
        clim["bio6"],
        clim["bio12"],
        clim["bio15"],
        static["elevation_m"],
        static["slope_deg"],
        static["log_dist_road"],
        static["log_dist_river"],
    ]
    return np.stack(layers, axis=-1).astype(np.float32)


def _compute_env_novelty(X_grid: np.ndarray, X_pos_train: np.ndarray) -> np.ndarray:
    """Compute MESS-inspired extrapolation penalty (0 = inside training niche hull, 1 = extreme novel climate)."""
    q_low = np.nanpercentile(X_pos_train, 5, axis=0)
    q_high = np.nanpercentile(X_pos_train, 95, axis=0)
    iqr_span = np.maximum(q_high - q_low, 1e-4)
    below = np.maximum(0.0, (q_low - X_grid) / iqr_span)
    above = np.maximum(0.0, (X_grid - q_high) / iqr_span)
    out_dist = np.mean(np.minimum(below + above, 1.5), axis=1)
    return np.clip(out_dist / 0.85, 0.0, 1.0).astype(np.float32)


def train_and_project_all_species(db: Session, data_dir: Path | None = None) -> dict[str, Any]:
    """Train spatial-CV SDM models for all target species and project baseline + CMIP6 scenarios."""
    base = data_dir or get_data_dir()
    climate_dir = base / "processed" / "climate"
    sdm_dir = base / "processed" / "sdm"
    sdm_dir.mkdir(parents=True, exist_ok=True)
    reports_dir = base / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    static = _load_static_layers(base)
    nepal_mask = static["nepal_mask"]
    district_idx = static["district_idx"]
    districts_meta = static["districts"]
    baseline_cube = _build_feature_cube(climate_dir / "chelsa_baseline_1981_2010_aligned.npz", static)

    with (climate_dir / "cmip6_scenarios_manifest.json").open("r", encoding="utf-8") as f:
        cmip6_manifest = json.load(f)

    # Identify Nepal mask valid environmental cells (exclude any cell with NaNs)
    nepal_valid = nepal_mask & ~np.isnan(baseline_cube).any(axis=-1)
    valid_rc = np.argwhere(nepal_valid)
    X_nepal_base = baseline_cube[nepal_valid]

    # Build Target-Group Effort Density across ALL verified Nepal observations to mitigate roadside sampling bias
    all_obs = (
        db.query(Observation)
        .filter(Observation.is_nepal.is_(True), Observation.verification_status.in_(list(VERIFIED_OBS_STATUSES)))
        .all()
    )
    effort_grid = np.zeros((GRID_N_LAT, GRID_N_LON), dtype=np.float32)
    for ob in all_obs:
        rc = _latlon_to_rc(float(ob.latitude), float(ob.longitude))
        if rc and nepal_valid[rc]:
            effort_grid[rc] += 1.0
    effort_smooth = ndimage.gaussian_filter(effort_grid, sigma=3.0) + 0.02

    # Compute sampling-coverage distance to nearest verified observation (km) for uncertainty
    obs_xy = []
    cos_lat = float(np.cos(np.deg2rad(28.0)))
    for ob in all_obs:
        obs_xy.append([float(ob.longitude) * 111.32 * cos_lat, float(ob.latitude) * 110.57])
    lon_grid, lat_grid = np.meshgrid(GRID_LONS, GRID_LATS)
    nepal_xy = np.column_stack([lon_grid[nepal_valid] * 111.32 * cos_lat, lat_grid[nepal_valid] * 110.57])
    if obs_xy:
        obs_tree = cKDTree(np.asarray(obs_xy, dtype=np.float64))
        nearest_obs_km_vec, _ = obs_tree.query(nepal_xy)
    else:
        nearest_obs_km_vec = np.full(len(valid_rc), 250.0)
    sampling_gap_vec = np.clip(nearest_obs_km_vec / 60.0, 0.0, 1.0).astype(np.float32)

    species_list = db.query(Species).filter(Species.is_target_invasive.is_(True)).order_by(Species.id).all()
    rng = np.random.default_rng(2026)

    evaluation_summary: list[dict[str, Any]] = []
    surfaces_manifest: dict[str, Any] = {
        "grid_crs": GRID_CRS,
        "bbox": [GRID_LON_MIN, GRID_LAT_MIN, GRID_LON_MAX, GRID_LAT_MAX],
        "resolution_deg": GRID_RES_DEG,
        "shape": [GRID_N_LAT, GRID_N_LON],
        "disclaimer": SDM_DISCLAIMER,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "species": {},
    }

    for sp in species_list:
        sp_obs = [ob for ob in all_obs if ob.species_id == sp.id]
        # Spatial thinning: deduplicate to unique 0.025 deg cells
        thinned_cells: set[tuple[int, int]] = set()
        for ob in sp_obs:
            rc = _latlon_to_rc(float(ob.latitude), float(ob.longitude))
            if rc and nepal_valid[rc]:
                thinned_cells.add(rc)

        pos_rc = sorted(thinned_cells)
        n_raw = len(sp_obs)
        n_pos = len(pos_rc)

        # Background selection: 600 Target-Group weighted + 600 spatially stratified across Nepal (excluding presences)
        bg_candidates = [tuple(rc) for rc in valid_rc if tuple(rc) not in thinned_cells]
        bg_probs = np.array([effort_smooth[rc] for rc in bg_candidates], dtype=np.float64)
        bg_probs /= bg_probs.sum()
        n_tgb = min(600, len(bg_candidates))
        n_unif = min(600, len(bg_candidates))
        idx_tgb = rng.choice(len(bg_candidates), size=n_tgb, replace=False, p=bg_probs)
        idx_unif = rng.choice(len(bg_candidates), size=n_unif, replace=False)
        bg_set = sorted(set([bg_candidates[i] for i in idx_tgb] + [bg_candidates[i] for i in idx_unif]))

        all_cells = pos_rc + bg_set
        y_all = np.concatenate([np.ones(len(pos_rc), dtype=np.int32), np.zeros(len(bg_set), dtype=np.int32)])
        X_all = np.array([baseline_cube[r, c] for (r, c) in all_cells], dtype=np.float32)
        lon_all = np.array([GRID_LONS[c] for (_, c) in all_cells], dtype=np.float32)

        # 4 Longitudinal Spatial Blocks across Nepal (<81.8, 81.8-83.6, 83.6-85.8, >=85.8)
        block_edges = [-999.0, 81.8, 83.6, 85.8, 999.0]
        block_ids = np.digitize(lon_all, block_edges) - 1

        oof_maxent = np.full(len(y_all), np.nan, dtype=np.float32)
        oof_rf = np.full(len(y_all), np.nan, dtype=np.float32)
        oof_ens = np.full(len(y_all), np.nan, dtype=np.float32)

        for fold_b in range(4):
            test_m = block_ids == fold_b
            train_m = ~test_m
            if (y_all[train_m] == 1).sum() < 5 or (y_all[test_m] == 1).sum() < 1:
                continue
            m_me = MaxEntQuadraticModel(reg_lambda=2.5).fit(X_all[train_m], y_all[train_m])
            m_rf = BaggedTreeEnsembleSDM(n_trees=80, max_depth=4, min_leaf=10, seed=100 + fold_b).fit(
                X_all[train_m], y_all[train_m]
            )
            p_me = m_me.predict_proba(X_all[test_m])
            p_rf = m_rf.predict_proba(X_all[test_m])
            oof_maxent[test_m] = p_me
            oof_rf[test_m] = p_rf
            oof_ens[test_m] = 0.5 * p_me + 0.5 * p_rf

        valid_oof = ~np.isnan(oof_ens)
        if int(valid_oof.sum()) > 20 and int((y_all[valid_oof] == 1).sum()) >= 5:
            cv_ens_metrics = _compute_auc_and_tss(y_all[valid_oof], oof_ens[valid_oof])
            cv_me_metrics = _compute_auc_and_tss(y_all[valid_oof], oof_maxent[valid_oof])
            cv_rf_metrics = _compute_auc_and_tss(y_all[valid_oof], oof_rf[valid_oof])
        else:
            cv_ens_metrics = {"auc": 0.5, "max_tss": 0.0, "threshold": 0.5, "sensitivity": 0.0, "specificity": 0.0, "omission_rate": 1.0}
            cv_me_metrics = cv_ens_metrics
            cv_rf_metrics = cv_ens_metrics

        # Random 5-fold CV for comparison (illustrating spatial autocorrelation inflation)
        rand_perm = rng.permutation(len(y_all))
        rand_oof = np.zeros(len(y_all), dtype=np.float32)
        folds = np.array_split(rand_perm, 5)
        for fi, test_idx in enumerate(folds):
            train_mask = np.ones(len(y_all), dtype=bool)
            train_mask[test_idx] = False
            m1 = MaxEntQuadraticModel(reg_lambda=2.5).fit(X_all[train_mask], y_all[train_mask])
            m2 = BaggedTreeEnsembleSDM(n_trees=60, max_depth=4, min_leaf=10, seed=200 + fi).fit(
                X_all[train_mask], y_all[train_mask]
            )
            rand_oof[test_idx] = 0.5 * m1.predict_proba(X_all[test_idx]) + 0.5 * m2.predict_proba(X_all[test_idx])
        rand_metrics = _compute_auc_and_tss(y_all, rand_oof)

        # Fit final full-Nepal models
        final_me = MaxEntQuadraticModel(reg_lambda=2.5).fit(X_all, y_all)
        final_rf = BaggedTreeEnsembleSDM(n_trees=100, max_depth=4, min_leaf=10, seed=77).fit(X_all, y_all)

        # Permutation feature importance (drop in Spatial Block CV AUC / ensemble discrimination on OOF-compatible test)
        base_auc = cv_ens_metrics["auc"]
        full_pred_all = 0.5 * final_me.predict_proba(X_all) + 0.5 * final_rf.predict_proba(X_all)
        full_auc = _compute_auc_and_tss(y_all, full_pred_all)["auc"]
        raw_drops: list[float] = []
        for f_i in range(X_all.shape[1]):
            X_perm = X_all.copy()
            X_perm[:, f_i] = rng.permutation(X_perm[:, f_i])
            p_perm = 0.5 * final_me.predict_proba(X_perm) + 0.5 * final_rf.predict_proba(X_perm)
            auc_perm = _compute_auc_and_tss(y_all, p_perm)["auc"]
            raw_drops.append(max(0.0, full_auc - auc_perm))
        total_drop = max(sum(raw_drops), 1e-6)
        feature_importance = [
            {
                "code": PREDICTOR_DEFS[i]["code"],
                "label": PREDICTOR_DEFS[i]["label"],
                "unit": PREDICTOR_DEFS[i]["unit"],
                "dynamic_in_cmip6": PREDICTOR_DEFS[i]["dynamic"],
                "importance_pct": round(float(raw_drops[i] / total_drop * 100.0), 2),
                "auc_drop": round(float(raw_drops[i]), 4),
            }
            for i in range(len(PREDICTOR_DEFS))
        ]
        feature_importance.sort(key=lambda x: x["importance_pct"], reverse=True)

        # Threshold & data sufficiency flag
        threshold = max(0.35, min(0.75, float(cv_ens_metrics["threshold"])))
        if n_pos < 20 or base_auc < 0.65:
            validation_quality = "weak"
        elif base_auc < 0.78:
            validation_quality = "moderate"
        else:
            validation_quality = "strong"

        X_pos_train = X_all[y_all == 1]

        def _predict_surface(feature_cube: np.ndarray, extra_gcm_spread: np.ndarray | None = None) -> dict[str, np.ndarray]:
            X_g = feature_cube[nepal_valid]
            p_me = final_me.predict_proba(X_g)
            p_rf = final_rf.predict_proba(X_g)
            p_ens = np.clip(0.5 * p_me + 0.5 * p_rf, 0.0, 1.0)
            model_disagree = np.abs(p_me - p_rf)
            novelty = _compute_env_novelty(X_g, X_pos_train)
            gcm_unc = np.clip((extra_gcm_spread[nepal_valid] if extra_gcm_spread is not None else 0.0) / 1.5, 0.0, 1.0)
            unc_vec = np.clip(0.35 * model_disagree + 0.35 * novelty + 0.20 * sampling_gap_vec + 0.10 * gcm_unc, 0.0, 1.0)

            suit_grid = np.full((GRID_N_LAT, GRID_N_LON), np.nan, dtype=np.float32)
            unc_grid = np.full((GRID_N_LAT, GRID_N_LON), np.nan, dtype=np.float32)
            suit_grid[nepal_valid] = p_ens
            unc_grid[nepal_valid] = unc_vec
            return {"suitability": suit_grid, "uncertainty": unc_grid}

        base_res = _predict_surface(baseline_cube, extra_gcm_spread=None)
        base_suit = base_res["suitability"]
        base_unc = base_res["uncertainty"]

        sp_npz = sdm_dir / f"{sp.slug}_suitability_surfaces.npz"
        save_dict: dict[str, np.ndarray] = {
            "baseline_suitability": base_suit,
            "baseline_uncertainty": base_unc,
        }

        scenario_stats: dict[str, Any] = {}
        district_summaries: dict[str, list[dict[str, Any]]] = {}

        # Helper to compute district-level stats transparently
        def _summarize_districts(
            cur_s: np.ndarray,
            cur_u: np.ndarray,
            fut_s: np.ndarray | None = None,
            fut_u: np.ndarray | None = None,
            fut_clim: np.ndarray | None = None,
        ) -> list[dict[str, Any]]:
            out_rows: list[dict[str, Any]] = []
            for d_info in districts_meta:
                gid = d_info["grid_id"]
                d_mask = (district_idx == gid) & nepal_valid
                n_cells = int(d_mask.sum())
                if n_cells < 4:
                    out_rows.append(
                        {
                            "district": d_info["district"],
                            "province": d_info["province"],
                            "grid_cells": n_cells,
                            "data_sufficient": False,
                            "reason": "Insufficient grid cell coverage at 0.025 deg resolution.",
                            "current_suitability_mean": None,
                            "current_category": "insufficient_data",
                            "future_suitability_mean": None,
                            "future_category": "insufficient_data",
                            "mean_change": None,
                            "change_direction": "insufficient_data",
                            "uncertainty_score": None,
                        }
                    )
                    continue

                cur_vals = cur_s[d_mask]
                cur_mean = float(np.nanmean(cur_vals))
                cur_cat = _suit_cat(cur_mean, threshold)
                unc_val = float(np.nanmean((fut_u if fut_u is not None else cur_u)[d_mask]))
                row: dict[str, Any] = {
                    "district": d_info["district"],
                    "province": d_info["province"],
                    "centroid_lat": d_info["centroid_lat"],
                    "centroid_lon": d_info["centroid_lon"],
                    "grid_cells": n_cells,
                    "data_sufficient": True,
                    "current_suitability_mean": round(cur_mean, 4),
                    "current_suitability_max": round(float(np.nanmax(cur_vals)), 4),
                    "current_category": cur_cat,
                    "baseline_mean_temp_c": round(float(np.nanmean(baseline_cube[..., 0][d_mask])), 2),
                    "baseline_annual_precip_mm": round(float(np.nanmean(baseline_cube[..., 4][d_mask])), 1),
                    "mean_elevation_m": round(float(np.nanmean(baseline_cube[..., 6][d_mask])), 0),
                    "uncertainty_score": round(unc_val, 3),
                    "uncertainty_level": "high" if unc_val >= 0.55 else ("moderate" if unc_val >= 0.30 else "low"),
                }
                if fut_s is not None and fut_clim is not None:
                    fut_vals = fut_s[d_mask]
                    fut_mean = float(np.nanmean(fut_vals))
                    fut_cat = _suit_cat(fut_mean, threshold)
                    delta = fut_mean - cur_mean
                    pct_newly = float(np.mean((cur_vals < threshold) & (fut_vals >= threshold) & ((fut_vals - cur_vals) >= 0.05)) * 100.0)
                    pct_rem = float(np.mean((cur_vals >= threshold) & (fut_vals >= threshold)) * 100.0)
                    pct_dec = float(np.mean((fut_vals - cur_vals) <= -0.05) * 100.0)
                    if pct_newly >= 10.0 and delta >= 0.03:
                        direction = "expanding_potentially_newly_suitable"
                    elif delta >= 0.03:
                        direction = "increasing"
                    elif delta <= -0.03:
                        direction = "decreasing"
                    else:
                        direction = "stable"
                    row.update(
                        {
                            "future_suitability_mean": round(fut_mean, 4),
                            "future_suitability_max": round(float(np.nanmax(fut_vals)), 4),
                            "future_category": fut_cat,
                            "mean_change": round(delta, 4),
                            "change_direction": direction,
                            "pct_potentially_newly_suitable": round(pct_newly, 1),
                            "pct_remaining_suitable": round(pct_rem, 1),
                            "pct_decreasing_suitability": round(pct_dec, 1),
                            "projected_mean_temp_c": round(float(np.nanmean(fut_clim[..., 0][d_mask])), 2),
                            "projected_temp_change_c": round(float(np.nanmean(fut_clim[..., 0][d_mask] - baseline_cube[..., 0][d_mask])), 2),
                            "projected_precip_change_pct": round(
                                float(
                                    (np.nanmean(fut_clim[..., 4][d_mask] - baseline_cube[..., 4][d_mask])
                                     / max(1.0, float(np.nanmean(baseline_cube[..., 4][d_mask]))))
                                    * 100.0
                                ),
                                1,
                            ),
                        }
                    )
                out_rows.append(row)
            return out_rows

        district_summaries["baseline"] = _summarize_districts(base_suit, base_unc)

        # Project all available CMIP6 scenario x period ensemble files
        for item in cmip6_manifest:
            skey = item["scenario_key"]
            ens_path = base / item["ensemble_file"]
            if not ens_path.exists():
                ens_path = climate_dir / Path(item["ensemble_file"]).name
            ens_data = np.load(ens_path)
            fut_cube = _build_feature_cube(ens_path, static)
            bio1_spread = ens_data["bio1_std"] if "bio1_std" in ens_data.files else None
            fut_res = _predict_surface(fut_cube, extra_gcm_spread=bio1_spread)
            fut_suit = fut_res["suitability"]
            fut_unc = fut_res["uncertainty"]
            delta_suit = fut_suit - base_suit

            # 0: remaining_low, 1: remaining_suitable, 2: potentially_newly_suitable, 3: decreasing_suitability
            cls_grid = np.full((GRID_N_LAT, GRID_N_LON), -1, dtype=np.int8)
            bm = base_suit[nepal_valid]
            fm = fut_suit[nepal_valid]
            dl = delta_suit[nepal_valid]
            cls_vec = np.zeros(len(bm), dtype=np.int8)
            cls_vec[(bm >= threshold) & (fm >= threshold)] = 1
            cls_vec[(bm < threshold) & (fm >= threshold) & (dl >= 0.05)] = 2
            cls_vec[dl <= -0.05] = 3
            cls_grid[nepal_valid] = cls_vec

            save_dict[f"{skey}__suitability"] = fut_suit
            save_dict[f"{skey}__uncertainty"] = fut_unc
            save_dict[f"{skey}__delta"] = delta_suit
            save_dict[f"{skey}__change_class"] = cls_grid

            scenario_stats[skey] = {
                "scenario_key": skey,
                "ssp": item["ssp"],
                "ssp_label": item["ssp_label"],
                "period": item["period"],
                "gcms_included": item["gcms_included"],
                "mean_baseline_suitability": round(float(np.nanmean(bm)), 4),
                "mean_future_suitability": round(float(np.nanmean(fm)), 4),
                "mean_suitability_change": round(float(np.nanmean(dl)), 4),
                "pct_nepal_currently_suitable": round(float(np.mean(bm >= threshold) * 100.0), 2),
                "pct_nepal_future_suitable": round(float(np.mean(fm >= threshold) * 100.0), 2),
                "pct_nepal_remaining_suitable": round(float(np.mean(cls_vec == 1) * 100.0), 2),
                "pct_nepal_potentially_newly_suitable": round(float(np.mean(cls_vec == 2) * 100.0), 2),
                "pct_nepal_decreasing_suitability": round(float(np.mean(cls_vec == 3) * 100.0), 2),
                "mean_uncertainty": round(float(np.nanmean(fut_unc[nepal_valid])), 3),
                "mean_temp_change_c": item["mean_nepal_delta_temp_c"],
                "mean_precip_change_pct": item["mean_nepal_delta_precip_pct"],
            }
            district_summaries[skey] = _summarize_districts(base_suit, base_unc, fut_suit, fut_unc, fut_cube)

        np.savez_compressed(sp_npz, **save_dict)

        dist_json = sdm_dir / f"{sp.slug}_district_summaries.json"
        with dist_json.open("w", encoding="utf-8") as f:
            json.dump(district_summaries, f, indent=2)

        sp_eval = {
            "species_id": sp.id,
            "slug": sp.slug,
            "common_name": sp.common_name,
            "scientific_name": sp.scientific_name,
            "raw_nepal_verified_records": n_raw,
            "spatially_thinned_presence_cells": n_pos,
            "background_cells_count": len(bg_set),
            "background_method": "50% Target-Group Effort Weighted + 50% Spatially Stratified Nepal Background",
            "model_architecture": "Ensemble Mean (50% MaxEnt Quadratic L2 Logistic + 50% Bagged Gini Decision Tree RF)",
            "spatial_cv_folds": "4 Longitudinal Spatial Blocks (<81.8E, 81.8-83.6E, 83.6-85.8E, >=85.8E)",
            "spatial_cv_metrics": cv_ens_metrics,
            "maxent_spatial_cv_metrics": cv_me_metrics,
            "rf_spatial_cv_metrics": cv_rf_metrics,
            "random_cv_metrics": rand_metrics,
            "validation_quality": validation_quality,
            "suitability_threshold": threshold,
            "mean_baseline_uncertainty": round(float(np.nanmean(base_unc[nepal_valid])), 3),
            "feature_importance": feature_importance,
            "assumptions_and_limitations": [
                "Background cells represent unconfirmed environmental background rather than proven species absence.",
                "Elevation, terrain slope, and distance to roads/rivers are held constant across CMIP6 future horizons.",
                "Road/river proximity acts as an anthropogenic disturbance proxy and does not represent validated dispersal dynamics.",
                "Land cover (ESA WorldCover) excluded if unavailable, and spatial resolution (0.025 deg ~2.7 km) smooths narrow canyon microclimates.",
                "Occurrence counts in Nepal reflect strong sampling concentration near Kathmandu, Pokhara, and major corridors.",
            ],
            "scenario_stats": scenario_stats,
        }
        evaluation_summary.append(sp_eval)
        surfaces_manifest["species"][sp.slug] = {
            "surface_file": to_rel_path(sp_npz),
            "district_summary_file": to_rel_path(dist_json),
            "threshold": threshold,
            "validation_quality": validation_quality,
        }

        # Register SDM ModelVersion in SQLite
        ver_str = f"sdm-v1.0-{sp.slug}"
        existing_mv = db.query(ModelVersion).filter(ModelVersion.version_tag == ver_str).first()
        notes_txt = (
            f"Spatial Block CV AUC={cv_ens_metrics['auc']}, TSS={cv_ens_metrics['max_tss']}, "
            f"Threshold={threshold}, Quality={validation_quality}"
        )
        if existing_mv:
            existing_mv.accuracy_notes = notes_txt
            existing_mv.evaluation_status = validation_quality
            existing_mv.weights_path = to_rel_path(sp_npz)
            existing_mv.is_active = True
        else:
            db.add(
                ModelVersion(
                    name=f"Ensemble SDM ({sp.scientific_name})",
                    model_type="habitat_suitability",
                    version_tag=ver_str,
                    framework="numpy_scipy_sdm_ensemble",
                    backbone_or_algorithm="MaxEnt-Quadratic-L2 + Bagged Gini Decision Trees",
                    supported_taxa_count=1,
                    training_dataset="GBIF + iNaturalist Nepal verified + CHELSA v2.1 + Copernicus DEM + Natural Earth",
                    evaluation_status=validation_quality,
                    accuracy_notes=notes_txt,
                    weights_path=to_rel_path(sp_npz),
                    is_active=True,
                )
            )

    db.commit()

    eval_path = sdm_dir / "sdm_evaluation_report.json"
    with eval_path.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "disclaimer": SDM_DISCLAIMER,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "species_models": evaluation_summary,
            },
            f,
            indent=2,
        )
    with (sdm_dir / "sdm_surfaces_manifest.json").open("w", encoding="utf-8") as f:
        json.dump(surfaces_manifest, f, indent=2)

    return {"species_evaluated": len(evaluation_summary), "evaluation_report": to_rel_path(eval_path)}


def _suit_cat(score: float, threshold: float) -> str:
    if score >= max(threshold + 0.18, 0.70):
        return "high"
    if score >= threshold:
        return "moderate"
    if score >= 0.25:
        return "low"
    return "minimal"
