"""Phase 6 API routes for Reports/Downloads (CSV & PDF) and Research Knowledge Centre."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.knowledge_service import (
    answer_grounded_question,
    list_indexed_documents,
    search_knowledge_base,
)
from app.services.reports_service import (
    REPORT_CATALOG,
    generate_report_csv,
    generate_report_pdf,
)
from app.services.sdm_suitability_engine import SDM_DISCLAIMER

reports_knowledge_router = APIRouter(tags=["Reports & Knowledge Centre"])


class KnowledgeAskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)


@reports_knowledge_router.get("/reports/catalog")
def get_reports_catalog() -> dict[str, Any]:
    """List supported downloadable CSV/PDF report templates and their scientific sources."""
    return {
        "disclaimer": SDM_DISCLAIMER,
        "formats": ["csv", "pdf"],
        "reports": REPORT_CATALOG,
    }


@reports_knowledge_router.get("/reports/export")
def export_report(
    report_type: str = Query(
        default="priorities",
        pattern="^(species|observations|districts|scenarios|suitability|datasets|priorities)$",
    ),
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    scenario_key: str = Query(default="ssp370__2041-2070"),
    db: Session = Depends(get_db),
) -> Response:
    """Generate and stream a real CSV or PDF report backed by SQLite & Phase 5 outputs."""
    try:
        if format == "csv":
            filename, content = generate_report_csv(db, report_type=report_type, scenario_key=scenario_key)
            return Response(
                content=content.encode("utf-8"),
                media_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        filename, pdf_bytes = generate_report_pdf(db, report_type=report_type, scenario_key=scenario_key)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@reports_knowledge_router.get("/knowledge/documents")
def list_knowledge_documents() -> dict[str, Any]:
    """List all indexed project documentation and dataset references."""
    docs = list_indexed_documents()
    return {
        "total_documents": len(docs),
        "documents": docs,
    }


@reports_knowledge_router.get("/knowledge/search")
def search_knowledge(
    q: str = Query(..., min_length=2, max_length=200),
    limit: int = Query(default=8, ge=1, le=20),
) -> dict[str, Any]:
    """Search across indexed project documents with source attribution."""
    return search_knowledge_base(q, limit=limit)


@reports_knowledge_router.post("/knowledge/ask")
def ask_knowledge_assistant(payload: KnowledgeAskRequest) -> dict[str, Any]:
    """Answer user questions strictly grounded in indexed local project documentation."""
    return answer_grounded_question(payload.question)
