# IAS Sentinel Nepal — Hackathon Live Demonstration Guide

Use this 13-step walkthrough to demonstrate the integrated end-to-end platform live at `http://127.0.0.1:5173/`.

1. **Introduce the Climate-Change Problem (`/`)**: Open the **Overview Dashboard** showing Nepal's core research question, 19 live integrated modules, 10 telemetry cards backed by SQLite, top district priority leads, and recent alerts.
2. **Explain Invasive Plants in Nepal (`/species-explorer`)**: Filter by Target Invasive species and inspect **Banmara** (*Ageratina adenophora*), **Mikania** (*Mikania micrantha*), and **Lantana** (*Lantana camara*).
3. **Show Detailed Target Profiles**: Click **Open Full Profile & Suitability** on *Mikania micrantha* to show verified training photographs, Nepal record counts, Spatial CV AUC (`0.8022`), and baseline vs future CMIP6 table.
4. **Upload a Plant Photograph (`/plant-identification`)**: Select a sample leaf/flower image and optional GPS coordinates inside Nepal (e.g., Chitwan `27.55, 84.43` or Kathmandu `27.7172, 85.3240`).
5. **Demonstrate Two-Tier AI Identification**: Run **Identify Plant & Screen IAS** showing Tier 1 PlantCLEF2024 botanical matches + Tier 2 invasive screening badge + uncertainty caveat.
6. **Submit an Observation**: Submit the unverified citizen observation from the identification card, then click **View on Nepal Map ->**.
7. **Display on the Nepal Distribution Map (`/distribution-map` & `/citizen-reporting`)**: Inspect distinct marker layers (`Verified` vs `Unverified` vs `AI Suggestions`), Protected Area overlays, and optionally approve a pending report in `/citizen-reporting` using the reviewer token (`IAS-EXPERT-REVIEW-2026` dev default) to demonstrate promotion to verified records.
8. **Open Climate Intelligence Dashboard (`/climate-analysis`)**: Highlight the mandatory scientific transparency notice, choose **Mikania**, **SSP5-8.5**, and **2071–2100**.
9. **Compare Current vs Future Suitability**: Toggle between **Current Suitability**, **Future Suitability**, and **Suitability Change** Leaflet raster overlays (`28.14%` baseline -> `40.5%` future under SSP5-8.5 2071-2100).
10. **Show Potentially Newly Suitable Areas (`/newly-suitable-areas`)**: Display districts crossing the suitability threshold (`+12.39%` expansion for Mikania under SSP5-8.5 2071-2100) with explicit terminology *"Potentially newly suitable area under the selected climate scenario"*.
11. **Explain Investigation Priorities (`/priority-ranking`)**: Walk through top ranked districts (*Bardiya*, *Kanchanpur*, *Bhaktapur*, *Chitawan*, etc.), pointing out scoring criteria weights, selection rationale, `Required Info`, and the note clarifying priority != invasion probability.
12. **Demonstrate Early Warning System (`/early-warning`)**: Filter across the 6 alert categories and click **Open Alert Details** to inspect supporting evidence and recommended monitoring actions.
13. **Support Monitoring Decisions (`/historical-trends`, `/satellite-monitoring`, `/spread-pathways`, `/reports-downloads`, `/knowledge-centre`)**: Show effort-aware trends, non-species-specific Sentinel-2 NDVI caveats, highway/river proximity corridors, export a live CSV & PDF report in `/reports-downloads`, and ask a cited question in `/knowledge-centre`.
