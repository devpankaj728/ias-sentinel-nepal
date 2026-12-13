"""API v1 router for IAS Sentinel Nepal."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.registry import INTEGRITY_PRINCIPLES, MODULES_REGISTRY
from app.db.session import get_db
from app.models.data_source import DataSource
from app.models.observation import Observation
from app.models.species import Species
from app.schemas.data_source import DataSourceListResponse, DataSourceRead
from app.schemas.species import SpeciesCreate, SpeciesListResponse, SpeciesRead
from app.schemas.system import HealthResponse, OverviewResponse

router = APIRouter()


def _serialize_species(sp: Species, obs_count: int) -> SpeciesRead:
    obs_status = (
        f"{obs_count} ingested record(s)"
        if obs_count > 0
        else "Data unavailable (no observations ingested yet)"
    )
    return SpeciesRead(
        id=sp.id,
        slug=sp.slug,
        common_name=sp.common_name,
        nepali_name=sp.nepali_name,
        scientific_name=sp.scientific_name,
        family=sp.family,
        taxonomic_status=sp.taxonomic_status,
        gbif_taxon_key=sp.gbif_taxon_key,
        inat_taxon_id=sp.inat_taxon_id,
        is_target_invasive=sp.is_target_invasive,
        priority_tier=sp.priority_tier,
        native_region=sp.native_region,
        ecology_summary=sp.ecology_summary,
        habitat_notes=sp.habitat_notes,
        elevation_notes=sp.elevation_notes,
        metadata_source=sp.metadata_source,
        observation_count=obs_count,
        observation_data_status=obs_status,
        created_at=sp.created_at,
    )


@router.get("/health", response_model=HealthResponse, tags=["System"])
def get_health(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify API and SQLite database connectivity."""
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        database_connected=db_ok,
        environment=settings.environment,
        current_phase=settings.current_phase,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/overview", response_model=OverviewResponse, tags=["System"])
def get_overview(db: Session = Depends(get_db)) -> OverviewResponse:
    """Return honest, database-backed system overview and module readiness."""
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    total_species = db.query(func.count(Species.id)).scalar() or 0
    target_species = (
        db.query(func.count(Species.id))
        .filter(Species.is_target_invasive.is_(True))
        .scalar()
        or 0
    )
    verified_obs = (
        db.query(func.count(Observation.id))
        .filter(Observation.is_unverified_citizen.is_(False))
        .scalar()
        or 0
    )
    unverified_obs = (
        db.query(func.count(Observation.id))
        .filter(Observation.is_unverified_citizen.is_(True))
        .scalar()
        or 0
    )
    sources_count = db.query(func.count(DataSource.id)).scalar() or 0

    total_obs = verified_obs + unverified_obs
    obs_label = (
        f"{verified_obs} verified / {unverified_obs} unverified citizen"
        if total_obs > 0
        else "Data unavailable — awaiting Phase 3 GBIF/iNaturalist & citizen ingestion"
    )

    return OverviewResponse(
        project_name="IAS Sentinel Nepal",
        research_question=(
            "How could changing climate conditions influence the potential distribution "
            "of invasive alien plants in Nepal, and which locations should be monitored?"
        ),
        current_phase=settings.current_phase,
        phase_label="Phase 1 — Foundation, Database Schema, API & Scientific Shell",
        database_connected=db_ok,
        target_species_count=target_species,
        total_species_count=total_species,
        verified_observations_count=verified_obs if total_obs > 0 else None,
        unverified_citizen_reports_count=unverified_obs if total_obs > 0 else None,
        observation_status_label=obs_label,
        climate_baseline_status="Data unavailable — climate raster & station ingestion begins in Phase 4",
        future_scenarios_status="Data unavailable — CMIP6/SSP comparison begins in Phase 5",
        ai_model_status="Not initialized — AI plant identification pipeline begins in Phase 2",
        ai_model_accuracy_label="Data unavailable (no trained or evaluated model yet)",
        data_sources_catalogued=sources_count,
        modules=MODULES_REGISTRY,
        integrity_principles=INTEGRITY_PRINCIPLES,
    )


@router.get("/species", response_model=SpeciesListResponse, tags=["Species"])
def list_species(
    target_only: bool = Query(default=False, description="Filter to target invasive species only"),
    db: Session = Depends(get_db),
) -> SpeciesListResponse:
    """List plant species registered in the platform."""
    query = db.query(Species)
    if target_only:
        query = query.filter(Species.is_target_invasive.is_(True))
    species_rows = query.order_by(Species.id.asc()).all()

    counts_rows = (
        db.query(Observation.species_id, func.count(Observation.id))
        .group_by(Observation.species_id)
        .all()
    )
    counts_map = {sp_id: cnt for sp_id, cnt in counts_rows}

    items = [_serialize_species(sp, counts_map.get(sp.id, 0)) for sp in species_rows]
    target_count = sum(1 for sp in items if sp.is_target_invasive)

    return SpeciesListResponse(
        items=items,
        total=len(items),
        target_invasive_count=target_count,
        data_note=(
            "Taxonomic metadata is seeded from GBIF Backbone & iNaturalist references. "
            "Occurrence records will populate in Phase 3 without synthetic placeholders."
        ),
    )


@router.get("/species/{slug}", response_model=SpeciesRead, tags=["Species"])
def get_species_by_slug(slug: str, db: Session = Depends(get_db)) -> SpeciesRead:
    """Fetch detailed species profile by URL slug."""
    sp = db.query(Species).filter(Species.slug == slug).first()
    if not sp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Species with slug '{slug}' was not found.",
        )
    obs_count = (
        db.query(func.count(Observation.id))
        .filter(Observation.species_id == sp.id)
        .scalar()
        or 0
    )
    return _serialize_species(sp, obs_count)


@router.post(
    "/species",
    response_model=SpeciesRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Species"],
)
def create_species(payload: SpeciesCreate, db: Session = Depends(get_db)) -> SpeciesRead:
    """Register an additional invasive or reference plant species dynamically."""
    existing = (
        db.query(Species)
        .filter(
            (Species.slug == payload.slug)
            | (Species.scientific_name == payload.scientific_name)
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A species with this slug or scientific_name already exists.",
        )

    sp = Species(**payload.model_dump())
    db.add(sp)
    db.commit()
    db.refresh(sp)
    return _serialize_species(sp, 0)


@router.get("/data-sources", response_model=DataSourceListResponse, tags=["Data Sources"])
def list_data_sources(db: Session = Depends(get_db)) -> DataSourceListResponse:
    """List external biodiversity, climate, image, and geospatial datasets evaluated for Nepal."""
    rows = db.query(DataSource).order_by(DataSource.id.asc()).all()
    items = [DataSourceRead.model_validate(row) for row in rows]
    return DataSourceListResponse(items=items, total=len(items))
