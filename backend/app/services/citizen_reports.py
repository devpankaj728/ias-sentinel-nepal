"""Citizen reporting submission, duplicate prevention, privacy masking, and authorized expert review."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.models.citizen import CitizenReport, VerificationRecord
from app.models.observation import Observation
from app.models.species import Species
from app.services.data_cleaning import get_data_dir, is_within_nepal_bbox, to_rel_path
from app.services.spatial_monitoring import find_nepal_admin, nearest_protected_area

ROOT_DIR = Path(__file__).resolve().parents[3]
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _mask_reporter_identity(raw_label: str | None) -> str:
    """Protect citizen privacy: never return full emails, phones, or raw identity strings."""
    if not raw_label or not raw_label.strip():
        return "Anonymous Citizen Observer"
    cleaned = raw_label.strip()
    if "@" in cleaned:
        prefix = cleaned.split("@", 1)[0]
        return f"Citizen ({prefix[:2]}***)"
    if len(cleaned) <= 2:
        return "Citizen Observer"
    return f"Citizen ({cleaned[0]}***{cleaned[-1]})"


def serialize_citizen_report(db: Session, rep: CitizenReport) -> dict[str, Any]:
    sp = db.query(Species).filter(Species.id == rep.reported_species_id).first() if rep.reported_species_id else None
    reviews = (
        db.query(VerificationRecord)
        .filter(VerificationRecord.citizen_report_id == rep.id)
        .order_by(VerificationRecord.id.desc())
        .all()
    )
    pa_info = (
        nearest_protected_area(rep.latitude, rep.longitude)
        if is_within_nepal_bbox(rep.latitude, rep.longitude)
        else None
    )

    return {
        "id": rep.id,
        "report_ref": rep.report_ref or f"IAS-NP-{rep.id:04d}",
        "reported_species_id": rep.reported_species_id,
        "reported_species_name": sp.scientific_name if sp else (rep.reported_species_name or "Unknown"),
        "reported_common_name": sp.common_name if sp else (rep.reported_species_name or "Unknown"),
        "observation_id": rep.observation_id,
        "reporter_display": _mask_reporter_identity(rep.reporter_label),
        "latitude": round(rep.latitude, 4),  # Masked precision for public privacy
        "longitude": round(rep.longitude, 4),
        "province": rep.province_name,
        "district": rep.district_name,
        "location_summary": (
            ", ".join(p for p in [rep.district_name, rep.province_name] if p) or "Nepal"
        ),
        "observed_at": rep.observed_at,
        "field_notes": rep.field_notes,
        "allow_photo_public": rep.allow_photo_public,
        "photo_url": f"/api/reports/{rep.id}/photo" if (rep.photo_path and rep.allow_photo_public) else None,
        "has_photo": bool(rep.photo_path),
        "verification_status": rep.verification_status,
        "is_unverified": rep.is_unverified,
        "nearest_protected_area": pa_info,
        "review_history": [
            {
                "id": r.id,
                "decision": r.decision,
                "reviewer_name": r.reviewer_name,
                "reviewer_role": r.reviewer_role,
                "corrected_species_id": r.corrected_species_id,
                "evidence_notes": r.evidence_notes,
                "verified_at": r.verified_at,
            }
            for r in reviews
        ],
        "created_at": rep.created_at,
    }


def submit_citizen_report(
    db: Session,
    *,
    species_id: int | None,
    reported_species_name: str | None,
    latitude: float,
    longitude: float,
    province: str | None,
    district: str | None,
    location_description: str | None,
    observed_at_str: str | None,
    notes: str | None,
    reporter_label: str | None,
    allow_photo_public: bool = True,
    photo_filename: str | None = None,
    photo_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Validate, deduplicate, and store an unverified citizen field report."""
    if not (-90.0 <= latitude <= 90.0) or not (-180.0 <= longitude <= 180.0):
        raise ValueError("Coordinates are outside valid WGS84 latitude/longitude bounds.")
    if latitude == 0.0 and longitude == 0.0:
        raise ValueError("Null-island (0.0, 0.0) coordinates are not permitted.")

    if species_id is not None:
        sp = db.query(Species).filter(Species.id == species_id).first()
        if not sp:
            raise ValueError(f"Species with id={species_id} was not found.")
        species_name_clean = sp.scientific_name
    else:
        species_name_clean = (reported_species_name or "Unknown").strip() or "Unknown"

    obs_dt: datetime | None = None
    if observed_at_str and observed_at_str.strip():
        try:
            obs_dt = datetime.fromisoformat(observed_at_str.strip().replace("Z", "+00:00"))
            if obs_dt.tzinfo is None:
                obs_dt = obs_dt.replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise ValueError(f"Invalid observation date format: {exc}") from exc

    # Image validation & SHA256 duplicate check
    photo_rel: str | None = None
    photo_sha: str | None = None
    if photo_bytes is not None:
        if len(photo_bytes) == 0:
            raise ValueError("Uploaded photo file is empty.")
        if len(photo_bytes) > MAX_UPLOAD_BYTES:
            raise ValueError("Uploaded photo exceeds 10 MB limit.")
        ext = Path(photo_filename or "photo.jpg").suffix.lower()
        if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise ValueError(f"Unsupported image extension '{ext}'. Allowed: .jpg, .jpeg, .png, .webp.")

        photo_sha = hashlib.sha256(photo_bytes).hexdigest()
        existing_photo_dup = (
            db.query(CitizenReport)
            .filter(CitizenReport.photo_sha256 == photo_sha)
            .first()
        )
        if existing_photo_dup:
            raise ValueError(
                f"Duplicate submission blocked: an identical photograph was already submitted under {existing_photo_dup.report_ref}."
            )

        try:
            with Image.open(io.BytesIO(photo_bytes)) as img:
                img_rgb = ImageOps.exif_transpose(img).convert("RGB")
                img_rgb.load()
        except Exception as exc:
            raise ValueError(f"Invalid or unreadable image file: {exc}") from exc

        upload_dir = get_data_dir() / "uploads" / "reports"
        upload_dir.mkdir(parents=True, exist_ok=True)
        ts_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest_path = upload_dir / f"report_{ts_tag}_{photo_sha[:12]}.jpg"
        img_rgb.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
        img_rgb.save(dest_path, format="JPEG", quality=90)
        photo_rel = to_rel_path(dest_path)

    # Spatial-temporal duplicate guard (~50m & same species & same date)
    for existing in db.query(CitizenReport).all():
        same_sp = (existing.reported_species_id == species_id) and (
            (existing.reported_species_name or "").lower() == species_name_clean.lower()
        )
        near_coords = (
            abs(existing.latitude - latitude) < 0.0005
            and abs(existing.longitude - longitude) < 0.0005
        )
        same_date = (
            existing.observed_at is not None
            and obs_dt is not None
            and existing.observed_at.date() == obs_dt.date()
        )
        if same_sp and near_coords and same_date:
            raise ValueError(
                f"Duplicate report detected near these coordinates on the same date ({existing.report_ref})."
            )

    # Spatial admin enrichment
    admin = find_nepal_admin(latitude, longitude) if is_within_nepal_bbox(latitude, longitude) else {"province": None, "district": None}
    prov_final = (province or "").strip() or admin["province"]
    dist_final = (district or "").strip() or admin["district"]

    rep = CitizenReport(
        reported_species_id=species_id,
        reported_species_name=species_name_clean,
        reporter_label=reporter_label.strip() if reporter_label else None,
        latitude=latitude,
        longitude=longitude,
        location_description=location_description.strip() if location_description else None,
        province_or_district=", ".join(p for p in [dist_final, prov_final] if p) or None,
        province_name=prov_final,
        district_name=dist_final,
        photo_path=photo_rel,
        photo_sha256=photo_sha,
        allow_photo_public=bool(allow_photo_public),
        observed_at=obs_dt,
        field_notes=notes.strip() if notes else None,
        verification_status="unverified_citizen_report",
        is_unverified=True,
    )
    db.add(rep)
    db.flush()
    rep.report_ref = f"IAS-NP-{datetime.now(timezone.utc).year}-{rep.id:04d}"
    db.commit()
    db.refresh(rep)
    return serialize_citizen_report(db, rep)


def review_citizen_report(
    db: Session,
    *,
    report_id: int,
    decision: str,
    reviewer_name: str,
    reviewer_role: str,
    corrected_species_id: int | None = None,
    expert_notes: str | None = None,
) -> dict[str, Any]:
    """Apply an authorized expert verification decision and record audit history."""
    rep = db.query(CitizenReport).filter(CitizenReport.id == report_id).first()
    if not rep:
        raise LookupError(f"Citizen report id={report_id} not found.")

    if corrected_species_id is not None:
        sp = db.query(Species).filter(Species.id == corrected_species_id).first()
        if not sp:
            raise ValueError(f"Corrected species_id={corrected_species_id} not found.")
        rep.reported_species_id = sp.id
        rep.reported_species_name = sp.scientific_name

    now_utc = datetime.now(timezone.utc)
    if decision in {"approve", "correct_identification"}:
        if rep.reported_species_id is None:
            raise ValueError(
                "Approving a report requires a linked registered species (supply corrected_species_id)."
            )
        rep.verification_status = "approved"
        rep.is_unverified = False

        # Promote to verified Observation record if not already linked
        if rep.observation_id is None:
            obs = Observation(
                species_id=rep.reported_species_id,
                source_type="citizen_report_verified",
                external_record_id=rep.report_ref,
                latitude=rep.latitude,
                longitude=rep.longitude,
                province_or_district=rep.province_or_district,
                country_code="NP" if is_within_nepal_bbox(rep.latitude, rep.longitude) else None,
                is_nepal=is_within_nepal_bbox(rep.latitude, rep.longitude),
                license="Citizen observation (expert verified)",
                attribution=f"Verified by {reviewer_name}",
                dataset_name="IAS Sentinel Nepal Citizen Monitoring",
                observed_at=rep.observed_at or rep.created_at,
                verification_status="expert_verified_citizen_report",
                is_unverified_citizen=False,
                notes=rep.field_notes,
            )
            db.add(obs)
            db.flush()
            rep.observation_id = obs.id
        else:
            existing_obs = db.query(Observation).filter(Observation.id == rep.observation_id).first()
            if existing_obs:
                existing_obs.species_id = rep.reported_species_id
                existing_obs.verification_status = "expert_verified_citizen_report"
                existing_obs.is_unverified_citizen = False
    elif decision == "reject":
        rep.verification_status = "rejected"
        rep.is_unverified = True
    elif decision == "request_more_info":
        rep.verification_status = "needs_more_info"
        rep.is_unverified = True
    else:
        raise ValueError(f"Unsupported review decision '{decision}'.")

    ver_rec = VerificationRecord(
        citizen_report_id=rep.id,
        observation_id=rep.observation_id,
        corrected_species_id=corrected_species_id,
        reviewer_name=reviewer_name.strip(),
        reviewer_role=reviewer_role.strip() if reviewer_role else "Authorized Reviewer",
        decision=decision,
        evidence_notes=expert_notes.strip() if expert_notes else None,
        verified_at=now_utc,
    )
    db.add(ver_rec)
    db.commit()
    db.refresh(rep)
    return serialize_citizen_report(db, rep)
