# IAS Sentinel Nepal — Master Dataset Sources Reference

Canonical machine-readable copy: [dataset_sources_registry.json](file:///c:/Users/sanji/ias-sentinel-nepal/data/metadata/dataset_sources_registry.json)

## 1. Plant Observations & Citizen Science
- **GBIF OpenAPI v1** (`https://api.gbif.org/v1/occurrence/search`) — Record-level CC0 / CC-BY / CC-BY-NC. Target keys: *Ageratina adenophora* (`5400613`), *Mikania micrantha* (`5398421`), *Lantana camara* (`2925303`).
- **iNaturalist API v1** (`https://api.inaturalist.org/v1/observations`) — Observer-level CC0 / CC-BY / CC-BY-NC. Target IDs: *Ageratina adenophora* (`64114`), *Mikania micrantha* (`165389`), *Lantana camara* (`50333`).

## 2. Plant Images & Pretrained Vision Models
- **Pl@ntNet-300K-v2** (`https://zenodo.org/records/10419064`) — Zenodo metadata CC-BY-4.0; images CC-BY-SA / CC-BY-NC / CC-BY-NC-SA (`306,087` images, `1,000` species; `0/3` target Nepal IAS covered).
- **PlantNet MobileNetV4-Hybrid-M (PlantCLEF2024)** (`PlantNet/mobilenetv4-hybrid-m-plantclef2024`) — Apache-2.0 (`7,806` SW European botanical species; Tier 1 backbone & Tier 2 embedding extractor).

## 3. Climate, Elevation & Land Cover
- **NASA POWER** (`https://power.larc.nasa.gov/api/temporal/climatology/point`) — US Federal Public Domain (`17 U.S.C. § 105`).
- **WorldClim v2.1 & CMIP6 Futures** (`https://www.worldclim.org/`) — Academic / non-commercial use.
- **CHELSA v2.1** (`https://chelsa-climate.org/`) — CC BY 4.0 (`~1 km` mountain-corrected climatologies).
- **Open-Meteo Elevation API** (`https://api.open-meteo.com/v1/elevation`) — CC BY 4.0.
- **USGS EarthExplorer** (`https://earthexplorer.usgs.gov/`) — USGS Public Domain / Open Data (SRTM DEM, Landsat).
- **ESA WorldCover 10m v200** (`https://esa-worldcover.org/`) — CC BY 4.0 (3°×3° Nepal tiles, e.g., `N27E084`).

## 4. Nepal Administrative & Protected-Area Boundaries
- **geoBoundaries Nepal (`NPL` ADM0 / ADM1 / ADM2)** (`https://www.geoboundaries.org/api/current/gbOpen/NPL/`) — CC BY 4.0 (National outline, 7 Provinces, 77 Districts).
- **OpenStreetMap Overpass API** (`https://overpass-api.de/api/interpreter`) — ODbL (Nepal protected areas, road networks, and river corridors).
- **Optional Manual Addition:** Official Nepal DNPWC / WDPA Protected Planet boundary shapefiles under `data/raw/protected_areas/`.
