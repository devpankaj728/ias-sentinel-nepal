# IAS Sentinel Nepal

**IAS Sentinel Nepal** is an AI-powered environmental monitoring platform investigating how climate change may influence the potential distribution and spread of invasive alien plant species in Nepal, and which locations should be prioritized for monitoring.

> **Core Research Question:**  
> *"How could changing climate conditions influence the potential distribution of invasive alien plants in Nepal, and which locations should be monitored?"*

## Target Invasive Species (Initial)
1. **Banmara** — *Ageratina adenophora* (Asteraceae)
2. **Mikania** — *Mikania micrantha* (Asteraceae)
3. **Lantana** — *Lantana camara* (Verbenaceae)

The SQLite database schema supports registering additional species dynamically via `POST /api/v1/species` without modifying database architecture.

## Technology Stack
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic, SQLite, Uvicorn
- **Frontend:** React, Vite, Tailwind CSS, React Router, Axios, Recharts, Leaflet / React Leaflet

## Running Locally (Phase 1)

### 1. Backend API
```powershell
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```
API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Web App
```powershell
npm.cmd run dev --prefix frontend
```
Frontend URL: `http://localhost:5173`

### 3. Backend Tests
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

## Documentation
- [System Architecture](docs/ARCHITECTURE.md)
- [Data Sources & Licensing](docs/DATA_SOURCES.md)
- [Phase Development Log](docs/PHASE_LOG.md)
