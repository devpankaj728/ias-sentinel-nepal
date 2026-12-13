# IAS Sentinel Nepal — Phase Development Log

## Phase 1 — Foundation, Database Schema, API & Scientific Shell

**Status:** Completed & Verified (waiting for user approval before Phase 2)

### Implemented
- Unified repository layout (`backend/`, `frontend/`, `data/`, `ml/`, `docs/`).
- FastAPI + SQLAlchemy + SQLite backend with all 11 relational tables: `species`, `observations`, `data_sources`, `uploaded_images`, `identification_results`, `environmental_records`, `climate_datasets`, `climate_scenarios`, `citizen_reports`, `verification_records`, and `model_versions`.
- Factual seeding of the 3 initial target invasive species (*Ageratina adenophora*, *Mikania micrantha*, *Lantana camara*) plus 8 external data sources.
- Endpoints mounted at `/api` (with `/api/v1` alias): `GET /api/health`, `GET /api/overview`, `GET /api/species`, `GET /api/species/{id}`, `POST /api/species`, `GET /api/observations`, `POST /api/observations`, and `GET /api/data-sources`.
- React + Vite + Tailwind CSS v4 frontend with deep forest green / charcoal theme, responsive navigation across all 19 modules (covering all 15 Phase 1 navigation targets plus 4 master modules), factual Recharts charts, live `Overview Dashboard`, live `Invasive Species Explorer`, live `Environmental Data Explorer`, `About the Project`, and integrity-compliant views for upcoming phases.

### Remaining / Pending Subsequent Phases
- **Phase 2:** Two-level AI plant identification & target invasive screening service.
- **Phase 3:** Live GBIF/iNaturalist ingestion for Nepal, interactive Leaflet distribution map, and citizen reporting workflow.
- **Phase 4:** Climate data ingestion (NASA POWER / WorldClim / CHELSA), elevation integration, and historical trend analysis.
- **Phase 5:** Habitat suitability modelling, CMIP6/SSP future comparisons, newly suitable area classification, and protected-area boundary monitoring.
- **Phase 6:** Early warning system, investigation priority ranking, satellite NDVI/EVI monitoring, and spread pathway analysis.
- **Phase 7:** Knowledge centre and reproducible report/CSV/GeoJSON exports.
