"""Real public API ingestion for GBIF and iNaturalist plant occurrences."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.models.dataset_inventory import DataQualityReport, DatasetInventory
from app.models.observation import Observation
from app.models.species import Species
from app.services.data_cleaning import (
    NEPAL_LAT_MAX,
    NEPAL_LAT_MIN,
    NEPAL_LON_MAX,
    NEPAL_LON_MIN,
    ROOT_DIR,
    clean_occurrence_records,
    get_data_dir,
    normalize_species_name,
    save_cleaned_occurrence_files,
    to_rel_path,
)
from app.services.http_utils import create_http_client

GBIF_SEARCH_URL = "https://api.gbif.org/v1/occurrence/search"
INAT_SEARCH_URL = "https://api.inaturalist.org/v1/observations"


def _upsert_dataset_inventory(
    db: Session,
    *,
    code: str,
    name: str,
    domain: str,
    layer_type: str,
    source_name: str,
    source_url: str | None,
    license_summary: str,
    attribution: str | None,
    file_path: str | None,
    file_format: str | None,
    file_size_bytes: int | None,
    record_count: int,
    nepal_record_count: int,
    broader_record_count: int,
    status: str,
    notes: str | None,
) -> DatasetInventory:
    existing = db.query(DatasetInventory).filter(DatasetInventory.code == code).first()
    if existing:
        existing.name = name
        existing.domain = domain
        existing.layer_type = layer_type
        existing.source_name = source_name
        existing.source_url = source_url
        existing.license_summary = license_summary
        existing.attribution = attribution
        existing.file_path = file_path
        existing.file_format = file_format
        existing.file_size_bytes = file_size_bytes
        existing.record_count = record_count
        existing.nepal_record_count = nepal_record_count
        existing.broader_record_count = broader_record_count
        existing.status = status
        existing.notes = notes
        existing.last_updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing)
        return existing

    entry = DatasetInventory(
        code=code,
        name=name,
        domain=domain,
        layer_type=layer_type,
        source_name=source_name,
        source_url=source_url,
        license_summary=license_summary,
        attribution=attribution,
        file_path=file_path,
        file_format=file_format,
        file_size_bytes=file_size_bytes,
        record_count=record_count,
        nepal_record_count=nepal_record_count,
        broader_record_count=broader_record_count,
        status=status,
        notes=notes,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def _save_quality_report(db: Session, report: dict[str, Any]) -> DataQualityReport:
    qr = DataQualityReport(
        dataset_code=report["dataset_code"],
        dataset_name=report["dataset_name"],
        total_raw_records=report["total_raw_records"],
        valid_cleaned_records=report["valid_cleaned_records"],
        duplicates_removed=report["duplicates_removed"],
        invalid_coordinates_removed=report["invalid_coordinates_removed"],
        taxonomic_mismatches=report["taxonomic_mismatches"],
        missing_date_count=report["missing_date_count"],
        missing_coord_count=report["missing_coord_count"],
        nepal_records=report["nepal_records"],
        broader_records=report["broader_records"],
        geographic_coverage_json=json.dumps(report.get("geographic_coverage")),
        license_breakdown_json=json.dumps(report.get("license_breakdown")),
        missing_values_json=json.dumps(report.get("missing_values")),
        cleaning_summary=report.get("cleaning_summary"),
    )
    db.add(qr)
    db.commit()
    db.refresh(qr)
    return qr


def _persist_cleaned_observations(
    db: Session, cleaned_records: list[dict[str, Any]]
) -> dict[str, int]:
    """Insert new cleaned observations into SQLite while skipping already-stored external IDs."""
    existing_keys = {
        (row[0], row[1])
        for row in db.query(Observation.source_type, Observation.external_record_id)
        .filter(Observation.external_record_id.isnot(None))
        .all()
    }
    inserted = 0
    skipped_existing = 0

    for rec in cleaned_records:
        ext_id = rec.get("external_record_id")
        src = rec["source_type"]
        if ext_id and (src, ext_id) in existing_keys:
            skipped_existing += 1
            continue

        obs = Observation(
            species_id=rec["species_id"],
            source_type=src,
            external_record_id=ext_id,
            latitude=rec["latitude"],
            longitude=rec["longitude"],
            coordinate_uncertainty_m=rec.get("coordinate_uncertainty_m"),
            elevation_m=rec.get("elevation_m"),
            province_or_district=rec.get("province_or_district"),
            country_code=rec.get("country_code"),
            is_nepal=rec.get("is_nepal", False),
            license=rec.get("license"),
            attribution=rec.get("attribution"),
            dataset_name=rec.get("dataset_name"),
            observed_at=rec.get("observed_at"),
            verification_status=rec["verification_status"],
            is_unverified_citizen=rec["is_unverified_citizen"],
            notes=rec.get("notes"),
        )
        db.add(obs)
        if ext_id:
            existing_keys.add((src, ext_id))
        inserted += 1

    db.commit()
    return {"inserted": inserted, "skipped_existing": skipped_existing}


def _get_target_species_map(db: Session) -> tuple[list[Species], dict[str, Species]]:
    all_species = db.query(Species).all()
    target_species = [sp for sp in all_species if sp.is_target_invasive]
    by_binomial = {normalize_species_name(sp.scientific_name): sp for sp in all_species}
    return target_species, by_binomial


def _extract_gbif_record(item: dict[str, Any], fallback_sci_name: str) -> dict[str, Any]:
    basis = item.get("basisOfRecord") or "OCCURRENCE"
    rights = item.get("rightsHolder") or item.get("publishingOrgKey") or "GBIF Publisher"
    return {
        "external_record_id": str(item["key"]) if item.get("key") is not None else None,
        "scientific_name": item.get("species") or item.get("scientificName") or fallback_sci_name,
        "latitude": item.get("decimalLatitude"),
        "longitude": item.get("decimalLongitude"),
        "coordinate_uncertainty_m": item.get("coordinateUncertaintyInMeters"),
        "elevation_m": item.get("elevation"),
        "province_or_district": item.get("stateProvince") or item.get("locality"),
        "country_code": item.get("countryCode"),
        "observed_at": item.get("eventDate"),
        "license": item.get("license") or "GBIF-Unspecified",
        "attribution": f"GBIF occurrence {item.get('key')} | {rights}",
        "dataset_name": item.get("datasetName") or "GBIF Occurrence Search",
        "source_type": "gbif",
        "verification_status": f"gbif_{basis.lower()}",
        "is_unverified_citizen": False,
        "notes": f"basisOfRecord={basis}",
    }


def ingest_gbif_occurrences(
    db: Session,
    nepal_limit_per_species: int = 100,
    broader_limit_per_species: int = 25,
) -> dict[str, Any]:
    """Fetch real occurrence records from the GBIF OpenAPI, clean, and persist."""
    target_species, by_binomial = _get_target_species_map(db)
    raw_dir = get_data_dir() / "raw" / "gbif"
    raw_dir.mkdir(parents=True, exist_ok=True)

    raw_records: list[dict[str, Any]] = []
    species_fetch_summary: list[dict[str, Any]] = []
    errors: list[str] = []

    with create_http_client(timeout=45.0) as client:
        for sp in target_species:
            if not sp.gbif_taxon_key:
                continue

            np_fetched = 0
            broader_fetched = 0

            # 1. Nepal-specific query (paginated in 25-record chunks for fast GBIF hydration)
            offset = 0
            np_raw_results: list[dict[str, Any]] = []
            while np_fetched < nepal_limit_per_species:
                page_limit = min(25, nepal_limit_per_species - np_fetched)
                try:
                    resp = client.get(
                        GBIF_SEARCH_URL,
                        params={
                            "taxonKey": sp.gbif_taxon_key,
                            "country": "NP",
                            "hasCoordinate": "true",
                            "hasGeospatialIssue": "false",
                            "limit": page_limit,
                            "offset": offset,
                        },
                    )
                    resp.raise_for_status()
                    payload = resp.json()
                except Exception as exc:
                    errors.append(f"GBIF Nepal fetch failed for {sp.scientific_name}: {exc}")
                    break

                results = payload.get("results", [])
                if not results:
                    break
                np_raw_results.extend(results)
                np_fetched += len(results)
                if payload.get("endOfRecords", True):
                    break
                offset += len(results)

            # 2. Broader regional/global reference sample for climate-envelope breadth
            broader_raw_results: list[dict[str, Any]] = []
            b_offset = 0
            while broader_fetched < broader_limit_per_species:
                b_limit = min(25, broader_limit_per_species - broader_fetched)
                try:
                    resp_b = client.get(
                        GBIF_SEARCH_URL,
                        params={
                            "taxonKey": sp.gbif_taxon_key,
                            "hasCoordinate": "true",
                            "hasGeospatialIssue": "false",
                            "limit": b_limit,
                            "offset": b_offset,
                        },
                    )
                    resp_b.raise_for_status()
                    b_payload = resp_b.json()
                    b_results = b_payload.get("results", [])
                    if not b_results:
                        break
                    broader_raw_results.extend(b_results)
                    broader_fetched += len(b_results)
                    if b_payload.get("endOfRecords", True):
                        break
                    b_offset += len(b_results)
                except Exception as exc:
                    errors.append(f"GBIF broader fetch failed for {sp.scientific_name}: {exc}")
                    break

            raw_bundle_path = raw_dir / f"{sp.slug}_gbif_raw.json"
            raw_bundle_path.write_text(
                json.dumps(
                    {
                        "species": sp.scientific_name,
                        "gbif_taxon_key": sp.gbif_taxon_key,
                        "fetched_at": datetime.now(timezone.utc).isoformat(),
                        "nepal_count_returned": len(np_raw_results),
                        "broader_count_returned": len(broader_raw_results),
                        "nepal_results": np_raw_results,
                        "broader_results": broader_raw_results,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

            for item in np_raw_results + broader_raw_results:
                raw_records.append(_extract_gbif_record(item, sp.scientific_name))

            species_fetch_summary.append(
                {
                    "species": sp.scientific_name,
                    "gbif_taxon_key": sp.gbif_taxon_key,
                    "nepal_raw": np_fetched,
                    "broader_raw": broader_fetched,
                    "raw_file": to_rel_path(raw_bundle_path),
                }
            )

    cleaned_records, quality_report = clean_occurrence_records(
        raw_records=raw_records,
        species_by_binomial=by_binomial,
        dataset_code="gbif_occurrences",
        dataset_name="GBIF Target Invasive Flora Occurrences (Nepal + Broader Sample)",
    )
    csv_rel, rep_rel = save_cleaned_occurrence_files(cleaned_records, quality_report, "gbif")
    db_counts = _persist_cleaned_observations(db, cleaned_records)
    _save_quality_report(db, quality_report)

    csv_abs = Path(csv_rel) if Path(csv_rel).is_absolute() else ROOT_DIR / csv_rel
    file_size = csv_abs.stat().st_size if csv_abs.exists() else 0
    _upsert_dataset_inventory(
        db,
        code="gbif_occurrences",
        name="GBIF Plant Occurrences (Cleaned)",
        domain="Plant Observations",
        layer_type="processed",
        source_name="GBIF OpenAPI v1",
        source_url="https://api.gbif.org/v1/occurrence/search",
        license_summary="Record-level CC0 / CC-BY / CC-BY-NC (tracked per observation)",
        attribution="Global Biodiversity Information Facility (GBIF) occurrence publishers",
        file_path=csv_rel,
        file_format="CSV",
        file_size_bytes=file_size,
        record_count=quality_report["valid_cleaned_records"],
        nepal_record_count=quality_report["nepal_records"],
        broader_record_count=quality_report["broader_records"],
        status="cleaned" if not errors else "partial",
        notes=quality_report["cleaning_summary"],
    )

    return {
        "source": "gbif",
        "species_summary": species_fetch_summary,
        "quality_report": quality_report,
        "db_persistence": db_counts,
        "processed_csv": csv_rel,
        "quality_report_file": rep_rel,
        "errors": errors,
    }


def _extract_inat_record(item: dict[str, Any], fallback_sci_name: str) -> dict[str, Any]:
    lat = None
    lon = None
    geojson = item.get("geojson")
    if isinstance(geojson, dict) and isinstance(geojson.get("coordinates"), list) and len(geojson["coordinates"]) == 2:
        lon, lat = geojson["coordinates"][0], geojson["coordinates"][1]
    elif isinstance(item.get("location"), str) and "," in item["location"]:
        parts = item["location"].split(",", 1)
        try:
            lat = float(parts[0])
            lon = float(parts[1])
        except ValueError:
            lat, lon = None, None

    quality_grade = item.get("quality_grade") or "needs_id"
    is_research = quality_grade == "research"
    taxon = item.get("taxon") or {}
    user = item.get("user") or {}
    obs_id = item.get("id")
    lic = item.get("license_code") or "All rights reserved / Unspecified"

    return {
        "external_record_id": str(obs_id) if obs_id is not None else None,
        "scientific_name": taxon.get("name") or fallback_sci_name,
        "latitude": lat,
        "longitude": lon,
        "coordinate_uncertainty_m": item.get("positional_accuracy"),
        "elevation_m": None,
        "province_or_district": item.get("place_guess"),
        "country_code": "NP" if (lat is not None and lon is not None and NEPAL_LAT_MIN <= lat <= NEPAL_LAT_MAX and NEPAL_LON_MIN <= lon <= NEPAL_LON_MAX) else None,
        "observed_at": item.get("time_observed_at") or item.get("observed_on"),
        "license": lic,
        "attribution": f"iNaturalist obs {obs_id} by {user.get('login', 'unknown')} ({item.get('uri', '')})",
        "dataset_name": "iNaturalist Observations API v1",
        "source_type": "inaturalist",
        "verification_status": "inat_research_grade" if is_research else "unverified_citizen_report",
        "is_unverified_citizen": not is_research,
        "notes": f"quality_grade={quality_grade}",
    }


def ingest_inaturalist_occurrences(
    db: Session,
    nepal_limit_per_species: int = 100,
    broader_limit_per_species: int = 50,
) -> dict[str, Any]:
    """Fetch real observations from iNaturalist API v1, preserve quality_grade, clean & persist."""
    target_species, by_binomial = _get_target_species_map(db)
    raw_dir = get_data_dir() / "raw" / "inaturalist"
    raw_dir.mkdir(parents=True, exist_ok=True)

    raw_records: list[dict[str, Any]] = []
    species_fetch_summary: list[dict[str, Any]] = []
    errors: list[str] = []

    with create_http_client(timeout=35.0) as client:
        for sp in target_species:
            if not sp.inat_taxon_id:
                continue

            np_results: list[dict[str, Any]] = []
            broader_results: list[dict[str, Any]] = []

            # 1. Nepal bounding box observations
            try:
                resp_np = client.get(
                    INAT_SEARCH_URL,
                    params={
                        "taxon_id": sp.inat_taxon_id,
                        "swlat": NEPAL_LAT_MIN,
                        "swlng": NEPAL_LON_MIN,
                        "nelat": NEPAL_LAT_MAX,
                        "nelng": NEPAL_LON_MAX,
                        "per_page": min(200, nepal_limit_per_species),
                        "page": 1,
                    },
                )
                resp_np.raise_for_status()
                np_results = resp_np.json().get("results", [])
            except Exception as exc:
                errors.append(f"iNaturalist Nepal fetch failed for {sp.scientific_name}: {exc}")

            # 2. Broader global reference observations
            if broader_limit_per_species > 0:
                try:
                    resp_br = client.get(
                        INAT_SEARCH_URL,
                        params={
                            "taxon_id": sp.inat_taxon_id,
                            "quality_grade": "research",
                            "geo": "true",
                            "per_page": min(200, broader_limit_per_species),
                            "page": 1,
                        },
                    )
                    resp_br.raise_for_status()
                    broader_results = resp_br.json().get("results", [])
                except Exception as exc:
                    errors.append(f"iNaturalist broader fetch failed for {sp.scientific_name}: {exc}")

            raw_bundle_path = raw_dir / f"{sp.slug}_inaturalist_raw.json"
            raw_bundle_path.write_text(
                json.dumps(
                    {
                        "species": sp.scientific_name,
                        "inat_taxon_id": sp.inat_taxon_id,
                        "fetched_at": datetime.now(timezone.utc).isoformat(),
                        "nepal_count_returned": len(np_results),
                        "broader_count_returned": len(broader_results),
                        "nepal_results": np_results,
                        "broader_results": broader_results,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

            for item in np_results + broader_results:
                raw_records.append(_extract_inat_record(item, sp.scientific_name))

            species_fetch_summary.append(
                {
                    "species": sp.scientific_name,
                    "inat_taxon_id": sp.inat_taxon_id,
                    "nepal_raw": len(np_results),
                    "broader_raw": len(broader_results),
                    "raw_file": to_rel_path(raw_bundle_path),
                }
            )

    cleaned_records, quality_report = clean_occurrence_records(
        raw_records=raw_records,
        species_by_binomial=by_binomial,
        dataset_code="inaturalist_occurrences",
        dataset_name="iNaturalist Target Invasive Flora Observations (Nepal + Broader Sample)",
    )
    csv_rel, rep_rel = save_cleaned_occurrence_files(cleaned_records, quality_report, "inaturalist")
    db_counts = _persist_cleaned_observations(db, cleaned_records)
    _save_quality_report(db, quality_report)

    csv_abs = Path(csv_rel) if Path(csv_rel).is_absolute() else ROOT_DIR / csv_rel
    file_size = csv_abs.stat().st_size if csv_abs.exists() else 0
    _upsert_dataset_inventory(
        db,
        code="inaturalist_occurrences",
        name="iNaturalist Plant Observations (Cleaned)",
        domain="Plant Observations",
        layer_type="processed",
        source_name="iNaturalist API v1",
        source_url="https://api.inaturalist.org/v1/observations",
        license_summary="Observer-level CC0 / CC-BY / CC-BY-NC / All rights reserved",
        attribution="iNaturalist community observers & taxonomic identifiers",
        file_path=csv_rel,
        file_format="CSV",
        file_size_bytes=file_size,
        record_count=quality_report["valid_cleaned_records"],
        nepal_record_count=quality_report["nepal_records"],
        broader_record_count=quality_report["broader_records"],
        status="cleaned" if not errors else "partial",
        notes=quality_report["cleaning_summary"],
    )

    return {
        "source": "inaturalist",
        "species_summary": species_fetch_summary,
        "quality_report": quality_report,
        "db_persistence": db_counts,
        "processed_csv": csv_rel,
        "quality_report_file": rep_rel,
        "errors": errors,
    }
