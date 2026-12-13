"""Data cleaning, validation, deduplication, and quality-reporting utilities."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.config import settings

# Geographic bounding box covering Nepal (used to separate Nepal vs broader records)
NEPAL_LAT_MIN = 26.347
NEPAL_LAT_MAX = 30.447
NEPAL_LON_MIN = 80.058
NEPAL_LON_MAX = 88.201

ROOT_DIR = Path(__file__).resolve().parents[3]


def get_data_dir() -> Path:
    """Resolve active data directory (honors IAS_DATA_DIR overrides during tests)."""
    return Path(settings.data_dir)


DATA_DIR = get_data_dir()


def to_rel_path(path: Path) -> str:
    """Return path relative to ROOT_DIR when possible, otherwise POSIX string."""
    try:
        return path.resolve().relative_to(ROOT_DIR.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def is_within_nepal_bbox(lat: float | None, lon: float | None) -> bool:
    """Return True if coordinates fall within Nepal's geographic bounding box."""
    if lat is None or lon is None:
        return False
    return (NEPAL_LAT_MIN <= lat <= NEPAL_LAT_MAX) and (NEPAL_LON_MIN <= lon <= NEPAL_LON_MAX)


def normalize_species_name(raw_name: str | None) -> str:
    """Extract lowercase binomial (Genus species) for taxonomic matching."""
    if not raw_name or not isinstance(raw_name, str):
        return ""
    tokens = [tok.strip() for tok in raw_name.strip().split() if tok.strip()]
    if len(tokens) >= 2:
        return f"{tokens[0].lower()} {tokens[1].lower()}"
    return tokens[0].lower() if tokens else ""


def clean_occurrence_records(
    raw_records: list[dict[str, Any]],
    species_by_binomial: dict[str, Any],
    dataset_code: str,
    dataset_name: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Validate, clean, deduplicate, and audit occurrence records without fabricating data."""
    total_raw = len(raw_records)
    if total_raw == 0:
        report = {
            "dataset_code": dataset_code,
            "dataset_name": dataset_name,
            "total_raw_records": 0,
            "valid_cleaned_records": 0,
            "duplicates_removed": 0,
            "invalid_coordinates_removed": 0,
            "taxonomic_mismatches": 0,
            "missing_date_count": 0,
            "missing_coord_count": 0,
            "nepal_records": 0,
            "broader_records": 0,
            "geographic_coverage": None,
            "license_breakdown": {},
            "missing_values": {},
            "cleaning_summary": "No raw records supplied for cleaning.",
        }
        return [], report

    df = pd.DataFrame(raw_records)

    # Ensure expected columns exist without altering missingness
    for col in [
        "external_record_id",
        "scientific_name",
        "latitude",
        "longitude",
        "coordinate_uncertainty_m",
        "elevation_m",
        "province_or_district",
        "country_code",
        "observed_at",
        "license",
        "attribution",
        "dataset_name",
        "source_type",
        "verification_status",
        "is_unverified_citizen",
        "notes",
    ]:
        if col not in df.columns:
            df[col] = None

    # Track missing values before filtering
    missing_values = {
        "latitude_missing": int(df["latitude"].isna().sum()),
        "longitude_missing": int(df["longitude"].isna().sum()),
        "observed_at_missing": int(df["observed_at"].isna().sum()),
        "elevation_m_missing": int(df["elevation_m"].isna().sum()),
        "coordinate_uncertainty_m_missing": int(df["coordinate_uncertainty_m"].isna().sum()),
        "license_missing": int(df["license"].isna().sum()),
    }

    # 1. Coordinate validation
    df["lat_num"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["lon_num"] = pd.to_numeric(df["longitude"], errors="coerce")
    missing_coord_mask = df["lat_num"].isna() | df["lon_num"].isna()
    invalid_bounds_mask = (
        (df["lat_num"] < -90.0)
        | (df["lat_num"] > 90.0)
        | (df["lon_num"] < -180.0)
        | (df["lon_num"] > 180.0)
        | ((df["lat_num"] == 0.0) & (df["lon_num"] == 0.0))
    )
    coord_valid_mask = (~missing_coord_mask) & (~invalid_bounds_mask)
    invalid_coord_count = int((~coord_valid_mask).sum())
    df_coord = df[coord_valid_mask].copy()

    # 2. Taxonomic validation against registered species
    df_coord["binomial"] = df_coord["scientific_name"].apply(normalize_species_name)
    df_coord["matched_species_id"] = df_coord["binomial"].map(
        lambda b: species_by_binomial[b].id if b in species_by_binomial else None
    )
    taxonomic_mismatches = int(df_coord["matched_species_id"].isna().sum())
    df_tax = df_coord[df_coord["matched_species_id"].notna()].copy()

    # 3. Date validation (never invent missing dates)
    parsed_dates = pd.to_datetime(df_tax["observed_at"], errors="coerce", utc=True)
    # Reject implausible future dates or pre-1700 typos
    now_utc = pd.Timestamp.now(tz="UTC")
    valid_date_mask = parsed_dates.notna() & (parsed_dates <= now_utc) & (parsed_dates.dt.year >= 1700)
    df_tax["parsed_observed_at"] = parsed_dates.where(valid_date_mask, pd.NaT)
    missing_date_count = int(df_tax["parsed_observed_at"].isna().sum())

    # 4. Duplicate detection: by external_record_id first, then spatio-temporal signature
    before_dedup = len(df_tax)
    df_tax["ext_key"] = df_tax["external_record_id"].fillna("").astype(str).str.strip()
    if (df_tax["ext_key"] != "").any():
        has_ext = df_tax[df_tax["ext_key"] != ""].drop_duplicates(
            subset=["source_type", "ext_key"], keep="first"
        )
        no_ext = df_tax[df_tax["ext_key"] == ""]
        df_tax = pd.concat([has_ext, no_ext], ignore_index=True)

    df_tax["lat_round"] = df_tax["lat_num"].round(5)
    df_tax["lon_round"] = df_tax["lon_num"].round(5)
    df_tax["date_key"] = df_tax["parsed_observed_at"].dt.strftime("%Y-%m-%d").fillna("NO_DATE")
    df_clean = df_tax.drop_duplicates(
        subset=["matched_species_id", "lat_round", "lon_round", "date_key"],
        keep="first",
    ).copy()
    duplicates_removed = before_dedup - len(df_clean)

    # 5. Geographic coverage (Nepal vs Broader)
    cleaned_records: list[dict[str, Any]] = []
    license_counts: dict[str, int] = {}
    nepal_count = 0
    broader_count = 0

    for _, row in df_clean.iterrows():
        lat = float(row["lat_num"])
        lon = float(row["lon_num"])
        country = str(row["country_code"]).upper() if pd.notna(row["country_code"]) and row["country_code"] else None
        in_nepal = (country == "NP") or is_within_nepal_bbox(lat, lon)
        if in_nepal:
            nepal_count += 1
        else:
            broader_count += 1

        lic = str(row["license"]).strip() if pd.notna(row["license"]) and str(row["license"]).strip() else "Unspecified"
        license_counts[lic] = license_counts.get(lic, 0) + 1

        obs_dt = None
        if pd.notna(row["parsed_observed_at"]):
            obs_dt = row["parsed_observed_at"].to_pydatetime()

        unc_val = float(row["coordinate_uncertainty_m"]) if pd.notna(row["coordinate_uncertainty_m"]) else None
        elev_val = float(row["elevation_m"]) if pd.notna(row["elevation_m"]) else None

        cleaned_records.append(
            {
                "species_id": int(row["matched_species_id"]),
                "scientific_name": species_by_binomial[row["binomial"]].scientific_name,
                "source_type": str(row["source_type"] or dataset_code),
                "external_record_id": str(row["external_record_id"]) if pd.notna(row["external_record_id"]) and row["external_record_id"] else None,
                "latitude": lat,
                "longitude": lon,
                "coordinate_uncertainty_m": unc_val,
                "elevation_m": elev_val,
                "province_or_district": str(row["province_or_district"]) if pd.notna(row["province_or_district"]) and row["province_or_district"] else None,
                "country_code": country,
                "is_nepal": bool(in_nepal),
                "license": lic,
                "attribution": str(row["attribution"]) if pd.notna(row["attribution"]) and row["attribution"] else None,
                "dataset_name": str(row["dataset_name"] or dataset_name),
                "observed_at": obs_dt,
                "verification_status": str(row["verification_status"] or "unverified_citizen_report"),
                "is_unverified_citizen": bool(row["is_unverified_citizen"]) if pd.notna(row["is_unverified_citizen"]) else True,
                "notes": str(row["notes"]) if pd.notna(row["notes"]) and row["notes"] else None,
            }
        )

    geo_cov = None
    if cleaned_records:
        lats = [r["latitude"] for r in cleaned_records]
        lons = [r["longitude"] for r in cleaned_records]
        geo_cov = {
            "min_lat": round(min(lats), 5),
            "max_lat": round(max(lats), 5),
            "min_lon": round(min(lons), 5),
            "max_lon": round(max(lons), 5),
            "nepal_records": nepal_count,
            "broader_records": broader_count,
        }

    report = {
        "dataset_code": dataset_code,
        "dataset_name": dataset_name,
        "total_raw_records": total_raw,
        "valid_cleaned_records": len(cleaned_records),
        "duplicates_removed": duplicates_removed,
        "invalid_coordinates_removed": invalid_coord_count,
        "taxonomic_mismatches": taxonomic_mismatches,
        "missing_date_count": missing_date_count,
        "missing_coord_count": missing_values["latitude_missing"] + missing_values["longitude_missing"],
        "nepal_records": nepal_count,
        "broader_records": broader_count,
        "geographic_coverage": geo_cov,
        "license_breakdown": license_counts,
        "missing_values": missing_values,
        "cleaning_summary": (
            f"Processed {total_raw} raw rows -> {len(cleaned_records)} valid cleaned records "
            f"({nepal_count} Nepal, {broader_count} broader); removed {invalid_coord_count} invalid-coordinate, "
            f"{taxonomic_mismatches} unmatched-taxon, and {duplicates_removed} duplicate rows."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    return cleaned_records, report


def save_cleaned_occurrence_files(
    cleaned_records: list[dict[str, Any]],
    quality_report: dict[str, Any],
    base_filename: str,
) -> tuple[str, str]:
    """Persist processed CSV and quality report JSON under data/processed/occurrences and data/reports."""
    data_dir = get_data_dir()
    proc_dir = data_dir / "processed" / "occurrences"
    rep_dir = data_dir / "reports"
    proc_dir.mkdir(parents=True, exist_ok=True)
    rep_dir.mkdir(parents=True, exist_ok=True)

    csv_path = proc_dir / f"{base_filename}_cleaned.csv"
    df_out = pd.DataFrame(cleaned_records)
    if not df_out.empty and "observed_at" in df_out.columns:
        df_out["observed_at"] = df_out["observed_at"].apply(
            lambda x: x.isoformat() if x is not None else None
        )
    df_out.to_csv(csv_path, index=False)

    report_path = rep_dir / f"{base_filename}_quality_report.json"
    report_path.write_text(json.dumps(quality_report, indent=2), encoding="utf-8")

    return to_rel_path(csv_path), to_rel_path(report_path)
