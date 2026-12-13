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
- **Phase 5+** (Climate Change Analysis, Current Habitat Suitability Modelling, Future CMIP6/SSP Scenarios, Newly Suitable Areas, Early Warning, Investigation Priorities, Satellite Vegetation Monitoring, Spread Pathways, Reports) — awaiting user approval.
