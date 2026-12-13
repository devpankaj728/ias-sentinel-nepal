"""Phase 3 AI Plant Identification, History, Human Verification, and Model Registry API routes."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.ai_models import IdentificationResult, ModelVersion, UploadedImage
from app.models.citizen import VerificationRecord
from app.services import plant_identification as pi_svc
from app.services.plant_identification import (
    ROOT_DIR,
    get_evaluation_report,
    identify_plant_image,
    serialize_identification_record,
)

id_router = APIRouter(tags=["AI Plant Identification"])


class HumanVerificationRequest(BaseModel):
    reviewer_name: str = Field(..., min_length=2, max_length=160)
    reviewer_role: str = Field(default="Botanist / Field Reviewer", max_length=120)
    decision: str = Field(..., pattern="^(confirmed|rejected|needs_more_evidence)$")
    notes: str | None = None


@id_router.post("/identify")
async def identify_plant(
    file: UploadFile = File(...),
    latitude: float | None = Form(default=None),
    longitude: float | None = Form(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Run two-tier plant recognition and invasive species screening on an uploaded image."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An image file is required.",
        )
    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )
    if not pi_svc.is_model_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI identification model artifacts are not trained or loaded yet.",
        )

    try:
        return pi_svc.identify_plant_image(
            db,
            filename=file.filename,
            mime_type=file.content_type or "image/jpeg",
            file_bytes=content,
            latitude=latitude,
            longitude=longitude,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Plant identification failed: {exc}",
        ) from exc


@id_router.get("/identifications")
def list_identifications(limit: int = 30, db: Session = Depends(get_db)) -> dict:
    """List recent AI plant identification records and their human verification state."""
    rows = (
        db.query(IdentificationResult)
        .order_by(IdentificationResult.id.desc())
        .limit(min(limit, 100))
        .all()
    )
    items = [serialize_identification_record(db=db, id_row=row) for row in rows]
    return {"items": items, "total": len(items)}


@id_router.get("/identifications/{identification_id}/image")
def get_identification_image(identification_id: int, db: Session = Depends(get_db)) -> FileResponse:
    """Serve the stored preview image for an identification record."""
    id_row = db.query(IdentificationResult).filter(IdentificationResult.id == identification_id).first()
    if not id_row:
        raise HTTPException(status_code=404, detail="Identification record not found.")
    img_row = db.query(UploadedImage).filter(UploadedImage.id == id_row.uploaded_image_id).first()
    if not img_row:
        raise HTTPException(status_code=404, detail="Uploaded image record not found.")

    p = Path(img_row.storage_path)
    abs_path = p if p.is_absolute() else ROOT_DIR / p
    if not abs_path.exists():
        raise HTTPException(status_code=404, detail="Stored image file is missing on disk.")
    return FileResponse(abs_path, media_type="image/jpeg")


@id_router.post("/identifications/{identification_id}/verify")
def verify_identification(
    identification_id: int,
    payload: HumanVerificationRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Record a human expert verification decision for an AI identification."""
    id_row = db.query(IdentificationResult).filter(IdentificationResult.id == identification_id).first()
    if not id_row:
        raise HTTPException(status_code=404, detail="Identification record not found.")

    ver = VerificationRecord(
        reviewer_name=payload.reviewer_name,
        reviewer_role=payload.reviewer_role,
        decision=payload.decision,
        evidence_notes=f"identification_id:{identification_id} | {payload.notes or 'No additional notes'}",
        verified_at=datetime.now(timezone.utc),
    )
    db.add(ver)
    db.commit()
    db.refresh(ver)
    return serialize_identification_record(db=db, id_row=id_row)


@id_router.get("/models")
def get_model_versions_and_evaluation(db: Session = Depends(get_db)) -> dict:
    """Return registered AI model versions and real held-out evaluation metrics."""
    models = db.query(ModelVersion).order_by(ModelVersion.id.desc()).all()
    eval_report = get_evaluation_report()
    return {
        "model_ready": pi_svc.is_model_ready(),
        "models": [
            {
                "id": m.id,
                "name": m.name,
                "model_type": m.model_type,
                "version_tag": m.version_tag,
                "framework": m.framework,
                "backbone_or_algorithm": m.backbone_or_algorithm,
                "supported_taxa_count": m.supported_taxa_count,
                "training_dataset": m.training_dataset,
                "evaluation_status": m.evaluation_status,
                "accuracy_notes": m.accuracy_notes,
                "is_active": m.is_active,
                "created_at": m.created_at,
            }
            for m in models
        ],
        "evaluation_report": eval_report,
    }
