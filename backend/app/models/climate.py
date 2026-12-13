"""ORM models for climate datasets, CMIP6/SSP scenarios, and environmental records."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ClimateDataset(Base):
    """Catalogues ingested or staged climate/geospatial raster and station datasets."""

    __tablename__ = "climate_datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    data_source_id: Mapped[int | None] = mapped_column(
        ForeignKey("data_sources.id"), nullable=True, index=True
    )
    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    variable_group: Mapped[str] = mapped_column(String(120), nullable=False)
    spatial_resolution: Mapped[str | None] = mapped_column(String(80), nullable=True)
    temporal_coverage: Mapped[str | None] = mapped_column(String(120), nullable=True)
    license_summary: Mapped[str] = mapped_column(String(240), nullable=False)
    local_storage_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    ingestion_status: Mapped[str] = mapped_column(
        String(80), default="pending_ingestion", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class ClimateScenario(Base):
    """Historical baseline and future CMIP6/SSP scenario definitions."""

    __tablename__ = "climate_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int | None] = mapped_column(
        ForeignKey("climate_datasets.id"), nullable=True, index=True
    )
    gcm_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    ssp_pathway: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    time_horizon: Mapped[str] = mapped_column(String(64), nullable=False)
    is_baseline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    scenario_label: Mapped[str] = mapped_column(String(160), nullable=False)
    uncertainty_caveat: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="planned", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class EnvironmentalRecord(Base):
    """Site-level or grid-cell environmental variables extracted for Nepal locations."""

    __tablename__ = "environmental_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    dataset_id: Mapped[int | None] = mapped_column(
        ForeignKey("climate_datasets.id"), nullable=True, index=True
    )
    scenario_id: Mapped[int | None] = mapped_column(
        ForeignKey("climate_scenarios.id"), nullable=True, index=True
    )
    latitude: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    longitude: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    elevation_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_label: Mapped[str | None] = mapped_column(String(160), nullable=True)
    mean_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    min_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    temp_seasonality: Mapped[float | None] = mapped_column(Float, nullable=True)
    annual_precip_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    seasonal_precip_mm: Mapped[float | None] = mapped_column(Float, nullable=True)
    land_cover_class: Mapped[str | None] = mapped_column(String(120), nullable=True)
    recorded_period: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
