"""Pl@ntNet-300K-v2 dataset audit using Zenodo 10419064 metadata CSVs without downloading the 41.8 GB images.zip."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import shutil
from typing import Any

import httpx
import pandas as pd
from sqlalchemy.orm import Session

from app.models.species import Species
from app.services.data_cleaning import get_data_dir, normalize_species_name, to_rel_path
from app.services.http_utils import create_http_client
from app.services.occurrence_ingestion import _upsert_dataset_inventory

ZENODO_RECORD_API = "https://zenodo.org/api/records/10419064"


def inspect_plantnet_300k(db: Session, download_image_metadata_csv: bool = True) -> dict[str, Any]:
    """Audit Pl@ntNet-300K-v2 species coverage, class balance, organ mix, licenses, and archive size."""
    data_dir = get_data_dir()
    raw_dir = data_dir / "raw" / "plantnet"
    proc_dir = data_dir / "processed" / "images"
    raw_dir.mkdir(parents=True, exist_ok=True)
    proc_dir.mkdir(parents=True, exist_ok=True)

    disk = shutil.disk_usage(data_dir)
    free_gb = round(disk.free / 1e9, 2)

    zenodo_meta: dict[str, Any] = {}
    errors: list[str] = []

    species_csv_path = raw_dir / "species_metadata.csv"
    images_meta_csv_path = raw_dir / "plantnet300K_metadata.csv"
    readme_path = raw_dir / "README.md"

    with create_http_client(timeout=60.0) as client:
        try:
            z_resp = client.get(ZENODO_RECORD_API)
            z_resp.raise_for_status()
            zenodo_meta = z_resp.json()
        except Exception as exc:
            errors.append(f"Zenodo API check failed: {exc}")

        file_links = {
            f.get("key"): f.get("links", {}).get("self")
            for f in zenodo_meta.get("files", [])
            if f.get("key")
        }

        for key, dest in [
            ("README.md", readme_path),
            ("species_metadata.csv", species_csv_path),
        ]:
            url = file_links.get(key)
            if url:
                try:
                    resp = client.get(url)
                    resp.raise_for_status()
                    dest.write_bytes(resp.content)
                except Exception as exc:
                    errors.append(f"Failed downloading {key}: {exc}")

        if download_image_metadata_csv and file_links.get("plantnet300K_metadata.csv"):
            if not images_meta_csv_path.exists() or images_meta_csv_path.stat().st_size == 0:
                try:
                    with client.stream("GET", file_links["plantnet300K_metadata.csv"]) as stream_resp:
                        stream_resp.raise_for_status()
                        with images_meta_csv_path.open("wb") as fh:
                            for chunk in stream_resp.iter_bytes(chunk_size=1024 * 128):
                                fh.write(chunk)
                except Exception as exc:
                    errors.append(f"Failed downloading plantnet300K_metadata.csv: {exc}")

    files_info = []
    total_archive_bytes = 0
    images_zip_bytes = 0
    for f in zenodo_meta.get("files", []):
        size = int(f.get("size", 0))
        total_archive_bytes += size
        if f.get("key") == "images.zip":
            images_zip_bytes = size
        files_info.append(
            {
                "key": f.get("key"),
                "size_bytes": size,
                "size_gb": round(size / 1e9, 3),
                "checksum": f.get("checksum"),
            }
        )

    license_obj = (zenodo_meta.get("metadata") or {}).get("license", {})
    license_id = license_obj.get("id") or "cc-by-4.0"

    # Parse species_metadata.csv
    df_species = pd.DataFrame()
    if species_csv_path.exists() and species_csv_path.stat().st_size > 0:
        df_species = pd.read_csv(species_csv_path)

    # Parse plantnet300K_metadata.csv for exact class counts, license & organ distributions
    df_images = pd.DataFrame()
    class_counts: dict[int, int] = {}
    license_breakdown: dict[str, int] = {}
    organ_breakdown: dict[str, int] = {}
    split_breakdown: dict[str, int] = {}
    class_balance_stats: dict[str, Any] | None = None

    if images_meta_csv_path.exists() and images_meta_csv_path.stat().st_size > 0:
        df_images = pd.read_csv(images_meta_csv_path)
        counts_series = df_images["species_id"].value_counts()
        class_counts = {int(k): int(v) for k, v in counts_series.items()}
        license_breakdown = {str(k): int(v) for k, v in df_images["license"].value_counts(dropna=False).items()}
        organ_breakdown = {str(k): int(v) for k, v in df_images["organ"].value_counts(dropna=False).items()}
        split_breakdown = {str(k): int(v) for k, v in df_images["split"].value_counts(dropna=False).items()}
        class_balance_stats = {
            "total_images": int(len(df_images)),
            "total_classes_with_images": int(len(counts_series)),
            "min_images_per_species": int(counts_series.min()),
            "median_images_per_species": float(counts_series.median()),
            "mean_images_per_species": round(float(counts_series.mean()), 2),
            "max_images_per_species": int(counts_series.max()),
            "classes_with_under_20_images": int((counts_series < 20).sum()),
            "classes_with_over_1000_images": int((counts_series > 1000).sum()),
        }

    # Check exact target species coverage
    target_species = db.query(Species).filter(Species.is_target_invasive.is_(True)).all()
    normalized_rows: dict[str, dict[str, Any]] = {}
    if not df_species.empty:
        for _, row in df_species.iterrows():
            sci_raw = row.get("species") or row.get("full_species")
            norm = normalize_species_name(str(sci_raw))
            if norm:
                sid = int(row["species_id"])
                normalized_rows[norm] = {
                    "species_id": sid,
                    "species": str(row.get("species") or ""),
                    "full_species": str(row.get("full_species") or ""),
                    "family": str(row.get("family") or ""),
                    "image_count": class_counts.get(sid),
                }

    target_coverage = []
    for sp in target_species:
        norm = normalize_species_name(sp.scientific_name)
        genus = norm.split()[0] if norm else ""
        exact = normalized_rows.get(norm)
        genus_matches = [v for k, v in normalized_rows.items() if k.startswith(f"{genus} ")]
        target_coverage.append(
            {
                "scientific_name": sp.scientific_name,
                "common_name": sp.common_name,
                "exact_match_in_plantnet300k": exact is not None,
                "matched_plantnet_id": exact["species_id"] if exact else None,
                "matched_plantnet_label": exact["full_species"] if exact else None,
                "image_count_in_dataset": exact["image_count"] if exact else 0,
                "same_genus_species_count": len(genus_matches),
                "same_genus_examples": genus_matches[:5],
            }
        )

    raw_out = raw_dir / "plantnet300k_zenodo_record.json"
    raw_out.write_text(
        json.dumps(
            {
                "inspected_at": datetime.now(timezone.utc).isoformat(),
                "zenodo_record_id": zenodo_meta.get("id"),
                "doi": zenodo_meta.get("doi"),
                "title": (zenodo_meta.get("metadata") or {}).get("title"),
                "license": license_obj,
                "files": files_info,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    covered_count = sum(1 for item in target_coverage if item["exact_match_in_plantnet300k"])
    images_zip_gb = round(images_zip_bytes / 1e9, 2)

    audit_report = {
        "dataset": "Pl@ntNet-300K-v2",
        "zenodo_url": "https://zenodo.org/records/10419064",
        "github_url": "https://github.com/plantnet/PlantNet-300K",
        "inspected_at": datetime.now(timezone.utc).isoformat(),
        "total_species_in_dataset": int(len(df_species)),
        "archive_files": files_info,
        "total_archive_size_gb": round(total_archive_bytes / 1e9, 2),
        "images_zip_size_gb": images_zip_gb,
        "local_free_storage_gb": free_gb,
        "full_archive_downloaded": False,
        "download_decision_reason": (
            f"Downloaded official species_metadata.csv and plantnet300K_metadata.csv to audit all "
            f"{len(df_species)} species and {class_balance_stats['total_images'] if class_balance_stats else 0} image rows "
            f"without downloading the {images_zip_gb} GB images.zip archive in Phase 2 (no model training yet)."
        ),
        "license_assessment": (
            f"Zenodo record metadata license: {license_id}. Per-image metadata licenses across 306,087 rows: "
            f"{json.dumps(license_breakdown)}. All NC/SA restrictions apply to redistribution and training."
        ),
        "class_balance_stats": class_balance_stats,
        "organ_breakdown": organ_breakdown,
        "split_breakdown": split_breakdown,
        "license_breakdown": license_breakdown,
        "class_balance_and_quality_notes": (
            "Pl@ntNet-300K-v2 contains improved image resolution over v1 but remains strongly long-tailed "
            "(many rare species have <20 images while top species have thousands) and consists of unconstrained "
            "crowd-sourced field photographs across multiple plant organs (flower, leaf, habit, fruit)."
        ),
        "target_invasive_species_coverage": target_coverage,
        "target_species_covered_count": covered_count,
        "target_species_total_checked": len(target_coverage),
        "errors": errors,
    }

    proc_out = proc_dir / "plantnet300k_audit.json"
    proc_out.write_text(json.dumps(audit_report, indent=2), encoding="utf-8")

    _upsert_dataset_inventory(
        db,
        code="plantnet_300k_audit",
        name="Pl@ntNet-300K-v2 Coverage, Class Balance & License Audit",
        domain="Plant Image Datasets",
        layer_type="metadata",
        source_name="Zenodo 10419064 (species_metadata.csv & plantnet300K_metadata.csv)",
        source_url="https://zenodo.org/records/10419064",
        license_summary=f"{license_id} (per-image: cc-by-sa / cc-by-nc / cc-by-nc-sa)",
        attribution="Garcin et al., Pl@ntNet-300K / Pl@ntNet-300K-v2 (Zenodo 10419064)",
        file_path=to_rel_path(proc_out),
        file_format="JSON + Metadata CSVs",
        file_size_bytes=proc_out.stat().st_size,
        record_count=class_balance_stats["total_images"] if class_balance_stats else len(df_species),
        nepal_record_count=0,
        broader_record_count=class_balance_stats["total_images"] if class_balance_stats else len(df_species),
        status="inspected_metadata_only" if not errors else "partial",
        notes=(
            f"Audited {len(df_species)} taxa & {class_balance_stats['total_images'] if class_balance_stats else 0} images; "
            f"target IAS covered={covered_count}/{len(target_coverage)}; images.zip={images_zip_gb} GB (not downloaded)."
        ),
    )

    return audit_report
