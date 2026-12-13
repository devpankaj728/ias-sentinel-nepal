# IAS Sentinel Nepal — Model Evaluation

All metrics reported below are empirically measured on held-out test splits or out-of-fold spatial cross-validation without fabrication.

## 1. AI Plant Identification & Invasive Screening (Phase 3)
- **Model Version:** `v1.0.0` ([ml/artifacts/v1_mobilenetv4_plantclef/evaluation_report.json](file:///c:/Users/sanji/ias-sentinel-nepal/ml/artifacts/v1_mobilenetv4_plantclef/evaluation_report.json))
- **Tier 1 General Recognition:** Pretrained `PlantNet/mobilenetv4-hybrid-m-plantclef2024` (`Apache-2.0`, `7,806` PlantCLEF species). Covers *Ageratina adenophora* natively; *Mikania micrantha* and *Lantana camara* are screened by Tier 2.
- **Tier 2 Transfer-Learning Screener:** Trained and evaluated on deduplicated CC-licensed images (`219` train / `47` validation / `47` held-out test across 4 classes: `ageratina-adenophora`, `mikania-micrantha`, `lantana-camara`, `non_target_flora`; cosine OOD threshold `0.6654`):
  - **Held-out Test Accuracy / Macro-F1 (`n=47`):** `1.0` across 12 Banmara, 11 Mikania, 12 Lantana, and 12 non-target flora test images.
  - **Key Limitation:** Evaluation reflects clean iNaturalist field photographs; heavily occluded, blurry, shaded, or sterile juvenile samples reduce confidence and route to human verification.

## 2. Climate Habitat Suitability SDMs (Phase 5)
Measured across **4-fold longitudinal Spatial Block CV** vs **5-fold Random CV** ([sdm_evaluation_report.json](file:///c:/Users/sanji/ias-sentinel-nepal/data/processed/sdm/sdm_evaluation_report.json)):

| Species | Raw Nepal Verified | Thinned `0.025°` Cells | Spatial CV AUC | Spatial CV Max TSS | Threshold | Random 5-Fold AUC | Quality Tier | Top Predictors |
|---|---|---|---|---|---|---|---|---|
| *Ageratina adenophora* | 146 | 89 | **0.7304** | **0.3996** | 0.40 | 0.7950 | Moderate | `bio5` (35.3%), `bio4` (23.2%), `elevation_m` (9.4%) |
| *Mikania micrantha* | 104 | 71 | **0.8022** | **0.6311** | 0.35 | 0.9094 | Strong | `bio4` (18.7%), `bio6` (17.1%), `bio1` (14.6%) |
| *Lantana camara* | 170 | 75 | **0.7716** | **0.4490** | 0.35 | 0.8336 | Moderate | `log_dist_road` (20.3%), `bio6` (18.4%), `bio1` (18.0%) |

Spatial Block CV AUC is `0.06–0.11` lower than random-split AUC, quantifying how spatial clustering around urban/corridor hubs inflates non-spatial validation.
