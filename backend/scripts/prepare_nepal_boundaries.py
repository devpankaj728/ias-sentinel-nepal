"""Prepare simplified Nepal ADM0/ADM1/ADM2 GeoJSONs and OSM Protected Area polygon GeoJSON."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.session import SessionLocal  # noqa: E402
from app.services.geospatial_utils import (  # noqa: E402
    point_in_geometry,
    simplify_geometry,
    stitch_overpass_relation_to_geojson,
)
from app.services.http_utils import create_http_client  # noqa: E402
from app.services.occurrence_ingestion import _upsert_dataset_inventory  # noqa: E402

RAW_GEO_DIR = ROOT_DIR / "data" / "raw" / "geospatial"
RAW_PA_DIR = ROOT_DIR / "data" / "raw" / "protected_areas"
PROC_GEO_DIR = ROOT_DIR / "data" / "processed" / "geospatial"

PROVINCE_RENAME = {
    "Biratnagar": "Koshi",
    "Janakpur": "Madhesh",
    "Bagmati": "Bagmati",
    "Gandaki": "Gandaki",
    "Lumbini": "Lumbini",
    "Karnali": "Karnali",
    "Sudurpaschim": "Sudurpashchim",
}

OVERPASS_URL = "https://overpass-api.de/api/interpreter"


def prepare_administrative_boundaries() -> dict:
    """Simplify Nepal ADM0/ADM1/ADM2 GeoJSONs into data/processed/geospatial."""
    PROC_GEO_DIR.mkdir(parents=True, exist_ok=True)

    # ADM0
    adm0_raw = json.loads((RAW_GEO_DIR / "nepal_adm0.geojson").read_text(encoding="utf-8"))
    adm0_proc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"name": "Nepal", "level": "ADM0"},
                "geometry": simplify_geometry(f["geometry"], tol=0.004),
            }
            for f in adm0_raw["features"]
        ],
    }
    (PROC_GEO_DIR / "nepal_adm0.geojson").write_text(json.dumps(adm0_proc), encoding="utf-8")

    # ADM1 (7 Provinces)
    adm1_raw = json.loads((RAW_GEO_DIR / "nepal_adm1.geojson").read_text(encoding="utf-8"))
    adm1_proc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "province_name": PROVINCE_RENAME.get(
                        f["properties"]["shapeName"], f["properties"]["shapeName"]
                    ),
                    "raw_shape_name": f["properties"]["shapeName"],
                    "level": "ADM1",
                },
                "geometry": simplify_geometry(f["geometry"], tol=0.003),
            }
            for f in adm1_raw["features"]
        ],
    }
    (PROC_GEO_DIR / "nepal_adm1.geojson").write_text(json.dumps(adm1_proc), encoding="utf-8")

    # ADM2 (Districts)
    adm2_raw = json.loads((RAW_GEO_DIR / "nepal_adm2.geojson").read_text(encoding="utf-8"))
    adm2_proc = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "district_name": f["properties"]["shapeName"],
                    "level": "ADM2",
                },
                "geometry": simplify_geometry(f["geometry"], tol=0.0015),
            }
            for f in adm2_raw["features"]
        ],
    }
    (PROC_GEO_DIR / "nepal_adm2.geojson").write_text(json.dumps(adm2_proc), encoding="utf-8")
    return adm0_proc


def classify_pa_category(name: str, tags: dict) -> str:
    lower = name.lower()
    title = str(tags.get("protection_title") or "").lower()
    if "national park" in lower or title == "national_park":
        return "National Park"
    if "conservation area" in lower or "conservation" in title:
        return "Conservation Area"
    if "wildlife reserve" in lower or tags.get("leisure") == "nature_reserve":
        return "Wildlife Reserve"
    if "hunting reserve" in lower:
        return "Hunting Reserve"
    if "buffer zone" in lower:
        return "Buffer Zone"
    return "Protected Area"


def prepare_protected_areas(adm0_fc: dict) -> list[dict]:
    """Fetch OSM Nepal protected-area relation geometries and build clean GeoJSON."""
    RAW_PA_DIR.mkdir(parents=True, exist_ok=True)
    raw_geom_path = RAW_PA_DIR / "osm_nepal_protected_areas_geom.json"

    query = (
        '[out:json][timeout:45];'
        'area["ISO3166-1"="NP"]->.np;'
        '('
        'relation["boundary"="protected_area"](area.np);'
        'relation["boundary"="national_park"](area.np);'
        'relation["leisure"="nature_reserve"](area.np);'
        ');'
        'out center geom;'
    )

    try:
        with create_http_client(timeout=55.0) as client:
            resp = client.post(OVERPASS_URL, data={"data": query})
            resp.raise_for_status()
            ov_data = resp.json()
        raw_geom_path.write_text(json.dumps(ov_data), encoding="utf-8")
    except Exception as exc:
        print(f"Overpass fetch warning: {exc}", flush=True)
        if not raw_geom_path.exists():
            return []
        ov_data = json.loads(raw_geom_path.read_text(encoding="utf-8"))

    adm0_geom = adm0_fc["features"][0]["geometry"]
    # Known adjacent Indian/non-DNPWC border features returned by Overpass bounding-area intersection
    non_nepal_or_non_conservation = {
        "Barsey Rhododendron WLS",
        "Sohelwa WLS",
        "Dudhwa Tiger Reserve",
        "Welfare Area",
    }
    features = []
    seen_names: set[str] = set()

    for el in ov_data.get("elements", []):
        tags = el.get("tags") or {}
        name = tags.get("name:en") or tags.get("name")
        if not name or name in seen_names or name in non_nepal_or_non_conservation:
            continue
        center = el.get("center") or {}
        clat, clon = center.get("lat"), center.get("lon")
        # Exclude cross-border Indian reserves whose center lies outside Nepal's ADM0 boundary
        if clat is not None and clon is not None:
            if not point_in_geometry(float(clon), float(clat), adm0_geom):
                continue

        geom = stitch_overpass_relation_to_geojson(el)
        if not geom:
            continue
        seen_names.add(name)
        category = classify_pa_category(name, tags)
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "osm_id": el.get("id"),
                    "name": name,
                    "category": category,
                    "iucn_level": tags.get("iucn_level") or tags.get("protect_class"),
                    "center_lat": clat,
                    "center_lon": clon,
                    "wikidata": tags.get("wikidata"),
                    "source": "OpenStreetMap (ODbL)",
                },
                "geometry": geom,
            }
        )

    pa_fc = {"type": "FeatureCollection", "features": features}
    out_path = PROC_GEO_DIR / "nepal_protected_areas.geojson"
    out_path.write_text(json.dumps(pa_fc), encoding="utf-8")
    return features


def main() -> None:
    adm0_fc = prepare_administrative_boundaries()
    pa_features = prepare_protected_areas(adm0_fc)
    print(f"Prepared ADM0/ADM1/ADM2 and {len(pa_features)} Nepal protected area polygons.", flush=True)
    for f in pa_features:
        p = f["properties"]
        print(f"  - {p['name']} ({p['category']})", flush=True)

    db = SessionLocal()
    try:
        _upsert_dataset_inventory(
            db,
            code="nepal_admin_boundaries",
            name="Nepal Administrative Boundaries (ADM0, ADM1 Provinces, ADM2 Districts)",
            domain="Geospatial Boundaries",
            layer_type="processed",
            source_name="geoBoundaries",
            source_url="https://www.geoboundaries.org/api/current/gbOpen/NPL/",
            license_summary="CC BY 4.0 / CC BY 3.0 IGO / Public Domain",
            attribution="geoBoundaries (Runfola et al., 2020)",
            file_path="data/processed/geospatial/nepal_adm2.geojson",
            file_format="GeoJSON",
            file_size_bytes=(PROC_GEO_DIR / "nepal_adm2.geojson").stat().st_size,
            record_count=75,
            nepal_record_count=75,
            broader_record_count=0,
            status="cleaned",
            notes="Simplified Nepal national, 7-province (ADM1), and 75-district (ADM2) GeoJSONs.",
        )
        if pa_features:
            pa_path = PROC_GEO_DIR / "nepal_protected_areas.geojson"
            _upsert_dataset_inventory(
                db,
                code="nepal_protected_areas_polygons",
                name="Nepal Protected Area Boundary Polygons (OSM)",
                domain="Protected Areas",
                layer_type="processed",
                source_name="OpenStreetMap Overpass API",
                source_url="https://www.openstreetmap.org/",
                license_summary="ODbL (Open Database License)",
                attribution="OpenStreetMap contributors",
                file_path="data/processed/geospatial/nepal_protected_areas.geojson",
                file_format="GeoJSON",
                file_size_bytes=pa_path.stat().st_size,
                record_count=len(pa_features),
                nepal_record_count=len(pa_features),
                broader_record_count=0,
                status="cleaned",
                notes="Verified Nepal protected area polygons (National Parks, Conservation Areas, Wildlife Reserves).",
            )
    finally:
        db.close()


if __name__ == "__main__":
    main()
