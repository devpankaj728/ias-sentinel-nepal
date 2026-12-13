"""Phase 2 real data collection & cleaning runner."""

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.migrations import ensure_schema_upgrades
from app.db.seed import seed_reference_data
from app.db.session import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.services.environmental_collector import collect_environmental_datasets
from app.services.inventory_report import generate_dataset_inventory_report
from app.services.occurrence_ingestion import (
    ingest_gbif_occurrences,
    ingest_inaturalist_occurrences,
)
from app.services.plantnet_inspector import inspect_plantnet_300k


def main() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    db = SessionLocal()
    try:
        seed_reference_data(db)

        print("1/5 Collecting GBIF occurrences (Nepal + broader sample)...", flush=True)
        gbif_res = ingest_gbif_occurrences(db, nepal_limit_per_species=100, broader_limit_per_species=25)
        print("GBIF:", json.dumps(gbif_res["quality_report"]["cleaning_summary"]), flush=True)
        if gbif_res["errors"]:
            print("GBIF errors:", gbif_res["errors"], flush=True)

        print("2/5 Collecting iNaturalist observations (Nepal + broader sample)...", flush=True)
        inat_res = ingest_inaturalist_occurrences(db, nepal_limit_per_species=100, broader_limit_per_species=50)
        print("iNaturalist:", json.dumps(inat_res["quality_report"]["cleaning_summary"]), flush=True)
        if inat_res["errors"]:
            print("iNaturalist errors:", inat_res["errors"], flush=True)

        print("3/5 Auditing Pl@ntNet-300K coverage & licensing...", flush=True)
        pn_res = inspect_plantnet_300k(db)
        print(
            f"Pl@ntNet-300K: {pn_res['total_species_in_dataset']} taxa, "
            f"target IAS covered = {pn_res['target_species_covered_count']}/{pn_res['target_species_total_checked']}, "
            f"images.zip GB = {pn_res.get('images_zip_size_gb')}",
            flush=True,
        )
        if pn_res["errors"]:
            print("Pl@ntNet errors:", pn_res["errors"], flush=True)

        print("4/5 Collecting NASA POWER climate, elevation, OSM protected areas & probing rasters...", flush=True)
        env_res = collect_environmental_datasets(db)
        print(
            f"Environmental: NASA POWER stations={env_res['nasa_power_records']}, "
            f"Elevation pts={env_res['elevation_points']}, "
            f"Protected areas={env_res['protected_areas_found']}",
            flush=True,
        )
        if env_res["errors"]:
            print("Environmental errors:", env_res["errors"], flush=True)

        print("5/5 Generating dataset inventory report...", flush=True)
        report = generate_dataset_inventory_report(db)
        print("Report written to:", report["markdown_report_path"], flush=True)
        print("Database totals:", json.dumps(report["database_totals"]), flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    main()
