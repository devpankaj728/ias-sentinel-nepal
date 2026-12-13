# IAS Sentinel Nepal — Phase Development Log

## Phase 1 — Foundation, Database Schema, API & Scientific Shell

**Status:** Completed (awaiting user verification & approval to start Phase 2)

### Implemented
- Unified repository layout (`backend/`, `frontend/`, `data/`, `ml/`, `docs/`).
- FastAPI + SQLAlchemy + SQLite backend with extensible `species`, `observations`, and `data_sources` tables.
- Factual seeding of the 3 initial target invasive species (*Ageratina adenophora*, *Mikania micrantha*, *Lantana camara*) with verified GBIF `taxonKey` and iNaturalist `taxon_id` references, plus 8 external data sources.
- Dynamic `POST /api/v1/species` endpoint enabling new species registration without schema changes.
- React + Vite + Tailwind CSS v4 frontend featuring a deep forest green / charcoal environmental theme, responsive navigation across all 19 modules, live `Overview Dashboard`, live `Invasive Species Explorer`, live `Environmental Data Explorer`, `About the Project`, and integrity-compliant views for Phases 2–7 modules.

### Remaining / Pending Subsequent Phases
- **Phase 2:** Two-level AI plant identification & target invasive screening service.
- **Phase 3:** Live GBIF/iNaturalist ingestion for Nepal, interactive Leaflet distribution map, and citizen reporting workflow.
- **Phase 4:** Climate data ingestion (NASA POWER / WorldClim / CHELSA), elevation integration, and historical trend analysis.
- **Phase 5:** Habitat suitability modelling, CMIP6/SSP future comparisons, newly suitable area classification, and protected-area boundary monitoring.
- **Phase 6:** Early warning system, investigation priority ranking, satellite NDVI/EVI monitoring, and spread pathway analysis.
- **Phase 7:** Knowledge centre and reproducible report/CSV/GeoJSON exports.
