"""Deterministic PRISMA and metadata-quality helpers for journal mode."""

from __future__ import annotations

import math
from typing import Any

from .tools import SourceRecord, coerce_source


# Live relevance scores can reach 2.0; 1.5 is the normalization ceiling.
_RELEVANCE_SCALE_MAX = 1.5
_QUALITY_WEIGHTS = {
    "verification": 0.40,
    "relevance": 0.30,
    "metadata": 0.20,
    "provenance": 0.10,
}


def normalize_screening_decisions(
    sources: list[SourceRecord | dict[str, Any]],
    screening: list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Normalize decisions while preserving their original evidence fields."""

    if screening is None:
        return [
            {
                "title": coerce_source(source).title,
                "identifier": coerce_source(source).dedup_key(),
                "relevant": True,
                "included": True,
                "score": 1.0,
                "reasons": [],
                "basis": "context_default",
            }
            for source in sources
        ]
    normalized: list[dict[str, Any]] = []
    for raw in screening:
        if not isinstance(raw, dict):
            raise TypeError("screening decisions must be objects")
        item = dict(raw)
        relevant = bool(item.get("relevant", item.get("included", False)))
        included = bool(item.get("included", relevant))
        score = item.get("score", 1.0 if included else 0.0)
        if isinstance(score, bool) or not isinstance(score, (int, float)):
            raise TypeError("screening score must be numeric")
        if not math.isfinite(float(score)):
            raise ValueError("screening score must be finite")
        reasons = item.get("reasons") or []
        if isinstance(reasons, str):
            reasons = [reasons]
        item.update({
            "title": str(item.get("title") or ""),
            "identifier": str(item.get("identifier") or ""),
            "relevant": relevant,
            "included": included,
            "score": float(score),
            "reasons": list(reasons),
        })
        normalized.append(item)
    return normalized


def build_prisma_flow(
    decisions: list[dict[str, Any]],
    identified_count: int | None = None,
    *,
    deduplication_complete: bool = True,
) -> dict[str, Any]:
    """Build a metadata screening flow without claiming fulltext review.

    ``duplicates_removed`` is calculated only when the decision list represents
    the complete deduplicated set. Partial lists use ``not_assessed`` instead.
    """

    screened = len(decisions)
    identified = screened if identified_count is None else int(identified_count)
    issues: list[str] = []
    if identified < screened:
        issues.append("identified_count_less_than_screened")
    unscreened = max(0, identified - screened)
    if identified_count is None:
        duplicates: int | None = 0
        deduplication_status = "not_recorded"
    elif not deduplication_complete:
        duplicates = None
        deduplication_status = "not_assessed"
    else:
        duplicates = unscreened
        deduplication_status = "recorded"
    excluded = sum(1 for item in decisions if not item.get("included", False))
    included = screened - excluded
    missing_reasons = [
        item for item in decisions
        if not item.get("included", False) and not item.get("reasons")
    ]
    if missing_reasons:
        issues.append("missing_exclusion_reasons")
    if included < 1:
        issues.append("no_included_records")
    return {
        "identification": identified,
        "duplicates_removed": duplicates,
        "unscreened_records": unscreened,
        "deduplication_status": deduplication_status,
        "screening": screened,
        "records_excluded": excluded,
        "included": included,
        "fulltext_status": "not_performed",
        "fulltext_sought": included,
        "fulltext_retrieved": 0,
        "fulltext_not_retrieved": included,
        "fulltext_assessed": 0,
        "fulltext_excluded": 0,
        "studies_included": 0,
        "status": "metadata_only",
        "valid": not issues,
        "issues": issues,
    }


def build_prisma_checklist(
    flow: dict[str, Any],
    quality: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return an honest checklist with fulltext work explicitly pending."""

    items = [
        {
            "item": "Identification and deduplication recorded",
            "status": "done",
            "evidence": "literature/prisma_flow.json",
        },
        {
            "item": "Screening decisions and exclusion reasons recorded",
            "status": "done" if flow.get("valid") else "pending",
            "evidence": "literature/screening.json",
        },
        {
            "item": "Fulltext eligibility assessment",
            "status": "not_performed",
            "evidence": "literature/prisma_flow.json",
        },
        {
            "item": "Metadata quality scoring",
            "status": "done" if quality is not None else "pending",
            "evidence": "literature/quality.json",
            "passed": bool(quality and quality.get("passed")),
        },
    ]
    return {"status": "partial", "items": items}


def prisma_checklist_markdown(checklist: dict[str, Any]) -> str:
    lines = [
        "# PRISMA checklist",
        "",
        "Status: partial. Fulltext eligibility assessment was not performed.",
        "",
    ]
    for item in checklist["items"]:
        marker = {"done": "[x]", "not_performed": "[N/A]"}.get(item["status"], "[ ]")
        passed = f"; passed={item['passed']}" if "passed" in item else ""
        lines.append(
            f"- {marker} {item['item']} ({item['status']}{passed}; evidence: {item['evidence']})"
        )
    return "\n".join(lines) + "\n"


def _decision_maps(decisions: list[dict[str, Any]]) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    by_identifier: dict[str, dict[str, Any]] = {}
    by_title: dict[str, dict[str, Any]] = {}
    for decision in decisions:
        identifier = str(decision.get("identifier") or "")
        title = str(decision.get("title") or "")
        if identifier:
            by_identifier[identifier] = decision
        if title:
            by_title[title] = decision
    return by_identifier, by_title


def _metadata_score(source: SourceRecord) -> float:
    metadata = source.metadata or {}
    fields = [
        bool(source.title.strip()),
        bool(source.doi or source.arxiv_id or source.pmid or source.pmcid or source.url),
        bool(metadata.get("authors")),
        bool(metadata.get("abstract") or metadata.get("summary")),
        bool(metadata.get("year") or metadata.get("published") or metadata.get("publication_year")),
        bool(metadata.get("venue") or metadata.get("journal") or metadata.get("container-title")),
    ]
    return sum(fields) / len(fields)


def score_journal_quality(
    citations: list[SourceRecord | dict[str, Any]],
    citation_results: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    *,
    threshold: float = 0.6,
) -> dict[str, Any]:
    """Score metadata quality using actual citation verification results."""

    if not 0 <= threshold <= 1:
        raise ValueError("quality threshold must be between 0 and 1")
    normalized_decisions = normalize_screening_decisions([], decisions)
    by_identifier, by_title = _decision_maps(normalized_decisions)
    rows: list[dict[str, Any]] = []
    raw_scores: list[float] = []
    missing_screening = 0
    for index, citation in enumerate(citations):
        source = coerce_source(citation)
        result = citation_results[index] if index < len(citation_results) else {}
        result_source = coerce_source(result.get("source", source)) if isinstance(result, dict) else source
        decision = by_identifier.get(source.dedup_key()) or by_title.get(source.title)
        if decision is None:
            missing_screening += 1
            relevance = 0.0
        else:
            relevance = min(1.0, max(0.0, float(decision.get("score", 0.0)) / _RELEVANCE_SCALE_MAX))
        verification = 1.0 if result.get("status") == "verified" else 0.0
        metadata = _metadata_score(source)
        verification_evidence = result_source.verification or {}
        provenance = 1.0 if source.url or verification_evidence.get("api_endpoint") else 0.0
        total = (
            _QUALITY_WEIGHTS["verification"] * verification
            + _QUALITY_WEIGHTS["relevance"] * relevance
            + _QUALITY_WEIGHTS["metadata"] * metadata
            + _QUALITY_WEIGHTS["provenance"] * provenance
        )
        raw_scores.append(total)
        rows.append({
            "title": source.title,
            "identifier": source.dedup_key(),
            "verified": bool(verification),
            "relevance": round(relevance, 3),
            "metadata": round(metadata, 3),
            "provenance": provenance,
            "score": round(total, 3),
            "screening_found": decision is not None,
        })
    aggregate = round(sum(raw_scores) / len(raw_scores), 3) if raw_scores else 0.0
    issues: list[str] = []
    if not rows:
        issues.append("no_citations")
    if missing_screening:
        issues.append("missing_screening_decisions")
    if any(not row["verified"] for row in rows):
        issues.append("unverified_citation")
    if aggregate < threshold:
        issues.append("quality_below_threshold")
    return {
        "threshold": threshold,
        "aggregate": aggregate,
        "passed": bool(rows) and not missing_screening and all(row["verified"] for row in rows) and aggregate >= threshold,
        "sources": rows,
        "missing_screening": missing_screening,
        "weights": _QUALITY_WEIGHTS,
        "issues": issues,
        "limitations": "Metadata-based quality scoring; fulltext methodological appraisal was not performed.",
    }


def journal_slide_content(
    topic: str,
    quality: dict[str, Any] | None,
    flow: dict[str, Any] | None,
) -> list[str]:
    """Create concise slides from actual journal artifacts."""

    quality = quality or {}
    flow = flow or {}
    rows = quality.get("sources", [])
    evidence = "; ".join(row.get("title", "") for row in rows[:3]) or "No included metadata records"
    return [
        f"{topic} | Journal systematic review",
        (
            "Methods | PRISMA metadata screening | "
            f"identified={flow.get('identification', 0)} | screened={flow.get('screening', 0)} | "
            f"included={flow.get('included', 0)} | fulltext=not_performed"
        ),
        (
            "Quality assessment | "
            f"aggregate={quality.get('aggregate', 'not_available')} | "
            f"threshold={quality.get('threshold', 'not_available')} | "
            f"passed={quality.get('passed', False)}"
        ),
        f"Evidence and limitations | {evidence} | Metadata quality only; fulltext appraisal not performed",
    ]
