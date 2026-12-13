"""Phase 6 Research Knowledge Centre: Indexed Project Document Search & Grounded Q&A."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import Any

from app.services.data_cleaning import ROOT_DIR

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "not", "but", "what", "how", "which", "where", "when", "does",
    "can", "into", "about", "their", "they", "only", "more", "than", "also", "been",
    "is", "of", "in", "on", "at", "to", "be", "by", "or", "an", "as", "it",
    "if", "do", "did", "we", "our", "all", "may", "will", "why", "who", "any",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9_.-]{2,}", text.lower())
    return [t for t in tokens if t not in STOPWORDS]


def _discover_project_docs() -> list[Path]:
    candidates: list[Path] = []
    readme = ROOT_DIR / "README.md"
    if readme.exists():
        candidates.append(readme)
    docs_dir = ROOT_DIR / "docs"
    if docs_dir.exists():
        candidates.extend(sorted(docs_dir.glob("*.md")))
    inv_rep = ROOT_DIR / "data" / "reports" / "dataset_inventory_report.md"
    if inv_rep.exists():
        candidates.append(inv_rep)
    reg_json = ROOT_DIR / "data" / "metadata" / "dataset_sources_registry.json"
    if reg_json.exists():
        candidates.append(reg_json)
    return candidates


def _chunk_document(path: Path) -> list[dict[str, Any]]:
    rel = path.relative_to(ROOT_DIR).as_posix()
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".json":
        try:
            obj = json.loads(raw)
            sources = obj.get("dataset_sources", [])
            chunks = []
            for ds in sources:
                body = (
                    f"{ds.get('name')} ({ds.get('code')}): domain={ds.get('domain')}. "
                    f"URL={ds.get('portal_url')}. License={ds.get('license')}. "
                    f"Use={ds.get('future_use') or ds.get('use')}."
                )
                chunks.append(
                    {
                        "source_file": rel,
                        "section_title": ds.get("name", "Dataset Source"),
                        "content": body,
                    }
                )
            return chunks
        except Exception:
            return [{"source_file": rel, "section_title": rel, "content": raw[:1200]}]

    chunks = []
    current_title = path.stem.replace("_", " ").title()
    current_lines: list[str] = []
    for line in raw.splitlines():
        if line.startswith("#"):
            if current_lines:
                txt = "\n".join(current_lines).strip()
                if txt:
                    chunks.append({"source_file": rel, "section_title": current_title, "content": txt})
                current_lines = []
            current_title = line.lstrip("#").strip() or current_title
        else:
            current_lines.append(line)
    if current_lines:
        txt = "\n".join(current_lines).strip()
        if txt:
            chunks.append({"source_file": rel, "section_title": current_title, "content": txt})
    return chunks


def list_indexed_documents() -> list[dict[str, Any]]:
    """Return metadata summary of all real indexed project documents."""
    docs = []
    for p in _discover_project_docs():
        rel = p.relative_to(ROOT_DIR).as_posix()
        raw = p.read_text(encoding="utf-8", errors="replace")
        title = p.stem.replace("_", " ").title()
        for ln in raw.splitlines():
            if ln.startswith("# "):
                title = ln[2:].strip()
                break
        chunks = _chunk_document(p)
        docs.append(
            {
                "path": rel,
                "title": title,
                "size_bytes": p.stat().st_size,
                "section_count": len(chunks),
                "preview": raw[:280].replace("\n", " ").strip(),
            }
        )
    return docs


def search_knowledge_base(query: str, limit: int = 8) -> dict[str, Any]:
    """BM25/TF-IDF ranked search strictly over indexed local project documents."""
    q_tokens = _tokenize(query)
    if not q_tokens:
        return {"query": query, "total_hits": 0, "results": []}

    all_chunks: list[dict[str, Any]] = []
    for p in _discover_project_docs():
        all_chunks.extend(_chunk_document(p))

    if not all_chunks:
        return {"query": query, "total_hits": 0, "results": []}

    # Compute IDF across chunks
    n_docs = len(all_chunks)
    df: dict[str, int] = {}
    chunk_tokens: list[list[str]] = []
    for ch in all_chunks:
        toks = _tokenize(f"{ch['section_title']} {ch['content']}")
        chunk_tokens.append(toks)
        for t in set(toks):
            df[t] = df.get(t, 0) + 1

    scored: list[tuple[float, dict[str, Any]]] = []
    for ch, toks in zip(all_chunks, chunk_tokens):
        if not toks:
            continue
        title_toks = set(_tokenize(ch["section_title"]))
        tf_map: dict[str, int] = {}
        for t in toks:
            tf_map[t] = tf_map.get(t, 0) + 1
        score = 0.0
        matched = 0
        for qt in set(q_tokens):
            if qt in tf_map:
                matched += 1
                idf = math.log(1.0 + (n_docs + 0.5) / (df.get(qt, 0) + 0.5))
                tf = tf_map[qt] / (len(toks) ** 0.4)
                boost = 2.0 if qt in title_toks else 1.0
                score += idf * tf * boost
        if score > 0.0:
            scored.append((score, matched, ch))

    scored.sort(key=lambda x: x[0], reverse=True)
    results = [
        {
            "score": round(sc, 3),
            "matched_terms": m_cnt,
            "source_file": ch["source_file"],
            "section_title": ch["section_title"],
            "excerpt": ch["content"][:550],
        }
        for sc, m_cnt, ch in scored[:limit]
    ]
    return {"query": query, "total_hits": len(scored), "query_terms_count": len(set(q_tokens)), "results": results}


def answer_grounded_question(question: str) -> dict[str, Any]:
    """Synthesize a strictly document-grounded answer citing only verified local files."""
    search_res = search_knowledge_base(question, limit=4)
    hits = search_res["results"]
    req_terms = max(min(2, search_res.get("query_terms_count", 1)), int(math.ceil(search_res.get("query_terms_count", 1) * 0.45)))
    if not hits or hits[0]["matched_terms"] < req_terms or hits[0]["score"] < 0.45:
        return {
            "question": question,
            "grounded": False,
            "answer": (
                "Insufficient documentation in the indexed project knowledge base to answer this question "
                "without speculation. Please consult only verified datasets or inspect docs/ directly."
            ),
            "citations": [],
            "disclaimer": "Document-grounded assistant: answers synthesize only indexed local project files and never invent citations.",
        }

    # Build extractive synthesis quoting retrieved sections cleanly without hallucinating outside facts
    bullets = []
    citations = []
    seen_sources = set()
    for h in hits[:3]:
        clean_lines = [
            ln.strip("-* ").strip()
            for ln in h["excerpt"].splitlines()
            if ln.strip() and not ln.strip().startswith("|---")
        ]
        summary_line = " ".join(clean_lines[:3])[:260]
        bullets.append(f"[{h['source_file']} — {h['section_title']}]: {summary_line}")
        cit_key = (h["source_file"], h["section_title"])
        if cit_key not in seen_sources:
            seen_sources.add(cit_key)
            citations.append(
                {
                    "source_file": h["source_file"],
                    "section_title": h["section_title"],
                    "relevance_score": h["score"],
                }
            )

    answer_txt = (
        "Based strictly on indexed IAS Sentinel Nepal documentation:\n\n"
        + "\n".join(f"• {b}" for b in bullets)
    )
    return {
        "question": question,
        "grounded": True,
        "answer": answer_txt,
        "citations": citations,
        "disclaimer": "Document-grounded synthesis strictly limited to indexed local project files; never invents external references.",
    }
