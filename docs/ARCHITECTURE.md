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
│   │   ├── api/v1/          # Versioned REST endpoints (/api/v1/...)
│   │   ├── core/            # Configuration, settings, module registry, integrity charter
│   │   ├── db/              # SQLAlchemy engine, session lifecycle, factual seed
│   │   ├── models/          # Extensible ORM models (Species, DataSource, Observation)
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

## 3. Database Extensibility Design

The SQLite schema (managed via SQLAlchemy ORM) separates:
- **`species`**: Stores common name, Nepali name, scientific name, family, GBIF `taxonKey`, iNaturalist `taxon_id`, target invasive flag, priority tier, and ecological notes. New invasive species can be added via `POST /api/v1/species` or data migrations without altering the schema.
- **`observations`**: Stores georeferenced records linked to `species.id` with explicit `source_type`, `verification_status`, and `is_unverified_citizen` flags so unverified citizen submissions are never conflated with verified records.
- **`data_sources`**: Tracks external datasets, licensing terms, geographic coverage, access methods, and current integration status.

---

## 4. Scientific Integrity Enforcement

1. **No fabricated data**: Zero synthetic observations, climate readings, or model accuracies.
2. **Explicit unavailability**: Unpopulated metrics return and render `"Data unavailable"` or `"Insufficient data"`.
3. **Strict terminology**: Habitat suitability is never equated with confirmed occurrence or invasion probability.
4. **Citizen science separation**: Unverified citizen submissions are labeled separately from verified records.
5. **AI screening safeguards**: An `"Unknown or unsupported plant"` result is never treated as proof that a plant is non-invasive.
