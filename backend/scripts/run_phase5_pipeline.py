"""Run Phase 5 environmental, CMIP6, corridor, NASA POWER, and Sentinel-2 NDVI ingestion."""

from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app.models  # noqa: F401
from app.db.migrations import ensure_schema_upgrades
from app.db.session import Base, SessionLocal, engine
from app.services.climate_raster_pipeline import (
    build_admin_masks,
    build_copernicus_dem_layer,
    ingest_esa_worldcover_if_accessible,
    ingest_nasa_power_historical_series,
    ingest_osm_corridors_and_distances,
    ingest_sentinel2_ndvi_monitoring,
    run_climate_and_geospatial_pipeline,
)
from app.services.sdm_suitability_engine import train_and_project_all_species

Base.metadata.create_all(bind=engine)
ensure_schema_upgrades(engine)
t0 = time.time()
print("[1/7] Building Nepal ADM0/ADM2 raster masks...", flush=True)
adm = build_admin_masks()
print(f"      Nepal mask cells: {int(adm['nepal_mask'].sum())}, districts: {len(adm['districts'])} ({time.time()-t0:.1f}s)", flush=True)

t1 = time.time()
print("[2/7] Fetching Copernicus DEM GLO-30 overviews...", flush=True)
_, _, dem_m = build_copernicus_dem_layer()
print(f"      DEM tiles: {dem_m['tiles_downloaded']} ok, {dem_m['elevation_min_m']}..{dem_m['elevation_max_m']}m ({time.time()-t1:.1f}s)", flush=True)

t2 = time.time()
print("[3/7] Checking ESA WorldCover 2021 access...", flush=True)
wc_m = ingest_esa_worldcover_if_accessible()
print(f"      WorldCover status: {wc_m['status']} ({time.time()-t2:.1f}s)", flush=True)

t3 = time.time()
print("[4/7] Fetching OpenStreetMap Overpass roads/rivers/settlements...", flush=True)
_, _, _, osm_m = ingest_osm_corridors_and_distances()
print(f"      OSM roads={osm_m['road_segments']}, rivers={osm_m['river_segments']}, towns={osm_m['settlements']} ({time.time()-t3:.1f}s)", flush=True)

t4 = time.time()
print("[5/7] Fetching NASA POWER 1990-2024 monthly series (7 stations)...", flush=True)
np_m = ingest_nasa_power_historical_series()
print(f"      NASA POWER stations={len(np_m['stations'])}, years={len(np_m['annual_composite'])} ({time.time()-t4:.1f}s)", flush=True)

t5 = time.time()
print("[6/7] Computing Sentinel-2 Level-2A post-monsoon NDVI (5 ROIs)...", flush=True)
s2_m = ingest_sentinel2_ndvi_monitoring()
print(f"      Sentinel-2 ROIs={len(s2_m['rois'])} ({time.time()-t5:.1f}s)", flush=True)

t6 = time.time()
print("[7/8] Fetching CHELSA v2.1 baseline + CMIP6 scenarios & registering DB...", flush=True)
db = SessionLocal()
try:
    doc = run_climate_and_geospatial_pipeline(db)
    print(f"      CHELSA CMIP6 scenarios={doc['cmip6_scenarios_count']} ({time.time()-t6:.1f}s)", flush=True)
    t7 = time.time()
    print("[8/8] Training Spatial-CV SDMs & projecting suitability surfaces...", flush=True)
    sdm_res = train_and_project_all_species(db)
    print(f"      SDM species evaluated={sdm_res['species_evaluated']} ({time.time()-t7:.1f}s)", flush=True)
    print(f"ALL PHASE 5 DATA & SDM PIPELINE READY in {time.time()-t0:.1f}s", flush=True)
finally:
    db.close()
