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


def test_phase3_identification_duplicate_check_and_human_verification(monkeypatch):
    from PIL import Image
    import numpy as np
    from app.services import plant_identification as pi_svc

    class _FakeTensor:
        def __init__(self, arr):
            self.arr = arr

        def unsqueeze(self, _dim):
            return self

        def cpu(self):
            return self

        def numpy(self):
            return self.arr

        def __getitem__(self, idx):
            return _FakeTensor(self.arr[idx])

    class _FakeTorch:
        float32 = "float32"

        class _NoGrad:
            def __enter__(self):
                return None

            def __exit__(self, *args):
                return False

        def no_grad(self):
            return self._NoGrad()

        def tensor(self, arr, dtype=None):
            return _FakeTensor(np.array(arr, dtype=np.float32))

        def softmax(self, logits, dim=-1):
            arr = logits.arr
            e = np.exp(arr - np.max(arr, axis=dim, keepdims=True))
            return _FakeTensor(e / np.sum(e, axis=dim, keepdims=True))

    class _FakeBackbone:
        def forward_features(self, _tensor):
            return None

        def forward_head(self, _feats, pre_logits=False):
            if pre_logits:
                return _FakeTensor(np.array([[1.0, 0.0, 0.0, 0.0]], dtype=np.float32))
            return _FakeTensor(np.array([[4.5, 0.2, 0.1]], dtype=np.float32))

    fake_bundle = {
        "torch": _FakeTorch(),
        "model": _FakeBackbone(),
        "transform": lambda img: _FakeTensor(np.zeros((3, 32, 32), dtype=np.float32)),
        "labels": [
            {"species_id": "1", "species": "Ageratina adenophora (Spreng.) R.M.King & H.Rob.", "genus": "Ageratina", "family": "Asteraceae"},
            {"species_id": "2", "species": "Bidens pilosa L.", "genus": "Bidens", "family": "Asteraceae"},
            {"species_id": "3", "species": "Lactuca virosa L.", "genus": "Lactuca", "family": "Asteraceae"},
        ],
        "screener": {
            "head": lambda _vec_norm: _FakeTensor(np.array([[4.0, 0.1, 0.0, 0.1]], dtype=np.float32)),
            "scaler_mean": np.zeros(4, dtype=np.float32),
            "scaler_std": np.ones(4, dtype=np.float32),
            "class_order": ["ageratina-adenophora", "mikania-micrantha", "lantana-camara", "non_target_flora"],
            "centroids": {
                "ageratina-adenophora": [1.0, 0.0, 0.0, 0.0],
                "mikania-micrantha": [0.0, 1.0, 0.0, 0.0],
                "lantana-camara": [0.0, 0.0, 1.0, 0.0],
                "non_target_flora": [0.0, 0.0, 0.0, 1.0],
            },
            "ood_cosine_threshold": 0.4,
        },
        "eval_report": None,
    }

    monkeypatch.setattr(pi_svc, "is_model_ready", lambda: True)
    monkeypatch.setattr(pi_svc, "_load_model_bundle", lambda: fake_bundle)

    # Create valid test JPEG image bytes
    img_buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(34, 120, 56)).save(img_buf, format="JPEG")
    img_bytes = img_buf.getvalue()

    res1 = asyncio.run(
        _request(
            "POST",
            "/api/identify",
            files={"file": ("banmara_test.jpg", img_bytes, "image/jpeg")},
            data={"latitude": "27.7172", "longitude": "85.3240"},
        )
    )
    assert res1.status_code == 200
    d1 = res1.json()
    assert d1["invasive_screening"]["status"] == "High-confidence model match"
    assert d1["invasive_screening"]["matched_species"]["scientific_name"] == "Ageratina adenophora"
    assert d1["general_recognition"]["family"] == "Asteraceae"
    assert d1["duplicate_of_image_id"] is None

    # Re-uploading identical image triggers SHA-256 duplicate notice
    res2 = asyncio.run(
        _request(
            "POST",
            "/api/identify",
            files={"file": ("banmara_dup.jpg", img_bytes, "image/jpeg")},
        )
    )
    assert res2.status_code == 200
    assert res2.json()["duplicate_of_image_id"] == d1["uploaded_image_id"]

    # Image preview route works
    img_resp = asyncio.run(_request("GET", f"/api/identifications/{d1['id']}/image"))
    assert img_resp.status_code == 200

    # Human verification endpoint persists decision
    ver_resp = asyncio.run(
        _request(
            "POST",
            f"/api/identifications/{d1['id']}/verify",
            json={
                "reviewer_name": "Dr. Test Botanist",
                "reviewer_role": "Taxonomist",
                "decision": "confirmed",
                "notes": "Verified diagnostic capitula",
            },
        )
    )
    assert ver_resp.status_code == 200
    assert ver_resp.json()["human_verification"]["decision"] == "confirmed"

    hist_resp = asyncio.run(_request("GET", "/api/identifications"))
    assert hist_resp.status_code == 200
    assert hist_resp.json()["total"] == 2

    mods_resp = asyncio.run(_request("GET", "/api/models"))
    assert mods_resp.status_code == 200


def test_phase4_map_boundaries_protected_areas_and_citizen_workflow():
    from PIL import Image
    from app.core.config import settings

    # 1. Boundaries & Protected areas GeoJSON endpoints
    adm1 = asyncio.run(_request("GET", "/api/map/boundaries?level=adm1"))
    assert adm1.status_code == 200
    assert len(adm1.json()["features"]) == 7

    adm2 = asyncio.run(_request("GET", "/api/map/boundaries?level=adm2"))
    assert adm2.status_code == 200
    assert len(adm2.json()["features"]) == 75

    pa_geo = asyncio.run(_request("GET", "/api/map/protected-areas"))
    assert pa_geo.status_code == 200
    assert len(pa_geo.json()["features"]) >= 10

    # 2. Seed a verified Nepal observation near Chitwan National Park & an unverified report
    sp_res = asyncio.run(_request("GET", "/api/species"))
    banmara_id = sp_res.json()["items"][0]["id"]
    mikania_id = sp_res.json()["items"][1]["id"]

    # Verified external observation inside/near Chitwan
    obs_v = asyncio.run(
        _request(
            "POST",
            "/api/observations",
            json={
                "species_id": banmara_id,
                "source_type": "inat_research_grade",
                "latitude": 27.55,
                "longitude": 84.42,
                "province_or_district": "Chitwan",
                "notes": "Verified sample",
            },
        )
    )
    assert obs_v.status_code == 201

    # 3. Citizen report submission with valid photo upload & privacy masking
    img_buf = io.BytesIO()
    Image.new("RGB", (80, 80), color=(40, 140, 60)).save(img_buf, format="JPEG")
    img_bytes = img_buf.getvalue()

    rep_res = asyncio.run(
        _request(
            "POST",
            "/api/reports",
            files={"photo": ("field_sighting.jpg", img_bytes, "image/jpeg")},
            data={
                "latitude": "27.7172",
                "longitude": "85.3240",
                "reported_species_name": "Unknown",
                "observed_at": "2026-08-15",
                "notes": "Roadside patch near Kathmandu",
                "reporter_label": "sanjay@example.org",
                "allow_photo_public": "true",
            },
        )
    )
    assert rep_res.status_code == 201
    rep = rep_res.json()
    assert rep["report_ref"].startswith("IAS-NP-")
    assert rep["is_unverified"] is True
    assert rep["verification_status"] == "unverified_citizen_report"
    assert "@" not in rep["reporter_display"]  # Email masked for privacy
    assert rep["district"] in {"Kathmandu", "Lalitpur", "Bhaktapur"}

    # Duplicate photo submission blocked
    dup_res = asyncio.run(
        _request(
            "POST",
            "/api/reports",
            files={"photo": ("dup.jpg", img_bytes, "image/jpeg")},
            data={"latitude": "27.72", "longitude": "85.33"},
        )
    )
    assert dup_res.status_code == 400

    # Photo serving endpoint works
    photo_res = asyncio.run(_request("GET", f"/api/reports/{rep['id']}/photo"))
    assert photo_res.status_code == 200

    # 4. Review authorization enforced
    unauth = asyncio.run(
        _request(
            "PUT",
            f"/api/reports/{rep['id']}/review",
            json={
                "decision": "approve",
                "reviewer_name": "Unauthorized User",
                "corrected_species_id": mikania_id,
            },
        )
    )
    assert unauth.status_code == 403

    # Authorized expert review corrects identification & approves
    auth_rev = asyncio.run(
        _request(
            "PUT",
            f"/api/reports/{rep['id']}/review",
            headers={"X-Reviewer-Token": settings.expert_review_token},
            json={
                "decision": "correct_identification",
                "reviewer_name": "Dr. Expert Botanist",
                "reviewer_role": "Senior Taxonomist",
                "corrected_species_id": mikania_id,
                "expert_notes": "Confirmed Mikania micrantha from leaf venation",
            },
        )
    )
    assert auth_rev.status_code == 200
    rev_json = auth_rev.json()
    assert rev_json["verification_status"] == "approved"
    assert rev_json["is_unverified"] is False
    assert rev_json["reported_species_name"] == "Mikania micrantha"
    assert len(rev_json["review_history"]) == 1

    # 5. Map observations filters & monitoring statistics
    map_all = asyncio.run(_request("GET", "/api/map/observations"))
    assert map_all.status_code == 200
    assert map_all.json()["counts"]["verified"] == 2  # obs_v + promoted citizen report

    map_filtered = asyncio.run(
        _request("GET", f"/api/map/observations?species_id={mikania_id}&verification_category=verified")
    )
    assert map_filtered.status_code == 200
    assert map_filtered.json()["counts"]["verified"] == 1

    stats_res = asyncio.run(_request("GET", "/api/map/statistics"))
    assert stats_res.status_code == 200
    assert stats_res.json()["district_summary"]["total_districts"] == 73

    dist_res = asyncio.run(_request("GET", "/api/map/districts"))
    assert dist_res.status_code == 200
    assert "do NOT necessarily mean" in dist_res.json()["survey_gap_disclaimer"]

    pa_mon = asyncio.run(_request("GET", "/api/protected-areas/monitoring"))
    assert pa_mon.status_code == 200
    assert pa_mon.json()["total_protected_areas"] >= 10
    assert "do NOT prove ecological damage" in pa_mon.json()["scientific_disclaimer"]


def test_phase5_climate_suitability_alerts_and_pathways():
    """Verify Phase 5 Climate Change Intelligence endpoints if real raster/SDM outputs exist on disk."""
    # Check health reports phase >= 5
    h = asyncio.run(_request("GET", "/api/health"))
    assert h.status_code == 200
    assert h.json()["current_phase"] >= 5

    # Variables & environmental alignment metadata
    vars_res = asyncio.run(_request("GET", "/api/climate/variables"))
    assert vars_res.status_code == 200
    assert vars_res.json().get("grid_crs") == "EPSG:4326"
    assert len(vars_res.json().get("variables", [])) >= 8

    # Scenarios
    sc_res = asyncio.run(_request("GET", "/api/climate/scenarios"))
    assert sc_res.status_code == 200
    sc_json = sc_res.json()
    assert len(sc_json["future_scenarios"]) >= 1
    first_skey = sc_json["future_scenarios"][0]["scenario_key"]

    # Suitability predict & map
    pred_res = asyncio.run(
        _request(
            "POST",
            "/api/suitability/predict",
            json={"species_slug": "ageratina-adenophora", "scenario_key": first_skey, "retrain_models": False},
        )
    )
    assert pred_res.status_code == 200
    assert "do not represent confirmed species presence" in pred_res.json()["disclaimer"].lower()

    map_res = asyncio.run(
        _request("GET", f"/api/suitability/map?species_slug=ageratina-adenophora&scenario_key={first_skey}&mode=newly_suitable")
    )
    assert map_res.status_code == 200
    mj = map_res.json()
    assert mj["raster_png_data_uri"].startswith("data:image/png;base64,")
    assert len(mj["bounds"]) == 2
    assert "potentially newly suitable" in mj["terminology_note"].lower()

    # Climate comparison, newly suitable areas, district summary
    comp_res = asyncio.run(_request("GET", "/api/climate/comparison"))
    assert comp_res.status_code == 200
    assert len(comp_res.json()["species_models"]) == 3

    nsa_res = asyncio.run(
        _request("GET", f"/api/climate/newly-suitable-areas?species_slug=mikania-micrantha&scenario_key={first_skey}")
    )
    assert nsa_res.status_code == 200
    assert "Potentially newly suitable area" in nsa_res.json()["terminology_label"]

    ds_res = asyncio.run(
        _request("GET", f"/api/climate/district-summary?species_slug=lantana-camara&scenario_key={first_skey}")
    )
    assert ds_res.status_code == 200
    assert ds_res.json()["sufficient_count"] >= 50

    # Alerts & Investigation Priorities
    al_res = asyncio.run(_request("GET", f"/api/alerts?scenario_key={first_skey}"))
    assert al_res.status_code == 200
    assert al_res.json()["total_alerts"] >= 4

    pr_res = asyncio.run(_request("GET", f"/api/investigation-priorities?scenario_key={first_skey}&limit=20"))
    assert pr_res.status_code == 200
    assert "not an invasion probability" in pr_res.json()["terminology_note"].lower()
    assert len(pr_res.json()["priorities"]) == 20

    # Environmental trends, satellite NDVI, spread pathways
    tr_res = asyncio.run(_request("GET", "/api/trends/environmental"))
    assert tr_res.status_code == 200
    assert len(tr_res.json()["nasa_power"]["stations"]) >= 5

    ndvi_res = asyncio.run(_request("GET", "/api/satellite/ndvi"))
    assert ndvi_res.status_code == 200
    assert "do not identify specific invasive plant species" in ndvi_res.json()["mandatory_caveat"].lower()

    path_res = asyncio.run(_request("GET", "/api/pathways/corridors"))
    assert path_res.status_code == 200
    assert "does not prove dispersal" in path_res.json()["disclaimer"].lower()


def test_phase6_species_profile_reports_knowledge_and_security():
    """Verify Phase 6 integration: overview telemetry, species dossiers, CSV/PDF reports, knowledge Q&A, and security headers."""
    # Overview telemetry & security headers
    ov = asyncio.run(_request("GET", "/api/overview"))
    assert ov.status_code == 200
    assert ov.headers.get("x-content-type-options") == "nosniff"
    assert ov.headers.get("x-frame-options") == "SAMEORIGIN"
    oj = ov.json()
    assert oj["current_phase"] == 6
    assert len(oj["modules"]) == 19
    assert all(m["status"] == "active" for m in oj["modules"])
    assert oj["supported_plant_taxa_count"] >= 7000

    # Species detailed dossier & photo serving
    prof = asyncio.run(_request("GET", "/api/species/ageratina-adenophora/profile"))
    assert prof.status_code == 200
    pj = prof.json()
    assert pj["species"]["scientific_name"] == "Ageratina adenophora"
    assert pj["suitability_model"] is not None
    assert len(pj["photos"]) >= 1
    first_photo_res = asyncio.run(_request("GET", pj["photos"][0]))
    assert first_photo_res.status_code == 200

    # Path traversal protection on species sample photos
    trav_res = asyncio.run(_request("GET", "/api/species/ageratina-adenophora/photos/..%2F..%2Fias_sentinel.db"))
    assert trav_res.status_code in {400, 404}

    # Unauthorized retrain rejected cleanly (403)
    unauth_retrain = asyncio.run(
        _request(
            "POST",
            "/api/suitability/predict",
            json={"species_slug": "ageratina-adenophora", "scenario_key": "ssp370__2041-2070", "retrain_models": True},
        )
    )
    assert unauth_retrain.status_code == 403

    # Reports catalog + CSV & PDF real exports
    cat_res = asyncio.run(_request("GET", "/api/reports/catalog"))
    assert cat_res.status_code == 200
    assert len(cat_res.json()["reports"]) == 7

    for rtype in ["species", "observations", "districts", "scenarios", "suitability", "datasets", "priorities"]:
        csv_r = asyncio.run(_request("GET", f"/api/reports/export?report_type={rtype}&format=csv"))
        assert csv_r.status_code == 200
        assert "IAS Sentinel Nepal" in csv_r.text
        pdf_r = asyncio.run(_request("GET", f"/api/reports/export?report_type={rtype}&format=pdf"))
        assert pdf_r.status_code == 200
        assert pdf_r.content.startswith(b"%PDF-")

    # Knowledge Centre documents, search, and document-grounded Q&A
    docs_res = asyncio.run(_request("GET", "/api/knowledge/documents"))
    assert docs_res.status_code == 200
    assert docs_res.json()["total_documents"] >= 10

    search_res = asyncio.run(_request("GET", "/api/knowledge/search?q=Spatial+Block+CV+AUC"))
    assert search_res.status_code == 200
    assert search_res.json()["total_hits"] >= 1

    ask_res = asyncio.run(
        _request("POST", "/api/knowledge/ask", json={"question": "What Spatial Block CV AUC did Mikania achieve?"})
    )
    assert ask_res.status_code == 200
    assert ask_res.json()["grounded"] is True
    assert len(ask_res.json()["citations"]) >= 1

    # Unrelated question rejects hallucination cleanly
    ungrounded = asyncio.run(
        _request("POST", "/api/knowledge/ask", json={"question": "What is the price of coffee in Antarctica zxq999?"})
    )
    assert ungrounded.status_code == 200
    assert ungrounded.json()["grounded"] is False

