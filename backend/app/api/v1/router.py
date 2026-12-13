"""API router for IAS Sentinel Nepal (mounted at /api and /api/v1)."""

from datetime import datetime, timezone
import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import func, text
from sqlalchemy.orm import Session, joinedload

from app.api.v1.climate_and_suitability_routes import climate_router
from app.api.v1.data_routes import data_router
from app.api.v1.identification_routes import id_router
from app.api.v1.map_and_report_routes import map_report_router
from app.api.v1.reports_and_knowledge_routes import reports_knowledge_router
from app.core.config import settings
from app.core.registry import INTEGRITY_PRINCIPLES, MODULES_REGISTRY
from app.db.session import get_db
from app.models.ai_models import ModelVersion
from app.models.climate import ClimateDataset, ClimateScenario, EnvironmentalRecord
from app.models.data_source import DataSource
from app.models.observation import Observation
from app.models.species import Species
from app.schemas.data_source import DataSourceListResponse, DataSourceRead
from app.schemas.observation import (
    ObservationCreate,
    ObservationListResponse,
    ObservationRead,
)
from app.schemas.species import SpeciesCreate, SpeciesListResponse, SpeciesRead
from app.schemas.system import HealthResponse, OverviewResponse
from app.services.data_cleaning import ROOT_DIR, get_data_dir, is_within_nepal_bbox
from app.services.early_warning_and_priority import (
    compute_investigation_priorities,
    generate_evidence_based_alerts,
)
from app.services.spatial_monitoring import get_district_coverage

router = APIRouter()
router.include_router(reports_knowledge_router)
router.include_router(data_router)
router.include_router(id_router)
router.include_router(map_report_router)
router.include_router(climate_router)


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


def _serialize_observation(obs: Observation) -> ObservationRead:
    return ObservationRead(
        id=obs.id,
        species_id=obs.species_id,
        species_scientific_name=obs.species.scientific_name,
        species_common_name=obs.species.common_name,
        source_type=obs.source_type,
        external_record_id=obs.external_record_id,
        latitude=obs.latitude,
        longitude=obs.longitude,
        coordinate_uncertainty_m=obs.coordinate_uncertainty_m,
        elevation_m=obs.elevation_m,
        province_or_district=obs.province_or_district,
        observed_at=obs.observed_at,
        verification_status=obs.verification_status,
        is_unverified_citizen=obs.is_unverified_citizen,
        notes=obs.notes,
        created_at=obs.created_at,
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
    env_count = db.query(func.count(EnvironmentalRecord.id)).scalar() or 0
    climate_ds_count = db.query(func.count(ClimateDataset.id)).scalar() or 0
    scenario_count = db.query(func.count(ClimateScenario.id)).filter(ClimateScenario.status == "available").scalar() or 0
    active_model = db.query(ModelVersion).filter(ModelVersion.is_active.is_(True)).first()
    sdm_model_count = (
        db.query(func.count(ModelVersion.id))
        .filter(ModelVersion.model_type == "habitat_suitability", ModelVersion.is_active.is_(True))
        .scalar()
        or 0
    )

    total_obs = verified_obs + unverified_obs
    district_cov = get_district_coverage(db) if total_obs > 0 else {"districts_with_observations": 0, "total_districts_in_layer": 73}
    districts_rep = int(district_cov.get("districts_with_observations", 0))
    total_dists = int(district_cov.get("total_districts_in_layer", 73))

    data_root = get_data_dir()
    eff_data = data_root if (data_root / "processed" / "sdm" / "sdm_evaluation_report.json").exists() else ROOT_DIR / "data"
    suit_avail = (eff_data / "processed" / "sdm" / "sdm_evaluation_report.json").exists() and sdm_model_count > 0

    top_prios: list[dict] = []
    recent_alerts: list[dict] = []
    if (eff_data / "processed" / "sdm" / "sdm_evaluation_report.json").exists():
        prio_res = compute_investigation_priorities(db, limit=5, data_dir=eff_data)
        top_prios = prio_res.get("priorities", [])[:5]
        al_res = generate_evidence_based_alerts(db, data_dir=eff_data)
        recent_alerts = al_res.get("alerts", [])[:5]

    obs_label = (
        f"{verified_obs} verified / {unverified_obs} unverified citizen"
        if total_obs > 0
        else "Data unavailable — awaiting GBIF/iNaturalist & citizen records"
    )
    climate_status = (
        f"{climate_ds_count} aligned dataset(s), {scenario_count} scenario(s) & {env_count} station records"
        if scenario_count > 0
        else (
            f"{env_count} Nepal baseline station record(s) ingested (NASA POWER / DEM)"
            if env_count > 0
            else "Data unavailable — climate raster & station ingestion pending"
        )
    )
    ai_status = (
        f"Active: {active_model.name} ({active_model.version_tag})"
        if active_model
        else "Not trained — AI plant identification pipeline pending"
    )
    ai_acc_label = (
        active_model.accuracy_notes
        if active_model and active_model.accuracy_notes
        else "Data unavailable (no trained or evaluated model yet)"
    )

    return OverviewResponse(
        project_name="IAS Sentinel Nepal",
        research_question=(
            "How could changing climate conditions influence the potential distribution "
            "of invasive alien plants in Nepal, and which locations should be monitored?"
        ),
        current_phase=settings.current_phase,
        phase_label="Phase 6 — Integrated Climate Change & Invasive Flora Platform",
        database_connected=db_ok,
        target_species_count=target_species,
        total_species_count=total_species,
        supported_plant_taxa_count=7806,
        verified_observations_count=verified_obs if total_obs > 0 else None,
        unverified_citizen_reports_count=unverified_obs if total_obs > 0 else None,
        districts_represented_count=districts_rep,
        total_nepal_districts=total_dists,
        climate_datasets_count=climate_ds_count,
        suitability_available=suit_avail,
        future_scenarios_count=max(0, scenario_count - 1) if scenario_count > 0 else 0,
        observation_status_label=obs_label,
        climate_baseline_status=climate_status,
        future_scenarios_status=(
            f"Active — {max(0, scenario_count - 1)} CMIP6 multi-GCM ensemble scenario(s) projected"
            if scenario_count > 1
            else "Data unavailable — CMIP6/SSP suitability projections not yet generated"
        ),
        ai_model_status=ai_status,
        ai_model_accuracy_label=ai_acc_label,
        data_sources_catalogued=sources_count,
        top_priorities_preview=top_prios,
        recent_alerts_preview=recent_alerts,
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
            "Observations reflect only real records stored in SQLite."
        ),
    )


@router.get("/species/{identifier}", response_model=SpeciesRead, tags=["Species"])
def get_species_by_id_or_slug(identifier: str, db: Session = Depends(get_db)) -> SpeciesRead:
    """Fetch detailed species profile by numeric ID or URL slug."""
    if identifier.isdigit():
        sp = db.query(Species).filter(Species.id == int(identifier)).first()
    else:
        sp = db.query(Species).filter(Species.slug == identifier).first()

    if not sp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Species '{identifier}' was not found.",
        )
    obs_count = (
        db.query(func.count(Observation.id))
        .filter(Observation.species_id == sp.id)
        .scalar()
        or 0
    )
    return _serialize_species(sp, obs_count)


@router.get("/species/{identifier}/profile", tags=["Species"])
def get_species_full_profile(identifier: str, db: Session = Depends(get_db)) -> dict:
    """Return full botanical dossier: observations, sample photos, suitability baseline, and CMIP6 scenarios."""
    if identifier.isdigit():
        sp = db.query(Species).filter(Species.id == int(identifier)).first()
    else:
        sp = db.query(Species).filter(Species.slug == identifier).first()
    if not sp:
        raise HTTPException(status_code=404, detail=f"Species '{identifier}' was not found.")

    obs_rows = db.query(Observation).filter(Observation.species_id == sp.id).all()
    nepal_obs = [o for o in obs_rows if o.is_nepal]
    verified_nepal = [o for o in nepal_obs if not o.is_unverified_citizen]
    unverified_nepal = [o for o in nepal_obs if o.is_unverified_citizen]

    data_root = get_data_dir()
    eff_data = data_root if (data_root / "processed" / "images" / "dataset").exists() else ROOT_DIR / "data"
    img_dir = eff_data / "processed" / "images" / "dataset" / sp.slug
    photos: list[str] = []
    if img_dir.exists():
        for p in sorted(img_dir.glob("*.jpg"))[:6]:
            photos.append(f"/api/species/{sp.slug}/photos/{p.name}")

    # Load SDM suitability & CMIP6 scenario breakdown if trained
    sdm_data_dir = data_root if (data_root / "processed" / "sdm" / "sdm_evaluation_report.json").exists() else ROOT_DIR / "data"
    eval_path = sdm_data_dir / "processed" / "sdm" / "sdm_evaluation_report.json"
    sdm_eval = None
    if eval_path.exists():
        with eval_path.open("r", encoding="utf-8") as f:
            rep = json.load(f)
        sdm_eval = next((m for m in rep.get("species_models", []) if m["slug"] == sp.slug), None)

    dist_path = sdm_data_dir / "processed" / "sdm" / f"{sp.slug}_district_summaries.json"
    top_current_districts: list[dict] = []
    if dist_path.exists():
        with dist_path.open("r", encoding="utf-8") as f:
            dmap = json.load(f)
        base_rows = [r for r in dmap.get("baseline", []) if r.get("data_sufficient")]
        base_rows.sort(key=lambda r: float(r.get("current_suitability_mean") or 0.0), reverse=True)
        top_current_districts = base_rows[:8]

    return {
        "species": _serialize_species(sp, len(obs_rows)).model_dump(),
        "photos": photos,
        "nepal_observations": {
            "total": len(nepal_obs),
            "verified": len(verified_nepal),
            "unverified": len(unverified_nepal),
            "global_total": len(obs_rows),
        },
        "suitability_model": sdm_eval,
        "top_baseline_districts": top_current_districts,
        "references": [
            f"GBIF Backbone Taxonomy (TaxonKey: {sp.gbif_taxon_key})" if sp.gbif_taxon_key else "GBIF Occurrence Archive",
            f"iNaturalist Community Observations (Taxon ID: {sp.inat_taxon_id})" if sp.inat_taxon_id else "iNaturalist Research-Grade Media",
            "CHELSA v2.1 Climatologies & CMIP6 Ensembles (Karger et al., CC BY 4.0)",
            "Copernicus DEM GLO-30 & Sentinel-2 Level-2A (ESA)",
        ],
        "disclaimer": (
            "Ecological notes derive strictly from verified platform taxonomy & Nepal datasets; "
            "habitat suitability models do not establish confirmed occurrence or invasion probability."
        ),
    }


@router.get("/species/{slug}/photos/{filename}", tags=["Species"])
def serve_species_sample_photo(slug: str, filename: str):
    """Serve verified reference botanical photos cleanly without exposing arbitrary paths."""
    safe_slug = Path(slug).name
    safe_name = Path(filename).name
    if safe_slug != slug or safe_name != filename or ".." in safe_name:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    data_root = get_data_dir()
    eff_data = data_root if (data_root / "processed" / "images" / "dataset").exists() else ROOT_DIR / "data"
    target = (eff_data / "processed" / "images" / "dataset" / safe_slug / safe_name).resolve()
    base_dir = (eff_data / "processed" / "images" / "dataset").resolve()
    if not str(target).startswith(str(base_dir)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Sample photograph not found.")
    return FileResponse(path=str(target), media_type="image/jpeg")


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


@router.get("/observations", response_model=ObservationListResponse, tags=["Observations"])
def list_observations(
    species_id: int | None = Query(default=None, gt=0),
    source_type: str | None = Query(default=None),
    unverified_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> ObservationListResponse:
    """List georeferenced plant observations stored in SQLite."""
    query = db.query(Observation).options(joinedload(Observation.species))
    if species_id is not None:
        query = query.filter(Observation.species_id == species_id)
    if source_type is not None:
        query = query.filter(Observation.source_type == source_type)
    if unverified_only:
        query = query.filter(Observation.is_unverified_citizen.is_(True))

    rows = query.order_by(Observation.created_at.desc(), Observation.id.desc()).all()
    items = [_serialize_observation(row) for row in rows]
    verified_count = sum(1 for item in items if not item.is_unverified_citizen)
    unverified_count = sum(1 for item in items if item.is_unverified_citizen)

    note = (
        f"{len(items)} record(s) persisted in SQLite ({verified_count} verified, "
        f"{unverified_count} unverified citizen)."
        if items
        else "Data unavailable — no plant observations have been recorded or ingested yet."
    )
    return ObservationListResponse(
        items=items,
        total=len(items),
        verified_count=verified_count,
        unverified_citizen_count=unverified_count,
        data_note=note,
    )


@router.post(
    "/observations",
    response_model=ObservationRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Observations"],
)
def create_observation(
    payload: ObservationCreate, db: Session = Depends(get_db)
) -> ObservationRead:
    """Store a georeferenced observation record without fabricating expert verification."""
    sp = db.query(Species).filter(Species.id == payload.species_id).first()
    if not sp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Species with id={payload.species_id} was not found.",
        )

    is_external_verified = payload.source_type in {"gbif_research_grade", "inat_research_grade", "herbarium_verified"}
    verification_status = (
        "verified_external_record"
        if is_external_verified
        else "unverified_citizen_report"
    )

    in_nepal = is_within_nepal_bbox(payload.latitude, payload.longitude)
    obs = Observation(
        species_id=payload.species_id,
        source_type=payload.source_type,
        external_record_id=payload.external_record_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        coordinate_uncertainty_m=payload.coordinate_uncertainty_m,
        elevation_m=payload.elevation_m,
        province_or_district=payload.province_or_district,
        country_code="NP" if in_nepal else None,
        is_nepal=in_nepal,
        observed_at=payload.observed_at,
        verification_status=verification_status,
        is_unverified_citizen=not is_external_verified,
        notes=payload.notes,
    )
    db.add(obs)
    db.commit()
    db.refresh(obs)
    obs_with_species = (
        db.query(Observation)
        .options(joinedload(Observation.species))
        .filter(Observation.id == obs.id)
        .first()
    )
    return _serialize_observation(obs_with_species)


@router.get("/data-sources", response_model=DataSourceListResponse, tags=["Data Sources"])
def list_data_sources(db: Session = Depends(get_db)) -> DataSourceListResponse:
    """List external biodiversity, climate, image, and geospatial datasets evaluated for Nepal."""
    rows = db.query(DataSource).order_by(DataSource.id.asc()).all()
    items = [DataSourceRead.model_validate(row) for row in rows]
    return DataSourceListResponse(items=items, total=len(items))
