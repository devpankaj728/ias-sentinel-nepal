# IAS Sentinel Nepal — Dataset Sources

All biodiversity, botanical imagery, climate, elevation, corridor, and remote-sensing inputs are ingested from verifiable public archives and catalogued in `data/metadata/dataset_sources_registry.json` and SQLite `dataset_inventory`.

1. **GBIF (Global Biodiversity Information Facility):**
   - Portal: `https://www.gbif.org/` | API: `https://api.gbif.org/v1/occurrence/search`
   - Used for georeferenced Nepal & global occurrences of *Ageratina adenophora* (`5400613`), *Mikania micrantha* (`5398421`), and *Lantana camara* (`2925303`).
2. **iNaturalist Open Data & API:**
   - Portal: `https://www.inaturalist.org/` | API: `https://api.inaturalist.org/v1/observations`
   - Used for Research-Grade occurrences (`quality_grade=research`) and CC-licensed botanical training photographs.
3. **Pl@ntNet MobileNetV4-Hybrid-M (PlantCLEF2024) & Pl@ntNet-300K-v2:**
   - Hugging Face: `PlantNet/mobilenetv4-hybrid-m-plantclef2024` (7,806 botanical species backbone).
   - Zenodo `10419064`: Audited for taxonomic overlap (confirmed 0/3 Nepal target IAS in its 1,000 European classes; documented transparently).
4. **CHELSA v2.1 Climatologies & CMIP6 Downscaled Futures:**
   - Host: `https://os.zhdk.cloud.switch.ch/chelsav2/GLOBAL/climatologies/`
   - Used for 30 arc-sec (~1 km) baseline (`1981-2010`) and 9 CMIP6 multi-GCM ensemble horizons (`GFDL-ESM4`, `IPSL-CM6A-LR`, `MRI-ESM2-0` across `SSP1-2.6`, `SSP3-7.0`, `SSP5-8.5` for `2011-2040`, `2041-2070`, `2071-2100`).
5. **NASA POWER Monthly Historical Climatology:**
   - API: `https://power.larc.nasa.gov/api/temporal/monthly/point`
   - Used for 1990–2024 annual temperature and precipitation series across 7 Nepal sentinel stations (`Kathmandu`, `Pokhara`, `Chitwan`, `Biratnagar`, `Nepalgunj`, `Surkhet`, `Jumla`).
6. **Copernicus DEM GLO-30 & Sentinel-2 Level-2A (Element84 Earth Search STAC):**
   - STAC API: `https://earth-search.aws.element84.com/v1/search` | DEM S3 COGs: `https://copernicus-dem-30m.s3.amazonaws.com/`
   - Used for Nepal elevation (`47.8–7899.6 m`), slope derivatives, and post-monsoon 2020/2022/2024 NDVI time series across 5 protected-area/corridor ROIs.
7. **ESA WorldCover 2021 v200 (Microsoft Planetary Computer STAC + SAS):**
   - STAC: `https://planetarycomputer.microsoft.com/api/stac/v1/search` (24 COG overview tiles loaded for Nepal land-cover audit).
8. **Administrative Boundaries, Protected Areas & Corridors:**
   - **geoBoundaries ADM0/ADM1/ADM2:** National, 7 province, and 75 district (`73` unique names) GeoJSON polygons.
   - **OpenStreetMap Protected Areas:** 15 Nepal national parks, wildlife reserves, and conservation areas (`Chitwan NP`, `Bardiya NP`, `Langtang NP`, `Sagarmatha NP`, `Annapurna CA`, `Koshi Tappu WR`, etc.).
   - **Natural Earth 10m Vectors:** Public-domain highways (`109` segments), major river centerlines (`8`), and cities/towns (`17`) clipped to Nepal *(used after `overpass-api.de` returned upstream throttling/ban)*.
