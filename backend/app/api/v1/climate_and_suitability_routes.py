"""Phase 5 Climate Change Intelligence, Suitability, Early Warning, Trends, Satellite & Pathway Routes."""

from __future__ import annotations

import base64
from collections import Counter
import io
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query
import numpy as np
from PIL import Image
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal, get_db
from app.models.climate import ClimateDataset, ClimateScenario
from app.models.observation import Observation
from app.models.species import Species
from app.services.climate_raster_pipeline import (
    GRID_LAT_MAX,
    GRID_LAT_MIN,
    GRID_LATS,
    GRID_LON_MAX,
    GRID_LON_MIN,
    GRID_LONS,
    GRID_RES_DEG,
)
from app.services.data_cleaning import ROOT_DIR, get_data_dir
from app.services.early_warning_and_priority import (
    compute_investigation_priorities,
    generate_evidence_based_alerts,
)
from app.services.sdm_suitability_engine import (
    SDM_DISCLAIMER,
    VERIFIED_OBS_STATUSES,
    train_and_project_all_species,
)
from app.services.spatial_monitoring import find_nepal_admin, get_boundary_geojson

climate_router = APIRouter(tags=["Climate & Suitability Intelligence"])


def _resolve_phase5_data_dir() -> Path:
    """Use active data dir when populated, else fall back cleanly to project data/ (for test isolation)."""
    active = get_data_dir()
    if (active / "processed" / "sdm" / "sdm_evaluation_report.json").exists():
        return active
    return ROOT_DIR / "data"


def _load_json(path: Path) -> Any:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _render_surface_png_base64(arr: np.ndarray, mode: str, threshold: float = 0.5) -> str:
    """Encode 172 x 332 Nepal matrix as a transparent RGBA PNG data URI cleanly in memory."""
    h, w = arr.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    valid = ~np.isnan(arr)

    if mode in ("current", "future"):
        # Natural earth -> deep emerald -> amber -> crimson gradient for experimental suitability [0..1]
        v = np.clip(np.where(valid, arr, 0.0), 0.0, 1.0)
        # 0.0 -> muted slate (#2a3b34), 0.45 -> teal-green (#2f8f5b), 0.7 -> amber (#d97706), 1.0 -> crimson (#dc2626)
        r = np.where(v < 0.45, 42 + (v / 0.45) * 5, np.where(v < 0.72, 47 + ((v - 0.45) / 0.27) * 170, 217 + ((v - 0.72) / 0.28) * 18))
        g = np.where(v < 0.45, 59 + (v / 0.45) * 84, np.where(v < 0.72, 143 - ((v - 0.45) / 0.27) * 24, 119 - ((v - 0.72) / 0.28) * 81))
        b = np.where(v < 0.45, 52 + (v / 0.45) * 39, np.where(v < 0.72, 91 - ((v - 0.45) / 0.27) * 85, 6 + ((v - 0.72) / 0.28) * 32))
        a = np.where(valid, np.where(v >= threshold * 0.6, 225, 165), 0)
    elif mode == "change":
        # Diverging: blue (-0.25) -> dark neutral (0) -> orange/crimson (+0.25)
        v = np.clip(np.where(valid, arr, 0.0) / 0.25, -1.0, 1.0)
        pos = v >= 0
        r = np.where(pos, 55 + v * 190, 55 - (-v) * 20)
        g = np.where(pos, 65 + (1 - v) * 20 - v * 20, 65 + (-v) * 75)
        b = np.where(pos, 62 - v * 45, 62 + (-v) * 165)
        a = np.where(valid, np.where(np.abs(v) > 0.08, 225, 130), 0)
    elif mode == "newly_suitable":
        # 1=remaining_suitable (emerald), 2=potentially_newly_suitable (bright amber-orange), 3=decreasing (sky blue), 0=low (muted grey-green)
        iv = np.where(valid, arr, -1).astype(np.int8)
        r = np.where(iv == 2, 245, np.where(iv == 1, 34, np.where(iv == 3, 56, 36)))
        g = np.where(iv == 2, 158, np.where(iv == 1, 197, np.where(iv == 3, 189, 52)))
        b = np.where(iv == 2, 11, np.where(iv == 1, 94, np.where(iv == 3, 248, 45)))
        a = np.where(iv == 2, 235, np.where(iv == 1, 195, np.where(iv == 3, 200, np.where(iv == 0, 110, 0))))
    elif mode == "decreasing":
        # Highlight decreasing suitability strictly (delta <= -0.05 or categorical 3)
        v = np.where(valid, arr, 0.0)
        is_dec = v <= -0.04
        intensity = np.clip(-v / 0.20, 0.0, 1.0)
        r = np.where(is_dec, 40 - intensity * 15, 36)
        g = np.where(is_dec, 145 + intensity * 75, 50)
        b = np.where(is_dec, 220 + intensity * 35, 44)
        a = np.where(valid, np.where(is_dec, 230, 95), 0)
    else:  # uncertainty
        v = np.clip(np.where(valid, arr, 0.0), 0.0, 1.0)
        r = 60 + v * 175
        g = 120 - v * 20
        b = 140 + (1 - v) * 40
        a = np.where(valid, 205, 0)

    rgba[..., 0] = np.clip(r, 0, 255).astype(np.uint8)
    rgba[..., 1] = np.clip(g, 0, 255).astype(np.uint8)
    rgba[..., 2] = np.clip(b, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(a, 0, 255).astype(np.uint8)

    img = Image.fromarray(rgba, mode="RGBA")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _run_retrain_background(data_dir: Path) -> None:
    db = SessionLocal()
    try:
        train_and_project_all_species(db, data_dir=data_dir)
    finally:
        db.close()


class SuitabilityPredictRequest(BaseModel):
    species_slug: str = "ageratina-adenophora"
    scenario_key: str = "ssp370__2041-2070"
    retrain_models: bool = False


@climate_router.post("/suitability/predict")
def predict_suitability(
    payload: SuitabilityPredictRequest,
    background_tasks: BackgroundTasks,
    x_reviewer_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return immediate experimental suitability statistics for species/scenario, or queue async model retrain."""
    data_dir = _resolve_phase5_data_dir()
    if payload.retrain_models:
        if x_reviewer_token != settings.expert_review_token:
            raise HTTPException(
                status_code=403,
                detail="Authorized admin/reviewer token required to trigger model retraining.",
            )
        background_tasks.add_task(_run_retrain_background, data_dir)
        return {
            "status": "accepted_background_training",
            "message": "Full spatial-CV SDM retraining queued asynchronously so API requests remain non-blocking.",
            "species_slug": payload.species_slug,
            "scenario_key": payload.scenario_key,
            "disclaimer": SDM_DISCLAIMER,
        }

    eval_report = _load_json(data_dir / "processed" / "sdm" / "sdm_evaluation_report.json")
    if not eval_report:
        return {
            "status": "insufficient_data",
            "message": "SDM surfaces not yet generated. Run raster & SDM pipeline first.",
            "disclaimer": SDM_DISCLAIMER,
        }

    sp_eval = next((m for m in eval_report["species_models"] if m["slug"] == payload.species_slug), None)
    if not sp_eval:
        raise HTTPException(status_code=404, detail=f"Target species SDM '{payload.species_slug}' not found.")

    sc_stat = sp_eval.get("scenario_stats", {}).get(payload.scenario_key)
    return {
        "status": "completed",
        "disclaimer": SDM_DISCLAIMER,
        "species_slug": sp_eval["slug"],
        "scientific_name": sp_eval["scientific_name"],
        "common_name": sp_eval["common_name"],
        "scenario_key": payload.scenario_key,
        "validation_quality": sp_eval["validation_quality"],
        "spatial_cv_metrics": sp_eval["spatial_cv_metrics"],
        "threshold": sp_eval["suitability_threshold"],
        "scenario_summary": sc_stat,
        "feature_importance": sp_eval["feature_importance"],
    }


@climate_router.get("/suitability/map")
def get_suitability_map(
    species_slug: str = Query(default="ageratina-adenophora"),
    scenario_key: str = Query(default="ssp370__2041-2070"),
    mode: str = Query(default="future", pattern="^(current|future|change|newly_suitable|decreasing|uncertainty)$"),
    stride: int = Query(default=4, ge=1, le=8),
) -> dict[str, Any]:
    """Serve geo-registered PNG overlay, district summaries, and grid sample points for Leaflet suitability maps."""
    data_dir = _resolve_phase5_data_dir()
    eval_report = _load_json(data_dir / "processed" / "sdm" / "sdm_evaluation_report.json")
    if not eval_report:
        raise HTTPException(status_code=404, detail="SDM surfaces are not available yet.")

    sp_eval = next((m for m in eval_report["species_models"] if m["slug"] == species_slug), None)
    if not sp_eval:
        raise HTTPException(status_code=404, detail=f"Species '{species_slug}' not found in SDM evaluation.")

    avail_keys = list(sp_eval.get("scenario_stats", {}).keys())
    eff_key = scenario_key if scenario_key in avail_keys else (avail_keys[0] if avail_keys else "baseline")

    npz_path = data_dir / "processed" / "sdm" / f"{species_slug}_suitability_surfaces.npz"
    if not npz_path.exists():
        raise HTTPException(status_code=404, detail="Suitability raster archive missing.")

    surf = np.load(npz_path)
    threshold = float(sp_eval["suitability_threshold"])

    if mode == "current" or eff_key == "baseline":
        arr = surf["baseline_suitability"]
    elif mode == "future":
        arr = surf[f"{eff_key}__suitability"]
    elif mode in ("change", "decreasing"):
        arr = surf[f"{eff_key}__delta"]
    elif mode == "newly_suitable":
        arr = surf[f"{eff_key}__change_class"].astype(np.float32)
        arr = np.where(arr < 0, np.nan, arr)
    else:
        key_u = f"{eff_key}__uncertainty"
        arr = surf[key_u] if key_u in surf.files else surf["baseline_uncertainty"]

    png_uri = _render_surface_png_base64(arr, mode, threshold=threshold)

    # Compact sampled cell points for interactive inspection / JSON API validation
    sampled_points: list[dict[str, Any]] = []
    sub_base = surf["baseline_suitability"]
    sub_fut = surf[f"{eff_key}__suitability"] if f"{eff_key}__suitability" in surf.files else sub_base
    sub_unc = surf[f"{eff_key}__uncertainty"] if f"{eff_key}__uncertainty" in surf.files else surf["baseline_uncertainty"]
    for r in range(0, arr.shape[0], stride):
        for c in range(0, arr.shape[1], stride):
            val = arr[r, c]
            if np.isnan(val):
                continue
            sampled_points.append(
                {
                    "lat": round(float(GRID_LATS[r]), 4),
                    "lon": round(float(GRID_LONS[c]), 4),
                    "value": round(float(val), 4),
                    "baseline": round(float(sub_base[r, c]), 3),
                    "future": round(float(sub_fut[r, c]), 3),
                    "uncertainty": round(float(sub_unc[r, c]), 3),
                }
            )

    # District-level map values joined to ADM2 metadata
    dist_map_data = _load_json(data_dir / "processed" / "sdm" / f"{species_slug}_district_summaries.json") or {}
    dist_list = dist_map_data.get(eff_key) or dist_map_data.get("baseline") or []
    dist_lookup = {d["district"].lower(): d for d in dist_list}

    warnings_list: list[str] = [
        SDM_DISCLAIMER,
        f"Resolution limit: aligned grid is {GRID_RES_DEG} deg (~2.7 km); steep Himalayan gorges contain sub-grid microclimates.",
    ]
    if sp_eval["validation_quality"] == "weak":
        warnings_list.append(
            f"Weak spatial validation warning: Spatial Block CV AUC={sp_eval['spatial_cv_metrics']['auc']} (< 0.65) or sparse thinned samples ({sp_eval['spatially_thinned_presence_cells']})."
        )
    if sp_eval["mean_baseline_uncertainty"] >= 0.45:
        warnings_list.append("High environmental extrapolation or sampling-gap uncertainty in parts of Nepal.")

    legends = {
        "current": "0.0 (Minimal) -> 0.45 (Moderate) -> 0.7+ (High Experimental Suitability)",
        "future": "0.0 (Minimal) -> 0.45 (Moderate) -> 0.7+ (High Projected Experimental Suitability)",
        "change": "Blue: Suitability Decrease | Neutral: Minimal Change | Amber/Red: Suitability Increase",
        "newly_suitable": "Amber/Orange: Potentially newly suitable area under selected climate scenario | Emerald: Remaining suitable | Blue: Decreasing | Slate: Low",
        "decreasing": "Cyan/Blue: Projected Suitability Decrease (delta <= -0.04)",
        "uncertainty": "Teal: Lower Uncertainty -> Purple/Magenta: Elevated Extrapolation / Sampling-Gap Uncertainty",
    }

    return {
        "disclaimer": SDM_DISCLAIMER,
        "terminology_note": "Newly crossed areas represent potentially newly suitable habitat under the selected scenario, NOT confirmed future invasion.",
        "species": {
            "slug": sp_eval["slug"],
            "common_name": sp_eval["common_name"],
            "scientific_name": sp_eval["scientific_name"],
            "threshold": threshold,
            "validation_quality": sp_eval["validation_quality"],
            "spatial_cv_metrics": sp_eval["spatial_cv_metrics"],
        },
        "scenario_key": eff_key,
        "mode": mode,
        "bounds": [[GRID_LAT_MIN, GRID_LON_MIN], [GRID_LAT_MAX, GRID_LON_MAX]],
        "raster_png_data_uri": png_uri,
        "legend": legends[mode],
        "scenario_stats": sp_eval.get("scenario_stats", {}).get(eff_key),
        "district_values": dist_lookup,
        "sampled_points_count": len(sampled_points),
        "sampled_points": sampled_points[:1800],
        "warnings": warnings_list,
    }


@climate_router.get("/climate/scenarios")
def list_climate_scenarios(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return ONLY real historical baseline and CMIP6 SSP/period scenarios present on disk."""
    data_dir = _resolve_phase5_data_dir()
    cmip6 = _load_json(data_dir / "processed" / "climate" / "cmip6_scenarios_manifest.json") or []
    db_scenarios = db.query(ClimateScenario).order_by(ClimateScenario.id.asc()).all()
    return {
        "disclaimer": "Future scenarios are exploratory CMIP6 multi-GCM ensemble outputs (GFDL-ESM4, IPSL-CM6A-LR, MRI-ESM2-0), not deterministic predictions.",
        "baseline": {
            "scenario_key": "baseline",
            "ssp": "baseline",
            "ssp_label": "Historical Climatology (1981-2010)",
            "period": "1981-2010",
            "source": "CHELSA v2.1",
        },
        "future_scenarios": cmip6,
        "available_ssps": sorted(list({c["ssp"] for c in cmip6})),
        "available_periods": sorted(list({c["period"] for c in cmip6})),
        "db_scenario_records": [
            {
                "id": s.id,
                "gcm_model": s.gcm_model,
                "ssp_pathway": s.ssp_pathway,
                "time_horizon": s.time_horizon,
                "is_baseline": s.is_baseline,
                "scenario_label": s.scenario_label,
                "uncertainty_caveat": s.uncertainty_caveat,
                "status": s.status,
            }
            for s in db_scenarios
        ],
    }


@climate_router.get("/climate/comparison")
def compare_climate_scenarios(
    species_slug: str | None = Query(default=None),
) -> dict[str, Any]:
    """Compare baseline vs all available CMIP6 scenarios & periods across species (Modules 5 & 11)."""
    data_dir = _resolve_phase5_data_dir()
    eval_report = _load_json(data_dir / "processed" / "sdm" / "sdm_evaluation_report.json")
    cmip6 = _load_json(data_dir / "processed" / "climate" / "cmip6_scenarios_manifest.json") or []
    if not eval_report:
        return {"status": "insufficient_data", "disclaimer": SDM_DISCLAIMER, "species_models": []}

    models = eval_report.get("species_models", [])
    if species_slug:
        models = [m for m in models if m["slug"] == species_slug]

    return {
        "disclaimer": SDM_DISCLAIMER,
        "generated_at": eval_report.get("generated_at"),
        "climate_projections": cmip6,
        "species_models": models,
    }


@climate_router.get("/climate/newly-suitable-areas")
def get_newly_suitable_areas(
    species_slug: str = Query(default="ageratina-adenophora"),
    scenario_key: str = Query(default="ssp370__2041-2070"),
    min_new_pct: float = Query(default=0.0, ge=0.0),
) -> dict[str, Any]:
    """Return districts with potentially newly suitable areas under selected CMIP6 scenario."""
    data_dir = _resolve_phase5_data_dir()
    eval_report = _load_json(data_dir / "processed" / "sdm" / "sdm_evaluation_report.json")
    dist_data = _load_json(data_dir / "processed" / "sdm" / f"{species_slug}_district_summaries.json")
    if not eval_report or not dist_data:
        raise HTTPException(status_code=404, detail="Newly suitable area summaries are not available.")

    sp_eval = next((m for m in eval_report["species_models"] if m["slug"] == species_slug), None)
    avail = list(sp_eval["scenario_stats"].keys()) if sp_eval else []
    eff_key = scenario_key if scenario_key in avail else (avail[0] if avail else "baseline")
    rows = dist_data.get(eff_key) or []

    sufficient = [r for r in rows if r.get("data_sufficient") and float(r.get("pct_potentially_newly_suitable") or 0.0) >= min_new_pct]
    sufficient.sort(key=lambda r: (float(r.get("pct_potentially_newly_suitable") or 0.0), float(r.get("mean_change") or 0.0)), reverse=True)
    insufficient = [r for r in rows if not r.get("data_sufficient")]

    return {
        "disclaimer": SDM_DISCLAIMER,
        "terminology_label": "Potentially newly suitable area under the selected climate scenario",
        "species": {
            "slug": species_slug,
            "common_name": sp_eval["common_name"] if sp_eval else species_slug,
            "scientific_name": sp_eval["scientific_name"] if sp_eval else species_slug,
            "threshold": sp_eval["suitability_threshold"] if sp_eval else 0.5,
        },
        "scenario_key": eff_key,
        "scenario_summary": sp_eval["scenario_stats"].get(eff_key) if sp_eval else None,
        "ranked_districts": sufficient,
        "insufficient_data_districts": insufficient,
    }


@climate_router.get("/climate/district-summary")
def get_climate_district_summary(
    species_slug: str = Query(default="ageratina-adenophora"),
    scenario_key: str = Query(default="ssp370__2041-2070"),
    province: str | None = Query(default=None),
) -> dict[str, Any]:
    """Return full ADM2 district suitability categories, climate shifts, and uncertainty."""
    data_dir = _resolve_phase5_data_dir()
    eval_report = _load_json(data_dir / "processed" / "sdm" / "sdm_evaluation_report.json")
    dist_data = _load_json(data_dir / "processed" / "sdm" / f"{species_slug}_district_summaries.json")
    if not eval_report or not dist_data:
        raise HTTPException(status_code=404, detail="District summaries unavailable.")

    sp_eval = next((m for m in eval_report["species_models"] if m["slug"] == species_slug), None)
    avail = list(sp_eval["scenario_stats"].keys()) if sp_eval else []
    eff_key = scenario_key if scenario_key in avail else (avail[0] if avail else "baseline")
    rows = dist_data.get(eff_key) or dist_data.get("baseline") or []

    if province:
        rows = [r for r in rows if (r.get("province") or "").lower() == province.lower()]

    sufficient = [r for r in rows if r.get("data_sufficient")]
    insufficient = [r for r in rows if not r.get("data_sufficient")]
    return {
        "disclaimer": SDM_DISCLAIMER,
        "species_slug": species_slug,
        "scientific_name": sp_eval["scientific_name"] if sp_eval else species_slug,
        "scenario_key": eff_key,
        "sufficient_count": len(sufficient),
        "insufficient_count": len(insufficient),
        "districts": sufficient,
        "insufficient_data_districts": insufficient,
    }


@climate_router.get("/climate/variables")
def get_climate_variables(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return Module 1 environmental raster alignment metadata, CRS, units, resampling, and gaps."""
    data_dir = _resolve_phase5_data_dir()
    align_doc = _load_json(data_dir / "metadata" / "phase5_environmental_alignment.json")
    datasets = db.query(ClimateDataset).order_by(ClimateDataset.id.asc()).all()
    if not align_doc:
        return {"status": "unavailable", "datasets": []}
    return {
        **align_doc,
        "registered_datasets": [
            {
                "code": d.code,
                "title": d.title,
                "variable_group": d.variable_group,
                "spatial_resolution": d.spatial_resolution,
                "temporal_coverage": d.temporal_coverage,
                "license_summary": d.license_summary,
                "ingestion_status": d.ingestion_status,
            }
            for d in datasets
        ],
    }


@climate_router.get("/alerts")
def get_early_warning_alerts(
    scenario_key: str = Query(default="ssp370__2041-2070"),
    alert_type: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return Module 8 evidence-based early warning monitoring alerts."""
    data_dir = _resolve_phase5_data_dir()
    res = generate_evidence_based_alerts(db, scenario_key=scenario_key, data_dir=data_dir)
    alerts = res["alerts"]
    if alert_type:
        alerts = [a for a in alerts if a["alert_type"] == alert_type]
    if severity:
        alerts = [a for a in alerts if a["severity"] == severity]
    return {**res, "filtered_total": len(alerts), "alerts": alerts}


@climate_router.get("/investigation-priorities")
def get_investigation_priorities(
    scenario_key: str = Query(default="ssp370__2041-2070"),
    species_slug: str | None = Query(default=None),
    limit: int = Query(default=75, ge=5, le=100),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return Module 7 explainable Field Investigation Priority Ranking by Nepal district."""
    data_dir = _resolve_phase5_data_dir()
    return compute_investigation_priorities(
        db,
        scenario_key=scenario_key,
        species_slug=species_slug or None,
        limit=limit,
        data_dir=data_dir,
    )


@climate_router.get("/trends/environmental")
def get_environmental_trends(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return Module 14 Historical Climate Trends (NASA POWER 1990-2024) + Effort-Aware Observation Trends."""
    data_dir = _resolve_phase5_data_dir()
    nasa_trends = _load_json(data_dir / "processed" / "climate" / "nasa_power_station_trends.json")

    # Compute annual verified vs unverified observation counts in Nepal from SQLite
    obs_rows = (
        db.query(Observation, Species)
        .join(Species, Observation.species_id == Species.id)
        .filter(Observation.is_nepal.is_(True))
        .all()
    )
    year_counts: dict[int, dict[str, Any]] = {}
    for ob, sp in obs_rows:
        if not ob.observed_at:
            continue
        yr = ob.observed_at.year
        bucket = year_counts.setdefault(
            yr,
            {
                "year": yr,
                "total_nepal_records": 0,
                "verified_records": 0,
                "citizen_records": 0,
                "ageratina": 0,
                "mikania": 0,
                "lantana": 0,
            },
        )
        bucket["total_nepal_records"] += 1
        if ob.verification_status in VERIFIED_OBS_STATUSES and not ob.is_unverified_citizen:
            bucket["verified_records"] += 1
        else:
            bucket["citizen_records"] += 1
        if "ageratina" in sp.slug:
            bucket["ageratina"] += 1
        elif "mikania" in sp.slug:
            bucket["mikania"] += 1
        elif "lantana" in sp.slug:
            bucket["lantana"] += 1

    obs_series = [year_counts[y] for y in sorted(year_counts.keys()) if y >= 1990]

    # Top districts by species observation records
    district_buckets: dict[str, dict[str, Any]] = {}
    for ob, sp in obs_rows:
        dname = ob.province_or_district
        if not dname:
            adm = find_nepal_admin(float(ob.latitude), float(ob.longitude))
            dname = adm.get("district") or "Unspecified"
        else:
            dname = dname.split(",")[0].strip()
        dbkt = district_buckets.setdefault(
            dname,
            {"district": dname, "ageratina": 0, "mikania": 0, "lantana": 0, "total": 0},
        )
        dbkt["total"] += 1
        if "ageratina" in sp.slug:
            dbkt["ageratina"] += 1
        elif "mikania" in sp.slug:
            dbkt["mikania"] += 1
        elif "lantana" in sp.slug:
            dbkt["lantana"] += 1
    top_districts = sorted(district_buckets.values(), key=lambda x: x["total"], reverse=True)[:12]

    # Suitability trajectory across baseline -> 2011-2040 -> 2041-2070 -> 2071-2100 (SSP3-7.0 & SSP5-8.5)
    eval_report = _load_json(data_dir / "processed" / "sdm" / "sdm_evaluation_report.json") or {}
    suitability_shift_series: list[dict[str, Any]] = []
    for horizon in ["baseline", "2011-2040", "2041-2070", "2071-2100"]:
        row_pt: dict[str, Any] = {"horizon": "1981-2010" if horizon == "baseline" else horizon}
        for sp_ev in eval_report.get("species_models", []):
            key = sp_ev["slug"].split("-")[0]
            if horizon == "baseline":
                st = next(iter(sp_ev.get("scenario_stats", {}).values()), {})
                row_pt[f"{key}_ssp370"] = st.get("pct_nepal_currently_suitable", 0)
                row_pt[f"{key}_ssp585"] = st.get("pct_nepal_currently_suitable", 0)
            else:
                st370 = sp_ev.get("scenario_stats", {}).get(f"ssp370__{horizon}", {})
                st585 = sp_ev.get("scenario_stats", {}).get(f"ssp585__{horizon}", {})
                row_pt[f"{key}_ssp370"] = st370.get("pct_nepal_future_suitable", 0)
                row_pt[f"{key}_ssp585"] = st585.get("pct_nepal_future_suitable", 0)
        suitability_shift_series.append(row_pt)

    return {
        "reporting_bias_disclaimer": (
            "Annual observation totals strongly reflect smartphone citizen-science adoption (iNaturalist/GBIF growth after 2015) "
            "and sampling effort rather than true rate of biological spread."
        ),
        "nasa_power": nasa_trends,
        "observation_effort_series": obs_series,
        "species_by_district": top_districts,
        "suitability_shift_series": suitability_shift_series,
    }


@climate_router.get("/satellite/ndvi")
def get_satellite_ndvi() -> dict[str, Any]:
    """Return Module 9 Sentinel-2 Level-2A multi-year NDVI time series for 5 Nepal monitoring ROIs."""
    data_dir = _resolve_phase5_data_dir()
    payload = _load_json(data_dir / "processed" / "geospatial" / "sentinel2_ndvi_monitoring.json")
    if not payload:
        return {
            "status": "unavailable",
            "mandatory_caveat": "Satellite vegetation index changes do not identify invasive plant species.",
            "rois": [],
        }
    return payload


@climate_router.get("/pathways/corridors")
def get_spread_pathways(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return Module 10 OSM Spread Pathway corridors & occurrence proximity breakdown."""
    data_dir = _resolve_phase5_data_dir()
    corridors_geo = _load_json(data_dir / "processed" / "geospatial" / "nepal_corridors.geojson")
    dist_npz_path = data_dir / "processed" / "climate" / "nepal_corridor_distances_aligned.npz"
    admin_npz_path = data_dir / "processed" / "climate" / "nepal_admin_grid_masks.npz"

    proximity_stats: list[dict[str, Any]] = []
    nepal_bg_road_median = None
    nepal_bg_river_median = None

    if dist_npz_path.exists() and admin_npz_path.exists():
        dists = np.load(dist_npz_path)
        adm = np.load(admin_npz_path)
        nm = adm["nepal_mask"].astype(bool)
        d_road = dists["dist_road_km"]
        d_river = dists["dist_river_km"]
        d_town = dists["dist_settlement_km"]
        nepal_bg_road_median = round(float(np.nanmedian(d_road[nm])), 2)
        nepal_bg_river_median = round(float(np.nanmedian(d_river[nm])), 2)

        species_list = db.query(Species).filter(Species.is_target_invasive.is_(True)).all()
        obs_all = (
            db.query(Observation)
            .filter(Observation.is_nepal.is_(True), Observation.verification_status.in_(list(VERIFIED_OBS_STATUSES)))
            .all()
        )
        for sp in species_list:
            sp_obs = [o for o in obs_all if o.species_id == sp.id]
            r_vals, rv_vals, tw_vals = [], [], []
            for ob in sp_obs:
                r = int(np.floor((GRID_LAT_MAX - float(ob.latitude)) / GRID_RES_DEG))
                c = int(np.floor((float(ob.longitude) - GRID_LON_MIN) / GRID_RES_DEG))
                if 0 <= r < d_road.shape[0] and 0 <= c < d_road.shape[1]:
                    r_vals.append(float(d_road[r, c]))
                    rv_vals.append(float(d_river[r, c]))
                    tw_vals.append(float(d_town[r, c]))
            if r_vals:
                r_arr = np.asarray(r_vals)
                rv_arr = np.asarray(rv_vals)
                proximity_stats.append(
                    {
                        "slug": sp.slug,
                        "common_name": sp.common_name,
                        "scientific_name": sp.scientific_name,
                        "nepal_verified_count": len(r_vals),
                        "within_5km_of_major_road_pct": round(float(np.mean(r_arr <= 5.0) * 100.0), 1),
                        "median_road_distance_km": round(float(np.median(r_arr)), 2),
                        "within_5km_of_named_river_pct": round(float(np.mean(rv_arr <= 5.0) * 100.0), 1),
                        "median_river_distance_km": round(float(np.median(rv_arr)), 2),
                        "median_town_distance_km": round(float(np.median(tw_vals)), 2),
                    }
                )

    return {
        "disclaimer": (
            "Geographic proximity between plant observations and roads, rivers, or settlements highlights potential human/riparian "
            "monitoring corridors AND strong observer accessibility bias—it does NOT prove dispersal pathways."
        ),
        "nepal_grid_background_median_road_km": nepal_bg_road_median,
        "nepal_grid_background_median_river_km": nepal_bg_river_median,
        "species_corridor_proximity": proximity_stats,
        "corridors_geojson": corridors_geo,
    }
