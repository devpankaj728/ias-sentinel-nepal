"""Pydantic schemas for plant species."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class SpeciesBase(BaseModel):
    slug: str = Field(..., min_length=2, max_length=120, pattern=r"^[a-z0-9-]+$")
    common_name: str = Field(..., min_length=1, max_length=160)
    nepali_name: str | None = Field(default=None, max_length=160)
    scientific_name: str = Field(..., min_length=3, max_length=200)
    family: str = Field(..., min_length=2, max_length=120)
    taxonomic_status: str = Field(default="accepted", max_length=64)
    gbif_taxon_key: int | None = None
    inat_taxon_id: int | None = None
    is_target_invasive: bool = True
    priority_tier: str = Field(default="target_initial", max_length=40)
    native_region: str | None = Field(default=None, max_length=200)
    ecology_summary: str | None = None
    habitat_notes: str | None = None
    elevation_notes: str | None = Field(default=None, max_length=200)
    metadata_source: str = Field(..., min_length=2, max_length=200)


class SpeciesCreate(SpeciesBase):
    """Payload to register a new invasive or reference plant species."""


class SpeciesRead(SpeciesBase):
    """Serialized species record with observation count."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    observation_count: int = 0
    observation_data_status: str
    created_at: datetime


class SpeciesListResponse(BaseModel):
    items: list[SpeciesRead]
    total: int
    target_invasive_count: int
    data_note: str
