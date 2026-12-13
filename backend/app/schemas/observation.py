"""Pydantic schemas for plant observations."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class ObservationCreate(BaseModel):
    """Payload to record a georeferenced plant observation or unverified citizen report."""

    species_id: int = Field(..., gt=0)
    source_type: str = Field(
        default="citizen_report",
        min_length=2,
        max_length=64,
        description="e.g., citizen_report, gbif, inaturalist, field_survey",
    )
    external_record_id: str | None = Field(default=None, max_length=120)
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    coordinate_uncertainty_m: float | None = Field(default=None, ge=0.0)
    elevation_m: float | None = Field(default=None, ge=-100.0, le=9000.0)
    province_or_district: str | None = Field(default=None, max_length=120)
    observed_at: datetime | None = None
    notes: str | None = None


class ObservationRead(BaseModel):
    """Serialized observation with explicit verification labeling."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    species_id: int
    species_scientific_name: str
    species_common_name: str
    source_type: str
    external_record_id: str | None
    latitude: float
    longitude: float
    coordinate_uncertainty_m: float | None
    elevation_m: float | None
    province_or_district: str | None
    observed_at: datetime | None
    verification_status: str
    is_unverified_citizen: bool
    notes: str | None
    created_at: datetime


class ObservationListResponse(BaseModel):
    items: list[ObservationRead]
    total: int
    verified_count: int
    unverified_citizen_count: int
    data_note: str
