"""Phase 5 Investigation Priority Engine (Module 7) and Early Warning System (Module 8).

All priorities and alerts are derived deterministically from real database observations,
verified/unverified citizen reports, aligned SDM suitability surfaces, protected area
boundaries, and dataset audit metadata. Nothing is fabricated, and suitability is never
misrepresented as confirmed invasion probability.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.models.citizen import CitizenReport
from app.models.observation import Observation
from app.models.species import Species
from app.services.data_cleaning import get_data_dir
from app.services.geospatial_utils import distance_to_geometry_km, geometry_bbox, haversine_km
from app.services.sdm_suitability_engine import SDM_DISCLAIMER, VERIFIED_OBS_STATUSES
from app.services.spatial_monitoring import get_boundary_geojson


def _load_sdm_artifacts(data_dir: Path) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    sdm_dir = data_dir / "processed" / "sdm"
    eval_path = sdm_dir / "sdm_evaluation_report.json"
    if not eval_path.exists():
        return {}, {}
    with eval_path.open("r", encoding="utf-8") as f:
        eval_report = json.load(f)

    district_by_slug: dict[str, dict[str, Any]] = {}
    for sp_ev in eval_report.get("species_models", []):
        slug = sp_ev["slug"]
        dp = sdm_dir / f"{slug}_district_summaries.json"
        if dp.exists():
            with dp.open("r", encoding="utf-8") as df:
                district_by_slug[slug] = json.load(df)
    return eval_report, district_by_slug


def _protected_area_links(data_dir: Path) -> list[dict[str, Any]]:
    pa_geo = get_boundary_geojson("protected_areas")
    links: list[dict[str, Any]] = []
    for feat in pa_geo.get("features", []):
        props = feat.get("properties", {})
        geom = feat.get("geometry")
        if not geom:
            continue
        min_lon, min_lat, max_lon, max_lat = geometry_bbox(geom)
        links.append(
            {
                "name": props.get("name") or props.get("NAME") or "Protected Area",
                "designation": props.get("designation") or props.get("protect_class") or "Protected Area",
                "geometry": geom,
                "centroid_lat": (min_lat + max_lat) / 2.0,
                "centroid_lon": (min_lon + max_lon) / 2.0,
            }
        )
    return links


def compute_investigation_priorities(
    db: Session,
    *,
    scenario_key: str = "ssp370__2041-2070",
    species_slug: str | None = None,
    limit: int = 75,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Compute transparent, explainable multi-criteria Field Investigation Priorities by Nepal district."""
    base = data_dir or get_data_dir()
    eval_report, district_by_slug = _load_sdm_artifacts(base)
    if not eval_report:
        return {
            "status": "insufficient_data",
            "disclaimer": SDM_DISCLAIMER,
            "scenario_key": scenario_key,
            "priorities": [],
            "insufficient_districts": [],
        }

    # Resolve valid scenario_key fallback if requested isn't present
    all_species_models = eval_report.get("species_models", [])
    target_models = [m for m in all_species_models if not species_slug or m["slug"] == species_slug]
    available_scenarios = list(all_species_models[0].get("scenario_stats", {}).keys()) if all_species_models else []
    eff_scenario = scenario_key if scenario_key in available_scenarios else (available_scenarios[0] if available_scenarios else "baseline")

    # Gather real DB verified observations & citizen reports aggregated by district name
    verified_by_district: dict[str, int] = {}
    species_verified_by_district: dict[str, set[str]] = {}
    obs_rows = (
        db.query(Observation, Species)
        .join(Species, Observation.species_id == Species.id)
        .filter(Observation.is_nepal.is_(True), Observation.verification_status.in_(list(VERIFIED_OBS_STATUSES)))
        .all()
    )
    pa_links = _protected_area_links(base)
    obs_points_by_species: dict[str, list[tuple[float, float]]] = {}
    for ob, sp in obs_rows:
        obs_points_by_species.setdefault(sp.slug, []).append((float(ob.latitude), float(ob.longitude)))
        if ob.province_or_district:
            d_key = ob.province_or_district.strip().lower()
            verified_by_district[d_key] = verified_by_district.get(d_key, 0) + 1
            species_verified_by_district.setdefault(d_key, set()).add(sp.common_name)

    pending_reports_by_district: dict[str, int] = {}
    rep_rows = db.query(CitizenReport).all()
    for rep in rep_rows:
        if rep.district_name and rep.is_unverified:
            dk = rep.district_name.strip().lower()
            pending_reports_by_district[dk] = pending_reports_by_district.get(dk, 0) + 1

    # Aggregate district metrics across selected target species
    district_rows_by_name: dict[str, list[dict[str, Any]]] = {}
    for m in target_models:
        sp_d_map = district_by_slug.get(m["slug"], {})
        rows = sp_d_map.get(eff_scenario) or sp_d_map.get("baseline") or []
        for r in rows:
            dname = r["district"]
            district_rows_by_name.setdefault(dname, []).append({"species": m["common_name"], "slug": m["slug"], "sci": m["scientific_name"], **r})

    ranked: list[dict[str, Any]] = []
    insufficient_list: list[dict[str, Any]] = []

    for dname, sp_entries in district_rows_by_name.items():
        suff_entries = [e for e in sp_entries if e.get("data_sufficient")]
        if not suff_entries:
            insufficient_list.append(
                {
                    "district": dname,
                    "province": sp_entries[0]["province"],
                    "reason": "Insufficient environmental grid cell coverage for reliable priority ranking.",
                }
            )
            continue

        dk = dname.strip().lower()
        c_lat = float(suff_entries[0]["centroid_lat"])
        c_lon = float(suff_entries[0]["centroid_lon"])

        # Spatial observation counts near district centroid (since DB obs locality may not always repeat exact ADM2 string)
        nearby_verified = verified_by_district.get(dk, 0)
        if nearby_verified == 0:
            for pts in obs_points_by_species.values():
                for ola, olo in pts:
                    if haversine_km(c_lat, c_lon, ola, olo) <= 22.0:
                        nearby_verified += 1
        unverified_cnt = pending_reports_by_district.get(dk, 0)

        # Nearest Protected Area to district centroid
        nearest_pa_name = None
        nearest_pa_km = 999.0
        for pa in pa_links:
            d_pa = distance_to_geometry_km(c_lon, c_lat, pa["geometry"])
            if d_pa < nearest_pa_km:
                nearest_pa_km = d_pa
                nearest_pa_name = pa["name"]

        # Multi-criteria components (all explicitly transparent and bounded [0, 1])
        best_suit = max(float(e.get("future_suitability_mean") or e.get("current_suitability_mean") or 0.0) for e in suff_entries)
        best_delta = max(float(e.get("mean_change") or 0.0) for e in suff_entries)
        max_newly_pct = max(float(e.get("pct_potentially_newly_suitable") or 0.0) for e in suff_entries)
        mean_unc = float(np.mean([float(e.get("uncertainty_score") or 0.5) for e in suff_entries]))

        c_suit = float(np.clip(best_suit, 0.0, 1.0))
        c_change = float(np.clip((max(0.0, best_delta) / 0.15) * 0.6 + (max_newly_pct / 40.0) * 0.4, 0.0, 1.0))
        c_pa = float(np.clip(1.0 - (nearest_pa_km / 35.0), 0.0, 1.0))
        c_reports = float(np.clip(unverified_cnt / 3.0, 0.0, 1.0))
        # Monitoring gap: high suitability yet zero/sparse verified records
        c_gap = float(np.clip(c_suit * (1.0 / (1.0 + 0.35 * nearby_verified)), 0.0, 1.0))
        # Verified presence pressure (modest signal where already confirmed)
        c_verified = float(np.clip(nearby_verified / 12.0, 0.0, 1.0))

        # Weighted Priority Score (0-100); explicitly deduct confidence clarity note for high uncertainty
        score_raw = (
            30.0 * c_suit
            + 24.0 * c_change
            + 18.0 * c_pa
            + 14.0 * c_gap
            + 8.0 * c_reports
            + 6.0 * c_verified
        )
        priority_score = round(float(np.clip(score_raw, 0.0, 100.0)), 1)

        if priority_score >= 65.0:
            tier = "critical_attention"
        elif priority_score >= 50.0:
            tier = "high_priority"
        elif priority_score >= 35.0:
            tier = "moderate_monitoring"
        else:
            tier = "routine_surveillance"

        lead_sp = max(suff_entries, key=lambda e: float(e.get("future_suitability_mean") or e.get("current_suitability_mean") or 0.0))
        reasons: list[str] = [
            f"Lead modelled species: {lead_sp['species']} (mean suitability {lead_sp.get('future_suitability_mean') or lead_sp.get('current_suitability_mean'):.2f}, category: {lead_sp.get('future_category') or lead_sp.get('current_category')})"
        ]
        if best_delta >= 0.03 or max_newly_pct >= 5.0:
            reasons.append(f"+{best_delta:.2f} suitability shift ({max_newly_pct:.1f}% area newly crossing suitability threshold)")
        if nearest_pa_km <= 15.0 and nearest_pa_name:
            reasons.append(f"Touches or lies within {nearest_pa_km:.1f} km of {nearest_pa_name}")
        if nearby_verified == 0 and c_suit >= 0.45:
            reasons.append("Zero nearby verified observations despite moderate/high modelled suitability (surveillance gap)")
        elif nearby_verified > 0:
            reasons.append(f"{nearby_verified} verified occurrences recorded in district/22 km buffer")
        if unverified_cnt > 0:
            reasons.append(f"{unverified_cnt} unverified citizen report(s) pending expert review")

        needs_list: list[str] = []
        if unverified_cnt > 0:
            needs_list.append(f"Expert verification for {unverified_cnt} pending citizen report(s)")
        if nearby_verified == 0:
            needs_list.append("Baseline botanical presence/absence transect along road and riparian edges")
        else:
            needs_list.append("Longitudinal seasonal monitoring across adjacent habitat fragments")
        if mean_unc >= 0.40:
            needs_list.append("Higher-resolution local microclimate and land-cover validation")

        ranked.append(
            {
                "district": dname,
                "province": suff_entries[0]["province"],
                "centroid_lat": c_lat,
                "centroid_lon": c_lon,
                "priority_score": priority_score,
                "priority_tier": tier,
                "lead_species": lead_sp["species"],
                "lead_species_scientific": lead_sp["sci"],
                "current_suitability_mean": lead_sp.get("current_suitability_mean"),
                "future_suitability_mean": lead_sp.get("future_suitability_mean"),
                "mean_suitability_change": round(best_delta, 4),
                "pct_potentially_newly_suitable": round(max_newly_pct, 1),
                "verified_records_nearby": nearby_verified,
                "unverified_reports_pending": unverified_cnt,
                "nearest_protected_area": nearest_pa_name,
                "nearest_pa_distance_km": round(nearest_pa_km, 1) if nearest_pa_name else None,
                "uncertainty_score": round(mean_unc, 3),
                "uncertainty_level": "high" if mean_unc >= 0.55 else ("moderate" if mean_unc >= 0.30 else "low"),
                "criteria_breakdown": {
                    "experimental_suitability": round(c_suit * 30.0, 1),
                    "future_suitability_increase": round(c_change * 24.0, 1),
                    "protected_area_proximity": round(c_pa * 18.0, 1),
                    "surveillance_coverage_gap": round(c_gap * 14.0, 1),
                    "pending_citizen_reports": round(c_reports * 8.0, 1),
                    "verified_occurrence_presence": round(c_verified * 6.0, 1),
                },
                "explanation": "; ".join(reasons) + ".",
                "additional_info_required": "; ".join(needs_list) + ".",
            }
        )

    ranked.sort(key=lambda r: r["priority_score"], reverse=True)
    for idx, item in enumerate(ranked, start=1):
        item["rank"] = idx

    return {
        "disclaimer": SDM_DISCLAIMER,
        "terminology_note": "Priority Index ranks field surveillance attention using suitability, change, protected areas, and gaps—it is NOT an invasion probability.",
        "scenario_key": eff_scenario,
        "species_filter": species_slug,
        "criteria_weights": {
            "experimental_suitability": 30,
            "future_suitability_increase": 24,
            "protected_area_proximity": 18,
            "surveillance_coverage_gap": 14,
            "pending_citizen_reports": 8,
            "verified_occurrence_presence": 6,
        },
        "total_ranked_districts": len(ranked),
        "insufficient_data_districts": insufficient_list,
        "priorities": ranked[:limit],
    }


def generate_evidence_based_alerts(
    db: Session,
    *,
    scenario_key: str = "ssp370__2041-2070",
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Generate auditable monitoring alerts across all 6 Phase 5 alert categories."""
    base = data_dir or get_data_dir()
    eval_report, district_by_slug = _load_sdm_artifacts(base)
    pa_links = _protected_area_links(base)
    alerts: list[dict[str, Any]] = []

    all_species_models = eval_report.get("species_models", []) if eval_report else []
    avail_scenarios = list(all_species_models[0].get("scenario_stats", {}).keys()) if all_species_models else []
    eff_scenario = scenario_key if scenario_key in avail_scenarios else (avail_scenarios[0] if avail_scenarios else "baseline")

    # 1. Newly verified invasive occurrence near Protected Area
    obs_pa_candidates = (
        db.query(Observation, Species)
        .join(Species, Observation.species_id == Species.id)
        .filter(Observation.is_nepal.is_(True), Observation.verification_status.in_(list(VERIFIED_OBS_STATUSES)))
        .order_by(Observation.observed_at.desc().nullslast(), Observation.id.desc())
        .all()
    )
    pa_verified_hits: dict[str, int] = {}
    verified_alert_count = 0
    for ob, sp in obs_pa_candidates:
        best_pa = None
        best_d = 999.0
        for pa in pa_links:
            d = distance_to_geometry_km(float(ob.longitude), float(ob.latitude), pa["geometry"])
            if d < best_d:
                best_d = d
                best_pa = pa["name"]
        if best_pa and best_d <= 10.0:
            pa_verified_hits[best_pa] = pa_verified_hits.get(best_pa, 0) + 1
            if verified_alert_count < 6:
                verified_alert_count += 1
                alerts.append(
                    {
                        "alert_id": f"AL-VER-{ob.id}",
                        "alert_type": "newly_verified_invasive_occurrence",
                        "severity": "high",
                        "title": f"Verified {sp.common_name} observation near {best_pa}",
                        "location": f"{ob.province_or_district or 'Nepal'} ({best_d:.1f} km to {best_pa})",
                        "province": ob.province_or_district,
                        "species": sp.scientific_name,
                        "date": str(ob.observed_at.date()) if ob.observed_at else "Historical verified record",
                        "evidence": f"Observation #{ob.id} ({ob.verification_status}) at {ob.latitude:.4f}, {ob.longitude:.4f}",
                        "reason": f"Confirmed GBIF/iNaturalist research-grade record lies inside or within 10 km of {best_pa}.",
                        "verification_status": "verified",
                        "recommended_action": "Conduct targeted quadrat transect check inside adjacent park buffer; proximity alone does not establish ecological damage.",
                        "uncertainty": "Low taxonomic uncertainty; spatial coordinate uncertainty depends on source observer GPS precision.",
                    }
                )

    # 2. New unverified citizen reports
    pending_reps = (
        db.query(CitizenReport, Species)
        .outerjoin(Species, CitizenReport.reported_species_id == Species.id)
        .filter(CitizenReport.is_unverified.is_(True))
        .order_by(CitizenReport.created_at.desc())
        .limit(8)
        .all()
    )
    for rep, sp in pending_reps:
        sp_label = sp.scientific_name if sp else (rep.reported_species_name or "Unknown / Unidentified Plant")
        alerts.append(
            {
                "alert_id": f"AL-CIT-{rep.id}",
                "alert_type": "new_unverified_citizen_report",
                "severity": "medium",
                "title": f"Unverified citizen report ({rep.report_ref or f'REP-{rep.id}'}): {sp_label}",
                "location": f"{rep.district_name or 'Nepal'}, {rep.province_name or ''}".strip(", "),
                "province": rep.province_name,
                "species": sp_label,
                "date": str(rep.observed_at.date()) if rep.observed_at else str(rep.created_at.date()),
                "evidence": f"CitizenReport #{rep.id} (status={rep.verification_status}) at {rep.latitude:.4f}, {rep.longitude:.4f}",
                "reason": "Public submission awaiting authorized expert taxonomic confirmation.",
                "verification_status": "unverified_citizen_report",
                "recommended_action": "Review uploaded photograph and locality in Citizen Reporting Expert Queue before counting as confirmed distribution.",
                "uncertainty": "High until verified: citizen identification is unconfirmed.",
            }
        )

    # 3 & 4. Increase in experimental suitability + Potentially newly suitable districts
    for m in all_species_models:
        d_rows = (district_by_slug.get(m["slug"], {}).get(eff_scenario)) or []
        suff = [r for r in d_rows if r.get("data_sufficient") and r.get("mean_change") is not None]
        # Top increases
        inc_rows = sorted(suff, key=lambda r: float(r["mean_change"]), reverse=True)
        for r in inc_rows[:2]:
            if float(r["mean_change"]) >= 0.04:
                alerts.append(
                    {
                        "alert_id": f"AL-INC-{m['slug']}-{r['district'].replace(' ', '_')}",
                        "alert_type": "increase_in_experimental_suitability",
                        "severity": "medium",
                        "title": f"Modelled suitability increase for {m['common_name']} in {r['district']}",
                        "location": f"{r['district']} District, {r['province']}",
                        "province": r["province"],
                        "species": m["scientific_name"],
                        "date": eff_scenario.replace("__", " / "),
                        "evidence": (
                            f"Mean suitability {r['current_suitability_mean']:.2f} -> {r['future_suitability_mean']:.2f} "
                            f"(+{r['mean_change']:.2f}); dT=+{r.get('projected_temp_change_c')} C"
                        ),
                        "reason": "CMIP6 warming shifts thermal conditions toward the empirical suitability niche of the target species.",
                        "verification_status": "model_projection_unconfirmed",
                        "recommended_action": "Prioritize baseline road-verge and disturbed-edge monitoring over future seasons.",
                        "uncertainty": f"Moderate-to-high scenario uncertainty (uncertainty={r['uncertainty_score']}, {r['uncertainty_level']}). Not a confirmed invasion forecast.",
                    }
                )
        # Potentially newly suitable districts
        newly_rows = sorted(
            [r for r in suff if float(r.get("pct_potentially_newly_suitable") or 0.0) >= 8.0],
            key=lambda r: float(r["pct_potentially_newly_suitable"]),
            reverse=True,
        )
        for r in newly_rows[:2]:
            alerts.append(
                {
                    "alert_id": f"AL-NEW-{m['slug']}-{r['district'].replace(' ', '_')}",
                    "alert_type": "potentially_newly_suitable_district",
                    "severity": "high" if float(r["pct_potentially_newly_suitable"]) >= 20.0 else "medium",
                    "title": f"Potentially newly suitable district for {m['common_name']}: {r['district']}",
                    "location": f"{r['district']} District, {r['province']}",
                    "province": r["province"],
                    "species": m["scientific_name"],
                    "date": eff_scenario.replace("__", " / "),
                    "evidence": (
                        f"{r['pct_potentially_newly_suitable']:.1f}% of district crosses threshold ({m['suitability_threshold']:.2f}) "
                        f"under {eff_scenario.replace('__', ' ')}"
                    ),
                    "reason": "Potentially newly suitable area under the selected climate scenario compared against 1981-2010 baseline.",
                    "verification_status": "model_projection_unconfirmed",
                    "recommended_action": "Schedule pre-emptive early-detection survey along valley corridors; suitability shift does not prove colonization.",
                    "uncertainty": f"Uncertainty={r['uncertainty_score']} ({r['uncertainty_level']}); elevation/static dispersal limits are not simulated dynamically.",
                }
            )

    # 5. Important protected-area monitoring gap
    # Find protected areas with 0 verified hits inside 10 km despite proximity to mid-hill / lowland suitable corridors
    for pa in pa_links:
        if pa_verified_hits.get(pa["name"], 0) == 0 and pa["centroid_lat"] < 29.3:
            alerts.append(
                {
                    "alert_id": f"AL-GAP-{pa['name'].replace(' ', '_')[:24]}",
                    "alert_type": "protected_area_monitoring_gap",
                    "severity": "low",
                    "title": f"Protected-area verification gap: {pa['name']}",
                    "location": f"{pa['name']} ({pa['designation']})",
                    "province": "Nepal Protected Area Network",
                    "species": "All 3 target invasive species",
                    "date": datetime.now(timezone.utc).date().isoformat(),
                    "evidence": "0 verified GBIF/iNaturalist occurrences recorded inside or within 10 km of boundary polygon.",
                    "reason": "Absence of digitized records inside this protected area may reflect under-reporting rather than confirmed species absence.",
                    "verification_status": "monitoring_gap",
                    "recommended_action": "Establish baseline botanical presence/absence transect survey and park ranger citizen-reporting protocol.",
                    "uncertainty": "High reporting bias uncertainty: zero occurrences cannot be interpreted as confirmed absence.",
                }
            )
            if len([a for a in alerts if a["alert_type"] == "protected_area_monitoring_gap"]) >= 4:
                break

    # 6. Significant environmental data gap alerts
    align_path = base / "metadata" / "phase5_environmental_alignment.json"
    if align_path.exists():
        with align_path.open("r", encoding="utf-8") as f:
            align_doc = json.load(f)
        wc_stat = align_doc.get("worldcover_status", {})
        if wc_stat.get("status") != "available":
            alerts.append(
                {
                    "alert_id": "AL-DATAGAP-LANDCOVER",
                    "alert_type": "significant_environmental_data_gap",
                    "severity": "low",
                    "title": "ESA WorldCover 2021 raster unavailable in local stack",
                    "location": "Nepal-wide environmental raster stack",
                    "province": "National",
                    "species": "All modelled species",
                    "date": datetime.now(timezone.utc).date().isoformat(),
                    "evidence": wc_stat.get("reason") or "Land cover COG excluded from SDM covariates to avoid synthetic substitution.",
                    "reason": "Distinguishing forest edge from cropland or urban cover relies indirectly on elevation, slope, and OSM road distance.",
                    "verification_status": "data_limitation",
                    "recommended_action": "Obtain authenticated ESA WorldCover or national land-cover GeoTIFFs to refine habitat fragmentation modelling.",
                    "uncertainty": "Structural covariate omission uncertainty across intensively cultivated Terai/mid-hill mosaics.",
                }
            )

    for m in all_species_models:
        if m.get("validation_quality") == "weak" or m.get("spatially_thinned_presence_cells", 0) < 35:
            alerts.append(
                {
                    "alert_id": f"AL-DATAGAP-SAMPLE-{m['slug']}",
                    "alert_type": "significant_environmental_data_gap",
                    "severity": "medium",
                    "title": f"Sparse spatial sampling coverage for {m['common_name']}",
                    "location": "Nepal-wide occurrence coverage",
                    "province": "National",
                    "species": m["scientific_name"],
                    "date": datetime.now(timezone.utc).date().isoformat(),
                    "evidence": (
                        f"Only {m.get('spatially_thinned_presence_cells')} unique 0.025 deg cells; "
                        f"Spatial Block CV AUC={m['spatial_cv_metrics']['auc']}"
                    ),
                    "reason": "Clustered occurrence sampling outside central/western mid-hills limits model transferability.",
                    "verification_status": "data_limitation",
                    "recommended_action": "Collect georeferenced records in under-sampled Karnali, Sudurpashchim, and eastern hill districts.",
                    "uncertainty": "Elevated spatial extrapolation uncertainty in poorly sampled provinces.",
                }
            )

    counts_by_type: dict[str, int] = {}
    for a in alerts:
        counts_by_type[a["alert_type"]] = counts_by_type.get(a["alert_type"], 0) + 1

    return {
        "disclaimer": SDM_DISCLAIMER,
        "scenario_key": eff_scenario,
        "total_alerts": len(alerts),
        "counts_by_type": counts_by_type,
        "alerts": alerts,
    }
