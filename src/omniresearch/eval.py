"""Local quality evaluation harness and optional PRISMA fulltext eligibility (F7.4)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

GOLDEN_TOPICS: list[dict[str, str]] = [
    {"id": "rag-eval", "topic": "Retrieval-augmented generation evaluation", "mode": "paper"},
    {"id": "llm-citations", "topic": "Citation verification in language models", "mode": "journal"},
    {"id": "efficient-attention", "topic": "Memory-efficient attention mechanisms", "mode": "paper"},
    {"id": "scientific-tables", "topic": "Automated table extraction from PDFs", "mode": "report"},
    {"id": "prisma-automation", "topic": "Systematic review screening automation", "mode": "journal"},
]


def evaluate_fulltext_eligibility(
    records: list[dict[str, Any]],
    *,
    min_words: int = 200,
) -> dict[str, Any]:
    """Optional staged fulltext eligibility check beyond metadata-only PRISMA."""
    if min_words < 1:
        raise ValueError("min_words must be at least 1")
    decisions: list[dict[str, Any]] = []
    eligible = 0
    excluded = 0
    for index, record in enumerate(records, 1):
        fulltext = str(record.get("fulltext") or "").strip()
        word_count = len(fulltext.split()) if fulltext else 0
        if not fulltext:
            status, reason = "excluded", "fulltext_missing"
            excluded += 1
        elif word_count < min_words:
            status, reason = "excluded", "insufficient_length"
            excluded += 1
        else:
            status, reason = "eligible", "meets_threshold"
            eligible += 1
        decisions.append({
            "id": record.get("id") or record.get("doi") or f"rec-{index}",
            "title": record.get("title", ""),
            "status": status,
            "reason": reason,
            "word_count": word_count,
        })
    return {
        "mode": "fulltext_eligibility",
        "min_words": min_words,
        "assessed": len(decisions),
        "eligible": eligible,
        "excluded": excluded,
        "decisions": decisions,
    }


def evaluate_run_dir(run_dir: str | Path) -> dict[str, Any]:
    """Compute local quality metrics for a completed OmniResearch run directory."""
    root = Path(run_dir)
    sources_path = root / "literature" / "sources.json"
    gates_path = root / "audit" / "gates.json"
    manuscript_path = root / "manuscript" / "paper.natural.md"
    if not manuscript_path.is_file():
        manuscript_path = root / "manuscript" / "paper.md"

    sources = json.loads(sources_path.read_text(encoding="utf-8")) if sources_path.is_file() else []
    total_sources = len(sources)
    verified_sources = sum(1 for item in sources if item.get("verified"))
    citation_verified_ratio = (verified_sources / total_sources) if total_sources else 0.0

    gates = json.loads(gates_path.read_text(encoding="utf-8")) if gates_path.is_file() else {}
    gate_statuses = [bool(info.get("passed")) for info in gates.values() if isinstance(info, dict)]
    gates_passed_ratio = (sum(gate_statuses) / len(gate_statuses)) if gate_statuses else 0.0

    text = manuscript_path.read_text(encoding="utf-8") if manuscript_path.is_file() else ""
    em_dash_free = "\u2014" not in text
    word_count = len(text.split())

    sections_dir = root / "sections"
    section_count = len(list(sections_dir.glob("*.md"))) if sections_dir.is_dir() else 0

    quality_score = round(
        0.4 * citation_verified_ratio
        + 0.4 * gates_passed_ratio
        + 0.1 * (1.0 if em_dash_free else 0.0)
        + 0.1 * (1.0 if section_count >= 2 else section_count / 2.0),
        4,
    )
    return {
        "run_dir": str(root),
        "total_sources": total_sources,
        "verified_sources": verified_sources,
        "citation_verified_ratio": round(citation_verified_ratio, 4),
        "gates_passed_ratio": round(gates_passed_ratio, 4),
        "section_count": section_count,
        "word_count": word_count,
        "em_dash_free": em_dash_free,
        "quality_score": quality_score,
    }


def evaluate_golden_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate metrics across a golden evaluation run batch."""
    if not results:
        return {"count": 0, "mean_quality_score": 0.0, "mean_citation_ratio": 0.0}
    count = len(results)
    mean_quality = sum(float(item.get("quality_score", 0.0)) for item in results) / count
    mean_citation = sum(float(item.get("citation_verified_ratio", 0.0)) for item in results) / count
    return {
        "count": count,
        "mean_quality_score": round(mean_quality, 4),
        "mean_citation_ratio": round(mean_citation, 4),
        "all_em_dash_free": all(bool(item.get("em_dash_free", False)) for item in results),
    }
