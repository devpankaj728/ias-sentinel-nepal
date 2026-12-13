"""ORM models for citizen science field reports and expert verification audit logs."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class CitizenReport(Base):
    """Unverified citizen submission workflow separated from confirmed records."""

    __tablename__ = "citizen_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    report_ref: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    reported_species_id: Mapped[int | None] = mapped_column(
        ForeignKey("species.id"), nullable=True, index=True
    )
    reported_species_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    uploaded_image_id: Mapped[int | None] = mapped_column(
        ForeignKey("uploaded_images.id"), nullable=True, index=True
    )
    observation_id: Mapped[int | None] = mapped_column(
        ForeignKey("observations.id"), nullable=True, index=True
    )
    reporter_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location_description: Mapped[str | None] = mapped_column(String(240), nullable=True)
    province_or_district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    province_name: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    district_name: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    photo_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    photo_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    allow_photo_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    field_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(64), default="unverified_citizen_report", nullable=False, index=True
    )
    is_unverified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class VerificationRecord(Base):
    """Audit trail of expert or curator verification decisions without fabrication."""

    __tablename__ = "verification_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    citizen_report_id: Mapped[int | None] = mapped_column(
        ForeignKey("citizen_reports.id"), nullable=True, index=True
    )
    observation_id: Mapped[int | None] = mapped_column(
        ForeignKey("observations.id"), nullable=True, index=True
    )
    corrected_species_id: Mapped[int | None] = mapped_column(
        ForeignKey("species.id"), nullable=True, index=True
    )
    reviewer_name: Mapped[str] = mapped_column(String(160), nullable=False)
    reviewer_role: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decision: Mapped[str] = mapped_column(String(64), default="pending", nullable=False, index=True)
    evidence_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
