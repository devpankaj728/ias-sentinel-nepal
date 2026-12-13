# IAS Sentinel Nepal — Phase 5 Technical Report: Climate Change Intelligence Engine

## 1. Research Question & Scope
This technical report documents the Phase 5 Climate Change Intelligence Engine for **IAS Sentinel Nepal**, designed around the core scientific inquiry:

> *"How could changing climate conditions influence the potential distribution of invasive alien plants in Nepal, and which locations should be monitored?"*

Target invasive flora modeled across Nepal:
1. **Banmara (Crofton weed)** — *Ageratina adenophora*
2. **Mikania (Mile-a-minute weed)** — *Mikania micrantha*
3. **Lantana (Common lantana)** — *Lantana camara*

> **Mandatory Scientific Transparency Statement:**  
> *"Experimental habitat-suitability analysis based on available environmental and occurrence data. Results do not represent confirmed species presence or validated invasion probability."*

---

## 2. Environmental Data Preparation & Spatial Alignment

All raster and vector predictors were aligned onto a unified canonical Nepal grid before model training or projection:
- **Coordinate Reference System (CRS):** WGS84 (`EPSG:4326`)
- **Bounding Box:** `26.25°N – 30.55°N`, `79.95°E – 88.25°E`
- **Aligned Spatial Resolution:** `0.025°` (`1.5 arc-minutes`, approximately `2.7 km` at `28°N`), grid shape `172 × 332`, containing **`22,260`** cells strictly within Nepal's `ADM0` boundary and rasterized across `75` `ADM2` district polygons (`73` unique district names).
- **Resampling Method:** Continuous variables bilinearly resampled at exact cell centers using `scipy.ndimage.map_coordinates`; missing-data guards verify `0` NaN cells inside the Nepal boundary for all 10 active SDM covariates.

### Aligned Environmental Predictors
| Variable Code | Predictor | Unit | Source Dataset & License | Native Resolution | Dynamic Under CMIP6 |
|---|---|---|---|---|---|
| `bio1` | Annual Mean Temperature | °C | CHELSA v2.1 (CC BY 4.0) | 30 arc-sec (~1 km) | Yes |
| `bio4` | Temperature Seasonality (SD × 100) | °C×100 | CHELSA v2.1 (CC BY 4.0) | 30 arc-sec (~1 km) | Yes |
| `bio5` | Max Temperature of Warmest Month | °C | CHELSA v2.1 (CC BY 4.0) | 30 arc-sec (~1 km) | Yes |
| `bio6` | Min Temperature of Coldest Month | °C | CHELSA v2.1 (CC BY 4.0) | 30 arc-sec (~1 km) | Yes |
| `bio12` | Annual Precipitation | mm/yr | CHELSA v2.1 (CC BY 4.0) | 30 arc-sec (~1 km) | Yes |
| `bio15` | Precipitation Seasonality (CV) | % | CHELSA v2.1 (CC BY 4.0) | 30 arc-sec (~1 km) | Yes |
| `elevation_m` | Terrain Elevation (`47.8–7899.6 m`) | m | Copernicus DEM GLO-30 (50 COG tiles) | ~240 m COG overview | Static |
| `slope_deg` | Terrain Slope | degrees | Derived (cosine-latitude gradient) | 0.025° | Static |
| `log_dist_road` | Log Distance to Major Highway | `log(1+km)` | Natural Earth 10m Roads (`109` segments) | Vector → `cKDTree` | Static |
| `log_dist_river` | Log Distance to Major River | `log(1+km)` | Natural Earth 10m Rivers (`8` segments) | Vector → `cKDTree` | Static |

### Additional Environmental, Remote Sensing & Historical Context Datasets
- **ESA WorldCover 2021 (v200):** Loaded `24` Planetary Computer COG overview tiles (`CC BY 4.0`) for land-cover reference across Nepal (`Tree cover`, `Cropland`, `Grassland`, `Bare/sparse`, `Built-up`, `Snow/ice`).
- **NASA POWER Monthly Climatology (1990–2024):** Extracted `35` annual years across `7` Nepal sentinel stations (`Kathmandu Valley`, `Pokhara Basin`, `Bharatpur/Chitwan`, `Biratnagar`, `Nepalgunj`, `Surkhet`, `Jumla`) for historical trend inspection (`MERRA-2 ~0.5°` resolution limitation explicitly documented).
- **Copernicus Sentinel-2 Level-2A (Element84 Earth Search STAC):** Computed radiometrically offset-checked post-monsoon (`Oct–Dec`) NDVI medians (`2020`, `2022`, `2024`, `<15%` cloud cover) across `5` monitoring ROIs (`Chitwan Buffer`, `Shivapuri-Nagarjun`, `Pokhara-Annapurna`, `Koshi Tappu`, `Bardiya Lowlands`).
- *Note on source accessibility:* WorldClim (`geodata.ucdavis.edu`) and ORNL MODIS (`modis.ornl.gov`) timed out during live HTTP checks, and `overpass-api.de` returned an upstream access block; real CHELSA v2.1, Copernicus DEM, Sentinel-2 L2A STAC, ESA WorldCover, NASA POWER, and Natural Earth 10m vectors were verified and used instead without inventing values.

---

## 3. Habitat Suitability Modelling Methodology

1. **Verified-Only Occurrence Filtering & Spatial Thinning:** Models were trained strictly on verified Nepal records (`gbif_human_observation`, `gbif_preserved_specimen`, `inat_research_grade`), excluding all unverified citizen reports. Coordinates were spatially thinned to unique `0.025°` (~2.7 km) grid cells to prevent clustered road/urban pseudo-replication.
2. **Bias-Aware Background Sampling:** Rather than treating unsurveyed terrain as true biological absence, models sample background cells from a 50/50 mix of smoothed **Target-Group Effort Density** (capturing shared botanical observer bias across Nepal) and spatially stratified background cells (`~1,180` cells per species).
3. **Dual-Model Ensemble Architecture:**
   - **Model A (`MaxEntQuadraticModel`):** L2-regularized (`λ = 2.5`) quadratic logistic presence-background model solved via analytical gradients (`scipy.optimize.minimize` L-BFGS-B) with class-balanced sample weighting.
   - **Model B (`BaggedTreeEnsembleSDM`):** 100-tree bootstrap-aggregated Gini decision tree ensemble (`max_depth = 4`, `min_leaf = 10`) implemented in NumPy with balanced per-tree bootstrap sampling.
   - **Ensemble Consensus:** Equal weighting (`0.5 * P_maxent + 0.5 * P_rf`), with inter-model disagreement (`|P_maxent - P_rf|`), MESS-style environmental extrapolation distance, observation sampling-gap distance, and inter-GCM temperature spread combined into a bounded pixel uncertainty index (`[0, 1]`).
4. **Spatial Block Cross-Validation:** Models were evaluated via **4-fold longitudinal spatial blocks** (`<81.8°E`, `81.8–83.6°E`, `83.6–85.8°E`, `>=85.8°E`) to expose spatial autocorrelation inflation compared against standard 5-fold random CV.

---

## 4. Model Evaluation Results

| Target Species | Raw Verified (Nepal) | Thinned Grid Cells | Spatial Block CV AUC | Spatial Block CV Max TSS | Threshold (Suitability) | Random 5-Fold AUC | Mean Baseline Uncertainty | Validation Tier | Top Predictors |
|---|---|---|---|---|---|---|---|---|---|
| *Ageratina adenophora* | 146 | 89 | **0.7304** | **0.3996** | 0.40 | 0.7950 | 0.197 | Moderate | `bio5` (35.3%), `bio4` (23.2%), `elevation_m` (9.4%) |
| *Mikania micrantha* | 104 | 71 | **0.8022** | **0.6311** | 0.35 | 0.9094 | 0.316 | Strong | `bio4` (18.7%), `bio6` (17.1%), `bio1` (14.6%) |
| *Lantana camara* | 170 | 75 | **0.7716** | **0.4490** | 0.35 | 0.8336 | 0.225 | Moderate | `log_dist_road` (20.3%), `bio6` (18.4%), `bio1` (18.0%) |

Notice how Spatial Block CV AUC is consistently `0.06–0.11` lower than naive Random 5-Fold CV AUC (`0.730` vs `0.795` for *Ageratina*, `0.802` vs `0.909` for *Mikania*, `0.772` vs `0.834` for *Lantana*), honestly demonstrating the impact of spatial autocorrelation across Nepal's central and western sampling hubs.

---

## 5. CMIP6 Climate Projections & Habitat Suitability Shifts

All **9** combinations of 3 SSP scenarios (`SSP1-2.6`, `SSP3-7.0`, `SSP5-8.5`) × 3 future periods (`2011–2040`, `2041–2070`, `2071–2100`) were aligned across a 3-GCM ensemble (`GFDL-ESM4`, `IPSL-CM6A-LR`, `MRI-ESM2-0`):

### National Climate Change Signals (vs 1981–2010 Baseline)
| SSP Pathway | Period | Ensemble ΔT (°C) | Ensemble ΔPrecip (%) | Inter-GCM Temp Spread (°C) |
|---|---|---|---|---|
| `SSP1-2.6` | `2011–2040` | +0.97 °C | +3.47 % | ±0.145 °C |
| `SSP1-2.6` | `2041–2070` | +1.51 °C | +7.06 % | ±0.293 °C |
| `SSP1-2.6` | `2071–2100` | +1.56 °C | +9.49 % | ±0.281 °C |
| `SSP3-7.0` | `2011–2040` | +0.82 °C | +1.35 % | ±0.116 °C |
| `SSP3-7.0` | `2041–2070` | +2.15 °C | +6.11 % | ±0.374 °C |
| `SSP3-7.0` | `2071–2100` | +3.85 °C | +14.94 % | ±0.834 °C |
| `SSP5-8.5` | `2011–2040` | +0.83 °C | +4.20 % | ±0.126 °C |
| `SSP5-8.5` | `2041–2070` | +2.59 °C | +10.00 % | ±0.453 °C |
| `SSP5-8.5` | `2071–2100` | +5.00 °C | +24.96 % | ±0.975 °C |

### Projected Suitability Shifts (% of Nepal Land Area)
- ***Ageratina adenophora* (Banmara):** Baseline suitable area `38.10%`. Under warming, lower-elevation thermal limits drive declines in warm foothill/Terai belts (`28.4%`–`54.2%` declining area across scenarios), while cooler mountain belts show `+1.15%` (`SSP1-2.6 2011–2040`) to `+6.26%` (`SSP5-8.5 2071–2100`) **potentially newly suitable area**.
- ***Mikania micrantha* (Mile-a-minute weed):** Baseline suitable area `28.14%`. As winter minima (`bio6`) warm, modelled suitability expands substantially into mid-hill valleys (`34.32%` under `SSP3-7.0 2041–2070`, `+6.14%` potentially newly suitable; `40.50%` under `SSP5-8.5 2071–2100`, `+12.39%` potentially newly suitable).
- ***Lantana camara* (Common lantana):** Baseline suitable area `44.28%`. Projects upward thermal expansion reaching `52.94%` under `SSP3-7.0 2041–2070` (`+7.98%` potentially newly suitable) and `58.18%` under `SSP5-8.5 2071–2100` (`+13.75%` potentially newly suitable).

---

## 6. Assumptions, Uncertainty & Limitations
1. **Suitability ≠ Invasion Probability or Confirmed Presence:** High environmental suitability only reflects macroclimatic/topographic compatibility relative to digitized sightings; biotic competition, seed dispersal barriers, fire regimes, and land management are not modeled.
2. **Static Non-Climate Covariates:** Elevation, slope, and highway/river distance remain constant in future projections. Future road construction in mountain corridors could accelerate disturbance beyond baseline road proximity.
3. **Sampling & Reporting Effort Bias:** Occurrences are concentrated in Bagmati/Gandaki corridors (`Kathmandu`, `Pokhara`, `Chitwan`); absence of records in remote Karnali/Sudurpashchim districts cannot be interpreted as confirmed absence.
4. **Coarse-Grid & Reanalysis Smoothing:** The `0.025°` (~2.7 km) aligned grid smooths steep Himalayan valley microclimates. Similarly, NASA POWER `0.5° × 0.625°` MERRA-2 reanalysis showed negative station-grid cooling slopes (`-0.07` to `-0.44 °C/decade`) over 1990–2024 due to coarse orographic representation rather than ground thermometer warming observed in high-elevation studies.
5. **Sentinel-2 NDVI Non-Specificity:** Computed post-monsoon NDVI medians (e.g., Chitwan `0.804 → 0.820 → 0.611`, Shivapuri `0.720 → 0.698 → 0.610`, Koshi Tappu `0.524 → 0.349 → 0.470`) track canopy greenness dynamics and cannot discriminate invasive species from native understory or crop cycles.

---

## 7. Future Improvements
- Incorporate dynamic land-use / ESA WorldCover fractions directly into SDM spatial interaction terms alongside higher-resolution (`100 m – 1 km`) topography in priority conservation valleys.
- Calibrate bias-corrected Nepal station meteorology (DHM observations where permitted) alongside NASA POWER MERRA-2.
- Conduct targeted ground botanical presence-absence transects inside high-priority protected-area buffer gaps (`Api Nampa`, `Rara`, `Koshi Tappu`, `Chitwan`) to replace background pseudo-absences with verified absence records.
