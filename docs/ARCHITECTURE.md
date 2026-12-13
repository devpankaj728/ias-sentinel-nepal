# IAS Sentinel Nepal — System Architecture

## 1. Overview
IAS Sentinel Nepal integrates ecological biodiversity repositories, image-based AI recognition, climate projections, spatial GIS monitoring, explainable species distribution modelling (SDM), citizen science verification, and reproducible scientific reporting inside a unified architecture in `ias-sentinel-nepal/`.

```text
[React + Vite + Tailwind + Leaflet + Recharts Frontend (19 Active Modules)]
                                 |
                        HTTP / JSON / Multipart / PNG-PDF-CSV
                                 v
[FastAPI Backend (/api & /api/v1) + Security Headers + Pydantic Validation]
   |-- Identification Engine (ml/ & services/ai_identification.py)
   |     -> PlantCLEF2024 MobileNetV4 backbone (timm) + Invasive Screener Head
   |-- Spatial Monitoring & Citizen Workflow (spatial_monitoring.py, citizen_reports.py)
   |     -> Ray-casting ADM1/ADM2 assignment + OSM Protected Area distance + VerificationRecord
   |-- Climate & Geospatial Pipeline (climate_raster_pipeline.py)
   |     -> CHELSA v2.1 1981-2010 + 9 CMIP6 Ensembles + Copernicus DEM + ESA WorldCover + Natural Earth + NASA POWER + Sentinel-2 L2A NDVI
   |-- Habitat Suitability & Validation Engine (sdm_suitability_engine.py)
   |     -> MaxEntQuadraticModel (L-BFGS-B) + BaggedTreeEnsembleSDM + 4-Fold Spatial Block CV
   |-- Priority & Alert Engines (early_warning_and_priority.py)
   |     -> Multi-criteria Priority Index + 6-category Evidence-Backed Early Warnings
   |-- Reproducible Exports & Grounded Knowledge (reports_service.py, knowledge_service.py)
         -> UTF-8 CSV + fpdf2 PDF Exports + TF-IDF Document-Grounded Q&A
                                 |
                                 v
        [SQLite Database (data/ias_sentinel.db) + Aligned NPZ/GeoJSON Cache]
```

## 2. Database Schema
SQLAlchemy models persisted in `data/ias_sentinel.db`:
- `species`: Extensible taxonomic registry (`slug`, `common_name`, `scientific_name`, `family`, `gbif_taxon_key`, `inat_taxon_id`, `is_target_invasive`).
- `observations`: Cleaned GBIF/iNaturalist/citizen occurrences with `is_nepal`, `verification_status`, `is_unverified_citizen`, and source licensing.
- `data_sources`, `dataset_inventory`, `data_quality_reports`: External data provenance and automated cleaning audits.
- `uploaded_images`, `identification_results`, `model_versions`: Image recognition submissions, dual-level screening outputs, human review state, and active model tracking (`v1.0.0` AI + `sdm-v1.0-*` SDMs).
- `climate_datasets`, `climate_scenarios`, `environmental_records`: Baseline `1981-2010`, CMIP6 ensemble horizons, and Nepal meteorological station records.
- `citizen_reports`, `verification_records`: Photo-validated public reports separated from confirmed observations until reviewed with `X-Reviewer-Token`.

## 3. Connected 13-Step Operational Flow
1. Photograph uploaded (`/plant-identification`) ->
2. General PlantCLEF2024 identification + Tier 2 invasive screening ->
3. User submits observation or citizen report ->
4. Stored in SQLite strictly labeled unverified ->
5. Displayed cleanly under unverified marker styling (`/distribution-map`) ->
6. Authorized reviewer audits via `X-Reviewer-Token` (`/citizen-reporting`) ->
7. Approved reports promote to `expert_verified_citizen_report` in `observations` ->
8. Verified Nepal observations feed SDM calibration (`sdm_suitability_engine.py`) ->
9. Baseline & CMIP6 suitability analyzed (`/climate-analysis`) ->
10. Potentially newly suitable districts flagged (`/newly-suitable-areas`) ->
11. District priorities ranked (`/priority-ranking`) ->
12. Evidence-based alerts generated (`/early-warning`) ->
13. CSV/PDF reports & grounded docs served (`/reports-downloads`, `/knowledge-centre`).
