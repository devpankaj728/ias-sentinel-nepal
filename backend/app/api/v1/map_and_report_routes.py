"""Phase 4 API routes for Nepal Distribution Map, Protected Areas, Citizen Reports, and Expert Review."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.citizen import CitizenReport
from app.services.citizen_reports import (
    ROOT_DIR,
    review_citizen_report,
    serialize_citizen_report,
    submit_citizen_report,
)
from app.services.spatial_monitoring import (
    get_boundary_geojson,
    get_district_coverage,
    get_map_observations,
    get_map_statistics,
    get_protected_areas_monitoring,
)

map_report_router = APIRouter(tags=["Map & Field Monitoring"])


class ReportReviewPayload(BaseModel):
    decision: str = Field(
        ...,
        pattern="^(approve|reject|request_more_info|correct_identification)$",
    )
    reviewer_name: str = Field(..., min_length=2, max_length=160)
    reviewer_role: str = Field(default="Authorized Botanical Reviewer", max_length=120)
    corrected_species_id: int | None = Field(default=None, gt=0)
    expert_notes: str | None = None


@map_report_router.get("/map/observations")
def map_observations(
    species_id: int | None = Query(default=None, gt=0),
    province: str | None = Query(default=None),
    district: str | None = Query(default=None),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    verification_category: str | None = Query(
        default=None, pattern="^(verified|unverified_report|ai_suggestion)$"
    ),
    source_type: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return filtered Nepal occurrence markers categorized cleanly into 3 verification tiers."""
    return get_map_observations(
        db,
        species_id=species_id,
        province=province,
        district=district,
        date_from=date_from,
        date_to=date_to,
        verification_category=verification_category,
        source_type=source_type,
        include_non_nepal=False,
    )


@map_report_router.get("/map/protected-areas")
def map_protected_areas() -> dict[str, Any]:
    """Return Nepal protected-area polygon GeoJSON boundaries."""
    return get_boundary_geojson("protected_areas")


@map_report_router.get("/map/boundaries")
def map_admin_boundaries(
    level: str = Query(default="adm1", pattern="^(adm0|adm1|adm2)$"),
) -> dict[str, Any]:
    """Return simplified Nepal ADM0 (national), ADM1 (provinces), or ADM2 (districts) GeoJSON."""
    return get_boundary_geojson(level)


@map_report_router.get("/map/statistics")
def map_statistics(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return monitoring dashboard statistics across Nepal provinces, districts, and trends."""
    return get_map_statistics(db)


@map_report_router.get("/map/districts")
def map_districts(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return per-district observation coverage and survey-gap analysis."""
    return get_district_coverage(db)


@map_report_router.get("/protected-areas/monitoring")
def protected_areas_monitoring(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return protected-area proximity counts and nearest-observation distances."""
    return get_protected_areas_monitoring(db)


@map_report_router.post("/reports", status_code=status.HTTP_201_CREATED)
async def create_citizen_report(
    latitude: float = Form(...),
    longitude: float = Form(...),
    species_id: int | None = Form(default=None),
    reported_species_name: str | None = Form(default="Unknown"),
    province: str | None = Form(default=None),
    district: str | None = Form(default=None),
    location_description: str | None = Form(default=None),
    observed_at: str | None = Form(default=None),
    notes: str | None = Form(default=None),
    reporter_label: str | None = Form(default=None),
    allow_photo_public: bool = Form(default=True),
    photo: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Submit a citizen field report (always stored as unverified until authorized review)."""
    photo_bytes: bytes | None = None
    photo_filename: str | None = None
    if photo is not None and photo.filename:
        photo_bytes = await photo.read()
        photo_filename = photo.filename

    try:
        return submit_citizen_report(
            db,
            species_id=species_id,
            reported_species_name=reported_species_name,
            latitude=latitude,
            longitude=longitude,
            province=province,
            district=district,
            location_description=location_description,
            observed_at_str=observed_at,
            notes=notes,
            reporter_label=reporter_label,
            allow_photo_public=allow_photo_public,
            photo_filename=photo_filename,
            photo_bytes=photo_bytes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@map_report_router.get("/reports")
def list_citizen_reports(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """List citizen reports with masked reporter identity for privacy."""
    query = db.query(CitizenReport)
    if status_filter:
        query = query.filter(CitizenReport.verification_status == status_filter)
    rows = query.order_by(CitizenReport.id.desc()).all()
    items = [serialize_citizen_report(db, r) for r in rows]
    return {"items": items, "total": len(items)}


@map_report_router.get("/reports/{report_id}")
def get_citizen_report(report_id: int, db: Session = Depends(get_db)) -> dict[str, Any]:
    """Fetch citizen report detail and full verification audit history."""
    rep = db.query(CitizenReport).filter(CitizenReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail=f"Citizen report id={report_id} not found.")
    return serialize_citizen_report(db, rep)


@map_report_router.get("/reports/{report_id}/photo")
def get_citizen_report_photo(report_id: int, db: Session = Depends(get_db)) -> FileResponse:
    """Serve citizen report photograph only if permitted by privacy flag."""
    rep = db.query(CitizenReport).filter(CitizenReport.id == report_id).first()
    if not rep or not rep.photo_path:
        raise HTTPException(status_code=404, detail="Report photo not found.")
    if not rep.allow_photo_public:
        raise HTTPException(status_code=403, detail="Photo visibility restricted by submitter.")
    p = Path(rep.photo_path)
    abs_path = p if p.is_absolute() else ROOT_DIR / p
    if not abs_path.exists():
        raise HTTPException(status_code=404, detail="Stored report photo file missing on disk.")
    return FileResponse(abs_path, media_type="image/jpeg")


@map_report_router.put("/reports/{report_id}/review")
def review_report(
    report_id: int,
    payload: ReportReviewPayload,
    x_reviewer_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Authorized expert verification endpoint (requires valid X-Reviewer-Token)."""
    if not x_reviewer_token or x_reviewer_token != settings.expert_review_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Expert verification requires a valid authorized X-Reviewer-Token header.",
        )

    try:
        return review_citizen_report(
            db,
            report_id=report_id,
            decision=payload.decision,
            reviewer_name=payload.reviewer_name,
            reviewer_role=payload.reviewer_role,
            corrected_species_id=payload.corrected_species_id,
            expert_notes=payload.expert_notes,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
