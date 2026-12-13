# IAS Sentinel Nepal

**IAS Sentinel Nepal** is an AI-powered environmental monitoring platform investigating how climate change may influence the potential distribution and spread of invasive alien plant species in Nepal, and which locations should be prioritized for monitoring.

> **Core Research Question:**  
> *"How could changing climate conditions influence the potential distribution of invasive alien plants in Nepal, and which locations should be monitored?"*

## Target Invasive Species (Initial)
1. **Banmara** — *Ageratina adenophora* (Asteraceae)
2. **Mikania** — *Mikania micrantha* (Asteraceae)
3. **Lantana** — *Lantana camara* (Verbenaceae)

The SQLite database schema supports registering additional species dynamically via `POST /api/species` without modifying database architecture.

## Technology Stack
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic, SQLite, Uvicorn, Pandas, NumPy, OpenPyXL
- **Data & Spatial:** `tifffile`, `imagecodecs`, SciPy, NumPy, Pandas, OpenPyXL
- **AI / ML:** PyTorch, `timm` (`PlantNet/mobilenetv4-hybrid-m-plantclef2024`), Pillow, custom NumPy/SciPy SDM ensembles (`MaxEntQuadraticModel` + `BaggedTreeEnsembleSDM`)
- **Frontend:** React, Vite, Tailwind CSS, React Router, Axios, Recharts, Leaflet / React Leaflet

## Running Locally

### 1. Backend API (Port 8000)
```powershell
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```
API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Web App (Port 5173)
```powershell
npm.cmd run dev --prefix frontend
```
Frontend URL: `http://localhost:5173`

### 3. Data Collection & AI Pipeline Scripts
```powershell
# Phase 2 real data collection & cleaning
backend\.venv\Scripts\python.exe -u backend\scripts\collect_phase2_data.py

# Phase 3 image dataset preparation & deduplication
backend\.venv\Scripts\python.exe -u ml\prepare_image_dataset.py

# Phase 3 transfer-learning training & held-out evaluation
backend\.venv\Scripts\python.exe -u ml\train_and_evaluate.py

# Phase 5 environmental/CMIP6 pipeline & spatial-CV SDM engine
backend\.venv\Scripts\python.exe -u backend\scripts\run_phase5_pipeline.py
```

### 4. Run Backend Integration Tests
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

## Documentation
- [System Architecture](docs/ARCHITECTURE.md)
- [Data Sources & Licensing](docs/DATA_SOURCES.md)
- [Phase Development Log](docs/PHASE_LOG.md)
- [Phase 2 Dataset Inventory Report](data/reports/dataset_inventory_report.md)
- [Phase 5 Technical Report](docs/PHASE5_TECHNICAL_REPORT.md)
