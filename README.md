# IAS Sentinel Nepal

**IAS Sentinel Nepal** is an integrated AI, climate-science, and geospatial monitoring platform built to investigate how climate change may influence the potential distribution and spread of invasive alien plant species in Nepal, and which locations should be prioritized for field monitoring.

> **Core Research Question:**  
> *"How could changing climate conditions influence the potential distribution of invasive alien plants in Nepal, and which locations should be monitored?"*

## Target Invasive Flora (Initial Registry)
1. **Banmara (Crofton weed)** — *Ageratina adenophora* (Asteraceae)
2. **Mikania (Mile-a-minute weed)** — *Mikania micrantha* (Asteraceae)
3. **Lantana (Common lantana)** — *Lantana camara* (Verbenaceae)

Additional plant species can be registered dynamically via `POST /api/species` or the UI without schema changes.

## Key Capabilities Across All 19 Modules
- **Two-Level AI Plant Identification:** `PlantNet/mobilenetv4-hybrid-m-plantclef2024` (7,806-taxa backbone) + custom transfer-learning invasive screener distinguishing verified target matches from uncertain/unknown flora.
- **Nepal Distribution Map, Protected Areas & Citizen Science:** Interactive React Leaflet GIS with strict marker separation (`verified`, `unverified_report`, `ai_suggestion`), `ADM1`/`ADM2` boundaries, 15 protected areas, photo-validated citizen reporting, and `X-Reviewer-Token` expert verification.
- **Climate Change & Experimental Habitat Suitability:** CHELSA v2.1 (`1981–2010`) + 9 CMIP6 multi-GCM ensembles (`GFDL-ESM4`, `IPSL-CM6A-LR`, `MRI-ESM2-0` across `SSP1-2.6`, `SSP3-7.0`, `SSP5-8.5` for `2011–2100`), Copernicus DEM GLO-30, ESA WorldCover 2021, and Natural Earth 10m corridors aligned to `0.025°` (`EPSG:4326`), driving dual-model ensemble SDMs evaluated via 4-fold spatial block CV.
- **Decision Support & Monitoring:** Explainable 100-point District Investigation Priorities, 6-category Early Warning Alerts, NASA POWER 1990–2024 climate trends, Sentinel-2 Level-2A post-monsoon NDVI tracking, and corridor proximity analytics.
- **Reports & Document-Grounded Knowledge Centre:** Reproducible CSV + `fpdf2` PDF scientific exports and BM25/TF-IDF local documentation Q&A citing exact repository sources.

## Quick Start

```powershell
# 1. Start FastAPI Backend (http://127.0.0.1:8000)
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# 2. Start React + Vite Frontend (http://127.0.0.1:5173)
npm.cmd run dev --prefix frontend -- --host 127.0.0.1 --port 5173 --strictPort

# 3. Run Complete Integration Test Suite
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

See [docs/installation.md](docs/installation.md) for environment configuration (`backend/.env.example`) and pipeline scripts.

## Documentation Index
- [Architecture](docs/architecture.md)
- [Installation Guide](docs/installation.md)
- [API Documentation](docs/api_documentation.md)
- [Dataset Sources](docs/dataset_sources.md)
- [Data Licensing & Attribution](docs/data_licensing.md)
- [Climate & SDM Methodology](docs/climate_methodology.md)
- [Model Evaluation](docs/model_evaluation.md)
- [Scientific Limitations](docs/scientific_limitations.md)
- [Hackathon Demonstration Guide](docs/hackathon_demo.md)
- [Phase Development Log](docs/PHASE_LOG.md)
- [Phase 5 Technical Report](docs/PHASE5_TECHNICAL_REPORT.md)
