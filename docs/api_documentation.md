# IAS Sentinel Nepal — API Documentation

Base URL: `http://127.0.0.1:8000/api` (also aliased at `/api/v1`). Interactive OpenAPI Swagger UI is available at `/docs`.

## System & Species
- `GET /api/health` — Database status, runtime environment, and active phase (`current_phase: 6`).
- `GET /api/overview` — Live database counts across species, observations, represented districts, climate datasets, suitability readiness, priority leads, alerts, and all 19 modules.
- `GET /api/species` / `POST /api/species` — List or register invasive flora dynamically.
- `GET /api/species/{identifier}` & `GET /api/species/{identifier}/profile` — Full botanical profile including verified sample photos, Nepal observation breakdown, baseline suitability metrics, and CMIP6 comparisons.
- `GET /api/species/{slug}/photos/{filename}` — Serve verified botanical reference images.

## Data Collection & Management (Phase 2)
- `GET /api/data/sources`, `GET /api/data/datasets`, `GET /api/data/statistics`, `GET /api/data/quality`
- `POST /api/data/import/gbif`, `POST /api/data/import/inaturalist`, `POST /api/data/import/environmental`, `POST /api/data/inspect/plantnet`
- `POST /api/data/upload` (CSV/XLSX) & `GET /api/data/export?format=csv|geojson`

## AI Plant Identification (Phase 3)
- `POST /api/identify` — Upload plant image (+ optional lat/lon) for Tier 1 PlantCLEF recognition + Tier 2 target invasive screening (`>= 10 MB` guard, SHA-256 hash).
- `GET /api/identifications`, `POST /api/identifications/{id}/verify`, `GET /api/models`

## Geospatial Map, Protected Areas & Citizen Science (Phase 4)
- `GET /api/map/observations` — Filterable Nepal occurrence markers strictly tagged `verified`, `unverified_report`, or `ai_suggestion`.
- `GET /api/map/boundaries?level=adm0|adm1|adm2`, `GET /api/map/protected-areas`, `GET /api/map/statistics`, `GET /api/map/districts`, `GET /api/protected-areas/monitoring`
- `POST /api/reports`, `GET /api/reports`, `GET /api/reports/{id}`, `GET /api/reports/{id}/photo`
- `PUT /api/reports/{id}/review` — Authorized expert review (`X-Reviewer-Token` header required). Approved/corrected reports promote cleanly into `observations`.

## Climate Change Intelligence, Early Warning & Monitoring (Phase 5)
- `POST /api/suitability/predict` — Returns suitability statistics for `species_slug` & `scenario_key`; `retrain_models=true` requires `X-Reviewer-Token` and runs asynchronously via `BackgroundTasks`.
- `GET /api/suitability/map` — Geo-registered RGBA PNG surface overlay, `ADM2` district statistics, and uncertainty notices across `current`, `future`, `change`, `newly_suitable`, `decreasing`, and `uncertainty` modes.
- `GET /api/climate/scenarios`, `GET /api/climate/comparison`, `GET /api/climate/newly-suitable-areas`, `GET /api/climate/district-summary`, `GET /api/climate/variables`
- `GET /api/alerts` — Evidence-based alerts across all 6 monitoring categories.
- `GET /api/investigation-priorities` — 100-point district surveillance ranking with explicit rationale & `additional_info_required`.
- `GET /api/trends/environmental`, `GET /api/satellite/ndvi`, `GET /api/pathways/corridors`

## Reports & Research Knowledge Centre (Phase 6)
- `GET /api/reports/catalog` — Supported report types & metadata.
- `GET /api/reports/export?report_type={type}&format=csv|pdf&scenario_key={key}` — Streams CSV/PDF reports for `species`, `observations`, `districts`, `scenarios`, `suitability`, `datasets`, and `priorities`.
- `GET /api/knowledge/documents`, `GET /api/knowledge/search?q=...`, `POST /api/knowledge/ask`
