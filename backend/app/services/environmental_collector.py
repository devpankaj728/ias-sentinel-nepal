"""Real environmental, climate, elevation, and protected-area data collection for Nepal."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

import httpx
import pandas as pd
from sqlalchemy.orm import Session

from app.models.climate import ClimateDataset, ClimateScenario, EnvironmentalRecord
from app.services.data_cleaning import get_data_dir, to_rel_path
from app.services.http_utils import create_http_client
from app.services.occurrence_ingestion import _upsert_dataset_inventory

NASA_POWER_CLIMATOLOGY_URL = "https://power.larc.nasa.gov/api/temporal/climatology/point"
OPEN_METEO_ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
OVERPASS_API_URL = "https://overpass-api.de/api/interpreter"

# Representative Nepal physiographic gradient coordinates (Terai -> Mid-Hills -> Trans-Himalaya)
NEPAL_TRANSECT_STATIONS = [
    {"label": "Biratnagar (Eastern Terai)", "latitude": 26.4525, "longitude": 87.2718},
    {"label": "Chitwan / Bharatpur (Inner Terai)", "latitude": 27.6833, "longitude": 84.4333},
    {"label": "Kathmandu Valley (Central Mid-Hills)", "latitude": 27.7172, "longitude": 85.3240},
    {"label": "Pokhara (High-Rainfall Mid-Hills)", "latitude": 28.2096, "longitude": 83.9856},
    {"label": "Ilam (Eastern Hills)", "latitude": 26.9112, "longitude": 87.9261},
    {"label": "Jomsom (Trans-Himalayan Mustang)", "latitude": 28.7806, "longitude": 83.7230},
]

EXTERNAL_RASTER_PROBES = [
    {
        "code": "worldclim_v21_10m_bio",
        "title": "WorldClim v2.1 Historical Bioclimatic Variables (10m)",
        "domain": "Historical Climate",
        "folder": "historical_climate",
        "url": "https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_bio.zip",
        "license": "Free for academic/non-commercial research (commercial redistribution restricted)",
        "resolution": "10 arc-minutes (~18.5 km)",
        "temporal": "1970-2000 baseline",
    },
    {
        "code": "worldclim_cmip6_ssp245_10m",
        "title": "WorldClim CMIP6 MIROC6 SSP2-4.5 (2041-2060, 10m)",
        "domain": "Future Climate (CMIP6)",
        "folder": "future_climate",
        "url": "https://geodata.ucdavis.edu/cmip6/10m/MIROC6/ssp245/wc2.1_10m_bioc_MIROC6_ssp245_2041-2060.tif",
        "license": "WorldClim Academic / Non-Commercial + CMIP6 Attribution",
        "resolution": "10 arc-minutes (~18.5 km)",
        "temporal": "2041-2060 (SSP2-4.5)",
    },
    {
        "code": "worldclim_cmip6_ssp585_10m",
        "title": "WorldClim CMIP6 MIROC6 SSP5-8.5 (2041-2060, 10m)",
        "domain": "Future Climate (CMIP6)",
        "folder": "future_climate",
        "url": "https://geodata.ucdavis.edu/cmip6/10m/MIROC6/ssp585/wc2.1_10m_bioc_MIROC6_ssp585_2041-2060.tif",
        "license": "WorldClim Academic / Non-Commercial + CMIP6 Attribution",
        "resolution": "10 arc-minutes (~18.5 km)",
        "temporal": "2041-2060 (SSP5-8.5)",
    },
    {
        "code": "chelsa_v21_bio1",
        "title": "CHELSA v2.1 Mean Annual Air Temperature (BIO1, 1km)",
        "domain": "Historical Climate",
        "folder": "historical_climate",
        "url": "https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/1981-2010/bio/CHELSA_bio1_1981-2010_V.2.1.tif",
        "license": "CC BY 4.0",
        "resolution": "30 arc-seconds (~1 km)",
        "temporal": "1981-2010 baseline",
    },
    {
        "code": "esa_worldcover_catalog",
        "title": "ESA WorldCover 10m Land Cover (Central Nepal Tile N27E084, v200)",
        "domain": "Land Cover",
        "folder": "landcover",
        "url": "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N27E084_Map.tif",
        "license": "CC BY 4.0",
        "resolution": "10 m",
        "temporal": "2021",
    },
]


def _ensure_climate_dataset(
    db: Session,
    *,
    code: str,
    title: str,
    variable_group: str,
    spatial_resolution: str,
    temporal_coverage: str,
    license_summary: str,
    local_storage_path: str | None,
    ingestion_status: str,
) -> ClimateDataset:
    existing = db.query(ClimateDataset).filter(ClimateDataset.code == code).first()
    if existing:
        existing.title = title
        existing.variable_group = variable_group
        existing.spatial_resolution = spatial_resolution
        existing.temporal_coverage = temporal_coverage
        existing.license_summary = license_summary
        existing.local_storage_path = local_storage_path
        existing.ingestion_status = ingestion_status
        db.commit()
        db.refresh(existing)
        return existing

    ds = ClimateDataset(
        code=code,
        title=title,
        variable_group=variable_group,
        spatial_resolution=spatial_resolution,
        temporal_coverage=temporal_coverage,
        license_summary=license_summary,
        local_storage_path=local_storage_path,
        ingestion_status=ingestion_status,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return ds


def _ensure_climate_scenario(
    db: Session,
    *,
    dataset_id: int,
    gcm_model: str | None,
    ssp_pathway: str,
    time_horizon: str,
    is_baseline: bool,
    scenario_label: str,
    uncertainty_caveat: str,
    status: str,
) -> ClimateScenario:
    existing = (
        db.query(ClimateScenario)
        .filter(ClimateScenario.scenario_label == scenario_label)
        .first()
    )
    if existing:
        existing.status = status
        db.commit()
        db.refresh(existing)
        return existing

    sc = ClimateScenario(
        dataset_id=dataset_id,
        gcm_model=gcm_model,
        ssp_pathway=ssp_pathway,
        time_horizon=time_horizon,
        is_baseline=is_baseline,
        scenario_label=scenario_label,
        uncertainty_caveat=uncertainty_caveat,
        status=status,
    )
    db.add(sc)
    db.commit()
    db.refresh(sc)
    return sc


def collect_environmental_datasets(db: Session) -> dict[str, Any]:
    """Collect NASA POWER baseline points, Open-Meteo elevation, OSM protected areas, and probe raster sources."""
    data_dir = get_data_dir()
    for sub in [
        "raw/historical_climate",
        "raw/future_climate",
        "raw/elevation",
        "raw/landcover",
        "raw/protected_areas",
        "processed/climate",
        "processed/geospatial",
        "metadata",
    ]:
        (data_dir / sub).mkdir(parents=True, exist_ok=True)

    errors: list[str] = []

    # 1. Elevation from Open-Meteo DEM API for Nepal transect stations
    elev_map: dict[str, float | None] = {}
    try:
        lats = ",".join(str(st["latitude"]) for st in NEPAL_TRANSECT_STATIONS)
        lons = ",".join(str(st["longitude"]) for st in NEPAL_TRANSECT_STATIONS)
        with create_http_client(timeout=30.0) as client:
            el_resp = client.get(
                OPEN_METEO_ELEVATION_URL,
                params={"latitude": lats, "longitude": lons},
            )
            el_resp.raise_for_status()
            el_json = el_resp.json()
            (data_dir / "raw" / "elevation" / "nepal_transect_elevation_raw.json").write_text(
                json.dumps(el_json, indent=2), encoding="utf-8"
            )
            elevations = el_json.get("elevation", [])
            for st, el in zip(NEPAL_TRANSECT_STATIONS, elevations):
                elev_map[st["label"]] = float(el) if el is not None else None
    except Exception as exc:
        errors.append(f"Elevation API fetch failed: {exc}")

    # 2. NASA POWER Climatology for Nepal transect stations
    nasa_raw_records: list[dict[str, Any]] = []
    nasa_clean_rows: list[dict[str, Any]] = []

    nasa_ds = _ensure_climate_dataset(
        db,
        code="nasa_power_climatology_np",
        title="NASA POWER Climatology (Nepal Physiographic Transect)",
        variable_group="Temperature & Precipitation (T2M, T2M_MIN, T2M_MAX, PRECTOTCORR)",
        spatial_resolution="0.5° x 0.625° MERRA-2 / POWER grid",
        temporal_coverage="2001-2020 climatology",
        license_summary="US Federal Public Domain (17 U.S.C. § 105)",
        local_storage_path="data/processed/climate/nasa_power_nepal_transect.csv",
        ingestion_status="ingested_transect_sample",
    )
    baseline_sc = _ensure_climate_scenario(
        db,
        dataset_id=nasa_ds.id,
        gcm_model="NASA POWER Observation/Reanalysis Climatology",
        ssp_pathway="Historical Baseline",
        time_horizon="2001-2020",
        is_baseline=True,
        scenario_label="NASA POWER Historical Baseline (2001-2020)",
        uncertainty_caveat="Coarse grid cell averages smooth steep Himalayan valley microclimates.",
        status="ingested",
    )

    with create_http_client(timeout=30.0) as client:
        for st in NEPAL_TRANSECT_STATIONS:
            try:
                resp = client.get(
                    NASA_POWER_CLIMATOLOGY_URL,
                    params={
                        "parameters": "T2M,T2M_MAX,T2M_MIN,PRECTOTCORR",
                        "community": "AG",
                        "longitude": st["longitude"],
                        "latitude": st["latitude"],
                        "format": "JSON",
                    },
                )
                resp.raise_for_status()
                raw_json = resp.json()
                nasa_raw_records.append({"station": st["label"], "response": raw_json})

                params = (raw_json.get("properties") or {}).get("parameter") or {}
                t2m_ann = (params.get("T2M") or {}).get("ANN")
                tmax_ann = (params.get("T2M_MAX") or {}).get("ANN")
                tmin_ann = (params.get("T2M_MIN") or {}).get("ANN")
                # NASA POWER PRECTOTCORR ANN is average mm/day; multiply by 365.25 for annual mm
                prectot_day = (params.get("PRECTOTCORR") or {}).get("ANN")
                annual_precip_mm = round(float(prectot_day) * 365.25, 2) if prectot_day is not None else None

                # Monthly T2M std dev (Bio4-style seasonality proxy * 100 in °C)
                t2m_monthly = [
                    v for k, v in (params.get("T2M") or {}).items()
                    if k != "ANN" and isinstance(v, (int, float)) and v > -900
                ]
                temp_seasonality = (
                    round(float(pd.Series(t2m_monthly).std(ddof=0)), 3)
                    if len(t2m_monthly) == 12
                    else None
                )
                # Monsoon (JJAS) precipitation mm
                prectot_dict = params.get("PRECTOTCORR") or {}
                jjas_days = {"JUN": 30, "JUL": 31, "AUG": 31, "SEP": 30}
                jjas_mm = (
                    round(
                        sum(float(prectot_dict[m]) * d for m, d in jjas_days.items() if m in prectot_dict and prectot_dict[m] > -900),
                        2,
                    )
                    if all(m in prectot_dict for m in jjas_days)
                    else None
                )

                elev_m = elev_map.get(st["label"])
                row = {
                    "location_label": st["label"],
                    "latitude": st["latitude"],
                    "longitude": st["longitude"],
                    "elevation_m": elev_m,
                    "mean_temp_c": float(t2m_ann) if t2m_ann is not None and t2m_ann > -900 else None,
                    "min_temp_c": float(tmin_ann) if tmin_ann is not None and tmin_ann > -900 else None,
                    "max_temp_c": float(tmax_ann) if tmax_ann is not None and tmax_ann > -900 else None,
                    "temp_seasonality_c_sd": temp_seasonality,
                    "annual_precip_mm": annual_precip_mm,
                    "monsoon_jjas_precip_mm": jjas_mm,
                    "recorded_period": "2001-2020 climatology",
                    "source": "NASA POWER AG Climatology API",
                }
                nasa_clean_rows.append(row)

                # Upsert into environmental_records by location_label + scenario_id
                existing_rec = (
                    db.query(EnvironmentalRecord)
                    .filter(
                        EnvironmentalRecord.location_label == st["label"],
                        EnvironmentalRecord.scenario_id == baseline_sc.id,
                    )
                    .first()
                )
                if not existing_rec:
                    db.add(
                        EnvironmentalRecord(
                            dataset_id=nasa_ds.id,
                            scenario_id=baseline_sc.id,
                            latitude=row["latitude"],
                            longitude=row["longitude"],
                            elevation_m=row["elevation_m"],
                            location_label=row["location_label"],
                            mean_temp_c=row["mean_temp_c"],
                            min_temp_c=row["min_temp_c"],
                            max_temp_c=row["max_temp_c"],
                            temp_seasonality=row["temp_seasonality_c_sd"],
                            annual_precip_mm=row["annual_precip_mm"],
                            seasonal_precip_mm=row["monsoon_jjas_precip_mm"],
                            recorded_period=row["recorded_period"],
                        )
                    )
                else:
                    existing_rec.elevation_m = row["elevation_m"]
                    existing_rec.mean_temp_c = row["mean_temp_c"]
                    existing_rec.min_temp_c = row["min_temp_c"]
                    existing_rec.max_temp_c = row["max_temp_c"]
                    existing_rec.temp_seasonality = row["temp_seasonality_c_sd"]
                    existing_rec.annual_precip_mm = row["annual_precip_mm"]
                    existing_rec.seasonal_precip_mm = row["monsoon_jjas_precip_mm"]
                db.commit()
            except Exception as exc:
                errors.append(f"NASA POWER fetch failed for {st['label']}: {exc}")

    raw_nasa_path = data_dir / "raw" / "historical_climate" / "nasa_power_nepal_raw.json"
    raw_nasa_path.write_text(json.dumps(nasa_raw_records, indent=2), encoding="utf-8")
    proc_nasa_path = data_dir / "processed" / "climate" / "nasa_power_nepal_transect.csv"
    pd.DataFrame(nasa_clean_rows).to_csv(proc_nasa_path, index=False)

    proc_elev_path = data_dir / "processed" / "geospatial" / "nepal_transect_elevation.csv"
    pd.DataFrame(
        [
            {
                "location_label": r["location_label"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
                "elevation_m": r["elevation_m"],
                "source": "Open-Meteo DEM Elevation API",
            }
            for r in nasa_clean_rows
        ]
    ).to_csv(proc_elev_path, index=False)

    _upsert_dataset_inventory(
        db,
        code="nasa_power_transect",
        name="NASA POWER Historical Climate (Nepal Transect)",
        domain="Historical Climate",
        layer_type="processed",
        source_name="NASA POWER API",
        source_url=NASA_POWER_CLIMATOLOGY_URL,
        license_summary="US Federal Public Domain (17 U.S.C. § 105)",
        attribution="NASA Langley Research Center POWER Project",
        file_path=to_rel_path(proc_nasa_path),
        file_format="CSV",
        file_size_bytes=proc_nasa_path.stat().st_size,
        record_count=len(nasa_clean_rows),
        nepal_record_count=len(nasa_clean_rows),
        broader_record_count=0,
        status="cleaned" if nasa_clean_rows else "failed",
        notes="Representative 6-station Nepal elevation & climate gradient (2001-2020 climatology).",
    )
    _upsert_dataset_inventory(
        db,
        code="nepal_transect_elevation",
        name="Nepal Station Elevation Profile (DEM)",
        domain="Elevation",
        layer_type="processed",
        source_name="Open-Meteo DEM API (Copernicus/SRTM-derived)",
        source_url=OPEN_METEO_ELEVATION_URL,
        license_summary="CC BY 4.0 (Open-Meteo / Copernicus DEM)",
        attribution="Open-Meteo Elevation API",
        file_path=to_rel_path(proc_elev_path),
        file_format="CSV",
        file_size_bytes=proc_elev_path.stat().st_size,
        record_count=len(nasa_clean_rows),
        nepal_record_count=len(nasa_clean_rows),
        broader_record_count=0,
        status="cleaned" if elev_map else "failed",
        notes="Point elevation values for Nepal transect; full SRTM GeoTIFF raster clipping planned for Phase 4.",
    )

    # 3. Protected Area Boundaries metadata from OpenStreetMap Overpass API
    protected_areas_rows: list[dict[str, Any]] = []
    raw_pa_path = data_dir / "raw" / "protected_areas" / "osm_nepal_protected_areas_raw.json"
    ov_json: dict[str, Any] | None = None
    try:
        overpass_query = (
            '[out:json][timeout:25];'
            'area["ISO3166-1"="NP"]->.np;'
            '(relation["boundary"="protected_area"](area.np);'
            'relation["leisure"="nature_reserve"](area.np););'
            'out center tags;'
        )
        with create_http_client(timeout=35.0) as client:
            ov_resp = client.post(OVERPASS_API_URL, data={"data": overpass_query})
            ov_resp.raise_for_status()
            ov_json = ov_resp.json()
        raw_pa_path.write_text(json.dumps(ov_json, indent=2), encoding="utf-8")
    except Exception as exc:
        if raw_pa_path.exists() and raw_pa_path.stat().st_size > 10:
            ov_json = json.loads(raw_pa_path.read_text(encoding="utf-8"))
        else:
            errors.append(f"OpenStreetMap Overpass protected areas fetch failed: {exc}")

    if ov_json:
        seen_names: set[str] = set()
        for el in ov_json.get("elements", []):
            tags = el.get("tags") or {}
            name = tags.get("name:en") or tags.get("name")
            if not name or name in seen_names:
                continue
            seen_names.add(name)
            center = el.get("center") or {}
            protected_areas_rows.append(
                {
                    "osm_id": el.get("id"),
                    "name": name,
                    "protection_title": tags.get("protection_title") or tags.get("boundary"),
                    "iucn_level": tags.get("iucn_level") or tags.get("protect_class"),
                    "center_lat": center.get("lat"),
                    "center_lon": center.get("lon"),
                    "wikidata": tags.get("wikidata"),
                    "license": "ODbL (OpenStreetMap contributors)",
                }
            )

    proc_pa_path = data_dir / "processed" / "geospatial" / "nepal_protected_areas.csv"
    if protected_areas_rows or not proc_pa_path.exists():
        pd.DataFrame(protected_areas_rows).to_csv(proc_pa_path, index=False)
    _upsert_dataset_inventory(
        db,
        code="osm_nepal_protected_areas",
        name="Nepal Protected Areas Index (OpenStreetMap)",
        domain="Protected Areas",
        layer_type="processed",
        source_name="OpenStreetMap Overpass API",
        source_url="https://www.openstreetmap.org/",
        license_summary="ODbL (Open Database License)",
        attribution="OpenStreetMap contributors",
        file_path=to_rel_path(proc_pa_path),
        file_format="CSV",
        file_size_bytes=proc_pa_path.stat().st_size,
        record_count=len(protected_areas_rows),
        nepal_record_count=len(protected_areas_rows),
        broader_record_count=0,
        status="cleaned" if protected_areas_rows else "failed",
        notes="Protected area centroids & classifications from OSM; full polygon/WDPA verification pending Phase 5.",
    )

    # 4. Probe WorldClim, CMIP6, CHELSA, ESA WorldCover raster endpoints (HTTP HEAD/range size check)
    probe_results: list[dict[str, Any]] = []
    with create_http_client(timeout=20.0) as client:
        for probe in EXTERNAL_RASTER_PROBES:
            status_str = "failed"
            http_status = None
            content_length_mb = None
            err_msg = None
            try:
                head = client.head(probe["url"])
                http_status = head.status_code
                cl = head.headers.get("content-length")
                if cl and cl.isdigit():
                    content_length_mb = round(int(cl) / (1024 * 1024), 2)
                status_str = "accessible_remote_raster" if 200 <= head.status_code < 400 else f"http_{head.status_code}"
            except Exception as exc:
                err_msg = str(exc)

            probe_entry = {
                **probe,
                "http_status": http_status,
                "content_length_mb": content_length_mb,
                "probe_status": status_str,
                "error": err_msg,
                "checked_at": datetime.now(timezone.utc).isoformat(),
            }
            probe_results.append(probe_entry)

            if probe["domain"] in {"Historical Climate", "Future Climate (CMIP6)"}:
                ds_obj = _ensure_climate_dataset(
                    db,
                    code=probe["code"],
                    title=probe["title"],
                    variable_group=probe["domain"],
                    spatial_resolution=probe["resolution"],
                    temporal_coverage=probe["temporal"],
                    license_summary=probe["license"],
                    local_storage_path=None,
                    ingestion_status=status_str,
                )
                if "cmip6" in probe["code"]:
                    ssp = "SSP2-4.5" if "ssp245" in probe["code"] else "SSP5-8.5"
                    _ensure_climate_scenario(
                        db,
                        dataset_id=ds_obj.id,
                        gcm_model="MIROC6",
                        ssp_pathway=ssp,
                        time_horizon="2041-2060",
                        is_baseline=False,
                        scenario_label=probe["title"],
                        uncertainty_caveat="CMIP6 SSP projections are exploratory climate scenarios, not predictions.",
                        status="verified_accessible_pending_raster_clip",
                    )

            _upsert_dataset_inventory(
                db,
                code=probe["code"],
                name=probe["title"],
                domain=probe["domain"],
                layer_type="metadata",
                source_name=probe["title"].split()[0],
                source_url=probe["url"],
                license_summary=probe["license"],
                attribution=probe["license"],
                file_path=f"data/metadata/environmental_raster_probes.json",
                file_format="GeoTIFF / Remote Raster",
                file_size_bytes=int(content_length_mb * 1024 * 1024) if content_length_mb else None,
                record_count=0,
                nepal_record_count=0,
                broader_record_count=0,
                status=status_str,
                notes=(
                    f"Verified remote HTTP {http_status}; size ~{content_length_mb} MB. "
                    "Full global GeoTIFF download/Nepal clipping deferred to Phase 4/5."
                    if err_msg is None
                    else f"Remote probe error: {err_msg}"
                ),
            )

    probe_path = data_dir / "metadata" / "environmental_raster_probes.json"
    probe_path.write_text(json.dumps(probe_results, indent=2), encoding="utf-8")

    return {
        "nasa_power_records": len(nasa_clean_rows),
        "elevation_points": len(elev_map),
        "protected_areas_found": len(protected_areas_rows),
        "raster_probes": probe_results,
        "errors": errors,
    }
