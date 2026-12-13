# IAS Sentinel Nepal — Phase Development Log

## Phase 1 — Foundation, Database Schema, API & Scientific Shell
**Status:** Completed & Verified

## Phase 2 — Real Data Collection and Management
**Status:** Completed & Verified

## Phase 3 — Two-Level AI Plant Identification & Invasive Screening
**Status:** Completed & Verified

---

## Phase 4 — Nepal Distribution Map and Field Monitoring
**Status:** Completed & Verified (waiting for user approval before Phase 5)

### Implemented
- **Master Dataset Sources Reference:** Added standalone machine-readable [dataset_sources_registry.json](file:///c:/Users/sanji/ias-sentinel-nepal/data/metadata/dataset_sources_registry.json) and [DATASET_SOURCES_REFERENCE.md](file:///c:/Users/sanji/ias-sentinel-nepal/docs/DATASET_SOURCES_REFERENCE.md).
- **Nepal GIS Boundaries & Protected Areas:**
  - Downloaded and simplified geoBoundaries Nepal `ADM0` (national), `ADM1` (7 provinces), and `ADM2` (75 polygons / 73 unique district names) GeoJSONs under `data/processed/geospatial/`.
  - Extracted 15 Nepal protected-area polygon boundaries from OpenStreetMap Overpass API (`Langtang NP`, `Sagarmatha NP`, `Chitwan NP`, `Bardiya NP`, `Annapurna CA`, `Parsa NP`, `Koshi Tappu WR`, `Shukla Phanta NP`, etc.) into `data/processed/geospatial/nepal_protected_areas.geojson`.
- **Spatial Monitoring & Protected-Area Proximity (`backend/app/services/spatial_monitoring.py`, `geospatial_utils.py`):**
  - Pure-Python point-in-polygon province/district assignment and geodesic protected-area boundary distance calculations.
  - Strict separation of 3 marker categories: `verified`, `unverified_report`, and `ai_suggestion`.
- **Citizen Reporting & Authorized Expert Verification (`backend/app/services/citizen_reports.py`):**
  - Photo validation (`<= 10 MB`, image verification, EXIF normalization, SHA-256 duplicate blocking), coordinate & spatio-temporal duplicate validation, reporter privacy masking, precision rounding, and `X-Reviewer-Token`-protected review workflow (`approve`, `reject`, `request_more_info`, `correct_identification`) with full `VerificationRecord` audit trail.
- **Backend APIs (`backend/app/api/v1/map_and_report_routes.py`):**
  - `GET /api/map/observations`, `GET /api/map/protected-areas`, `GET /api/map/boundaries`, `GET /api/map/statistics`, `GET /api/map/districts`, `POST /api/reports`, `GET /api/reports`, `GET /api/reports/{id}`, `GET /api/reports/{id}/photo`, `PUT /api/reports/{id}/review`, `GET /api/protected-areas/monitoring`.
- **Frontend Modules:**
  - [NepalDistributionMap.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/NepalDistributionMap.jsx): React Leaflet + OpenStreetMap map with distinct SVG icons for verified / unverified / AI markers, province/district/species/date/source/tier filters, boundary & protected-area overlays, rich popups with source links & photos, monitoring statistics, reporting trends, and district coverage/survey-gap cards.
  - [ProtectedAreaMonitoring.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/ProtectedAreaMonitoring.jsx): Interactive protected-area map + proximity table with explicit safeguard that proximity != ecological damage.
  - [CitizenReporting.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/CitizenReporting.jsx): Geolocation-assisted citizen submission form + authorized expert review queue.

### Remaining / Pending Subsequent Phases
- **Phase 6+** (Research & Knowledge Centre, Reports & Downloads, final integration) — awaiting user approval.

---

## Phase 5 — Climate Change Intelligence Engine
**Status:** Completed & Verified (waiting for user approval before Phase 6)

### Implemented
- **Environmental Data Preparation & Spatial Alignment (`backend/app/services/climate_raster_pipeline.py`):**
  - Aligned CHELSA v2.1 baseline (`1981–2010`) and **9 CMIP6 multi-GCM ensemble projections** (`GFDL-ESM4`, `IPSL-CM6A-LR`, `MRI-ESM2-0` across `SSP1-2.6`, `SSP3-7.0`, `SSP5-8.5` × `2011–2040`, `2041–2070`, `2071–2100`) together with Copernicus DEM GLO-30 (`50` COG tiles), derived slope, ESA WorldCover 2021 (`24` COG overview tiles), and Natural Earth 10m highway/river/settlement corridors onto an exact `EPSG:4326` `0.025°` (`172 × 332`, `22,260` Nepal cells) grid.
  - Ingested NASA POWER 1990–2024 monthly climate series (`7` Nepal sentinel stations) and Copernicus Sentinel-2 L2A post-monsoon NDVI (`5` monitoring ROIs × 3 scenes each).
- **Experimental Habitat Suitability Engine (`backend/app/services/sdm_suitability_engine.py`):**
  - Verified-only occurrences + `0.025°` spatial thinning + 50/50 target-group & stratified background sampling + dual `MaxEntQuadraticModel` & `BaggedTreeEnsembleSDM` ensemble + 4-fold longitudinal Spatial Block CV + MESS extrapolation uncertainty + `ADM2` district summaries.
- **Investigation Priority & Early Warning Engines (`backend/app/services/early_warning_and_priority.py`):**
  - Explainable 100-point district Field Investigation Priority Index (never invasion probability) and 6-category evidence-based monitoring alert generator.
- **Backend APIs (`backend/app/api/v1/climate_and_suitability_routes.py`):**
  - `POST /api/suitability/predict`, `GET /api/suitability/map`, `GET /api/climate/scenarios`, `GET /api/climate/comparison`, `GET /api/climate/newly-suitable-areas`, `GET /api/climate/district-summary`, `GET /api/climate/variables`, `GET /api/alerts`, `GET /api/investigation-priorities`, `GET /api/trends/environmental`, `GET /api/satellite/ndvi`, `GET /api/pathways/corridors`.
- **Frontend Pages (9 Active Modules):**
  - [ClimateChangeAnalysis.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/ClimateChangeAnalysis.jsx), [CurrentSuitability.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/CurrentSuitability.jsx), [FutureScenarios.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/FutureScenarios.jsx), [NewlySuitableAreas.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/NewlySuitableAreas.jsx), [EarlyWarningSystem.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/EarlyWarningSystem.jsx), [InvestigationPriorities.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/InvestigationPriorities.jsx), [HistoricalTrends.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/HistoricalTrends.jsx), [SatelliteMonitoring.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/SatelliteMonitoring.jsx), [SpreadPathways.jsx](file:///c:/Users/sanji/ias-sentinel-nepal/frontend/src/pages/SpreadPathways.jsx).
- **Technical Documentation:** [PHASE5_TECHNICAL_REPORT.md](file:///c:/Users/sanji/ias-sentinel-nepal/docs/PHASE5_TECHNICAL_REPORT.md).

---

## Phase 6 — Final Integration and Hackathon-Ready Application
**Status:** Completed & Verified

### Implemented
- **Integrated Overview & Connected Workflow (`OverviewDashboard.jsx`, `/api/overview`, `PlantIdentification.jsx`):** Added all 10 live metrics (supported taxa, target IAS, verified/unverified records, represented Nepal districts, climate datasets, suitability availability, future CMIP6 scenarios, priority leads, and alerts), connected 13-step pipeline links, and verification promotion from citizen report to analysis-ready observations (`expert_verified_citizen_report`).
- **Botanical Species Profiles (`GET /api/species/{id}/profile`, `SpeciesExplorer.jsx`):** Full target species dossier modal displaying verified dataset photographs, Nepal record counts, baseline suitability metrics, and CMIP6 comparisons.
- **Reports & Scientific Downloads (`reports_service.py`, `reports_and_knowledge_routes.py`, `ReportsDownloads.jsx`):** UTF-8 CSV and vector `fpdf2` PDF generation for all 7 report types (`species`, `observations`, `districts`, `scenarios`, `suitability`, `datasets`, `priorities`) embedding sources, methods, UTC dates, and mandatory limitations.
- **Research Knowledge Centre (`knowledge_service.py`, `KnowledgeCentre.jsx`):** Indexed project documentation search and document-grounded Q&A assistant (`POST /api/knowledge/ask`) citing verified local files without fabricating references.
- **Security & UX Hardening (`main.py`, `climate_and_suitability_routes.py`, `Layout.jsx`, `backend/.env.example`):** Security response headers, safe internal error handling, `X-Reviewer-Token` authorization on report review and SDM model retraining, and clean async status indicators.
- **Complete Phase 6 Documentation (`docs/`):** Added `architecture.md`, `installation.md`, `api_documentation.md`, `dataset_sources.md`, `data_licensing.md`, `climate_methodology.md`, `model_evaluation.md`, `scientific_limitations.md`, `hackathon_demo.md`, and updated `README.md`.
