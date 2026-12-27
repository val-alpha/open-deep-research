"""F14 Deep Research helpers: hybrid retrieval, excerpt extraction, and evidence synthesis."""

from __future__ import annotations

import hashlib
import re
from dataclasses import replace
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any, Callable

from .tools import SourceRecord, coerce_source, deduplicate_sources


class _TextExtractor(HTMLParser):
    """Stdlib HTML-to-text extractor skipping script/style/noscript content."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript"}:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._chunks.append(data)

    def get_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._chunks)).strip()


def extract_html_excerpt(raw_html: str, *, max_chars: int = 500) -> str:
    """Strip HTML tags/scripts and return a clean whitespace-normalized excerpt."""
    parser = _TextExtractor()
    try:
        parser.feed(raw_html or "")
        parser.close()
        text = parser.get_text()
    except Exception:
        text = re.sub(r"<[^>]+>", " ", str(raw_html or ""))
        text = re.sub(r"\s+", " ", text).strip()
    if max_chars > 0 and len(text) > max_chars:
        trimmed = text[:max_chars].rsplit(" ", 1)[0].strip()
        return (trimmed or text[:max_chars]).rstrip(",;:") + "..."
    return text


def build_evidence_excerpt(
    source: SourceRecord | dict[str, Any],
    text: str,
    *,
    source_type: str = "web",
    retrieved_at: str | None = None,
    max_chars: int = 500,
) -> dict[str, Any]:
    """Build a hashed, timestamped evidence excerpt record for a source."""
    rec = coerce_source(source)
    cleaned = extract_html_excerpt(text, max_chars=max_chars)
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
    ts = retrieved_at or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "source_key": rec.dedup_key(),
        "title": rec.title,
        "url": rec.url or "",
        "source_type": source_type,
        "excerpt": cleaned,
        "content_sha256": digest,
        "retrieved_at": ts,
    }


def _infer_source_type(source: SourceRecord, default_type: str) -> str:
    if source.doi or source.arxiv_id:
        return "academic"
    meta_type = str((source.metadata or {}).get("source_type") or "").strip().lower()
    if meta_type in {"academic", "web"}:
        return meta_type
    return default_type


def build_hybrid_search_fn(
    academic_search_fn: Callable[[str, int], list[SourceRecord | dict[str, Any]]] | None = None,
    web_search_fn: Callable[[str, int], list[SourceRecord | dict[str, Any]]] | None = None,
    *,
    page_fetcher: Callable[[str], str] | None = None,
    max_web_ratio: float = 0.4,
    max_excerpt_chars: int = 500,
) -> Callable[[str, int], list[SourceRecord]]:
    """Create a hybrid academic + web search callback compatible with run_iterative_research."""
    if academic_search_fn is None and web_search_fn is None:
        raise ValueError("at least one of academic_search_fn or web_search_fn must be provided")

    stats: dict[str, Any] = {
        "queries": 0,
        "academic_returned": 0,
        "web_returned": 0,
        "excerpts_attached": 0,
        "errors": [],
    }

    def _enrich_source(raw: SourceRecord | dict[str, Any], default_type: str) -> SourceRecord:
        rec = coerce_source(raw)
        meta = dict(rec.metadata or {})
        ver = dict(rec.verification or {})
        s_type = _infer_source_type(rec, default_type)
        meta["source_type"] = s_type

        candidate_text = str(meta.get("abstract") or meta.get("snippet") or "").strip()
        if not candidate_text and s_type == "web" and page_fetcher is not None and rec.url:
            try:
                fetched = page_fetcher(rec.url)
                if fetched and fetched.strip():
                    candidate_text = fetched
            except Exception as exc:
                stats["errors"].append({
                    "stage": "page_fetch",
                    "url": rec.url,
                    "error": re.sub(r"\s+", " ", str(exc)).strip()[:160],
                })

        if candidate_text and "evidence_excerpt" not in meta:
            excerpt = build_evidence_excerpt(
                rec,
                candidate_text,
                source_type=s_type,
                retrieved_at=str(ver.get("retrieved_at") or "") or None,
                max_chars=max_excerpt_chars,
            )
            meta["evidence_excerpt"] = excerpt
            ver.setdefault("retrieved_at", excerpt["retrieved_at"])
            ver.setdefault("content_sha256", excerpt["content_sha256"])
            stats["excerpts_attached"] += 1

        return replace(rec, metadata=meta, verification=ver)

    def _hybrid_search(query: str, limit: int) -> list[SourceRecord]:
        stats["queries"] += 1
        target = max(1, int(limit))
        academic_items: list[SourceRecord] = []
        web_items: list[SourceRecord] = []

        if academic_search_fn is not None:
            try:
                for item in academic_search_fn(query, target):
                    academic_items.append(_enrich_source(item, "academic"))
            except Exception as exc:
                stats["errors"].append({
                    "stage": "academic_search",
                    "query": query,
                    "error": re.sub(r"\s+", " ", str(exc)).strip()[:160],
                })

        if web_search_fn is not None:
            web_limit = target if academic_search_fn is None else max(1, int(round(target * max_web_ratio)))
            try:
                for item in web_search_fn(query, web_limit):
                    web_items.append(_enrich_source(item, "web"))
            except Exception as exc:
                stats["errors"].append({
                    "stage": "web_search",
                    "query": query,
                    "error": re.sub(r"\s+", " ", str(exc)).strip()[:160],
                })

        stats["academic_returned"] += len(academic_items)
        stats["web_returned"] += len(web_items)

        merged = deduplicate_sources([*academic_items, *web_items])
        if academic_items and web_items and len(merged) > target:
            max_web = max(1, int(round(target * max_web_ratio)))
            acad = [s for s in merged if (s.metadata or {}).get("source_type") == "academic"]
            web = [s for s in merged if (s.metadata or {}).get("source_type") == "web"]
            chosen = acad[: max(0, target - min(len(web), max_web))]
            remaining = target - len(chosen)
            chosen.extend(web[:remaining])
            return chosen[:target]
        return merged[:target]

    _hybrid_search.stats = stats  # type: ignore[attr-defined]
    return _hybrid_search


_STOP_WORDS = {
    "the", "and", "for", "with", "that", "from", "into", "about", "using", "based",
    "are", "was", "were", "have", "has", "had", "this", "these", "those", "their",
    "dan", "yang", "untuk", "dengan", "dari", "pada", "dalam", "atau", "sebagai",
}

_NEGATION_RE = re.compile(
    r"\b(?:not|no\s+evidence|never|fails?|failed|failing|contradicts?|refutes?|"
    r"worse|degrades?|unable\s+to|does\s+not|did\s+not|cannot|tidak|gagal|bertentangan)\b",
    flags=re.IGNORECASE,
)


def _distinctive_terms(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[A-Za-z0-9]{3,}", str(text or "").lower())
        if tok not in _STOP_WORDS
    }


def _source_text(source: SourceRecord) -> str:
    meta = source.metadata or {}
    excerpt = meta.get("evidence_excerpt")
    excerpt_txt = excerpt.get("excerpt", "") if isinstance(excerpt, dict) else ""
    keywords = " ".join(str(k) for k in (meta.get("keywords") or []))
    return " ".join([
        str(source.title or ""),
        str(meta.get("abstract") or ""),
        str(meta.get("snippet") or ""),
        str(excerpt_txt),
        keywords,
    ]).strip()


def _detect_stance(source_text: str, claim_terms: set[str]) -> str:
    """Classify a matching source excerpt as supporting or contradicting a claim."""
    sentences = re.split(r"(?<=[.!?])\s+", source_text)
    relevant = [s for s in sentences if len(_distinctive_terms(s) & claim_terms) >= 1]
    sample = " ".join(relevant) if relevant else source_text
    if _NEGATION_RE.search(sample):
        return "contradicting"
    return "supporting"


def build_evidence_matrix(
    claims: list[str | dict[str, Any]],
    sources: list[SourceRecord | dict[str, Any]],
    *,
    min_term_overlap: float = 0.35,
) -> dict[str, Any]:
    """F14.3: Map claims to supporting/contradicting verified sources with confidence and gaps."""
    verified = [src for src in deduplicate_sources(sources) if src.verified]
    rows: list[dict[str, Any]] = []
    counts = {"supported": 0, "contradicted": 0, "insufficient": 0}
    knowledge_gaps: list[str] = []

    for raw_claim in claims:
        claim_text = (
            str(raw_claim.get("claim") or raw_claim.get("text") or "").strip()
            if isinstance(raw_claim, dict)
            else str(raw_claim or "").strip()
        )
        if not claim_text:
            continue
        claim_terms = _distinctive_terms(claim_text)
        supporting: list[str] = []
        contradicting: list[str] = []
        acad_support = 0
        web_support = 0

        for src in verified:
            s_text = _source_text(src)
            if not s_text:
                continue
            s_terms = _distinctive_terms(s_text)
            if not claim_terms:
                continue
            overlap = len(claim_terms & s_terms) / len(claim_terms)
            if overlap < min_term_overlap:
                continue
            stance = _detect_stance(s_text, claim_terms)
            key = src.dedup_key()
            s_type = _infer_source_type(src, "web")
            if stance == "contradicting":
                contradicting.append(key)
            else:
                supporting.append(key)
                if s_type == "academic":
                    acad_support += 1
                else:
                    web_support += 1

        if contradicting:
            status = "contradicted"
            confidence = "medium" if supporting else "low"
            knowledge_gaps.append(claim_text)
        elif supporting:
            status = "supported"
            if len(supporting) >= 2 and acad_support >= 1:
                confidence = "high"
            elif acad_support >= 1 or web_support >= 2:
                confidence = "medium"
            else:
                confidence = "low"
        else:
            status = "insufficient"
            confidence = "low"
            knowledge_gaps.append(claim_text)

        counts[status] += 1
        rows.append({
            "claim": claim_text,
            "status": status,
            "confidence": confidence,
            "supporting_sources": supporting,
            "contradicting_sources": contradicting,
            "academic_support_count": acad_support,
            "web_support_count": web_support,
        })

    return {
        "claims": rows,
        "summary": {
            "total_claims": len(rows),
            "supported": counts["supported"],
            "contradicted": counts["contradicted"],
            "insufficient": counts["insufficient"],
            "conflict_count": counts["contradicted"],
        },
        "knowledge_gaps": knowledge_gaps,
    }

