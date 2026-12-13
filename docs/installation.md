# IAS Sentinel Nepal — Installation & Execution Guide

## 1. Prerequisites
- Python `3.11+` (tested on Python `3.14.11` with `backend/.venv`)
- Node.js `18+` & `npm`
- Recommended Windows PowerShell terminal

## 2. Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
```
Copy `backend/.env.example` to `backend/.env` and set a strong `IAS_EXPERT_REVIEW_TOKEN` for expert review and model-retraining authorization.

## 3. Frontend Setup
```powershell
cd frontend
npm.cmd install
```

## 4. Data & Modelling Pipelines (Optional Re-Run — Pre-Populated Outputs Included)
All Phase 2–5 processed datasets, AI screening weights (`ml/artifacts/v1_mobilenetv4_plantclef/`), aligned CHELSA/CMIP6 rasters, and SDM surfaces are stored inside `data/`. To re-execute from scratch:
```powershell
# Phase 2: Occurrence & baseline environmental data collection
backend\.venv\Scripts\python.exe -u backend\scripts\collect_phase2_data.py

# Phase 3: Botanical image preparation & transfer-learning model
backend\.venv\Scripts\python.exe -u ml\prepare_image_dataset.py
backend\.venv\Scripts\python.exe -u ml\train_and_evaluate.py

# Phase 5: Climate/CMIP6 raster alignment, NASA POWER, Sentinel-2 NDVI, Corridors & SDMs
backend\.venv\Scripts\python.exe -u backend\scripts\run_phase5_pipeline.py
```

## 5. Starting the Application
Open two terminals at `ias-sentinel-nepal/`:
```powershell
# Terminal 1 — FastAPI API (http://127.0.0.1:8000)
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# Terminal 2 — React + Vite UI (http://127.0.0.1:5173)
npm.cmd run dev --prefix frontend -- --host 127.0.0.1 --port 5173 --strictPort
```

## 6. Verification Tests & Production Build
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
npm.cmd run build --prefix frontend
```
