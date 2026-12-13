"""Phase 6 Reproducible CSV and PDF Report Generator (H. Reports and downloads)."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
from typing import Any

from fpdf import FPDF, XPos, YPos
from sqlalchemy.orm import Session

from app.models.dataset_inventory import DatasetInventory
from app.models.observation import Observation
from app.models.species import Species
from app.services.data_cleaning import ROOT_DIR, get_data_dir
from app.services.early_warning_and_priority import compute_investigation_priorities
from app.services.sdm_suitability_engine import SDM_DISCLAIMER
from app.services.spatial_monitoring import get_district_coverage

REPORT_CATALOG: list[dict[str, Any]] = [
    {
        "report_type": "species",
        "title": "Invasive Species Registry & Taxonomic Report",
        "description": "Registered invasive flora, GBIF/iNaturalist keys, ecology summaries, and observation counts.",
        "sources": "SQLite species registry, GBIF Backbone Taxonomy, iNaturalist Taxa",
        "method": "Direct SQLite query joining species registry with cleaned observation totals.",
    },
    {
        "report_type": "observations",
        "title": "Georeferenced Plant Observations Report",
        "description": "Cleaned GBIF, iNaturalist, and citizen-submitted occurrence records with verification status.",
        "sources": "GBIF API, iNaturalist API, Citizen Reporting Queue",
        "method": "Deduplicated, coordinate-validated records explicitly distinguishing verified vs unverified entries.",
    },
    {
        "report_type": "districts",
        "title": "Nepal District Monitoring & Coverage Report",
        "description": "ADM2 district coverage across verified/unverified records and protected-area proximity.",
        "sources": "SQLite observations, geoBoundaries Nepal ADM2, OpenStreetMap Protected Areas",
        "method": "Pure-Python ray-casting point-in-polygon assignment onto Nepal's 73 unique ADM2 districts.",
    },
    {
        "report_type": "scenarios",
        "title": "CMIP6 Climate Scenario Comparison Report",
        "description": "Multi-GCM ensemble temperature/rainfall deltas and national suitability shifts across SSPs & horizons.",
        "sources": "CHELSA v2.1 Baseline (1981-2010) & CMIP6 (GFDL-ESM4, IPSL-CM6A-LR, MRI-ESM2-0)",
        "method": "Aligned 0.025 deg ensemble means, inter-GCM spread, and SDM threshold-crossing statistics.",
    },
    {
        "report_type": "suitability",
        "title": "Experimental Habitat Suitability & Model Validation Report",
        "description": "Per-species Spatial Block CV AUC, Max TSS, random-CV comparison, thresholds, and predictor importance.",
        "sources": "CHELSA v2.1, Copernicus DEM GLO-30, Natural Earth Corridors, Verified Nepal Presences",
        "method": "Ensemble consensus (MaxEnt Quadratic L2 + Bagged Gini Decision Trees) with 4-fold spatial block CV.",
    },
    {
        "report_type": "datasets",
        "title": "Dataset Inventory, Quality & Licensing Report",
        "description": "Audited biodiversity, image, climate, elevation, corridor, and remote sensing datasets.",
        "sources": "SQLite dataset_inventory table & metadata audit logs",
        "method": "Real-time inventory aggregation preserving exact record counts, file paths, and licenses.",
    },
    {
        "report_type": "priorities",
        "title": "District Field Investigation Priorities Report",
        "description": "Multi-criteria priority ranking combining suitability, climate shifts, protected areas, and monitoring gaps.",
        "sources": "SDM Ensemble Outputs, Protected Area Boundaries, Verified & Pending Citizen Records",
        "method": "Weighted additive Priority Index (0-100); ranks surveillance attention, NOT invasion probability.",
    },
]


def _resolve_sdm_data_dir() -> Path:
    active = get_data_dir()
    if (active / "processed" / "sdm" / "sdm_evaluation_report.json").exists():
        return active
    return ROOT_DIR / "data"


def _ascii_safe(val: Any) -> str:
    """Ensure strings render reliably inside core FPDF Helvetica fonts."""
    txt = str(val if val is not None else "N/A")
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2265": ">=",
        "\u2264": "<=",
        "\u00b0": " deg",
        "\u00b1": "+/-",
        "\u2192": "->",
        "\u2022": "*",
    }
    for k, v in replacements.items():
        txt = txt.replace(k, v)
    return txt.encode("latin-1", errors="replace").decode("latin-1")


def _extract_report_rows(
    db: Session,
    report_type: str,
    scenario_key: str = "ssp370__2041-2070",
) -> tuple[dict[str, Any], list[str], list[list[Any]]]:
    meta = next((r for r in REPORT_CATALOG if r["report_type"] == report_type), None)
    if not meta:
        raise ValueError(f"Unsupported report_type '{report_type}'.")

    data_dir = _resolve_sdm_data_dir()
    eval_path = data_dir / "processed" / "sdm" / "sdm_evaluation_report.json"
    eval_doc = json.loads(eval_path.read_text(encoding="utf-8")) if eval_path.exists() else {}

    if report_type == "species":
        headers = ["ID", "Common Name", "Scientific Name", "Family", "Target IAS", "GBIF Key", "iNat ID", "Native Region", "Total Obs"]
        rows = []
        for sp in db.query(Species).order_by(Species.id.asc()).all():
            cnt = db.query(Observation).filter(Observation.species_id == sp.id).count()
            rows.append([sp.id, sp.common_name, sp.scientific_name, sp.family, sp.is_target_invasive, sp.gbif_taxon_key, sp.inat_taxon_id, sp.native_region, cnt])
        return meta, headers, rows

    if report_type == "observations":
        headers = ["ID", "Species", "Source Type", "Latitude", "Longitude", "In Nepal", "Region/District", "Observed Date", "Verification Status", "Unverified Citizen"]
        obs = db.query(Observation, Species).join(Species, Observation.species_id == Species.id).order_by(Observation.id.desc()).limit(500).all()
        rows = [
            [
                ob.id,
                sp.scientific_name,
                ob.source_type,
                round(ob.latitude, 5),
                round(ob.longitude, 5),
                ob.is_nepal,
                ob.province_or_district or "Unspecified",
                ob.observed_at.date().isoformat() if ob.observed_at else "Unknown",
                ob.verification_status,
                ob.is_unverified_citizen,
            ]
            for ob, sp in obs
        ]
        return meta, headers, rows

    if report_type == "districts":
        cov = get_district_coverage(db)
        headers = ["District", "Total Records", "Verified Records", "Unverified Citizen", "AI Suggestions", "Dominant Status"]
        rows = [
            [
                d["district"],
                d["total"],
                d["verified"],
                d["unverified_report"],
                d["ai_suggestion"],
                "Recorded" if d["total"] > 0 else "No digitized records (not proof of absence)",
            ]
            for d in cov.get("districts", [])
        ]
        return meta, headers, rows

    if report_type == "scenarios":
        headers = ["Species", "Scenario", "Horizon", "GCMs", "Nepal dT (C)", "Nepal dP (%)", "Baseline Suitable %", "Future Suitable %", "Potentially Newly Suitable %", "Decreasing %"]
        rows = []
        for m in eval_doc.get("species_models", []):
            for sc in m.get("scenario_stats", {}).values():
                rows.append([
                    m["scientific_name"],
                    sc["ssp_label"],
                    sc["period"],
                    ", ".join(sc["gcms_included"]),
                    sc["mean_temp_change_c"],
                    sc["mean_precip_change_pct"],
                    sc["pct_nepal_currently_suitable"],
                    sc["pct_nepal_future_suitable"],
                    sc["pct_nepal_potentially_newly_suitable"],
                    sc["pct_nepal_decreasing_suitability"],
                ])
        return meta, headers, rows

    if report_type == "suitability":
        headers = ["Species", "Raw Verified (Nepal)", "Thinned Cells", "Spatial CV AUC", "Spatial CV TSS", "Threshold", "Random CV AUC", "Validation Quality", "Top Predictor (%)"]
        rows = []
        for m in eval_doc.get("species_models", []):
            top_f = m["feature_importance"][0] if m.get("feature_importance") else {"label": "N/A", "importance_pct": 0}
            rows.append([
                m["scientific_name"],
                m["raw_nepal_verified_records"],
                m["spatially_thinned_presence_cells"],
                m["spatial_cv_metrics"]["auc"],
                m["spatial_cv_metrics"]["max_tss"],
                m["suitability_threshold"],
                m["random_cv_metrics"]["auc"],
                m["validation_quality"],
                f"{top_f['label']} ({top_f['importance_pct']}%)",
            ])
        return meta, headers, rows

    if report_type == "datasets":
        headers = ["Code", "Dataset Name", "Domain", "Source", "Records", "Nepal Records", "Status", "License"]
        rows = [
            [d.code, d.name, d.domain, d.source_name, d.record_count, d.nepal_record_count, d.status, d.license_summary]
            for d in db.query(DatasetInventory).order_by(DatasetInventory.id.asc()).all()
        ]
        return meta, headers, rows

    # priorities
    prio = compute_investigation_priorities(db, scenario_key=scenario_key, limit=75, data_dir=data_dir)
    headers = ["Rank", "District", "Province", "Priority Score (/100)", "Tier", "Lead Species", "Verified / Pending", "Nearest PA (km)", "Uncertainty", "Rationale & Required Info"]
    rows = [
        [
            p["rank"],
            p["district"],
            p["province"],
            p["priority_score"],
            p["priority_tier"],
            p["lead_species_scientific"],
            f"{p['verified_records_nearby']} / {p['unverified_reports_pending']}",
            f"{p['nearest_protected_area']} ({p['nearest_pa_distance_km']} km)" if p.get("nearest_protected_area") else "N/A",
            f"{p['uncertainty_score']} ({p['uncertainty_level']})",
            f"{p['explanation']} Needs: {p.get('additional_info_required', '')}",
        ]
        for p in prio.get("priorities", [])
    ]
    return meta, headers, rows


def generate_report_csv(
    db: Session,
    report_type: str,
    scenario_key: str = "ssp370__2041-2070",
) -> tuple[str, str]:
    """Return (filename, csv_content_with_metadata_header)."""
    meta, headers, rows = _extract_report_rows(db, report_type, scenario_key)
    ts = datetime.now(timezone.utc).isoformat()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["# IAS Sentinel Nepal Scientific Export", meta["title"]])
    writer.writerow(["# Generated At (UTC)", ts])
    writer.writerow(["# Data Sources", meta["sources"]])
    writer.writerow(["# Methodology", meta["method"]])
    writer.writerow(["# Mandatory Limitations", SDM_DISCLAIMER])
    writer.writerow([])
    writer.writerow(headers)
    for r in rows:
        writer.writerow(r)
    filename = f"ias_sentinel_{report_type}_{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv"
    return filename, buf.getvalue()


def generate_report_pdf(
    db: Session,
    report_type: str,
    scenario_key: str = "ssp370__2041-2070",
) -> tuple[str, bytes]:
    """Generate structured PDF scientific report embedding sources, methods, dates, and limitations."""
    meta, headers, rows = _extract_report_rows(db, report_type, scenario_key)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_margins(12, 12, 12)
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    # Header band
    pdf.set_fill_color(20, 48, 34)
    pdf.rect(0, 0, 297, 24, style="F")
    pdf.set_text_color(240, 244, 240)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_xy(12, 6)
    pdf.cell(273, 7, _ascii_safe(f"IAS Sentinel Nepal - {meta['title']}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_x(12)
    pdf.cell(273, 5, _ascii_safe(f"Generated: {ts} | Records exported: {len(rows)}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_xy(12, 28)
    pdf.set_text_color(30, 35, 32)
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(273, 5, _ascii_safe(f"Sources: {meta['sources']}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_x(12)
    pdf.multi_cell(273, 5, _ascii_safe(f"Method: {meta['method']}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_fill_color(253, 243, 224)
    pdf.set_draw_color(217, 119, 6)
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_x(12)
    pdf.multi_cell(273, 5, _ascii_safe(f"Scientific Transparency & Limitations: {SDM_DISCLAIMER}"), border=1, fill=True, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    # Calculate proportional column widths fitting 273mm usable landscape width
    usable_w = 273.0
    n_cols = len(headers)
    weights = [2.2 if "rationale" in h.lower() or "name" in h.lower() or "scenario" in h.lower() else 1.0 for h in headers]
    w_sum = sum(weights)
    col_widths = [usable_w * (w / w_sum) for w in weights]

    def _draw_table_header() -> None:
        pdf.set_fill_color(31, 61, 46)
        pdf.set_text_color(240, 245, 241)
        pdf.set_font("Helvetica", "B", 7.5)
        for cw, htxt in zip(col_widths, headers):
            pdf.cell(cw, 6.5, _ascii_safe(htxt)[:28], border=1, fill=True)
        pdf.ln()

    _draw_table_header()
    pdf.set_text_color(25, 30, 27)
    pdf.set_font("Helvetica", "", 7.2)

    max_rows = 120
    for idx, row in enumerate(rows[:max_rows]):
        if pdf.get_y() > 184:
            pdf.add_page()
            _draw_table_header()
            pdf.set_text_color(25, 30, 27)
            pdf.set_font("Helvetica", "", 7.2)
        fill_bg = idx % 2 == 1
        if fill_bg:
            pdf.set_fill_color(242, 246, 243)
        for cw, cell_val in zip(col_widths, row):
            max_chars = max(8, int(cw * 0.58))
            txt = _ascii_safe(cell_val).replace("\n", " ")
            if len(txt) > max_chars:
                txt = txt[: max_chars - 2] + ".."
            pdf.cell(cw, 5.5, txt, border=1, fill=fill_bg)
        pdf.ln()

    if len(rows) > max_rows:
        pdf.ln(2)
        pdf.set_font("Helvetica", "I", 8)
        pdf.cell(0, 5, _ascii_safe(f"Showing first {max_rows} of {len(rows)} rows in PDF preview; download CSV for complete dataset."))

    pdf_bytes = bytes(pdf.output())
    filename = f"ias_sentinel_{report_type}_{datetime.now(timezone.utc).strftime('%Y%m%d')}.pdf"
    return filename, pdf_bytes
