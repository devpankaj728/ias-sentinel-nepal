"""Phase 2 Data Management, Ingestion, Cleaning, Upload, and Export API routes."""

from __future__ import annotations

import json
import shutil

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.climate import ClimateDataset, ClimateScenario, EnvironmentalRecord
from app.models.data_source import DataSource
from app.models.dataset_inventory import DataQualityReport, DatasetInventory
from app.models.observation import Observation
from app.models.species import Species
from app.schemas.data_source import DataSourceListResponse, DataSourceRead
from app.services.data_cleaning import ROOT_DIR, get_data_dir
from app.services.environmental_collector import collect_environmental_datasets
from app.services.inventory_report import generate_dataset_inventory_report
from app.services.occurrence_ingestion import (
    ingest_gbif_occurrences,
    ingest_inaturalist_occurrences,
)
from app.services.plantnet_inspector import inspect_plantnet_300k
from app.services.tabular_import import export_observations_payload, process_uploaded_table

data_router = APIRouter(prefix="/data", tags=["Data Management"])


@data_router.get("/sources", response_model=DataSourceListResponse)
def get_data_sources(db: Session = Depends(get_db)) -> DataSourceListResponse:
    """List external biodiversity, climate, image, and geospatial data sources."""
    rows = db.query(DataSource).order_by(DataSource.id.asc()).all()
    items = [DataSourceRead.model_validate(row) for row in rows]
    return DataSourceListResponse(items=items, total=len(items))


@data_router.post("/import/gbif")
def import_gbif(
    nepal_limit_per_species: int = Query(default=100, ge=10, le=1000),
    broader_limit_per_species: int = Query(default=25, ge=0, le=500),
    db: Session = Depends(get_db),
) -> dict:
    """Fetch real target invasive species occurrences from GBIF OpenAPI, clean & persist."""
    result = ingest_gbif_occurrences(
        db,
        nepal_limit_per_species=nepal_limit_per_species,
        broader_limit_per_species=broader_limit_per_species,
    )
    generate_dataset_inventory_report(db)
    return result


@data_router.post("/import/inaturalist")
def import_inaturalist(
    nepal_limit_per_species: int = Query(default=100, ge=10, le=200),
    broader_limit_per_species: int = Query(default=50, ge=0, le=200),
    db: Session = Depends(get_db),
) -> dict:
    """Fetch real observations from iNaturalist API v1, clean & persist."""
    result = ingest_inaturalist_occurrences(
        db,
        nepal_limit_per_species=nepal_limit_per_species,
        broader_limit_per_species=broader_limit_per_species,
    )
    generate_dataset_inventory_report(db)
    return result


@data_router.post("/import/environmental")
def import_environmental_data(db: Session = Depends(get_db)) -> dict:
    """Collect NASA POWER baseline climate, elevation, OSM protected areas & probe raster endpoints."""
    result = collect_environmental_datasets(db)
    generate_dataset_inventory_report(db)
    return result


@data_router.post("/inspect/plantnet")
def audit_plantnet_dataset(db: Session = Depends(get_db)) -> dict:
    """Inspect Pl@ntNet-300K license, archive size, and target species coverage."""
    result = inspect_plantnet_300k(db)
    generate_dataset_inventory_report(db)
    return result


@data_router.post("/upload")
async def upload_tabular_dataset(
    file: UploadFile = File(...),
    source_label: str = Form(default="uploaded_csv_xlsx"),
    license_summary: str = Form(default="User-uploaded dataset (attribution required)"),
    db: Session = Depends(get_db),
) -> dict:
    """Upload CSV or XLSX occurrence data, clean & validate, and persist valid records."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a filename.",
        )
    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    try:
        result = process_uploaded_table(
            db,
            filename=file.filename,
            file_bytes=content,
            source_label=source_label,
            default_license=license_summary,
        )
        generate_dataset_inventory_report(db)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Failed to parse tabular file: {exc}",
        ) from exc


@data_router.get("/export")
def export_data(
    format: str = Query(default="csv", pattern="^(csv|json|geojson)$"),
    db: Session = Depends(get_db),
) -> Response:
    """Export cleaned observations as CSV, JSON, or GeoJSON."""
    payload, media_type, filename = export_observations_payload(db, fmt=format)
    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@data_router.get("/statistics")
def get_data_statistics(db: Session = Depends(get_db)) -> dict:
    """Return live storage, observation, species, and environmental data counts."""
    disk = shutil.disk_usage(ROOT_DIR)
    total_obs = db.query(func.count(Observation.id)).scalar() or 0
    nepal_obs = db.query(func.count(Observation.id)).filter(Observation.is_nepal.is_(True)).scalar() or 0
    verified_obs = (
        db.query(func.count(Observation.id))
        .filter(Observation.is_unverified_citizen.is_(False))
        .scalar()
        or 0
    )
    unverified_obs = total_obs - verified_obs

    by_source_rows = (
        db.query(Observation.source_type, func.count(Observation.id))
        .group_by(Observation.source_type)
        .all()
    )
    by_source = {src: cnt for src, cnt in by_source_rows}

    species_breakdown = []
    for sp in db.query(Species).order_by(Species.id.asc()).all():
        sp_total = db.query(func.count(Observation.id)).filter(Observation.species_id == sp.id).scalar() or 0
        sp_nepal = (
            db.query(func.count(Observation.id))
            .filter(Observation.species_id == sp.id, Observation.is_nepal.is_(True))
            .scalar()
            or 0
        )
        species_breakdown.append(
            {
                "species_id": sp.id,
                "scientific_name": sp.scientific_name,
                "common_name": sp.common_name,
                "total_observations": sp_total,
                "nepal_observations": sp_nepal,
                "broader_observations": sp_total - sp_nepal,
            }
        )

    return {
        "storage": {
            "total_gb": round(disk.total / 1e9, 2),
            "free_gb": round(disk.free / 1e9, 2),
        },
        "observations": {
            "total": total_obs,
            "nepal": nepal_obs,
            "broader": total_obs - nepal_obs,
            "verified": verified_obs,
            "unverified_citizen": unverified_obs,
            "by_source": by_source,
        },
        "species_breakdown": species_breakdown,
        "environmental": {
            "environmental_records": db.query(func.count(EnvironmentalRecord.id)).scalar() or 0,
            "climate_datasets": db.query(func.count(ClimateDataset.id)).scalar() or 0,
            "climate_scenarios": db.query(func.count(ClimateScenario.id)).scalar() or 0,
        },
        "datasets_in_inventory": db.query(func.count(DatasetInventory.id)).scalar() or 0,
        "quality_reports_count": db.query(func.count(DataQualityReport.id)).scalar() or 0,
    }


@data_router.get("/quality")
def get_quality_reports(db: Session = Depends(get_db)) -> dict:
    """Return data-cleaning and validation reports ordered newest first."""
    rows = db.query(DataQualityReport).order_by(DataQualityReport.id.desc()).all()
    items = []
    for r in rows:
        items.append(
            {
                "id": r.id,
                "dataset_code": r.dataset_code,
                "dataset_name": r.dataset_name,
                "total_raw_records": r.total_raw_records,
                "valid_cleaned_records": r.valid_cleaned_records,
                "duplicates_removed": r.duplicates_removed,
                "invalid_coordinates_removed": r.invalid_coordinates_removed,
                "taxonomic_mismatches": r.taxonomic_mismatches,
                "missing_date_count": r.missing_date_count,
                "missing_coord_count": r.missing_coord_count,
                "nepal_records": r.nepal_records,
                "broader_records": r.broader_records,
                "geographic_coverage": json.loads(r.geographic_coverage_json) if r.geographic_coverage_json else None,
                "license_breakdown": json.loads(r.license_breakdown_json) if r.license_breakdown_json else {},
                "missing_values": json.loads(r.missing_values_json) if r.missing_values_json else {},
                "cleaning_summary": r.cleaning_summary,
                "created_at": r.created_at,
            }
        )
    return {"items": items, "total": len(items)}


@data_router.get("/datasets")
def get_datasets_inventory(db: Session = Depends(get_db)) -> dict:
    """Return dataset inventory, Pl@ntNet-300K audit summary, and latest report status."""
    rows = db.query(DatasetInventory).order_by(DatasetInventory.id.asc()).all()
    items = [
        {
            "id": r.id,
            "code": r.code,
            "name": r.name,
            "domain": r.domain,
            "layer_type": r.layer_type,
            "source_name": r.source_name,
            "source_url": r.source_url,
            "license_summary": r.license_summary,
            "attribution": r.attribution,
            "file_path": r.file_path,
            "file_format": r.file_format,
            "file_size_bytes": r.file_size_bytes,
            "record_count": r.record_count,
            "nepal_record_count": r.nepal_record_count,
            "broader_record_count": r.broader_record_count,
            "status": r.status,
            "notes": r.notes,
            "last_updated_at": r.last_updated_at,
        }
        for r in rows
    ]

    data_dir = get_data_dir()
    plantnet_path = data_dir / "processed" / "images" / "plantnet300k_audit.json"
    plantnet_audit = (
        json.loads(plantnet_path.read_text(encoding="utf-8"))
        if plantnet_path.exists()
        else None
    )

    report_path = data_dir / "reports" / "dataset_inventory_report.json"
    inventory_report = (
        json.loads(report_path.read_text(encoding="utf-8"))
        if report_path.exists()
        else None
    )

    return {
        "items": items,
        "total": len(items),
        "plantnet_audit": plantnet_audit,
        "inventory_report": inventory_report,
    }


@data_router.post("/report")
def rebuild_inventory_report(db: Session = Depends(get_db)) -> dict:
    """Regenerate the Phase 2 dataset inventory Markdown and JSON reports."""
    return generate_dataset_inventory_report(db)
