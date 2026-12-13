"""Pydantic schemas for system health, overview, and scientific integrity."""

from datetime import datetime
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    database_connected: bool
    environment: str
    current_phase: int
    timestamp: datetime


class ModuleDescriptor(BaseModel):
    id: int
    slug: str
    name: str
    category: str
    status: str
    phase_target: str
    summary: str


class IntegrityPrinciple(BaseModel):
    code: str
    statement: str


class OverviewResponse(BaseModel):
    project_name: str
    research_question: str
    current_phase: int
    phase_label: str
    database_connected: bool
    target_species_count: int
    total_species_count: int
    verified_observations_count: int | None
    unverified_citizen_reports_count: int | None
    observation_status_label: str
    climate_baseline_status: str
    future_scenarios_status: str
    ai_model_status: str
    ai_model_accuracy_label: str
    data_sources_catalogued: int
    modules: list[ModuleDescriptor]
    integrity_principles: list[IntegrityPrinciple]
