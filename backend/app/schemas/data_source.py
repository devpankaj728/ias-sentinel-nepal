"""Pydantic schemas for external data sources."""

from datetime import datetime
from pydantic import BaseModel, ConfigDict


class DataSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    category: str
    url: str
    license_summary: str
    coverage_notes: str
    access_method: str
    integration_status: str
    suitability_notes: str
    created_at: datetime


class DataSourceListResponse(BaseModel):
    items: list[DataSourceRead]
    total: int
