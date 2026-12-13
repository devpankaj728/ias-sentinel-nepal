"""Generates Phase 2 dataset inventory & missing-data reports."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import shutil
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.climate import ClimateDataset, ClimateScenario, EnvironmentalRecord
from app.models.dataset_inventory import DataQualityReport, DatasetInventory
from app.models.observation import Observation
from app.models.species import Species
from app.services.data_cleaning import get_data_dir, to_rel_path


def generate_dataset_inventory_report(db: Session) -> dict[str, Any]:
    """Summarize downloaded datasets, failures, missing data, and manual tasks."""
    data_dir = get_data_dir()
    rep_dir = data_dir / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)

    disk = shutil.disk_usage(data_dir)
    inventory_rows = db.query(DatasetInventory).order_by(DatasetInventory.id.asc()).all()
    quality_rows = db.query(DataQualityReport).order_by(DataQualityReport.id.desc()).all()

    species_stats = []
    for sp in db.query(Species).order_by(Species.id.asc()).all():
        total_sp = db.query(func.count(Observation.id)).filter(Observation.species_id == sp.id).scalar() or 0
        np_sp = (
            db.query(func.count(Observation.id))
            .filter(Observation.species_id == sp.id, Observation.is_nepal.is_(True))
            .scalar()
            or 0
        )
        verified_sp = (
            db.query(func.count(Observation.id))
            .filter(Observation.species_id == sp.id, Observation.is_unverified_citizen.is_(False))
            .scalar()
            or 0
        )
        species_stats.append(
            {
                "scientific_name": sp.scientific_name,
                "common_name": sp.common_name,
                "total_observations": total_sp,
                "nepal_observations": np_sp,
                "broader_observations": total_sp - np_sp,
                "verified_observations": verified_sp,
                "unverified_observations": total_sp - verified_sp,
            }
        )

    successful = [
        {
            "code": r.code,
            "name": r.name,
            "domain": r.domain,
            "status": r.status,
            "record_count": r.record_count,
            "nepal_record_count": r.nepal_record_count,
            "broader_record_count": r.broader_record_count,
            "license": r.license_summary,
            "file_path": r.file_path,
        }
        for r in inventory_rows
        if r.status in {"cleaned", "downloaded", "inspected_metadata_only", "accessible_remote_raster"}
    ]
    failed_or_partial = [
        {
            "code": r.code,
            "name": r.name,
            "status": r.status,
            "notes": r.notes,
        }
        for r in inventory_rows
        if r.status not in {"cleaned", "downloaded", "inspected_metadata_only", "accessible_remote_raster"}
    ]

    plantnet_audit_path = data_dir / "processed" / "images" / "plantnet300k_audit.json"
    plantnet_audit = (
        json.loads(plantnet_audit_path.read_text(encoding="utf-8"))
        if plantnet_audit_path.exists()
        else None
    )

    missing_data_gaps = [
        "Full national 30m DEM (USGS SRTM GeoTIFF tiles) not yet downloaded; transect point elevations collected via Open-Meteo DEM.",
        "Full global/Nepal clipped WorldClim v2.1 & CHELSA GeoTIFF raster stacks probed for access & size; clipping to Nepal boundary scheduled prior to Phase 5 SDM.",
        "Land-cover raster classification (ESA WorldCover 10m tiles for Nepal) requires bounding-box tile download.",
        "Full Pl@ntNet-300K-v2 image archive (images.zip = 41.82 GB) was inspected for taxonomy, coverage, class balance, and licensing without downloading the bulk ZIP because no model is trained in Phase 2.",
    ]

    manual_tasks = [
        "Review Pl@ntNet-300K target invasive species coverage gaps (especially species absent from Pl@ntNet-300K) and plan targeted GBIF/iNaturalist image curation if needed in Phase 3.",
        "If official government protected-area polygons beyond OpenStreetMap boundaries are required, download Nepal DNPWC / WDPA Protected Planet boundary shapefiles after free portal registration and place them under data/raw/protected_areas/.",
        "If USGS EarthExplorer bulk SRTM/Landsat tiles are needed, supply USGS M2M credentials or download Nepal tiles manually into data/raw/elevation/ and data/raw/landcover/.",
    ]

    report_obj = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "storage": {
            "total_gb": round(disk.total / 1e9, 2),
            "free_gb": round(disk.free / 1e9, 2),
        },
        "database_totals": {
            "total_observations": db.query(func.count(Observation.id)).scalar() or 0,
            "nepal_observations": db.query(func.count(Observation.id)).filter(Observation.is_nepal.is_(True)).scalar() or 0,
            "environmental_records": db.query(func.count(EnvironmentalRecord.id)).scalar() or 0,
            "climate_datasets": db.query(func.count(ClimateDataset.id)).scalar() or 0,
            "climate_scenarios": db.query(func.count(ClimateScenario.id)).scalar() or 0,
        },
        "species_observation_breakdown": species_stats,
        "successful_datasets": successful,
        "failed_or_partial_datasets": failed_or_partial,
        "plantnet_audit_summary": plantnet_audit,
        "quality_reports_count": len(quality_rows),
        "missing_data_gaps": missing_data_gaps,
        "manual_tasks": manual_tasks,
    }

    json_path = rep_dir / "dataset_inventory_report.json"
    json_path.write_text(json.dumps(report_obj, indent=2), encoding="utf-8")

    # Build readable Markdown report
    lines = [
        "# IAS Sentinel Nepal — Phase 2 Dataset Inventory Report",
        f"Generated: {report_obj['generated_at']}",
        f"Available Storage: {report_obj['storage']['free_gb']} GB free / {report_obj['storage']['total_gb']} GB total",
        "",
        "## 1. Occurrence Counts by Species",
        "| Species | Total Records | Nepal Records | Broader Reference | Verified | Unverified |",
        "| :--- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for s in species_stats:
        lines.append(
            f"| *{s['scientific_name']}* ({s['common_name']}) | {s['total_observations']} | "
            f"{s['nepal_observations']} | {s['broader_observations']} | "
            f"{s['verified_observations']} | {s['unverified_observations']} |"
        )

    lines.extend(["", "## 2. Successful Downloads & Audited Datasets", "| Code | Dataset | Domain | Status | Records | License |", "| :--- | :--- | :--- | :--- | ---: | :--- |"])
    for item in successful:
        lines.append(
            f"| `{item['code']}` | {item['name']} | {item['domain']} | {item['status']} | {item['record_count']} | {item['license']} |"
        )

    lines.extend(["", "## 3. Failed or Partial Downloads"])
    if failed_or_partial:
        for item in failed_or_partial:
            lines.append(f"- **{item['code']}** ({item['status']}): {item['notes']}")
    else:
        lines.append("- None recorded in current run.")

    lines.extend(["", "## 4. Missing Data & Known Gaps"])
    for gap in missing_data_gaps:
        lines.append(f"- {gap}")

    lines.extend(["", "## 5. Manual Tasks"])
    for task in manual_tasks:
        lines.append(f"- {task}")

    md_path = rep_dir / "dataset_inventory_report.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    report_obj["markdown_report_path"] = to_rel_path(md_path)
    report_obj["json_report_path"] = to_rel_path(json_path)
    return report_obj
