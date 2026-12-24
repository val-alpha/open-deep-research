"""Citation verification backed by scholarly metadata adapters."""

from __future__ import annotations

from copy import deepcopy
import re
from typing import Any, Iterable

from .adapters import (
    AdapterError,
    _normalise_arxiv_id,
    _normalise_doi,
    default_adapters,
)
from .tools import SourceRecord, coerce_source


def _title_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _source_dict(source: SourceRecord) -> dict[str, Any]:
    return deepcopy(source.__dict__)


def _valid_endpoint_evidence(evidence: dict[str, Any], *, require_http_status: bool) -> bool:
    endpoint = evidence.get("api_endpoint")
    retrieved_at = evidence.get("retrieved_at")
    if not endpoint or not retrieved_at:
        return False
    if endpoint in {"metadata_lookup", "title_lookup"} or retrieved_at == "unknown":
        return False
    if require_http_status and evidence.get("http_status") != 200:
        return False
    return True


def _explicit_verification(source: SourceRecord) -> dict[str, Any] | None:
    evidence = source.verification or {}
    if evidence.get("status") != "verified":
        return None
    if not _valid_endpoint_evidence(evidence, require_http_status=False):
        return None
    return dict(evidence)


def _metadata_evidence(record: SourceRecord) -> dict[str, Any] | None:
    metadata = record.metadata or {}
    metadata_evidence = {
        "status": "metadata_retrieved",
        "adapter": metadata.get("adapter"),
        "api_endpoint": metadata.get("api_endpoint"),
        "retrieved_at": metadata.get("retrieved_at"),
        "http_status": metadata.get("http_status"),
    }
    for evidence in (record.verification or {}, metadata_evidence):
        if not evidence:
            continue
        if evidence.get("status") not in {"metadata_retrieved", "verified"}:
            continue
        if _valid_endpoint_evidence(evidence, require_http_status=True):
            return dict(evidence)
    return None


def _verified_result(source: SourceRecord, evidence: dict[str, Any]) -> dict[str, Any]:
    verified = deepcopy(source)
    verified.verified = True
    verification = dict(evidence)
    verification["status"] = "verified"
    verification["method"] = verification.get("method", "metadata_match")
    verified.verification = verification
    return {
        "status": "verified",
        "source": _source_dict(verified),
        "verification": verification,
    }


def _matches(source: SourceRecord, candidate_value: SourceRecord | dict[str, Any]) -> bool:
    candidate = coerce_source(candidate_value)
    if source.doi:
        return bool(candidate.doi and _normalise_doi(source.doi) == _normalise_doi(candidate.doi))
    if source.arxiv_id:
        return bool(
            candidate.arxiv_id
            and _normalise_arxiv_id(source.arxiv_id) == _normalise_arxiv_id(candidate.arxiv_id)
        )
    if source.title and candidate.title:
        return _title_key(source.title) == _title_key(candidate.title)
    return False


def _error(adapter: Any, exc: AdapterError) -> dict[str, str]:
    return {"adapter": getattr(adapter, "name", adapter.__class__.__name__), "error": str(exc)}


def verify_citation(
    value: SourceRecord | dict[str, Any],
    adapters: Iterable[Any] | None = None,
) -> dict[str, Any]:
    """Verify a citation through explicit evidence or a real metadata lookup.

    Search provenance alone is not verification. A lookup must match the DOI,
    arXiv identifier, or exact title and return valid API evidence.
    """

    source = coerce_source(value)
    if not source.title and not source.doi and not source.arxiv_id:
        return {"status": "invalid", "audit": "missing_identifier", "source": _source_dict(source)}

    explicit = _explicit_verification(source)
    if explicit is not None:
        return _verified_result(source, explicit)

    adapter_list = list(adapters) if adapters is not None else default_adapters()
    errors: list[dict[str, str]] = []

    if source.doi:
        for adapter in adapter_list:
            if not hasattr(adapter, "get_by_doi"):
                continue
            try:
                record = adapter.get_by_doi(source.doi)
            except AdapterError as exc:
                errors.append(_error(adapter, exc))
                continue
            if record and _matches(source, record):
                candidate = coerce_source(record)
                evidence = _metadata_evidence(candidate)
                if evidence is None:
                    errors.append({
                        "adapter": getattr(adapter, "name", adapter.__class__.__name__),
                        "error": "matching record lacks verifiable API provenance",
                    })
                    continue
                return _verified_result(candidate, evidence)

    if source.arxiv_id:
        for adapter in adapter_list:
            if not hasattr(adapter, "get_by_arxiv"):
                continue
            try:
                record = adapter.get_by_arxiv(source.arxiv_id)
            except AdapterError as exc:
                errors.append(_error(adapter, exc))
                continue
            if record and _matches(source, record):
                candidate = coerce_source(record)
                evidence = _metadata_evidence(candidate)
                if evidence is None:
                    errors.append({
                        "adapter": getattr(adapter, "name", adapter.__class__.__name__),
                        "error": "matching record lacks verifiable API provenance",
                    })
                    continue
                return _verified_result(candidate, evidence)

    if not source.doi and not source.arxiv_id and source.title:
        for adapter in adapter_list:
            if not hasattr(adapter, "search"):
                continue
            try:
                records = adapter.search(source.title, limit=3)
            except AdapterError as exc:
                errors.append(_error(adapter, exc))
                continue
            for record in records:
                if _matches(source, record):
                    candidate = coerce_source(record)
                    evidence = _metadata_evidence(candidate)
                    if evidence is None:
                        errors.append({
                            "adapter": getattr(adapter, "name", adapter.__class__.__name__),
                            "error": "matching record lacks verifiable API provenance",
                        })
                        continue
                    return _verified_result(candidate, evidence)

    return {
        "status": "error" if errors else "not_found",
        "audit": "citation_not_verified",
        "errors": errors,
        "source": _source_dict(source),
    }
