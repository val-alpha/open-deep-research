"""End-to-end report runner backed by live metadata adapters."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Callable, Iterable

from .adapters import AdapterError, default_adapters
from .llm_writer import GroundedSectionWriter, SectionWriter, writer_sources_from_records
from .paraphrase import ParaphraseProvider
from .pipeline import ResearchPipeline
from .spec import ResearchSpec, SectionSpec
from .store import ArtifactStore
from .tools import SourceRecord, coerce_source, deduplicate_sources, verify_citation


def _identifier(source: SourceRecord) -> str:
    return source.doi or source.arxiv_id or source.pmid or source.pmcid or source.url or "no identifier"


_ARTIFACT_TYPES = {"component", "dataset", "table", "figure", "supplementary-material"}
_NON_RESEARCH_TYPES = {"reference-entry", "reference-book"}
_ARTIFACT_TITLE = re.compile(
    r"^(?:table|figure|fig\.?)\s*\d+\b|^supplement(?:ary)?\s+(?:table|figure)\s*\d+\b",
    re.IGNORECASE,
)
_STOPWORDS = {
    "a", "an", "the", "of", "for", "and", "in", "on", "to", "with", "from",
    "by", "is", "are", "was", "were", "be", "this", "that", "these", "those",
    "you", "your", "i", "we", "it", "as", "at", "or", "all",
}


def _tokens(value: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", value.lower())


def _contains_phrase(tokens: list[str], phrase: list[str]) -> bool:
    if not phrase or len(phrase) > len(tokens):
        return False
    return any(tokens[index:index + len(phrase)] == phrase for index in range(len(tokens) - len(phrase) + 1))


def _topic_tokens(topic: str) -> tuple[list[str], list[str]]:
    raw = _tokens(topic)
    meaningful = [token for token in raw if token not in _STOPWORDS] or raw
    return raw, meaningful


def _metadata_text(metadata: dict[str, Any] | None) -> str:
    metadata = metadata or {}
    return " ".join(str(metadata.get(key) or "") for key in ("abstract", "summary"))


def _relevance_score(topic: str, title: str, metadata: dict[str, Any] | None = None) -> float:
    raw_topic_tokens, topic_tokens = _topic_tokens(topic)
    title_tokens = _tokens(title)
    if not topic_tokens or not title_tokens:
        return 0.0
    overlap = set(topic_tokens) & set(title_tokens)
    coverage = len(overlap) / len(topic_tokens)
    phrase = _contains_phrase(title_tokens, raw_topic_tokens)
    prefix = title_tokens[:len(raw_topic_tokens)] == raw_topic_tokens
    evidence_overlap = set(topic_tokens) & set(_tokens(_metadata_text(metadata)))
    evidence_coverage = len(evidence_overlap) / len(topic_tokens)
    return (
        coverage
        + (0.25 if phrase else 0.0)
        + (0.25 if prefix else 0.0)
        + evidence_coverage * 0.5
    )


def _screening_reasons(source: SourceRecord, score: float, threshold: float, topic: str) -> list[str]:
    reasons: list[str] = []
    title = source.title.strip()
    metadata_type = str((source.metadata or {}).get("type") or "").lower()
    if not title:
        reasons.append("missing_title")
    if metadata_type in _ARTIFACT_TYPES:
        reasons.append("artifact_metadata_type")
    if _ARTIFACT_TITLE.match(title):
        reasons.append("artifact_title")
    if metadata_type in _NON_RESEARCH_TYPES:
        reasons.append("non_research_metadata_type")
    if score <= threshold:
        reasons.append("low_topic_relevance")
    else:
        _, topic_tokens = _topic_tokens(topic)
        if len(topic_tokens) == 1:
            title_tokens = _tokens(title)
            prefix = title_tokens[:1] == topic_tokens
            evidence_match = topic_tokens[0] in set(_tokens(_metadata_text(source.metadata)))
            if not prefix and not evidence_match:
                reasons.append("insufficient_topic_evidence")
    return reasons


def _references(sources: Iterable[SourceRecord]) -> str:
    lines = ["## References", ""]
    for index, source in enumerate(sources, 1):
        authors = source.metadata.get("authors", [])
        author_text = f" {', '.join(authors)}." if authors else ""
        license_text = source.license or "not recorded"
        url_text = f" {source.url}" if source.url else ""
        lines.append(
            f"{index}. {source.title}.{author_text} {_identifier(source)}.{url_text} License: {license_text}."
        )
    return "\n".join(lines) + "\n"


def _section_draft(section: SectionSpec, topic: str, sources: list[SourceRecord]) -> str:
    if section.id.lower() in {"intro", "introduction"}:
        verified_count = sum(1 for source in sources if source.verified)
        return (
            f"# {section.title}\n\nTopic: {topic}\n\n"
            f"This report uses {verified_count} verified metadata record(s) and retains "
            f"{len(sources)} metadata record(s). "
            "Fulltext was not downloaded; this is a metadata-based report.\n"
        )
    if section.id.lower() in {"method", "methodology"}:
        return (
            f"# {section.title}\n\n"
            "Metadata was retrieved from Crossref, OpenAlex, and arXiv adapters. "
            "DOI, arXiv ID, or exact title matching is required for citation verification. "
            "Retrieval errors and unavailable licenses are recorded rather than hidden.\n"
        )
    lines = [f"# {section.title}", ""]
    for source in sources:
        lines.append(f"- {source.title}: {_identifier(source)}. Evidence: literature/sources.json.")
    return "\n".join(lines) + "\n"


class LiveResearchRunner:
    """Run a report from metadata search through verified exports."""

    def __init__(
        self,
        adapters: Iterable[Any] | None = None,
        max_sources: int = 2,
        candidate_limit: int = 10,
        relevance_threshold: float = 0.5,
        data: Iterable[float] | None = None,
        paraphrase_provider: ParaphraseProvider | None = None,
        section_writer: SectionWriter | None = None,
        pdf_compiler: Callable[..., dict[str, Any]] | None = None,
    ) -> None:
        if max_sources < 1:
            raise ValueError("max_sources must be positive")
        if candidate_limit < 1:
            raise ValueError("candidate_limit must be positive")
        if not 0 < relevance_threshold < 2.0:
            raise ValueError("relevance_threshold must be greater than 0 and less than 2.0")
        self.adapters = list(adapters) if adapters is not None else default_adapters()
        self.max_sources = max_sources
        self.candidate_limit = candidate_limit
        self.relevance_threshold = relevance_threshold
        self.data = list(data or [])
        self.paraphrase_provider = paraphrase_provider
        self.section_writer = section_writer
        self.pdf_compiler = pdf_compiler

    def _draft_sections(
        self, spec: ResearchSpec, sources: list[SourceRecord]
    ) -> tuple[dict[str, str], dict[str, str]]:
        writer_sources = writer_sources_from_records(sources)
        writer = self.section_writer or GroundedSectionWriter(raw_sources=sources)
        drafts = {
            section.id: writer.write_section(section, spec.topic, writer_sources)
            for section in spec.sections
        }
        status = dict(getattr(writer, "last_status", {}))
        return drafts, status

    def _verify(self, source: SourceRecord) -> dict[str, Any]:
        return verify_citation(source, adapters=self.adapters)

    def _screen(
        self, topic: str, sources: list[SourceRecord]
    ) -> tuple[list[SourceRecord], list[dict[str, Any]]]:
        decisions: list[dict[str, Any]] = []
        ranked: list[tuple[float, int, SourceRecord, dict[str, Any]]] = []
        for index, source in enumerate(sources):
            score = _relevance_score(topic, source.title, source.metadata)
            reasons = _screening_reasons(source, score, self.relevance_threshold, topic)
            decision = {
                "title": source.title,
                "identifier": source.dedup_key(),
                "relevant": not reasons,
                "included": False,
                "score": round(score, 3),
                "reasons": reasons,
            }
            decisions.append(decision)
            if not reasons:
                ranked.append((score, index, source, decision))
        ranked.sort(key=lambda item: (-item[0], item[1]))
        selected = ranked[: self.max_sources]
        for _, _, _, decision in selected:
            decision["included"] = True
        for decision in decisions:
            if decision["relevant"] and not decision["included"] and not decision["reasons"]:
                decision["reasons"].append("not_selected_quota")
        return [item[2] for item in selected], decisions

    def build_context(self, spec: ResearchSpec) -> dict[str, Any]:
        records: list[dict[str, Any]] = []
        errors: list[dict[str, str]] = []
        for adapter in self.adapters:
            if not hasattr(adapter, "search"):
                continue
            try:
                records.extend(adapter.search(spec.topic, limit=self.candidate_limit))
            except Exception as exc:
                errors.append({"adapter": getattr(adapter, "name", adapter.__class__.__name__), "error": str(exc)})
        if not records:
            detail = "; ".join(error["error"] for error in errors) or "no records returned"
            raise RuntimeError(f"No metadata records available: {detail}")

        identified_count = len(records)
        sources, screening = self._screen(spec.topic, deduplicate_sources(records))
        if not sources:
            raise RuntimeError(f"No relevant metadata records available for topic: {spec.topic}")
        checked_sources: list[SourceRecord] = []
        for source in sources:
            result = self._verify(source)
            if result["status"] == "verified":
                checked_sources.append(coerce_source(result["source"]))
            else:
                # Keep the unverified record so S11 can fail explicitly.
                checked_sources.append(source)

        if not checked_sources:
            raise RuntimeError("No metadata records available for verification")
        drafts, writer_status = self._draft_sections(spec, checked_sources)
        verified_count = sum(1 for source in checked_sources if source.verified)
        synthesis = (
            f"# Synthesis\n\nTopic: {spec.topic}\n\n"
            f"- Verified metadata records: {verified_count}\n"
            f"- Retained metadata records: {len(checked_sources)}\n"
            "- Fulltext retrieval: not performed\n"
            "- Evidence gap: metadata alone does not establish fulltext findings or reuse rights\n"
        )
        return {
            "sources": checked_sources,
            "citations": checked_sources,
            "screening": screening,
            "identified_count": identified_count,
            "section_drafts": drafts,
            "writer_status": writer_status,
            "synthesis": synthesis,
            "references_block": _references(checked_sources),
            "claims": [
                {"text": f"Metadata record: {source.title}", "evidence_artifact": "literature/sources.json"}
                for source in checked_sources
            ],
            "numeric_claims": [{"value": len(checked_sources), "provenance": "literature/sources.json"}],
            "retrieval_errors": errors,
            "data": self.data,
            "result_fitness": True,
        }

    def run(
        self,
        spec: ResearchSpec,
        output: str | Path,
        export_formats: list[str] | None = None,
    ) -> dict[str, Any]:
        context = self.build_context(spec)
        if export_formats is not None:
            context["export_formats"] = export_formats
        pipeline = ResearchPipeline(
            ArtifactStore(output),
            context,
            citation_verifier=lambda value: self._verify(coerce_source(value)),
            paraphrase_provider=self.paraphrase_provider,
            pdf_compiler=self.pdf_compiler,
        )
        return pipeline.run(spec)
