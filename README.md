# IAS Sentinel Nepal

**Team Name:** Ultima (team-3)
**Team Member:** Shivam kumar sah(Leader),jonson rai(presenter),Shrayamsha Aryal(reseacher),Pankaj kumar Singh(Coder)


**IAS Sentinel Nepal** is an AI- and climate-intelligence environmental monitoring platform that identifies Nepal's priority invasive alien plants from photographs and models how CMIP6 climate scenarios may shift their habitat suitability across Nepal's 73 districts and protected areas. It integrates biodiversity observations, two-tier computer vision, explainable species distribution modelling (SDM), citizen-science verification, and geospatial early-warning triage into one web application.

---

## 1. Problem

Invasive alien plant species—particularly **Banmara** (*Ageratina adenophora*), **Mikania** (*Mikania micrantha*), and **Lantana** (*Lantana camara*)—degrade forest regeneration, pasture productivity, wetland biodiversity, and protected-area buffer ecosystems across Nepal:

- **Climate-driven range shifts:** As temperatures rise across Himalayan elevation gradients, lowland and mid-hill invasive plants may find newly compatible thermal niches at higher elevations.
- **Who is affected:** Conservation managers (e.g., Chitwan National Park, Bardiya National Park, Annapurna Conservation Area), forestry officers, smallholder farmers, and biodiversity researchers across Nepal.
- **Why existing data falls short:** Observations from GBIF, iNaturalist, and citizen reports are fragmented, heavily biased toward major road corridors, and disconnected from future climate projections or field prioritization workflows.

---

## 2. What It Does (Prototype & AI Component)

### End-to-End Platform & Architecture
The application connects **19 functional modules** backed by a **FastAPI + SQLite + PyTorch/SciPy** backend and a **React + Vite + Tailwind + Leaflet + Recharts** frontend:

1. **Overview & Species Explorer:** Live telemetry across supported taxa, `735` cleaned biodiversity records (`639` verified / `96` unverified citizen) covering `52/73` represented districts, and species dossiers with reference photos and scenario curves.
2. **Citizen Field Reporting & Expert Verification:** Photo-validated submissions (EXIF normalization, SHA-256 duplicate blocking, coordinate validation, reporter privacy masking) held separately from verified records until approved via `X-Reviewer-Token`.
3. **Interactive Nepal GIS & Protected Areas:** Leaflet maps separating verified occurrences, unverified reports, and AI suggestions alongside geoBoundaries (`ADM0`/`ADM1`/`ADM2`) and 15 protected-area boundaries.
4. **Early Warning, Priorities, Trends, Satellite & Corridors:** Evidence-backed monitoring alerts across 6 categories, an explainable 100-point District Investigation Priority Index, NASA POWER 1990–2024 historical trends, Sentinel-2 L2A post-monsoon NDVI monitoring (`5` ROIs), Natural Earth 10m highway/river proximity analytics, reproducible **CSV & PDF report exports** (`7` report types), and a document-grounded **Research Knowledge Centre**.

### AI / ML & Climate Modelling Innovation
- **Two-Tier Botanical AI Recognition (`ml/`):**
  - *Tier 1 (General Recognition):* Pretrained **PlantNet MobileNetV4-Hybrid-M (`PlantCLEF2024`)** (`7,806` species backbone via `timm`) provides general taxon identification with top-5 alternatives.
  - *Tier 2 (Target Invasive Screening):* A custom transfer-learning classifier head with cosine out-of-distribution (OOD) thresholding (`0.6654`) screens uploaded photographs specifically for *Ageratina adenophora*, *Mikania micrantha*, and *Lantana camara*, explicitly distinguishing matches from uncertain/unknown flora (`1.0` macro-F1 on a `n=47` held-out test split of CC-licensed photos).
- **Spatial-CV Habitat Suitability SDMs (`backend/app/services/sdm_suitability_engine.py`):**
  - Combines a **MaxEnt-style L2-regularized quadratic logistic model (`L-BFGS-B`)** and a **100-tree Bagged Gini Decision Tree ensemble** across 10 aligned `0.025°` (`EPSG:4326`) predictors (`bio1`, `bio4`, `bio5`, `bio6`, `bio12`, `bio15`, Copernicus DEM elevation & slope, highway/river `cKDTree` distance).
  - Mitigates roadside sampling bias using 50% Target-Group Effort Weighted + 50% Spatially Stratified Nepal background sampling, and evaluates generalization strictly via **4-fold longitudinal Spatial Block Cross-Validation**:
    - *Ageratina adenophora:* Spatial Block CV AUC `0.7304` (Max TSS `0.3996`)
    - *Mikania micrantha:* Spatial Block CV AUC `0.8022` (Max TSS `0.6311`)
    - *Lantana camara:* Spatial Block CV AUC `0.7716` (Max TSS `0.4490`)
  - Projects current (`1981–2010`) suitability against **9 CMIP6 multi-GCM ensembles** (`GFDL-ESM4`, `IPSL-CM6A-LR`, `MRI-ESM2-0` across `SSP1-2.6`, `SSP3-7.0`, `SSP5-8.5` for `2011–2040`, `2041–2070`, `2071–2100`), highlighting potentially newly suitable areas and extrapolation uncertainty.

---

## 3. How to Run It

### Step 1: Clone & Backend Setup
```powershell
git clone https://github.com/devpankaj728/ias-sentinel-nepal.git
cd ias-sentinel-nepal

cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pip.exe install scipy tifffile imagecodecs fpdf2
cd ..
```

### Step 2: Configure Environment Variables
Copy `backend/.env.example` to `backend/.env` and replace placeholder secrets before running locally:
```env
IAS_ENVIRONMENT=development
IAS_DATA_DIR=data
IAS_DATABASE_URL=sqlite:///data/ias_sentinel.db
IAS_EXPERT_REVIEW_TOKEN=YOUR_EXPERT_REVIEW_TOKEN
IAS_CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```
*(Note: Override the default development fallback token in `backend/app/core/config.py` using `IAS_EXPERT_REVIEW_TOKEN` in `backend/.env` before deployment.)*

### Step 3: Frontend Setup
```powershell
cd frontend
npm.cmd install
cd ..
```
### Step 4: Large Files (Google Drive)
GitHub limits standard individual file uploads to `25 MB` (web UI) / `100 MB` (git push). In this workspace, `data/raw/plantnet/plantnet300K_metadata.csv` is **`26.45 MB`** and the full pre-processed geospatial/raster `data/` directory totals **`229.37 MB`**.

- **Google Drive Link:** [Download `data.zip` (~172 MB compressed)](https://drive.google.com/file/d/1qhSIbfM0ALb_nQMDxeDAzpRtcjCENkq9/view?usp=sharing)
- **Where to place downloaded files:**
  1. Download `data.zip` from the Google Drive link above.
  2. Extract `data.zip` into the repository root (`ias-sentinel-nepal/`) so the paths resolve as:
     - `ias-sentinel-nepal/data/raw/plantnet/plantnet300K_metadata.csv`
     - `ias-sentinel-nepal/data/ias_sentinel.db`
     - `ias-sentinel-nepal/data/processed/climate/`
     - `ias-sentinel-nepal/data/processed/sdm/`
     - `ias-sentinel-nepal/data/processed/geospatial/`
  3. Alternatively, regenerate processed datasets directly from public APIs (requires outbound internet access):
     ```powershell
     backend\.venv\Scripts\python.exe -u backend\scripts\collect_phase2_data.py
     backend\.venv\Scripts\python.exe -u ml\prepare_image_dataset.py
     backend\.venv\Scripts\python.exe -u ml\train_and_evaluate.py
     backend\.venv\Scripts\python.exe -u backend\scripts\run_phase5_pipeline.py
     ```

### Step 5: Launch Backend & Frontend Locally
Open two terminals at `ias-sentinel-nepal/`:
```powershell
# Terminal 1 — FastAPI API (http://127.0.0.1:8000 | Swagger at /docs)
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000

# Terminal 2 — React + Vite UI (http://127.0.0.1:5173)
npm.cmd run dev --prefix frontend -- --host 127.0.0.1 --port 5173 --strictPort
```

Run automated backend integration tests:
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

---

## 4. Data Sources

| Dataset | Purpose | Source & Link |
|---|---|---|
| **GBIF Occurrences** | Cleaned plant presence records & licenses | [https://www.gbif.org/](https://www.gbif.org/) / [OpenAPI](https://techdocs.gbif.org/en/openapi/) |
| **iNaturalist Open Data** | Research-Grade records & CC-licensed plant images | [https://www.inaturalist.org/](https://www.inaturalist.org/) / [API](https://www.inaturalist.org/api) |
| **PlantCLEF2024 MobileNetV4** | 7,806-species pretrained botanical backbone | [Hugging Face Model Card](https://huggingface.co/PlantNet/mobilenetv4-hybrid-m-plantclef2024) |
| **Pl@ntNet-300K-v2** | Taxonomic coverage & class-balance audit | [Zenodo Record 10419064](https://zenodo.org/records/10419064) |
| **CHELSA v2.1 & CMIP6** | `1981–2010` baseline & CMIP6 SSP bioclimatic rasters | [https://chelsa-climate.org/](https://chelsa-climate.org/) / [Archive](https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/) |
| **NASA POWER** | `1990–2024` monthly climate time series (7 stations) | [https://power.larc.nasa.gov/](https://power.larc.nasa.gov/) |
| **Copernicus DEM GLO-30 & Sentinel-2 L2A** | Elevation, slope, & post-monsoon NDVI time series | [Element84 Earth Search STAC](https://earth-search.aws.element84.com/v1/search) |
| **ESA WorldCover 2021 v200** | Reference land-cover COG audit tiles | [Planetary Computer STAC](https://planetarycomputer.microsoft.com/api/stac/v1/collections/esa-worldcover) |
| **geoBoundaries (ADM0/1/2)** | Nepal national, 7 province, and district polygons | [https://www.geoboundaries.org/](https://www.geoboundaries.org/) |
| **OpenStreetMap Protected Areas** | 15 Nepal national parks, reserves & conservation areas | [https://www.openstreetmap.org/](https://www.openstreetmap.org/) |
| **Natural Earth 10m Vectors** | Public-domain highways, rivers, & urban centers | [https://www.naturalearthdata.com/](https://www.naturalearthdata.com/) |

---

## 5. Tools & Credits

- **AI Coding Assistants:** Gemini / Antigravity (used for code generation, refactoring, and documentation assistance in this workspace); `[TODO: confirm or list any additional AI tools used by team members, e.g., ChatGPT, GitHub Copilot, Cursor]`
- **Backend & ML Stack:** Python, FastAPI, Uvicorn, SQLAlchemy, Pydantic, SQLite, PyTorch, `timm`, `torchvision`, NumPy, SciPy, Pandas, OpenPyXL, Pillow, `tifffile`, `imagecodecs`, `fpdf2`, `httpx`, `pytest`
- **Frontend Stack:** React, Vite, Tailwind CSS, React Router, Axios, Recharts, Leaflet, React Leaflet, Lucide Icons

---

## 6. Disclaimer

> **Educational & Prototype Notice:**  
> This application is an experimental prototype built strictly for **educational, research, and hackathon demonstration purposes only**. It must **NOT** be used, deployed, or relied upon as a real-world environmental safety, biosecurity enforcement, or emergency warning service.
> - **Habitat suitability ≠ confirmed species presence or invasion probability.**
> - **Future CMIP6 projections are exploratory scenarios, not guaranteed predictions.**
> - **Satellite NDVI changes do not identify invasive plant species**, and **unverified citizen sightings require expert botanical confirmation**.

---

### Additional Documentation
Detailed module specifications live in [`docs/`](docs/): [`architecture.md`](docs/architecture.md), [`installation.md`](docs/installation.md), [`api_documentation.md`](docs/api_documentation.md), [`dataset_sources.md`](docs/dataset_sources.md), [`data_licensing.md`](docs/data_licensing.md), [`climate_methodology.md`](docs/climate_methodology.md), [`model_evaluation.md`](docs/model_evaluation.md), [`scientific_limitations.md`](docs/scientific_limitations.md), and [`hackathon_demo.md`](docs/hackathon_demo.md).
