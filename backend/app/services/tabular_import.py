"""Tabular upload (CSV / XLSX) ingestion and multi-format export service."""

from __future__ import annotations

from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session, joinedload

from app.models.observation import Observation
from app.models.species import Species
from app.services.data_cleaning import (
    clean_occurrence_records,
    get_data_dir,
    save_cleaned_occurrence_files,
    to_rel_path,
)
from app.services.occurrence_ingestion import (
    _persist_cleaned_observations,
    _save_quality_report,
    _upsert_dataset_inventory,
)


COLUMN_ALIASES = {
    "scientific_name": ["scientific_name", "scientificname", "species", "taxon", "taxon_name"],
    "latitude": ["latitude", "lat", "decimallatitude", "y"],
    "longitude": ["longitude", "lon", "lng", "decimallongitude", "x"],
    "observed_at": ["observed_at", "eventdate", "observed_on", "date", "observation_date"],
    "elevation_m": ["elevation_m", "elevation", "altitude", "alt_m"],
    "coordinate_uncertainty_m": ["coordinate_uncertainty_m", "coordinateuncertaintyinmeters", "uncertainty_m", "accuracy_m"],
    "province_or_district": ["province_or_district", "district", "province", "stateprovince", "location", "locality"],
    "country_code": ["country_code", "countrycode", "country"],
    "license": ["license", "licence", "license_code"],
    "attribution": ["attribution", "observer", "collector", "rightsholder"],
    "external_record_id": ["external_record_id", "record_id", "gbifid", "id", "catalognumber"],
    "notes": ["notes", "remarks", "comments"],
}


def _map_columns(df: pd.DataFrame) -> pd.DataFrame:
    lower_to_actual = {str(col).strip().lower(): col for col in df.columns}
    mapped = pd.DataFrame()
    for canonical, aliases in COLUMN_ALIASES.items():
        matched_col = None
        for alias in aliases:
            if alias in lower_to_actual:
                matched_col = lower_to_actual[alias]
                break
        mapped[canonical] = df[matched_col] if matched_col is not None else None
    return mapped


def process_uploaded_table(
    db: Session,
    *,
    filename: str,
    file_bytes: bytes,
    source_label: str = "uploaded_dataset",
    default_license: str = "User-uploaded dataset (license check required)",
) -> dict[str, Any]:
    """Parse CSV or XLSX upload, clean records, store raw & processed artifacts, and persist."""
    ext = Path(filename).suffix.lower()
    if ext not in {".csv", ".xlsx", ".xls"}:
        raise ValueError("Only .csv and .xlsx files are supported.")

    raw_upload_dir = get_data_dir() / "raw" / "uploads"
    raw_upload_dir.mkdir(parents=True, exist_ok=True)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(filename).stem).strip("_") or "upload"
    timestamp_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_path = raw_upload_dir / f"{safe_stem}_{timestamp_tag}{ext}"
    raw_path.write_bytes(file_bytes)

    if ext == ".csv":
        df_raw = pd.read_csv(io.BytesIO(file_bytes))
    else:
        df_raw = pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl")

    df_mapped = _map_columns(df_raw)
    raw_records: list[dict[str, Any]] = []
    for _, row in df_mapped.iterrows():
        raw_records.append(
            {
                "external_record_id": None if pd.isna(row["external_record_id"]) else str(row["external_record_id"]),
                "scientific_name": None if pd.isna(row["scientific_name"]) else str(row["scientific_name"]),
                "latitude": None if pd.isna(row["latitude"]) else row["latitude"],
                "longitude": None if pd.isna(row["longitude"]) else row["longitude"],
                "coordinate_uncertainty_m": None if pd.isna(row["coordinate_uncertainty_m"]) else row["coordinate_uncertainty_m"],
                "elevation_m": None if pd.isna(row["elevation_m"]) else row["elevation_m"],
                "province_or_district": None if pd.isna(row["province_or_district"]) else str(row["province_or_district"]),
                "country_code": None if pd.isna(row["country_code"]) else str(row["country_code"]),
                "observed_at": None if pd.isna(row["observed_at"]) else str(row["observed_at"]),
                "license": default_license if pd.isna(row["license"]) else str(row["license"]),
                "attribution": None if pd.isna(row["attribution"]) else str(row["attribution"]),
                "dataset_name": filename,
                "source_type": source_label,
                "verification_status": "unverified_uploaded_record",
                "is_unverified_citizen": True,
                "notes": None if pd.isna(row["notes"]) else str(row["notes"]),
            }
        )

    all_species = db.query(Species).all()
    from app.services.data_cleaning import normalize_species_name

    by_binomial = {normalize_species_name(sp.scientific_name): sp for sp in all_species}
    dataset_code = f"upload_{safe_stem}_{timestamp_tag}".lower()

    cleaned_records, quality_report = clean_occurrence_records(
        raw_records=raw_records,
        species_by_binomial=by_binomial,
        dataset_code=dataset_code,
        dataset_name=f"Uploaded Table: {filename}",
    )
    csv_rel, rep_rel = save_cleaned_occurrence_files(cleaned_records, quality_report, dataset_code)
    db_counts = _persist_cleaned_observations(db, cleaned_records)
    _save_quality_report(db, quality_report)

    _upsert_dataset_inventory(
        db,
        code=dataset_code,
        name=f"Uploaded Occurrence Table ({filename})",
        domain="Uploaded Occurrence Data",
        layer_type="uploaded",
        source_name=source_label,
        source_url=None,
        license_summary=default_license,
        attribution=f"Uploaded file {filename}",
        file_path=csv_rel,
        file_format=ext.lstrip(".").upper(),
        file_size_bytes=len(file_bytes),
        record_count=quality_report["valid_cleaned_records"],
        nepal_record_count=quality_report["nepal_records"],
        broader_record_count=quality_report["broader_records"],
        status="cleaned",
        notes=quality_report["cleaning_summary"],
    )

    return {
        "dataset_code": dataset_code,
        "raw_file": to_rel_path(raw_path),
        "processed_csv": csv_rel,
        "quality_report_file": rep_rel,
        "quality_report": quality_report,
        "db_persistence": db_counts,
    }


def export_observations_payload(db: Session, fmt: str = "csv") -> tuple[str, str, str]:
    """Export stored observations in CSV, JSON, or GeoJSON format."""
    rows = (
        db.query(Observation)
        .options(joinedload(Observation.species))
        .order_by(Observation.id.asc())
        .all()
    )

    records = [
        {
            "id": obs.id,
            "species_id": obs.species_id,
            "scientific_name": obs.species.scientific_name,
            "common_name": obs.species.common_name,
            "source_type": obs.source_type,
            "external_record_id": obs.external_record_id,
            "latitude": obs.latitude,
            "longitude": obs.longitude,
            "coordinate_uncertainty_m": obs.coordinate_uncertainty_m,
            "elevation_m": obs.elevation_m,
            "province_or_district": obs.province_or_district,
            "country_code": obs.country_code,
            "is_nepal": obs.is_nepal,
            "license": obs.license,
            "attribution": obs.attribution,
            "dataset_name": obs.dataset_name,
            "observed_at": obs.observed_at.isoformat() if obs.observed_at else None,
            "verification_status": obs.verification_status,
            "is_unverified_citizen": obs.is_unverified_citizen,
            "notes": obs.notes,
        }
        for obs in rows
    ]

    fmt_clean = fmt.lower().strip()
    if fmt_clean == "json":
        return json.dumps(records, indent=2), "application/json", "ias_sentinel_observations.json"

    if fmt_clean == "geojson":
        features = [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]},
                "properties": {k: v for k, v in r.items() if k not in {"latitude", "longitude"}},
            }
            for r in records
        ]
        fc = {"type": "FeatureCollection", "features": features}
        return json.dumps(fc, indent=2), "application/geo+json", "ias_sentinel_observations.geojson"

    df = pd.DataFrame(records)
    return df.to_csv(index=False), "text/csv", "ias_sentinel_observations.csv"
