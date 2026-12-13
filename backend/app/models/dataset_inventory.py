"""ORM models for Phase 2 dataset inventory and data-quality reports."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class DatasetInventory(Base):
    """Tracks raw, processed, uploaded, and catalogued datasets in the project."""

    __tablename__ = "dataset_inventory"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    layer_type: Mapped[str] = mapped_column(String(40), nullable=False)  # raw, processed, uploaded, metadata
    source_name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(300), nullable=True)
    license_summary: Mapped[str] = mapped_column(String(240), nullable=False)
    attribution: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    file_format: Mapped[str | None] = mapped_column(String(40), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    nepal_record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    broader_record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="catalogued", nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class DataQualityReport(Base):
    """Persisted data-cleaning and validation report for each processed dataset."""

    __tablename__ = "data_quality_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_code: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    dataset_name: Mapped[str] = mapped_column(String(200), nullable=False)
    total_raw_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    valid_cleaned_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicates_removed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invalid_coordinates_removed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    taxonomic_mismatches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_date_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_coord_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    nepal_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    broader_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    geographic_coverage_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    license_breakdown_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_values_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    cleaning_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
