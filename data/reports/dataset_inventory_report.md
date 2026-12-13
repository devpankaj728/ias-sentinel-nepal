# IAS Sentinel Nepal — Phase 2 Dataset Inventory Report
Generated: 2026-12-13T07:44:13.483978+00:00
Available Storage: 327.3 GB free / 510.85 GB total

## 1. Occurrence Counts by Species
| Species | Total Records | Nepal Records | Broader Reference | Verified | Unverified |
| :--- | ---: | ---: | ---: | ---: | ---: |
| *Ageratina adenophora* (Banmara (Crofton weed)) | 270 | 196 | 74 | 220 | 50 |
| *Mikania micrantha* (Mikania (Mile-a-minute weed)) | 197 | 122 | 75 | 179 | 18 |
| *Lantana camara* (Lantana (Common lantana)) | 268 | 198 | 70 | 240 | 28 |

## 2. Successful Downloads & Audited Datasets
| Code | Dataset | Domain | Status | Records | License |
| :--- | :--- | :--- | :--- | ---: | :--- |
| `gbif_occurrences` | GBIF Plant Occurrences (Cleaned) | Plant Observations | cleaned | 361 | Record-level CC0 / CC-BY / CC-BY-NC (tracked per observation) |
| `inaturalist_occurrences` | iNaturalist Plant Observations (Cleaned) | Plant Observations | cleaned | 374 | Observer-level CC0 / CC-BY / CC-BY-NC / All rights reserved |
| `plantnet_300k_audit` | Pl@ntNet-300K-v2 Coverage, Class Balance & License Audit | Plant Image Datasets | inspected_metadata_only | 306087 | cc-by-4.0 (per-image: cc-by-sa / cc-by-nc / cc-by-nc-sa) |
| `nasa_power_transect` | NASA POWER Historical Climate (Nepal Transect) | Historical Climate | cleaned | 6 | US Federal Public Domain (17 U.S.C. § 105) |
| `nepal_transect_elevation` | Nepal Station Elevation Profile (DEM) | Elevation | cleaned | 6 | CC BY 4.0 (Open-Meteo / Copernicus DEM) |
| `osm_nepal_protected_areas` | Nepal Protected Areas Index (OpenStreetMap) | Protected Areas | cleaned | 11 | ODbL (Open Database License) |
| `worldclim_v21_10m_bio` | WorldClim v2.1 Historical Bioclimatic Variables (10m) | Historical Climate | accessible_remote_raster | 0 | Free for academic/non-commercial research (commercial redistribution restricted) |
| `worldclim_cmip6_ssp245_10m` | WorldClim CMIP6 MIROC6 SSP2-4.5 (2041-2060, 10m) | Future Climate (CMIP6) | accessible_remote_raster | 0 | WorldClim Academic / Non-Commercial + CMIP6 Attribution |
| `worldclim_cmip6_ssp585_10m` | WorldClim CMIP6 MIROC6 SSP5-8.5 (2041-2060, 10m) | Future Climate (CMIP6) | accessible_remote_raster | 0 | WorldClim Academic / Non-Commercial + CMIP6 Attribution |
| `chelsa_v21_bio1` | CHELSA v2.1 Mean Annual Air Temperature (BIO1, 1km) | Historical Climate | accessible_remote_raster | 0 | CC BY 4.0 |
| `esa_worldcover_catalog` | ESA WorldCover 10m Land Cover (Central Nepal Tile N27E084, v200) | Land Cover | accessible_remote_raster | 0 | CC BY 4.0 |

## 3. Failed or Partial Downloads
- None recorded in current run.

## 4. Missing Data & Known Gaps
- Full national 30m DEM (USGS SRTM GeoTIFF tiles) not yet downloaded; transect point elevations collected via Open-Meteo DEM.
- Full global/Nepal clipped WorldClim v2.1 & CHELSA GeoTIFF raster stacks probed for access & size; clipping to Nepal boundary scheduled prior to Phase 5 SDM.
- Land-cover raster classification (ESA WorldCover 10m tiles for Nepal) requires bounding-box tile download.
- Full Pl@ntNet-300K-v2 image archive (images.zip = 41.82 GB) was inspected for taxonomy, coverage, class balance, and licensing without downloading the bulk ZIP because no model is trained in Phase 2.

## 5. Manual Tasks
- Review Pl@ntNet-300K target invasive species coverage gaps (especially species absent from Pl@ntNet-300K) and plan targeted GBIF/iNaturalist image curation if needed in Phase 3.
- If official government protected-area polygons beyond OpenStreetMap boundaries are required, download Nepal DNPWC / WDPA Protected Planet boundary shapefiles after free portal registration and place them under data/raw/protected_areas/.
- If USGS EarthExplorer bulk SRTM/Landsat tiles are needed, supply USGS M2M credentials or download Nepal tiles manually into data/raw/elevation/ and data/raw/landcover/.