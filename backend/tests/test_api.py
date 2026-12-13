"""Phase 1 backend integration tests for IAS Sentinel Nepal."""

import asyncio
import os
from pathlib import Path

import httpx
import pytest
from sqlalchemy import inspect

# Point tests at an isolated temporary SQLite database before importing app
TEST_DB_PATH = Path(__file__).resolve().parent / "test_ias_sentinel.db"
os.environ["IAS_DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"

from app.db.seed import seed_reference_data  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_reference_data(db)
    finally:
        db.close()
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


async def _request(method: str, path: str, **kwargs) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, path, **kwargs)


def test_all_eleven_database_tables_created():
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "species",
        "observations",
        "data_sources",
        "uploaded_images",
        "identification_results",
        "environmental_records",
        "climate_datasets",
        "climate_scenarios",
        "citizen_reports",
        "verification_records",
        "model_versions",
    }
    assert expected.issubset(tables)


def test_health_and_overview_scientific_integrity():
    health = asyncio.run(_request("GET", "/api/health"))
    assert health.status_code == 200
    health_data = health.json()
    assert health_data["status"] == "ok"
    assert health_data["database_connected"] is True
    assert health_data["current_phase"] == 1

    # Also check /api/v1 alias
    health_v1 = asyncio.run(_request("GET", "/api/v1/health"))
    assert health_v1.status_code == 200

    overview = asyncio.run(_request("GET", "/api/overview"))
    assert overview.status_code == 200
    data = overview.json()
    assert data["target_species_count"] == 3
    assert data["verified_observations_count"] is None
    assert "Data unavailable" in data["observation_status_label"]
    assert "Data unavailable" in data["climate_baseline_status"]
    assert "Data unavailable" in data["ai_model_accuracy_label"]
    assert len(data["modules"]) == 19
    assert len(data["integrity_principles"]) >= 5


def test_species_endpoints_by_id_and_slug_and_extensibility():
    res = asyncio.run(_request("GET", "/api/species?target_only=true"))
    assert res.status_code == 200
    payload = res.json()
    assert payload["total"] == 3
    scientific_names = {item["scientific_name"] for item in payload["items"]}
    assert scientific_names == {
        "Ageratina adenophora",
        "Mikania micrantha",
        "Lantana camara",
    }
    first_id = payload["items"][0]["id"]

    # Numeric ID lookup
    by_id = asyncio.run(_request("GET", f"/api/species/{first_id}"))
    assert by_id.status_code == 200
    assert by_id.json()["id"] == first_id

    # Slug lookup
    by_slug = asyncio.run(_request("GET", "/api/species/ageratina-adenophora"))
    assert by_slug.status_code == 200
    assert by_slug.json()["scientific_name"] == "Ageratina adenophora"

    # Dynamic species registration
    new_species = {
        "slug": "chromolaena-odorata",
        "common_name": "Siam weed",
        "nepali_name": "सेतो बनमारा",
        "scientific_name": "Chromolaena odorata",
        "family": "Asteraceae",
        "taxonomic_status": "accepted",
        "gbif_taxon_key": 3106760,
        "inat_taxon_id": 159994,
        "is_target_invasive": True,
        "priority_tier": "expansion_candidate",
        "native_region": "Americas",
        "metadata_source": "GBIF Backbone Taxonomy",
    }
    created = asyncio.run(_request("POST", "/api/species", json=new_species))
    assert created.status_code == 201
    assert created.json()["scientific_name"] == "Chromolaena odorata"


def test_observations_endpoints_and_unverified_labeling():
    initial = asyncio.run(_request("GET", "/api/observations"))
    assert initial.status_code == 200
    assert initial.json()["total"] == 0
    assert "Data unavailable" in initial.json()["data_note"]

    species_res = asyncio.run(_request("GET", "/api/species"))
    banmara_id = species_res.json()["items"][0]["id"]

    obs_payload = {
        "species_id": banmara_id,
        "source_type": "citizen_report",
        "latitude": 27.7172,
        "longitude": 85.3240,
        "elevation_m": 1350.0,
        "province_or_district": "Kathmandu",
        "notes": "Test persistence check",
    }
    created = asyncio.run(_request("POST", "/api/observations", json=obs_payload))
    assert created.status_code == 201
    created_data = created.json()
    assert created_data["is_unverified_citizen"] is True
    assert created_data["verification_status"] == "unverified_citizen_report"
    assert created_data["species_scientific_name"] == "Ageratina adenophora"

    listed = asyncio.run(_request("GET", f"/api/observations?species_id={banmara_id}"))
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["unverified_citizen_count"] == 1
    assert listed.json()["verified_count"] == 0


def test_data_sources_catalog():
    res = asyncio.run(_request("GET", "/api/data-sources"))
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 8
    codes = {item["code"] for item in data["items"]}
    assert {"gbif", "inaturalist", "plantnet-300k", "nasa-power", "worldclim", "chelsa"}.issubset(
        codes
    )
