# IAS Sentinel Nepal — Phase Development Log

## Phase 1 — Foundation, Database Schema, API & Scientific Shell

**Status:** Completed & Verified

### Implemented
- Unified repository layout (`backend/`, `frontend/`, `data/`, `ml/`, `docs/`).
- FastAPI + SQLAlchemy + SQLite backend with relational tables covering `species`, `observations`, `data_sources`, `uploaded_images`, `identification_results`, `environmental_records`, `climate_datasets`, `climate_scenarios`, `citizen_reports`, `verification_records`, and `model_versions`.
- Factual seeding of *Ageratina adenophora*, *Mikania micrantha*, and *Lantana camara* plus 8 external data sources.
- React + Vite + Tailwind CSS v4 frontend shell with deep forest green / charcoal theme, responsive sidebar across all modules, live `Overview Dashboard`, live `Invasive Species Explorer`, and `About the Project`.

---

## Phase 2 — Real Data Collection and Management

**Status:** Completed & Verified (waiting for user approval before Phase 3)

### Implemented
- **Directory Layout:** Created all raw, processed, metadata, and report directories under `data/` (`raw/gbif`, `raw/inaturalist`, `raw/plantnet`, `raw/historical_climate`, `raw/future_climate`, `raw/elevation`, `raw/landcover`, `raw/protected_areas`, `processed/occurrences`, `processed/images`, `processed/climate`, `processed/geospatial`, `metadata`, `reports`).
- **Real Occurrence Ingestion:**
  - GBIF OpenAPI v1: 375 raw -> 361 cleaned records (288 Nepal, 73 broader; 14 duplicates removed).
  - iNaturalist API v1: 380 raw -> 374 cleaned records (228 Nepal, 146 broader; 6 duplicates removed), preserving Research-Grade vs. Needs-ID verification status.
  - Combined SQLite `observations` total: **735** records (**516** Nepal, **219** broader; **639** verified, **96** unverified citizen).
- **Pl@ntNet-300K-v2 Audit (Zenodo 10419064):**
  - Inspected `species_metadata.csv` (1,000 taxa) and `plantnet300K_metadata.csv` (306,087 image rows) without downloading the 41.82 GB `images.zip`.
  - Documented long-tailed class imbalance (4 to 9,010 images/species; median 28.0; 429 classes < 20 images), licenses (`cc-by-sa`: 305,614, `cc-by-nc`: 376, `cc-by-nc-sa`: 97), and verified **0/3** target invasive species are represented in Pl@ntNet-300K-v2.
- **Environmental & Geospatial Collection:**
  - NASA POWER Climatology API + Open-Meteo DEM Elevation API across 6 representative Nepal physiographic transect stations.
  - OpenStreetMap Overpass API query yielding 11 Nepal protected-area records.
  - HTTP 200 verification for WorldClim v2.1 (`47.56 MB`), WorldClim CMIP6 MIROC6 SSP2-4.5 (`33.14 MB`) & SSP5-8.5 (`33.16 MB`), CHELSA v2.1 BIO1 (`110.14 MB`), and ESA WorldCover 10m Nepal tile `N27E084` (`99.4 MB`).
- **Data Cleaning, Upload, Export & Reporting:**
  - `data_cleaning.py` handles duplicate removal, coordinate bounds & null-island checks, taxonomic matching, date validation, geographic Nepal/broader split, missing-value auditing, and license tracking.
  - Phase 2 API endpoints: `GET /api/data/sources`, `POST /api/data/import/gbif`, `POST /api/data/import/inaturalist`, `POST /api/data/import/environmental`, `POST /api/data/inspect/plantnet`, `POST /api/data/upload` (CSV/XLSX), `GET /api/data/export` (CSV/JSON/GeoJSON), `GET /api/data/statistics`, `GET /api/data/quality`, `GET /api/data/datasets`, `POST /api/data/report`.
  - Interactive `EnvironmentalDataExplorer.jsx` UI with live inventory, import buttons, Recharts species breakdown, data-quality report cards, Pl@ntNet-300K audit panel, CSV/XLSX upload, and CSV/JSON/GeoJSON export.
  - Generated `data/reports/dataset_inventory_report.md` and `.json`.

### Remaining / Pending Subsequent Phases
- **Phase 3+** (AI identification model development/screening, interactive Leaflet GIS map, full Nepal raster clipping, climate suitability modeling, citizen reporting workflow, early warning, and exports) — awaiting user approval.
