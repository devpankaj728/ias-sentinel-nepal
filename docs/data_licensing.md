# IAS Sentinel Nepal — Data Licensing & Attribution

IAS Sentinel Nepal strictly preserves upstream license terms and attributes every source in UI views, JSON metadata, and CSV/PDF reports.

| Dataset / Source | License / Terms | Attribution & Restrictions |
|---|---|---|
| **GBIF Occurrences** | Per-record `CC0`, `CC-BY 4.0`, `CC-BY-NC 4.0` | Record-level attribution preserved in SQLite `observations.license` & `attribution`. |
| **iNaturalist API & Media** | Observer-selected `CC0`, `CC-BY`, `CC-BY-NC` | Non-commercial filters respected; photographs restricted to permissive CC licenses for training. |
| **PlantNet MobileNetV4 (PlantCLEF2024)** | `Apache-2.0` | Used via `timm` feature extractor with full attribution. |
| **CHELSA v2.1 & CMIP6 Rasters** | `CC BY 4.0` | Cite Karger et al. (2017, 2021); commercial compliance & source URL logged. |
| **NASA POWER** | US Federal Public Domain | `17 U.S.C. § 105`; free for scientific & operational environmental use. |
| **Copernicus DEM & Sentinel-2 L2A** | Copernicus Sentinel Data Terms | Free, full, and open access courtesy ESA / European Commission. |
| **ESA WorldCover 2021** | `CC BY 4.0` | European Space Agency WorldCover consortium (`v200`). |
| **geoBoundaries Nepal ADM0/1/2** | `CC BY 4.0` | Runfola et al. (2020), geoBoundaries open academic boundary archive. |
| **OSM Protected Areas** | `ODbL 1.0` | `© OpenStreetMap contributors`; preserved in GeoJSON headers and map footers. |
| **Natural Earth 10m Vectors** | Public Domain (`CC0` equivalent) | Natural Earth public cartographic data. |

*Note:* WorldClim (`geodata.ucdavis.edu`) restricts commercial redistribution; it timed out during Phase 5 downloads and was not redistributed or bundled.
