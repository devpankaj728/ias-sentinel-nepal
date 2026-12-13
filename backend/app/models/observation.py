"""Plant observation ORM model prepared for verified and citizen records."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Observation(Base):
    """Georeferenced observation record.

    Enforces clear separation between verified scientific records (e.g., GBIF/iNaturalist
    research-grade) and unverified citizen science reports.
    """

    __tablename__ = "observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    species_id: Mapped[int] = mapped_column(ForeignKey("species.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    external_record_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    coordinate_uncertainty_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    elevation_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    province_or_district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    country_code: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    is_nepal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    license: Mapped[str | None] = mapped_column(String(160), nullable=True)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)
    dataset_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(64),
        default="unverified_citizen_report",
        nullable=False,
        index=True,
    )
    is_unverified_citizen: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    species = relationship("Species", back_populates="observations")
