# IAS Sentinel Nepal — External Data Source Assessment

All candidate datasets from the master specification are catalogued below with verified access methods, licensing terms, and ecological/geospatial caveats prior to ingestion.

| Code | Dataset | Category | License Summary | Coverage & Access | Suitability & Caveats |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `gbif` | GBIF | Plant Observations | Record-level CC0 / CC-BY / CC-BY-NC (attribution required) | Global occurrences filterable by `country=NP` & `taxonKey` via GBIF OpenAPI v1 | Primary occurrence source; requires coordinate-uncertainty filtering and reporting-effort awareness. |
| `inaturalist` | iNaturalist | Plant Observations | Observer-selected CC0 / CC-BY / CC-BY-NC | Community & Research-Grade records in Nepal via iNaturalist REST API v1 | Separates Research-Grade vs. Needs-ID; spatial sampling bias toward roads/urban valleys. |
| `plantnet-300k` | Pl@ntNet-300K (Zenodo 10419064) | Plant Images | Image-level CC-BY-SA / CC-BY-NC / CC-BY-NC-SA | 306,146 images across 1,081 species (~31.7 GB) | Useful botanical benchmark; coverage of target Nepal IAS must be verified before training. |
| `nasa-power` | NASA POWER | Climate | US Federal Public Domain (17 U.S.C. § 105) | Global gridded daily/monthly series (1981–present) via REST API | Reliable historical trends; coarser grid requires elevation awareness in Nepal's mountains. |
| `worldclim` | WorldClim v2.1 & CMIP6 | Climate | Free for academic/non-commercial use (redistribution restricted) | Bioclimatic layers (BIO1–BIO19) & CMIP6 SSPs via GeoTIFF | Standard baseline & CMIP6 SSP predictors; non-commercial licensing must be respected. |
| `chelsa` | CHELSA Climate | Climate | CC BY 4.0 | ~1 km downscaled climate & CMIP6 variables via GeoTIFF/COG | Strong orographic precipitation handling for steep Himalayan terrain. |
| `usgs-earthexplorer` | USGS EarthExplorer | Geospatial | USGS Public Domain / Open Data | SRTM 30m DEM, Landsat, Sentinel products | Elevation/terrain & NDVI/EVI vegetation indices (vegetation change != IAS proof). |
| `openstreetmap` | OpenStreetMap | Geospatial | ODbL | Nepal boundaries, roads, rivers, land-use tags | Interactive basemap & corridor analysis for dispersal pathway modelling. |
