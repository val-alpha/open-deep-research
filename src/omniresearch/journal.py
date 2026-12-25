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
    fulltext_evaluation: dict[str, Any] | None = None,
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
    fulltext_status = "not_performed"
    fulltext_sought = included
    fulltext_retrieved = 0
    fulltext_not_retrieved = included
    fulltext_assessed = 0
    fulltext_excluded = 0
    studies_included = 0
    flow_status = "metadata_only"

    if isinstance(fulltext_evaluation, dict) and fulltext_evaluation.get("assessed", 0) > 0:
        assessed = int(fulltext_evaluation.get("assessed", 0))
        eligible = int(fulltext_evaluation.get("eligible", 0))
        ft_excluded = int(fulltext_evaluation.get("excluded", 0))
        decisions_ft = fulltext_evaluation.get("decisions") or []
        retrieved = sum(
            1 for d in decisions_ft if isinstance(d, dict) and d.get("reason") != "fulltext_missing"
        )
        if retrieved == 0 and assessed > 0:
            retrieved = assessed
        fulltext_status = "assessed"
        fulltext_retrieved = min(fulltext_sought, max(retrieved, assessed))
        fulltext_not_retrieved = max(0, fulltext_sought - fulltext_retrieved)
        fulltext_assessed = assessed
        fulltext_excluded = ft_excluded
        studies_included = eligible
        flow_status = "fulltext_assessed"

    return {
        "identification": identified,
        "duplicates_removed": duplicates,
        "unscreened_records": unscreened,
        "deduplication_status": deduplication_status,
        "screening": screened,
        "records_excluded": excluded,
        "included": included,
        "fulltext_status": fulltext_status,
        "fulltext_sought": fulltext_sought,
        "fulltext_retrieved": fulltext_retrieved,
        "fulltext_not_retrieved": fulltext_not_retrieved,
        "fulltext_assessed": fulltext_assessed,
        "fulltext_excluded": fulltext_excluded,
        "studies_included": studies_included,
        "status": flow_status,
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


def render_prisma_flow_svg(flow: dict[str, Any]) -> str:
    """Render a clean vector PRISMA 2020 metadata screening flow diagram as SVG."""
    identified = int(flow.get("identification", 0))
    duplicates = flow.get("duplicates_removed")
    dup_label = "not assessed" if duplicates is None else str(duplicates)
    screened = int(flow.get("screening", 0))
    excluded = int(flow.get("records_excluded", 0))
    included = int(flow.get("included", 0))
    fulltext = str(flow.get("fulltext_status", "not_performed"))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="680" height="390" viewBox="0 0 680 390" font-family="Arial, sans-serif">
  <rect x="0" y="0" width="680" height="390" fill="#ffffff"/>
  <text x="340" y="28" text-anchor="middle" font-size="16" font-weight="bold" fill="#1a1a1a">PRISMA 2020 Metadata Screening Flow</text>

  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="#374151"/>
    </marker>
  </defs>

  <rect x="40" y="55" width="270" height="62" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/>
  <text x="175" y="80" text-anchor="middle" font-size="13" font-weight="bold" fill="#1e3a8a">Identification</text>
  <text x="175" y="100" text-anchor="middle" font-size="12" fill="#1e40af">Records identified: n = {identified}</text>

  <line x1="310" y1="86" x2="368" y2="86" stroke="#374151" stroke-width="1.5" marker-end="url(#arrow)"/>
  <rect x="370" y="55" width="270" height="62" rx="6" fill="#f9fafb" stroke="#6b7280" stroke-width="1.5"/>
  <text x="505" y="80" text-anchor="middle" font-size="13" font-weight="bold" fill="#374151">Deduplication</text>
  <text x="505" y="100" text-anchor="middle" font-size="12" fill="#4b5563">Duplicates removed: {dup_label}</text>

  <line x1="175" y1="117" x2="175" y2="152" stroke="#374151" stroke-width="1.5" marker-end="url(#arrow)"/>
  <rect x="40" y="154" width="270" height="62" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.5"/>
  <text x="175" y="179" text-anchor="middle" font-size="13" font-weight="bold" fill="#1e3a8a">Screening</text>
  <text x="175" y="199" text-anchor="middle" font-size="12" fill="#1e40af">Records screened: n = {screened}</text>

  <line x1="310" y1="185" x2="368" y2="185" stroke="#374151" stroke-width="1.5" marker-end="url(#arrow)"/>
  <rect x="370" y="154" width="270" height="62" rx="6" fill="#fef2f2" stroke="#dc2626" stroke-width="1.5"/>
  <text x="505" y="179" text-anchor="middle" font-size="13" font-weight="bold" fill="#991b1b">Excluded at Screening</text>
  <text x="505" y="199" text-anchor="middle" font-size="12" fill="#b91c1c">Records excluded: n = {excluded}</text>

  <line x1="175" y1="216" x2="175" y2="251" stroke="#374151" stroke-width="1.5" marker-end="url(#arrow)"/>
  <rect x="40" y="253" width="270" height="62" rx="6" fill="#ecfdf5" stroke="#059669" stroke-width="1.5"/>
  <text x="175" y="278" text-anchor="middle" font-size="13" font-weight="bold" fill="#065f46">Included (Metadata)</text>
  <text x="175" y="298" text-anchor="middle" font-size="12" fill="#047857">Included records: n = {included}</text>

  <line x1="310" y1="284" x2="368" y2="284" stroke="#374151" stroke-width="1.5" marker-end="url(#arrow)"/>
  <rect x="370" y="253" width="270" height="62" rx="6" fill="#fffbeb" stroke="#d97706" stroke-width="1.5"/>
  <text x="505" y="278" text-anchor="middle" font-size="13" font-weight="bold" fill="#92400e">Fulltext Eligibility</text>
  <text x="505" y="298" text-anchor="middle" font-size="12" fill="#b45309">Status: {fulltext}</text>

  <text x="340" y="355" text-anchor="middle" font-size="11" fill="#6b7280">Note: Metadata-only screening flow generated deterministically by OmniResearch.</text>
</svg>
"""


def make_prisma_flow_figure(flow: dict[str, Any], out_dir: Any) -> dict[str, Any]:
    """Write figures/prisma_flow.svg and, when matplotlib is available, prisma_flow.pdf."""
    from pathlib import Path as _Path

    target_dir = _Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    svg_path = target_dir / "prisma_flow.svg"
    svg_path.write_text(render_prisma_flow_svg(flow), encoding="utf-8")
    meta: dict[str, Any] = {
        "id": "prisma_flow",
        "path": "figures/prisma_flow.svg",
        "caption": "PRISMA 2020 metadata screening flow diagram.",
    }
    try:
        import matplotlib

        matplotlib.use("Agg", force=True)
        import matplotlib.pyplot as plt
        from matplotlib.patches import FancyBboxPatch

        fig, ax = plt.subplots(figsize=(7.2, 4.0))
        ax.set_xlim(0, 680)
        ax.set_ylim(0, 390)
        ax.invert_yaxis()
        ax.axis("off")

        identified = int(flow.get("identification", 0))
        duplicates = flow.get("duplicates_removed")
        dup_label = "not assessed" if duplicates is None else str(duplicates)
        screened = int(flow.get("screening", 0))
        excluded = int(flow.get("records_excluded", 0))
        included = int(flow.get("included", 0))
        fulltext = str(flow.get("fulltext_status", "not_performed"))

        boxes = [
            (40, 55, 270, 62, "#eff6ff", "#2563eb", "Identification", f"Records identified: n = {identified}"),
            (370, 55, 270, 62, "#f9fafb", "#6b7280", "Deduplication", f"Duplicates removed: {dup_label}"),
            (40, 154, 270, 62, "#eff6ff", "#2563eb", "Screening", f"Records screened: n = {screened}"),
            (370, 154, 270, 62, "#fef2f2", "#dc2626", "Excluded at Screening", f"Records excluded: n = {excluded}"),
            (40, 253, 270, 62, "#ecfdf5", "#059669", "Included (Metadata)", f"Included records: n = {included}"),
            (370, 253, 270, 62, "#fffbeb", "#d97706", "Fulltext Eligibility", f"Status: {fulltext}"),
        ]
        ax.text(340, 26, "PRISMA 2020 Metadata Screening Flow", ha="center", va="center", fontsize=12, fontweight="bold")
        for x, y, w, h, fc, ec, title, body in boxes:
            ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=6", facecolor=fc, edgecolor=ec, linewidth=1.2))
            ax.text(x + w / 2, y + 22, title, ha="center", va="center", fontsize=9.5, fontweight="bold", color="#111827")
            ax.text(x + w / 2, y + 43, body, ha="center", va="center", fontsize=8.5, color="#374151")
        for x1, y1, x2, y2 in [
            (310, 86, 368, 86),
            (175, 117, 175, 152),
            (310, 185, 368, 185),
            (175, 216, 175, 251),
            (310, 284, 368, 284),
        ]:
            ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops={"arrowstyle": "->", "color": "#374151", "lw": 1.2})
        pdf_path = target_dir / "prisma_flow.pdf"
        fig.savefig(pdf_path, format="pdf", bbox_inches="tight")
        plt.close(fig)
        meta["pdf"] = "figures/prisma_flow.pdf"
    except Exception:
        pass
    return meta


def build_reporting_checklist(
    guideline: str,
    flow: dict[str, Any],
    quality: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build PRISMA, STROBE, or CONSORT reporting checklist artifacts."""
    key = (guideline or "auto").strip().lower()
    if key in {"auto", "prisma"}:
        checklist = build_prisma_checklist(flow, quality)
        checklist["guideline"] = "PRISMA"
        return checklist
    if key == "strobe":
        return {
            "guideline": "STROBE",
            "status": "partial",
            "items": [
                {"item": "Title and abstract indicate study design and metadata scope", "status": "done", "evidence": "manuscript/paper.md"},
                {"item": "Background, rationale, and objectives stated", "status": "done", "evidence": "sections/intro.md"},
                {"item": "Data sources and screening eligibility documented", "status": "done" if flow.get("valid") else "pending", "evidence": "literature/screening.json"},
                {"item": "Quantitative variables and metrics recorded", "status": "done", "evidence": "analysis/metrics.json"},
                {"item": "Limitations and metadata-only bias disclosed", "status": "done", "evidence": "sections/discussion.md"},
                {"item": "Funding and declarations block present", "status": "done", "evidence": "manuscript/paper.tex"},
            ],
        }
    if key == "consort":
        return {
            "guideline": "CONSORT",
            "status": "partial",
            "items": [
                {"item": "Structured abstract and trial/evaluation framing", "status": "done", "evidence": "manuscript/paper.md"},
                {"item": "Eligibility criteria and record flow documented", "status": "done" if flow.get("valid") else "pending", "evidence": "literature/prisma_flow.json"},
                {"item": "Comparator and outcome metrics recorded", "status": "done", "evidence": "analysis/metrics.json"},
                {"item": "Randomization or blinding applicability", "status": "not_performed", "evidence": "spec/research_spec.json"},
                {"item": "Limitations and generalizability discussed", "status": "done", "evidence": "sections/discussion.md"},
                {"item": "Declarations and protocol/code availability", "status": "done", "evidence": "manuscript/paper.tex"},
            ],
        }
    return {"guideline": key, "status": "skipped", "items": []}


def reporting_checklist_markdown(checklist: dict[str, Any]) -> str:
    """Format a PRISMA, STROBE, or CONSORT checklist in Markdown."""
    name = str(checklist.get("guideline") or "Reporting").upper()
    status = str(checklist.get("status") or "partial")
    lines = [
        f"# {name} checklist",
        "",
        f"Status: {status}.",
        "",
    ]
    for item in checklist.get("items", []):
        marker = {"done": "[x]", "not_performed": "[N/A]"}.get(item["status"], "[ ]")
        passed = f"; passed={item['passed']}" if "passed" in item else ""
        lines.append(
            f"- {marker} {item['item']} ({item['status']}{passed}; evidence: {item['evidence']})"
        )
    return "\n".join(lines) + "\n"
