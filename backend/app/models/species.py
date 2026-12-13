"""Extensible invasive and reference plant species ORM model."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Species(Base):
    """Plant species tracked or screened by IAS Sentinel Nepal.

    Designed so new invasive or non-target plant species can be added
    without altering the database schema.
    """

    __tablename__ = "species"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    common_name: Mapped[str] = mapped_column(String(160), nullable=False)
    nepali_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    scientific_name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    family: Mapped[str] = mapped_column(String(120), nullable=False)
    taxonomic_status: Mapped[str] = mapped_column(String(64), default="accepted", nullable=False)
    gbif_taxon_key: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    inat_taxon_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    is_target_invasive: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    priority_tier: Mapped[str] = mapped_column(String(40), default="target_initial", nullable=False)
    native_region: Mapped[str | None] = mapped_column(String(200), nullable=True)
    ecology_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    habitat_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    elevation_notes: Mapped[str | None] = mapped_column(String(200), nullable=True)
    metadata_source: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    observations = relationship("Observation", back_populates="species", cascade="all, delete-orphan")
