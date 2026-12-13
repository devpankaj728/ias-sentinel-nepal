"""Idempotent database initialization and factual reference seeding."""

from sqlalchemy.orm import Session

from app.models.data_source import DataSource
from app.models.species import Species


INITIAL_SPECIES = [
    {
        "slug": "ageratina-adenophora",
        "common_name": "Banmara (Crofton weed)",
        "nepali_name": "बनमारा (Kalo Banmara)",
        "scientific_name": "Ageratina adenophora",
        "family": "Asteraceae",
        "taxonomic_status": "accepted",
        "gbif_taxon_key": 5400613,
        "inat_taxon_id": 64114,
        "is_target_invasive": True,
        "priority_tier": "target_initial",
        "native_region": "Mexico / Mesoamerica",
        "ecology_summary": (
            "Perennial herbaceous/subshrub invasive species forming dense stands along "
            "disturbed slopes, forest margins, roadsides, and agricultural fallow land."
        ),
        "habitat_notes": (
            "Subject to field occurrence and climate-suitability verification in Nepal "
            "using GBIF/iNaturalist records and environmental layers in upcoming phases."
        ),
        "elevation_notes": "Occurrence elevation profile pending GBIF/DEM ingestion (Data unavailable)",
        "metadata_source": "GBIF Backbone Taxonomy (taxonKey: 5400613) & iNaturalist (taxon_id: 64114)",
    },
    {
        "slug": "mikania-micrantha",
        "common_name": "Mikania (Mile-a-minute weed)",
        "nepali_name": "लहरे बनमारा / माइकेनिया",
        "scientific_name": "Mikania micrantha",
        "family": "Asteraceae",
        "taxonomic_status": "accepted",
        "gbif_taxon_key": 5398421,
        "inat_taxon_id": 165389,
        "is_target_invasive": True,
        "priority_tier": "target_initial",
        "native_region": "Central and South America",
        "ecology_summary": (
            "Fast-growing perennial climbing vine capable of smothering native shrubs, "
            "grasslands, wetland edges, and regenerating forest canopies."
        ),
        "habitat_notes": (
            "Subject to Terai/subtropical and protected-area boundary overlap analysis "
            "once occurrence and boundary datasets are ingested."
        ),
        "elevation_notes": "Occurrence elevation profile pending GBIF/DEM ingestion (Data unavailable)",
        "metadata_source": "GBIF Backbone Taxonomy (taxonKey: 5398421) & iNaturalist (taxon_id: 165389)",
    },
    {
        "slug": "lantana-camara",
        "common_name": "Lantana (Common lantana)",
        "nepali_name": "काँडे बनमारा / लान्ताना",
        "scientific_name": "Lantana camara",
        "family": "Verbenaceae",
        "taxonomic_status": "accepted",
        "gbif_taxon_key": 2925303,
        "inat_taxon_id": 50333,
        "is_target_invasive": True,
        "priority_tier": "target_initial",
        "native_region": "Tropical Americas",
        "ecology_summary": (
            "Woody, prickly perennial shrub that establishes thickets in open woodlands, "
            "pastures, scrublands, and disturbed riparian corridors."
        ),
        "habitat_notes": (
            "Subject to climatic envelope and spread pathway modeling across Nepal's "
            "physiographic zones in subsequent phases."
        ),
        "elevation_notes": "Occurrence elevation profile pending GBIF/DEM ingestion (Data unavailable)",
        "metadata_source": "GBIF Backbone Taxonomy (taxonKey: 2925303) & iNaturalist (taxon_id: 50333)",
    },
]


INITIAL_DATA_SOURCES = [
    {
        "code": "gbif",
        "name": "GBIF (Global Biodiversity Information Facility)",
        "category": "Plant Observations",
        "url": "https://www.gbif.org/",
        "license_summary": "Record-level CC0 / CC-BY / CC-BY-NC (per dataset attribution required)",
        "coverage_notes": "Global occurrence records filterable by country=NP and taxonKey.",
        "access_method": "GBIF REST OpenAPI v1",
        "integration_status": "Catalogued — Ingestion scheduled for Phase 3",
        "suitability_notes": (
            "Primary source for georeferenced biodiversity occurrences; requires filtering "
            "for coordinate uncertainty and awareness of spatial sampling bias."
        ),
    },
    {
        "code": "inaturalist",
        "name": "iNaturalist Open Data & API",
        "category": "Plant Observations",
        "url": "https://www.inaturalist.org/",
        "license_summary": "Observer-selected CC0 / CC-BY / CC-BY-NC",
        "coverage_notes": "Community & Research-Grade observations within Nepal bounding box.",
        "access_method": "iNaturalist REST API v1",
        "integration_status": "Catalogued — Ingestion scheduled for Phase 3",
        "suitability_notes": (
            "Distinguishes Research-Grade vs. Needs-ID records; useful for citizen observation "
            "cross-checking while guarding against reporting-effort bias."
        ),
    },
    {
        "code": "plantnet-300k",
        "name": "Pl@ntNet-300K (Zenodo Record 10419064)",
        "category": "Plant Image Datasets",
        "url": "https://zenodo.org/records/10419064",
        "license_summary": "Individual image CC-BY-SA / CC-BY-NC / CC-BY-NC-SA with attribution",
        "coverage_notes": "306,146 plant images across 1,081 species (~31.7 GB archive).",
        "access_method": "Zenodo archive & GitHub PlantNet-300K utilities",
        "integration_status": "Catalogued — AI evaluation scheduled for Phase 2",
        "suitability_notes": (
            "Benchmark dataset for botanical recognition; coverage of target Nepali invasive "
            "species must be verified before training or fine-tuning."
        ),
    },
    {
        "code": "nasa-power",
        "name": "NASA POWER (Prediction of Worldwide Energy Resources)",
        "category": "Climate",
        "url": "https://power.larc.nasa.gov/",
        "license_summary": "US Federal Public Domain (17 U.S.C. § 105) / CC0-equivalent",
        "coverage_notes": "Global gridded daily/monthly meteorological time series (1981–present).",
        "access_method": "NASA POWER REST API",
        "integration_status": "Catalogued — Climate pipeline scheduled for Phase 4",
        "suitability_notes": (
            "Strong for historical meteorological trends in Nepal; coarser spatial resolution "
            "requires elevation-aware interpretation in steep Himalayan terrain."
        ),
    },
    {
        "code": "worldclim",
        "name": "WorldClim v2.1 & CMIP6 Downscaled Futures",
        "category": "Climate",
        "url": "https://www.worldclim.org/",
        "license_summary": "Free for academic & non-commercial research (commercial redistribution restricted)",
        "coverage_notes": "Global bioclimatic variables (BIO1–BIO19) at 10m, 5m, 2.5m, 30s + CMIP6 SSPs.",
        "access_method": "GeoTIFF raster download & local Clip-to-Nepal processing",
        "integration_status": "Catalogued — Climate pipeline scheduled for Phase 4",
        "suitability_notes": (
            "Standard baseline & CMIP6 SSP (SSP1-2.6, SSP2-4.5, SSP5-8.5) bioclimatic predictors "
            "for species habitat suitability modelling."
        ),
    },
    {
        "code": "chelsa",
        "name": "CHELSA Climate",
        "category": "Climate",
        "url": "https://chelsa-climate.org/",
        "license_summary": "CC BY 4.0",
        "coverage_notes": "High-resolution (~1 km / 30 arcsec) downscaled climate & CMIP6 variables.",
        "access_method": "CHELSA HTTP/COG GeoTIFF access",
        "integration_status": "Catalogued — Climate evaluation scheduled for Phase 4",
        "suitability_notes": (
            "Orographic precipitation correction makes CHELSA especially valuable for "
            "mountainous regions such as Nepal."
        ),
    },
    {
        "code": "usgs-earthexplorer",
        "name": "USGS EarthExplorer (SRTM DEM / Landsat / Sentinel)",
        "category": "Geospatial",
        "url": "https://earthexplorer.usgs.gov/",
        "license_summary": "USGS Public Domain / Open data (registration required for bulk API)",
        "coverage_notes": "Elevation (SRTM 30m), multispectral imagery for NDVI/EVI vegetation indices.",
        "access_method": "USGS M2M API / GeoTIFF raster ingestion",
        "integration_status": "Catalogued — Geospatial & satellite modules scheduled for Phases 4–6",
        "suitability_notes": (
            "Provides elevation & terrain derivatives plus satellite vegetation proxies "
            "(note: vegetation indices cannot by themselves confirm invasive species identity)."
        ),
    },
    {
        "code": "openstreetmap",
        "name": "OpenStreetMap (Nepal Boundaries, Roads & Waterways)",
        "category": "Geospatial",
        "url": "https://www.openstreetmap.org/",
        "license_summary": "Open Database License (ODbL)",
        "coverage_notes": "Nepal administrative boundaries, road networks, rivers, and land-use tags.",
        "access_method": "Overpass API / Geofabrik extracts / Tile basemap",
        "integration_status": "Active basemap reference — Vector corridor extraction in Phase 5",
        "suitability_notes": (
            "Essential for corridor/spread-pathway analysis along roads and riverbanks "
            "and interactive Leaflet map rendering."
        ),
    },
]


def seed_reference_data(db: Session) -> None:
    """Insert initial factual species taxonomy and data-source registry if absent."""
    existing_slugs = {row[0] for row in db.query(Species.slug).all()}
    for item in INITIAL_SPECIES:
        if item["slug"] not in existing_slugs:
            db.add(Species(**item))

    existing_codes = {row[0] for row in db.query(DataSource.code).all()}
    for src in INITIAL_DATA_SOURCES:
        if src["code"] not in existing_codes:
            db.add(DataSource(**src))

    db.commit()
