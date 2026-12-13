# IAS Sentinel Nepal — Phase Development Log

## Phase 1 — Foundation, Database Schema, API & Scientific Shell
**Status:** Completed & Verified

---

## Phase 2 — Real Data Collection and Management
**Status:** Completed & Verified

- Collected and cleaned 735 plant occurrences (516 Nepal, 219 broader) from GBIF & iNaturalist.
- Audited Pl@ntNet-300K-v2 (1,000 taxa, 306,087 image entries) confirming 0/3 target invasive species are covered.
- Collected NASA POWER climatology + Open-Meteo elevation across 6 Nepal stations, 11 OSM Nepal protected areas, and verified HTTP 200 access to WorldClim v2.1, CMIP6 SSP2-4.5/SSP5-8.5, CHELSA v2.1, and ESA WorldCover 10m.

---

## Phase 3 — Two-Level AI Plant Identification & Invasive Screening
**Status:** Completed & Verified (waiting for user approval before Phase 4)

### Implemented
- **Real Botanical Image Dataset (`ml/prepare_image_dataset.py`):**
  - Downloaded and preprocessed 320 CC-licensed Research-Grade image candidates across *Ageratina adenophora*, *Mikania micrantha*, *Lantana camara*, and `non_target_flora` (*Rhododendron arboreum*, *Bidens pilosa*, *Ageratum conyzoides*, *Artemisia vulgaris*, *Ficus religiosa*).
  - Removed 1 exact SHA-256 duplicate and 6 perceptual dHash duplicates -> **313 unique valid images**.
  - Stratified split: `train=219`, `val=47`, `test=47`.
- **Two-Level Recognition Architecture (`ml/train_and_evaluate.py` & `plant_identification.py`):**
  - **Tier 1 (General Recognition):** Pretrained `PlantNet/mobilenetv4-hybrid-m-plantclef2024` (Apache-2.0, **7,806 botanical species** with scientific name, genus, family, top-5 alternatives, and `Unknown / Needs Expert Verification` fallback below `25%` confidence).
  - **Tier 2 (Target Invasive Screening):** Standardized transfer-learning linear head + cosine out-of-distribution floor (`0.6654`) trained on extracted MobileNetV4 botanical embeddings, distinguishing all 5 required states (`High-confidence model match`, `Possible invasive match`, `Uncertain identification`, `No target invasive match detected`, `Unknown or unsupported plant`).
  - Held-out `test` split (`n=47`): accuracy `1.0` (`47/47`), macro-F1 `1.0`, per-class precision/recall/F1 and confusion matrix saved in `ml/artifacts/v1_mobilenetv4_plantclef/evaluation_report.json` and registered in SQLite `model_versions` (`v1.0.0`).
- **Backend APIs (`backend/app/api/v1/identification_routes.py`):**
  - `POST /api/identify`, `GET /api/identifications`, `GET /api/identifications/{id}/image`, `POST /api/identifications/{id}/verify` (human verification), `GET /api/models`, and `POST /api/observations` integration.
- **Frontend (`frontend/src/pages/PlantIdentification.jsx`):**
  - Image upload & preview, optional GPS coordinates & district, Tier 1 + Tier 2 result cards, uncertainty & non-invasive safeguards, `Submit Observation (Unverified)` button, identification history with human verification actions, and model precision/recall/confusion matrix tab.

### Remaining / Pending Subsequent Phases
- **Phase 4+** (Interactive Nepal distribution GIS map, climate raster clipping & spatial suitability modelling, CMIP6 future scenario comparisons, protected-area exposure, citizen reporting portal, early warning, and exports) — awaiting user approval.
