"""Phase 1 & Phase 2 backend integration tests for IAS Sentinel Nepal."""

import asyncio
import io
import json
import os
from pathlib import Path
import shutil

import httpx
import pandas as pd
import pytest
from sqlalchemy import inspect

# Point tests at an isolated temporary SQLite database and data dir before importing app
TEST_DB_PATH = Path(__file__).resolve().parent / "test_ias_sentinel.db"
TEST_DATA_DIR = Path(__file__).resolve().parent / "test_data_tmp"
os.environ["IAS_DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["IAS_DATA_DIR"] = TEST_DATA_DIR.as_posix()

from app.db.migrations import ensure_schema_upgrades  # noqa: E402
from app.db.seed import seed_reference_data  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.species import Species  # noqa: E402
from app.services.data_cleaning import clean_occurrence_records, normalize_species_name  # noqa: E402


@pytest.fixture(autouse=True)
def clean_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    db = SessionLocal()
    try:
        seed_reference_data(db)
    finally:
        db.close()
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    if TEST_DATA_DIR.exists():
        shutil.rmtree(TEST_DATA_DIR, ignore_errors=True)


async def _request(method: str, path: str, **kwargs) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, path, **kwargs)


def test_all_database_tables_created():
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
        "dataset_inventory",
        "data_quality_reports",
    }
    assert expected.issubset(tables)


def test_health_and_overview_scientific_integrity():
    health = asyncio.run(_request("GET", "/api/health"))
    assert health.status_code == 200
    health_data = health.json()
    assert health_data["status"] == "ok"
    assert health_data["database_connected"] is True

    overview = asyncio.run(_request("GET", "/api/overview"))
    assert overview.status_code == 200
    data = overview.json()
    assert data["target_species_count"] == 3
    assert data["verified_observations_count"] is None
    assert "Data unavailable" in data["observation_status_label"]
    assert "Data unavailable" in data["climate_baseline_status"]
    assert "Data unavailable" in data["ai_model_accuracy_label"]
    assert len(data["modules"]) == 19


def test_species_endpoints_by_id_and_slug_and_extensibility():
    res = asyncio.run(_request("GET", "/api/species?target_only=true"))
    assert res.status_code == 200
    payload = res.json()
    assert payload["total"] == 3
    first_id = payload["items"][0]["id"]

    by_id = asyncio.run(_request("GET", f"/api/species/{first_id}"))
    assert by_id.status_code == 200
    assert by_id.json()["id"] == first_id

    by_slug = asyncio.run(_request("GET", "/api/species/ageratina-adenophora"))
    assert by_slug.status_code == 200
    assert by_slug.json()["scientific_name"] == "Ageratina adenophora"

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

    listed = asyncio.run(_request("GET", f"/api/observations?species_id={banmara_id}"))
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


def test_data_cleaning_dedup_validation_and_coverage():
    db = SessionLocal()
    try:
        species_map = {normalize_species_name(sp.scientific_name): sp for sp in db.query(Species).all()}
    finally:
        db.close()

    raw = [
        # Valid Nepal record
        {
            "external_record_id": "101",
            "scientific_name": "Ageratina adenophora (Spreng.) R.M.King",
            "latitude": 27.71,
            "longitude": 85.32,
            "observed_at": "2024-05-12",
            "license": "CC-BY-4.0",
            "source_type": "gbif",
            "is_unverified_citizen": False,
        },
        # Duplicate of 101
        {
            "external_record_id": "101",
            "scientific_name": "Ageratina adenophora",
            "latitude": 27.71,
            "longitude": 85.32,
            "observed_at": "2024-05-12",
            "license": "CC-BY-4.0",
            "source_type": "gbif",
            "is_unverified_citizen": False,
        },
        # Invalid coordinate (0, 0)
        {
            "external_record_id": "102",
            "scientific_name": "Mikania micrantha",
            "latitude": 0.0,
            "longitude": 0.0,
            "observed_at": "2024-06-01",
            "source_type": "gbif",
        },
        # Taxonomic mismatch
        {
            "external_record_id": "103",
            "scientific_name": "Quercus semecarpifolia",
            "latitude": 27.9,
            "longitude": 85.5,
            "observed_at": "2024-06-01",
            "source_type": "gbif",
        },
        # Valid broader non-Nepal record with missing date (must NOT fabricate date)
        {
            "external_record_id": "104",
            "scientific_name": "Lantana camara",
            "latitude": 12.97,
            "longitude": 77.59,
            "observed_at": None,
            "license": "CC0-1.0",
            "source_type": "gbif",
            "is_unverified_citizen": False,
        },
    ]

    cleaned, report = clean_occurrence_records(
        raw_records=raw,
        species_by_binomial=species_map,
        dataset_code="test_clean",
        dataset_name="Test Cleaning",
    )
    assert report["total_raw_records"] == 5
    assert report["valid_cleaned_records"] == 2
    assert report["duplicates_removed"] == 1
    assert report["invalid_coordinates_removed"] == 1
    assert report["taxonomic_mismatches"] == 1
    assert report["missing_date_count"] == 1
    assert report["nepal_records"] == 1
    assert report["broader_records"] == 1
    assert len(cleaned) == 2


def test_phase2_data_endpoints_upload_and_export():
    src = asyncio.run(_request("GET", "/api/data/sources"))
    assert src.status_code == 200
    assert src.json()["total"] >= 8

    # Upload an XLSX file
    df = pd.DataFrame(
        [
            {
                "scientific_name": "Ageratina adenophora",
                "latitude": 28.2096,
                "longitude": 83.9856,
                "observed_at": "2024-07-01",
                "province_or_district": "Kaski",
                "license": "CC-BY-4.0",
            },
            {
                "scientific_name": "Mikania micrantha",
                "latitude": 27.5291,
                "longitude": 84.3542,
                "observed_at": "2024-07-02",
                "province_or_district": "Chitwan",
                "license": "CC-BY-4.0",
            },
        ]
    )
    buf = io.BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    buf.seek(0)

    up_res = asyncio.run(
        _request(
            "POST",
            "/api/data/upload",
            files={"file": ("nepal_sample.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"source_label": "test_xlsx_upload", "license_summary": "CC-BY-4.0"},
        )
    )
    assert up_res.status_code == 200
    up_json = up_res.json()
    assert up_json["quality_report"]["valid_cleaned_records"] == 2
    assert up_json["db_persistence"]["inserted"] == 2

    stats_res = asyncio.run(_request("GET", "/api/data/statistics"))
    assert stats_res.status_code == 200
    assert stats_res.json()["observations"]["total"] == 2
    assert stats_res.json()["observations"]["nepal"] == 2

    qual_res = asyncio.run(_request("GET", "/api/data/quality"))
    assert qual_res.status_code == 200
    assert qual_res.json()["total"] >= 1

    ds_res = asyncio.run(_request("GET", "/api/data/datasets"))
    assert ds_res.status_code == 200
    assert ds_res.json()["total"] >= 1

    geojson_res = asyncio.run(_request("GET", "/api/data/export?format=geojson"))
    assert geojson_res.status_code == 200
    fc = json.loads(geojson_res.text)
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 2

    csv_res = asyncio.run(_request("GET", "/api/data/export?format=csv"))
    assert csv_res.status_code == 200
    assert "Ageratina adenophora" in csv_res.text
