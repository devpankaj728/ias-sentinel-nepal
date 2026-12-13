"""Phase 1 backend integration tests for IAS Sentinel Nepal."""

import asyncio
import os
from pathlib import Path

import httpx
import pytest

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


def test_health_and_overview_scientific_integrity():
    health = asyncio.run(_request("GET", "/api/v1/health"))
    assert health.status_code == 200
    health_data = health.json()
    assert health_data["status"] == "ok"
    assert health_data["database_connected"] is True
    assert health_data["current_phase"] == 1

    overview = asyncio.run(_request("GET", "/api/v1/overview"))
    assert overview.status_code == 200
    data = overview.json()
    assert data["target_species_count"] == 3
    assert data["verified_observations_count"] is None
    assert "Data unavailable" in data["observation_status_label"]
    assert "Data unavailable" in data["climate_baseline_status"]
    assert "Data unavailable" in data["ai_model_accuracy_label"]
    assert len(data["modules"]) == 19
    assert len(data["integrity_principles"]) >= 5


def test_initial_target_species_and_dynamic_extensibility():
    res = asyncio.run(_request("GET", "/api/v1/species?target_only=true"))
    assert res.status_code == 200
    payload = res.json()
    assert payload["total"] == 3
    scientific_names = {item["scientific_name"] for item in payload["items"]}
    assert scientific_names == {
        "Ageratina adenophora",
        "Mikania micrantha",
        "Lantana camara",
    }
    for item in payload["items"]:
        assert item["observation_count"] == 0
        assert "Data unavailable" in item["observation_data_status"]

    # Verify extensible architecture: adding a 4th species requires zero schema changes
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
    created = asyncio.run(_request("POST", "/api/v1/species", json=new_species))
    assert created.status_code == 201
    assert created.json()["scientific_name"] == "Chromolaena odorata"

    detail = asyncio.run(_request("GET", "/api/v1/species/chromolaena-odorata"))
    assert detail.status_code == 200
    assert detail.json()["family"] == "Asteraceae"


def test_data_sources_catalog():
    res = asyncio.run(_request("GET", "/api/v1/data-sources"))
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 8
    codes = {item["code"] for item in data["items"]}
    assert {"gbif", "inaturalist", "plantnet-300k", "nasa-power", "worldclim", "chelsa"}.issubset(
        codes
    )
