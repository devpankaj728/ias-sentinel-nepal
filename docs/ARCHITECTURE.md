# IAS Sentinel Nepal — System Architecture

## 1. Mission & Research Question

**Research Question:**
> *"How could changing climate conditions influence the potential distribution of invasive alien plants in Nepal, and which locations should be monitored?"*

IAS Sentinel Nepal combines AI plant identification, biodiversity observations, climate data, GIS, environmental suitability modelling, citizen science, and early-warning decision support inside a single modular repository (`ias-sentinel-nepal/`).

---

## 2. Repository Structure

```text
ias-sentinel-nepal/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # REST endpoints mounted at /api and /api/v1
│   │   ├── core/            # Configuration, settings, module registry, integrity charter
│   │   ├── db/              # SQLAlchemy engine, session lifecycle, factual seed
│   │   ├── models/          # 11 extensible ORM models
│   │   ├── schemas/         # Pydantic v2 request/response contracts
│   │   └── main.py          # FastAPI application entrypoint
│   ├── tests/               # Pytest integration suite
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # Shared layout & scientific integrity banners
│   │   ├── data/            # Client route registry for all 19 modules
│   │   ├── pages/           # Module views (Overview, Species Explorer, Data Explorer, About, Planned)
│   │   ├── services/        # Axios API client
│   │   ├── App.jsx
│   │   ├── index.css        # Deep forest green & charcoal environmental theme
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── data/                    # SQLite database (ias_sentinel.db) & future raster/vector inputs
├── ml/                      # Future Phase 2 plant recognition & Phase 5 SDM pipelines
├── docs/                    # Architecture, data source assessments, phase log
└── README.md
```

---

## 3. Database Schema (11 Relational Tables)

Managed via SQLAlchemy ORM in `backend/app/models/`:
1. **`species`**: Target & reference plant species (extensible via `POST /api/species` without schema edits).
2. **`observations`**: Georeferenced occurrence records with `source_type`, `verification_status`, and `is_unverified_citizen`.
3. **`data_sources`**: External biodiversity, climate, image, and geospatial dataset catalog.
4. **`uploaded_images`**: Metadata & hash tracking for uploaded plant images.
5. **`identification_results`**: Two-tier general plant ID + target invasive screening outputs.
6. **`model_versions`**: AI & SDM model registry with explicit evaluation status (never fabricated accuracy).
7. **`climate_datasets`**: Staged/ingested climate & elevation datasets.
8. **`climate_scenarios`**: Historical baseline & CMIP6/SSP future climate scenario definitions.
9. **`environmental_records`**: Site-level or grid-cell climate/elevation/land-cover predictors.
10. **`citizen_reports`**: Citizen field submissions separated from confirmed records until reviewed.
11. **`verification_records`**: Expert/curator verification audit trail.

---

## 4. Scientific Integrity Enforcement

1. **No fabricated data**: Zero synthetic observations, climate readings, or model accuracies.
2. **Explicit unavailability**: Unpopulated metrics return and render `"Data unavailable"` or `"Insufficient data"`.
3. **Strict terminology**: Habitat suitability is never equated with confirmed occurrence or invasion probability.
4. **Citizen science separation**: Unverified citizen submissions are labeled separately from verified records.
5. **AI screening safeguards**: An `"Unknown or unsupported plant"` result is never treated as proof that a plant is non-invasive.
