"""Spatial monitoring service: Nepal province/district lookup, protected-area distances, and map feeds."""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
import json
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session, joinedload

from app.models.ai_models import IdentificationResult, UploadedImage
from app.models.citizen import CitizenReport, VerificationRecord
from app.models.observation import Observation
from app.models.species import Species
from app.services.data_cleaning import ROOT_DIR, get_data_dir, is_within_nepal_bbox
from app.services.geospatial_utils import (
    distance_to_geometry_km,
    geometry_bbox,
    point_in_geometry,
)

DEFAULT_GEO_DIR = ROOT_DIR / "data" / "processed" / "geospatial"


def _resolve_geo_file(filename: str) -> Path | None:
    cand = get_data_dir() / "processed" / "geospatial" / filename
    if cand.exists():
        return cand
    fallback = DEFAULT_GEO_DIR / filename
    if fallback.exists():
        return fallback
    return None


@lru_cache(maxsize=4)
def _load_geojson_with_bboxes(filename: str) -> dict[str, Any]:
    path = _resolve_geo_file(filename)
    if not path:
        return {"type": "FeatureCollection", "features": [], "_bboxes": []}
    fc = json.loads(path.read_text(encoding="utf-8"))
    bboxes = [geometry_bbox(f["geometry"]) for f in fc.get("features", [])]
    fc["_bboxes"] = bboxes
    return fc


def get_boundary_geojson(level: str) -> dict[str, Any]:
    """Return clean GeoJSON FeatureCollection for adm0, adm1, adm2, or protected_areas."""
    file_map = {
        "adm0": "nepal_adm0.geojson",
        "adm1": "nepal_adm1.geojson",
        "adm2": "nepal_adm2.geojson",
        "protected_areas": "nepal_protected_areas.geojson",
    }
    fname = file_map.get(level)
    if not fname:
        return {"type": "FeatureCollection", "features": []}
    fc = _load_geojson_with_bboxes(fname)
    return {"type": "FeatureCollection", "features": fc.get("features", [])}


def find_nepal_admin(lat: float, lon: float) -> dict[str, str | None]:
    """Spatially resolve Nepal province (ADM1) and district (ADM2) for a WGS84 coordinate."""
    province_name: str | None = None
    district_name: str | None = None

    adm1 = _load_geojson_with_bboxes("nepal_adm1.geojson")
    for feat, (minx, miny, maxx, maxy) in zip(adm1.get("features", []), adm1.get("_bboxes", [])):
        if minx <= lon <= maxx and miny <= lat <= maxy:
            if point_in_geometry(lon, lat, feat.get("geometry")):
                province_name = feat["properties"].get("province_name")
                break

    adm2 = _load_geojson_with_bboxes("nepal_adm2.geojson")
    for feat, (minx, miny, maxx, maxy) in zip(adm2.get("features", []), adm2.get("_bboxes", [])):
        if minx <= lon <= maxx and miny <= lat <= maxy:
            if point_in_geometry(lon, lat, feat.get("geometry")):
                district_name = feat["properties"].get("district_name")
                break

    return {"province": province_name, "district": district_name}


def nearest_protected_area(lat: float, lon: float) -> dict[str, Any] | None:
    """Compute distance in km to nearest Nepal protected area polygon boundary."""
    pa_fc = _load_geojson_with_bboxes("nepal_protected_areas.geojson")
    features = pa_fc.get("features", [])
    if not features:
        return None

    best_info: dict[str, Any] | None = None
    best_dist = float("inf")

    for feat, (minx, miny, maxx, maxy) in zip(features, pa_fc.get("_bboxes", [])):
        props = feat.get("properties", {})
        geom = feat.get("geometry")
        if not geom:
            continue

        # Fast lower-bound skip if already inside or farther than best_dist * ~1 deg
        if minx <= lon <= maxx and miny <= lat <= maxy:
            dist_km = distance_to_geometry_km(lon, lat, geom)
        else:
            # Coarse bounding-box distance filter (~111 km/deg)
            dx = max(minx - lon, 0.0, lon - maxx) * 111.0
            dy = max(miny - lat, 0.0, lat - maxy) * 111.0
            if (dx * dx + dy * dy) ** 0.5 > best_dist:
                continue
            dist_km = distance_to_geometry_km(lon, lat, geom)

        if dist_km < best_dist:
            best_dist = dist_km
            best_info = {
                "name": props.get("name"),
                "category": props.get("category"),
                "distance_km": round(dist_km, 2),
                "inside_protected_area": dist_km == 0.0,
            }
            if dist_km == 0.0:
                break

    return best_info


@lru_cache(maxsize=1)
def _load_external_media_index() -> dict[tuple[str, str], dict[str, str | None]]:
    """Index source URLs and CC-permitted photo URLs from Phase 2 raw GBIF/iNaturalist JSONs."""
    index: dict[tuple[str, str], dict[str, str | None]] = {}
    raw_root = ROOT_DIR / "data" / "raw"

    inat_dir = raw_root / "inaturalist"
    if inat_dir.exists():
        for fp in inat_dir.glob("*_raw.json"):
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
                for item in data.get("nepal_results", []) + data.get("broader_results", []):
                    oid = str(item.get("id") or "")
                    if not oid:
                        continue
                    photos = item.get("photos") or []
                    photo_url = None
                    if photos:
                        lic = (photos[0].get("license_code") or "").lower()
                        if lic:  # Only include photo URL if CC/open license code is explicitly present
                            photo_url = str(photos[0].get("url") or "").replace("/square.", "/medium.")
                    index[("inaturalist", oid)] = {
                        "source_url": item.get("uri") or f"https://www.inaturalist.org/observations/{oid}",
                        "photo_url": photo_url,
                    }
            except Exception:
                continue

    gbif_dir = raw_root / "gbif"
    if gbif_dir.exists():
        for fp in gbif_dir.glob("*_raw.json"):
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
                for item in data.get("nepal_results", []) + data.get("broader_results", []):
                    key = str(item.get("key") or "")
                    if not key:
                        continue
                    media = item.get("media") or []
                    photo_url = None
                    if media and media[0].get("identifier") and media[0].get("license"):
                        photo_url = str(media[0].get("identifier"))
                    index[("gbif", key)] = {
                        "source_url": f"https://www.gbif.org/occurrence/{key}",
                        "photo_url": photo_url,
                    }
            except Exception:
                continue

    return index


def _mask_location_label(raw_label: str | None, district: str | None, province: str | None) -> str:
    """Protect sensitive personal details by preferring administrative division over street text."""
    parts = [p for p in [district, province] if p]
    if parts:
        return ", ".join(parts) + ", Nepal"
    return raw_label or "Nepal"


def get_map_observations(
    db: Session,
    *,
    species_id: int | None = None,
    province: str | None = None,
    district: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    verification_category: str | None = None,
    source_type: str | None = None,
    include_non_nepal: bool = False,
) -> dict[str, Any]:
    """Assemble filtered Nepal map markers across 3 distinct verification categories."""
    media_idx = _load_external_media_index()
    species_map = {sp.id: sp for sp in db.query(Species).all()}
    features: list[dict[str, Any]] = []

    dt_from = datetime.fromisoformat(date_from).date() if date_from else None
    dt_to = datetime.fromisoformat(date_to).date() if date_to else None

    def _passes_filters(
        *,
        sp_id: int | None,
        prov: str | None,
        dist: str | None,
        obs_dt: datetime | None,
        ver_cat: str,
        src: str,
    ) -> bool:
        if species_id is not None and sp_id != species_id:
            return False
        if province and (prov or "").lower() != province.lower():
            return False
        if district and (dist or "").lower() != district.lower():
            return False
        if verification_category and ver_cat != verification_category:
            return False
        if source_type and src != source_type:
            return False
        if dt_from or dt_to:
            if obs_dt is None:
                return False
            d = obs_dt.date()
            if dt_from and d < dt_from:
                return False
            if dt_to and d > dt_to:
                return False
        return True

    # 1. Stored Observations (Verified & Unverified Citizen/Needs-ID)
    obs_query = db.query(Observation).options(joinedload(Observation.species))
    if not include_non_nepal:
        obs_query = obs_query.filter(Observation.is_nepal.is_(True))

    for obs in obs_query.order_by(Observation.id.desc()).all():
        ver_cat = "unverified_report" if obs.is_unverified_citizen else "verified"
        admin = find_nepal_admin(obs.latitude, obs.longitude) if obs.is_nepal else {"province": None, "district": None}
        prov = admin["province"]
        dist = admin["district"]

        if not _passes_filters(
            sp_id=obs.species_id,
            prov=prov,
            dist=dist,
            obs_dt=obs.observed_at,
            ver_cat=ver_cat,
            src=obs.source_type,
        ):
            continue

        ext_meta = media_idx.get((obs.source_type, str(obs.external_record_id or "")), {})
        pa_info = nearest_protected_area(obs.latitude, obs.longitude) if obs.is_nepal else None

        features.append(
            {
                "marker_id": f"obs-{obs.id}",
                "record_id": obs.id,
                "record_type": "observation",
                "verification_category": ver_cat,
                "verification_status": obs.verification_status,
                "species_id": obs.species_id,
                "common_name": obs.species.common_name,
                "scientific_name": obs.species.scientific_name,
                "latitude": round(obs.latitude, 5),
                "longitude": round(obs.longitude, 5),
                "province": prov,
                "district": dist,
                "location_label": _mask_location_label(obs.province_or_district, dist, prov),
                "observed_at": obs.observed_at.isoformat() if obs.observed_at else None,
                "source": obs.source_type,
                "dataset_name": obs.dataset_name,
                "license": obs.license,
                "photo_url": ext_meta.get("photo_url"),
                "source_url": ext_meta.get("source_url"),
                "notes": obs.notes,
                "nearest_protected_area": pa_info,
            }
        )

    # 2. Unapproved Citizen Reports not yet promoted to Observations
    for rep in (
        db.query(CitizenReport)
        .filter(CitizenReport.observation_id.is_(None), CitizenReport.verification_status != "rejected")
        .order_by(CitizenReport.id.desc())
        .all()
    ):
        admin = find_nepal_admin(rep.latitude, rep.longitude) if is_within_nepal_bbox(rep.latitude, rep.longitude) else {"province": rep.province_name, "district": rep.district_name}
        prov = rep.province_name or admin["province"]
        dist = rep.district_name or admin["district"]

        if not _passes_filters(
            sp_id=rep.reported_species_id,
            prov=prov,
            dist=dist,
            obs_dt=rep.observed_at,
            ver_cat="unverified_report",
            src="citizen_report",
        ):
            continue

        sp = species_map.get(rep.reported_species_id) if rep.reported_species_id else None
        pa_info = nearest_protected_area(rep.latitude, rep.longitude) if is_within_nepal_bbox(rep.latitude, rep.longitude) else None

        features.append(
            {
                "marker_id": f"rep-{rep.id}",
                "record_id": rep.report_ref or f"REP-{rep.id}",
                "record_type": "citizen_report",
                "verification_category": "unverified_report",
                "verification_status": rep.verification_status,
                "species_id": rep.reported_species_id,
                "common_name": sp.common_name if sp else (rep.reported_species_name or "Unknown plant"),
                "scientific_name": sp.scientific_name if sp else (rep.reported_species_name or "Unknown / Unidentified"),
                "latitude": round(rep.latitude, 4),  # Truncated to ~11m for reporter privacy
                "longitude": round(rep.longitude, 4),
                "province": prov,
                "district": dist,
                "location_label": _mask_location_label(None, dist, prov),
                "observed_at": rep.observed_at.isoformat() if rep.observed_at else rep.created_at.isoformat(),
                "source": "citizen_report",
                "dataset_name": "IAS Sentinel Citizen Field Report",
                "license": "Citizen submission (pending verification)",
                "photo_url": f"/api/reports/{rep.id}/photo" if (rep.photo_path and rep.allow_photo_public) else None,
                "source_url": None,
                "notes": rep.field_notes,
                "nearest_protected_area": pa_info,
            }
        )

    # 3. Unconfirmed AI-generated Identification Suggestions with coordinates
    verified_id_notes = {
        row[0]
        for row in db.query(VerificationRecord.evidence_notes)
        .filter(VerificationRecord.evidence_notes.isnot(None))
        .all()
    }
    for id_res, up_img in (
        db.query(IdentificationResult, UploadedImage)
        .join(UploadedImage, IdentificationResult.uploaded_image_id == UploadedImage.id)
        .filter(
            UploadedImage.captured_latitude.isnot(None),
            UploadedImage.captured_longitude.isnot(None),
        )
        .order_by(IdentificationResult.id.desc())
        .all()
    ):
        is_human_verified = any(f"identification_id:{id_res.id}" in n for n in verified_id_notes)
        if is_human_verified:
            continue

        lat = float(up_img.captured_latitude)
        lon = float(up_img.captured_longitude)
        if not include_non_nepal and not is_within_nepal_bbox(lat, lon):
            continue
        admin = find_nepal_admin(lat, lon)
        prov = admin["province"]
        dist = admin["district"]

        if not _passes_filters(
            sp_id=id_res.matched_species_id,
            prov=prov,
            dist=dist,
            obs_dt=id_res.created_at,
            ver_cat="ai_suggestion",
            src="ai_identification",
        ):
            continue

        sp = species_map.get(id_res.matched_species_id) if id_res.matched_species_id else None
        pa_info = nearest_protected_area(lat, lon)

        features.append(
            {
                "marker_id": f"ai-{id_res.id}",
                "record_id": f"AI-{id_res.id}",
                "record_type": "ai_suggestion",
                "verification_category": "ai_suggestion",
                "verification_status": f"ai_unconfirmed ({id_res.screening_outcome})",
                "species_id": id_res.matched_species_id,
                "common_name": sp.common_name if sp else (id_res.general_common_name or "AI Suggestion"),
                "scientific_name": sp.scientific_name if sp else (id_res.general_scientific_name or "Unknown"),
                "latitude": round(lat, 4),
                "longitude": round(lon, 4),
                "province": prov,
                "district": dist,
                "location_label": _mask_location_label(None, dist, prov),
                "observed_at": id_res.created_at.isoformat(),
                "source": "ai_identification",
                "dataset_name": "Two-Level AI Plant Screening (Unconfirmed)",
                "license": "Uploaded identification image",
                "photo_url": f"/api/identifications/{id_res.id}/image",
                "source_url": None,
                "notes": id_res.uncertainty_notes,
                "nearest_protected_area": pa_info,
            }
        )

    counts = {
        "total": len(features),
        "verified": sum(1 for f in features if f["verification_category"] == "verified"),
        "unverified_report": sum(1 for f in features if f["verification_category"] == "unverified_report"),
        "ai_suggestion": sum(1 for f in features if f["verification_category"] == "ai_suggestion"),
    }
    return {"items": features, "counts": counts}


def get_district_coverage(db: Session) -> dict[str, Any]:
    """Compute per-district observation coverage across all 75 ADM2 Nepal districts."""
    adm2 = _load_geojson_with_bboxes("nepal_adm2.geojson")
    all_districts = sorted({f["properties"]["district_name"] for f in adm2.get("features", [])})

    map_data = get_map_observations(db, include_non_nepal=False)
    district_stats: dict[str, dict[str, Any]] = {
        d: {
            "district": d,
            "total": 0,
            "verified": 0,
            "unverified_report": 0,
            "ai_suggestion": 0,
            "species_present": set(),
            "coverage_status": "insufficient_data",
        }
        for d in all_districts
    }

    for item in map_data["items"]:
        d = item.get("district")
        if not d or d not in district_stats:
            continue
        st = district_stats[d]
        st["total"] += 1
        st[item["verification_category"]] += 1
        if item.get("scientific_name"):
            st["species_present"].add(item["scientific_name"])

    rows = []
    covered = 0
    insufficient = 0
    for d in all_districts:
        st = district_stats[d]
        if st["total"] >= 3:
            st["coverage_status"] = "monitored"
            covered += 1
        elif st["total"] > 0:
            st["coverage_status"] = "sparse_observations"
            covered += 1
            insufficient += 1
        else:
            st["coverage_status"] = "no_observations_recorded"
            insufficient += 1
        rows.append(
            {
                "district": st["district"],
                "total": st["total"],
                "verified": st["verified"],
                "unverified_report": st["unverified_report"],
                "ai_suggestion": st["ai_suggestion"],
                "species_count": len(st["species_present"]),
                "species_list": sorted(st["species_present"]),
                "coverage_status": st["coverage_status"],
            }
        )

    return {
        "total_districts_in_layer": len(all_districts),
        "districts_with_observations": covered,
        "districts_with_zero_observations": sum(1 for r in rows if r["total"] == 0),
        "districts_needing_survey": insufficient,
        "districts": rows,
        "survey_gap_disclaimer": (
            "Missing or zero observations in a district do NOT necessarily mean invasive species are absent; "
            "they often reflect survey effort, accessibility, and citizen reporting gaps."
        ),
    }


def get_protected_areas_monitoring(db: Session) -> dict[str, Any]:
    """Compute proximity counts for every Nepal protected area boundary."""
    pa_fc = _load_geojson_with_bboxes("nepal_protected_areas.geojson")
    map_data = get_map_observations(db, include_non_nepal=False)
    items = map_data["items"]

    summaries = []
    for feat in pa_fc.get("features", []):
        props = feat.get("properties", {})
        geom = feat.get("geometry")
        name = props.get("name")
        if not geom or not name:
            continue

        inside_cnt = 0
        within_5km = 0
        within_15km = 0
        verified_nearby = 0
        unverified_nearby = 0
        species_nearby: set[str] = set()
        nearest_km: float | None = None

        for obs in items:
            d_km = distance_to_geometry_km(obs["longitude"], obs["latitude"], geom)
            if nearest_km is None or d_km < nearest_km:
                nearest_km = d_km
            if d_km == 0.0:
                inside_cnt += 1
            if d_km <= 5.0:
                within_5km += 1
            if d_km <= 15.0:
                within_15km += 1
                species_nearby.add(obs["scientific_name"])
                if obs["verification_category"] == "verified":
                    verified_nearby += 1
                else:
                    unverified_nearby += 1

        summaries.append(
            {
                "name": name,
                "category": props.get("category"),
                "iucn_level": props.get("iucn_level"),
                "inside_boundary_count": inside_cnt,
                "within_5km_count": within_5km,
                "within_15km_count": within_15km,
                "verified_within_15km": verified_nearby,
                "unverified_or_ai_within_15km": unverified_nearby,
                "nearest_observation_km": round(nearest_km, 2) if nearest_km is not None else None,
                "species_within_15km": sorted(species_nearby),
            }
        )

    summaries.sort(key=lambda x: (x["inside_boundary_count"], x["within_15km_count"]), reverse=True)
    return {
        "total_protected_areas": len(summaries),
        "protected_areas": summaries,
        "scientific_disclaimer": (
            "Observations inside or near a protected-area boundary indicate spatial proximity requiring "
            "field monitoring and do NOT prove ecological damage, spread rate, or ecosystem degradation."
        ),
    }


def get_map_statistics(db: Session) -> dict[str, Any]:
    """Compute comprehensive monitoring dashboard statistics from real Nepal observations."""
    map_data = get_map_observations(db, include_non_nepal=False)
    items = map_data["items"]
    district_cov = get_district_coverage(db)
    pa_mon = get_protected_areas_monitoring(db)

    # Species distribution
    sp_counts: dict[str, dict[str, int]] = {}
    prov_counts: dict[str, int] = {}
    trend_by_year: dict[str, dict[str, int]] = {}

    for item in items:
        sci = item["scientific_name"]
        if sci not in sp_counts:
            sp_counts[sci] = {"verified": 0, "unverified_report": 0, "ai_suggestion": 0, "total": 0}
        sp_counts[sci][item["verification_category"]] += 1
        sp_counts[sci]["total"] += 1

        prov = item.get("province") or "Unassigned"
        prov_counts[prov] = prov_counts.get(prov, 0) + 1

        obs_at = item.get("observed_at")
        if obs_at:
            yr = str(obs_at)[:4]
            if yr.isdigit():
                if yr not in trend_by_year:
                    trend_by_year[yr] = {"year": int(yr), "verified": 0, "unverified_or_ai": 0, "total": 0}
                trend_by_year[yr]["total"] += 1
                if item["verification_category"] == "verified":
                    trend_by_year[yr]["verified"] += 1
                else:
                    trend_by_year[yr]["unverified_or_ai"] += 1

    trends_sorted = [trend_by_year[k] for k in sorted(trend_by_year.keys())]
    under_observed = [
        d["district"] for d in district_cov["districts"] if d["total"] == 0
    ]

    return {
        "counts": map_data["counts"],
        "species_distribution": [
            {"scientific_name": k, **v} for k, v in sp_counts.items()
        ],
        "province_distribution": [
            {"province": k, "count": v} for k, v in sorted(prov_counts.items(), key=lambda kv: -kv[1])
        ],
        "district_summary": {
            "total_districts": district_cov["total_districts_in_layer"],
            "districts_with_observations": district_cov["districts_with_observations"],
            "districts_with_zero_observations": district_cov["districts_with_zero_observations"],
            "sample_zero_observation_districts": under_observed[:20],
        },
        "protected_area_proximity": {
            "areas_with_inside_records": sum(1 for a in pa_mon["protected_areas"] if a["inside_boundary_count"] > 0),
            "areas_with_records_within_15km": sum(1 for a in pa_mon["protected_areas"] if a["within_15km_count"] > 0),
            "top_proximate_areas": pa_mon["protected_areas"][:6],
        },
        "reporting_trends": trends_sorted,
        "survey_gap_disclaimer": district_cov["survey_gap_disclaimer"],
        "protected_area_disclaimer": pa_mon["scientific_disclaimer"],
    }
