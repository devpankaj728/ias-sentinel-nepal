# IAS Sentinel Nepal — Climate & Spatial Suitability Methodology

## 1. Environmental Raster Alignment (`EPSG:4326`)
All raster predictors are aligned onto a shared Nepal grid (`26.25°N–30.55°N`, `79.95°E–88.25°E`, resolution `0.025°`, shape `172 × 332`, `22,260` Nepal cells inside `ADM0`, rasterized into `75` `ADM2` polygons):
- **Dynamic Bioclimatic Variables (CHELSA v2.1, CC BY 4.0):** `bio1` (Annual Mean Temp °C), `bio4` (Temperature Seasonality), `bio5` (Max Temp Warmest Month °C), `bio6` (Min Temp Coldest Month °C), `bio12` (Annual Precipitation mm/yr), `bio15` (Precipitation Seasonality CV %). Native 30 arc-sec (~1 km) GeoTIFFs parsed with verified `GDAL_METADATA` scale/offset tags and bilinearly resampled (`scipy.ndimage.map_coordinates`).
- **Topography & Corridor Proxies (Static):** Copernicus DEM GLO-30 elevation (`47.8–7899.6 m`) and cosine-latitude terrain slope (`degrees`), paired with `cKDTree` metric distances to Natural Earth 10m major roads (`109` segments) and rivers (`8` segments).

## 2. CMIP6 Climate Scenario Matrix
Projections combine **3 CMIP6 GCMs** (`GFDL-ESM4`, `IPSL-CM6A-LR`, `MRI-ESM2-0`) across **3 SSP pathways** (`SSP1-2.6`, `SSP3-7.0`, `SSP5-8.5`) and **3 horizons** (`2011–2040`, `2041–2070`, `2071–2100`) compared against the `1981–2010` baseline. Multi-GCM ensemble means and inter-GCM standard deviations are computed at each grid cell (`~2.7 km`).

## 3. Presence-Background Modelling & Spatial Validation
- **Presence Filtering:** Strictly verified records (`gbif_human_observation`, `gbif_preserved_specimen`, `inat_research_grade`, and `expert_verified_citizen_report`), thinned to unique `0.025°` cells.
- **Bias-Aware Background:** 50% Target-Group Effort Weighted (smoothed all-species Nepal observation density) + 50% Spatially Stratified Nepal Background (`~1,180` cells), preventing conflation of unvisited areas with true absence.
- **Model Consensus:** Equal average of **MaxEnt-Quadratic-L2 Logistic (`L-BFGS-B`)** and **100-tree Bagged Gini Decision Trees** evaluated via **4-fold longitudinal spatial block cross-validation** (`<81.8°E`, `81.8–83.6°E`, `83.6–85.8°E`, `>=85.8°E`).

## 4. Suitability Change Classification & Uncertainty
Future surfaces are compared against baseline using the species-specific Max-TSS threshold `T` and margin `0.05`:
- **Remaining suitable:** `baseline >= T` and `future >= T`.
- **Potentially newly suitable area under the selected climate scenario:** `baseline < T`, `future >= T`, and `delta >= +0.05`.
- **Decreasing suitability:** `delta <= -0.05`.
Pixel uncertainty combines inter-model disagreement (`|P_maxent - P_rf|`), MESS environmental novelty outside the `[5%, 95%]` observed niche, distance to nearest verified record, and CMIP6 inter-GCM temperature spread.
