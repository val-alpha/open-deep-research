"""Canonical BibTeX references for paper and journal modes."""

from __future__ import annotations

import re
from typing import Any, Iterable

from .export import latex_escape
from .tools import SourceRecord, coerce_source


def _year(source: SourceRecord) -> str:
    metadata = source.metadata or {}
    if metadata.get("publication_year"):
        return str(metadata["publication_year"])
    published = metadata.get("published")
    if isinstance(published, dict):
        parts = published.get("date-parts") or []
        if parts and parts[0]:
            return str(parts[0][0])
    if isinstance(published, str) and published[:4].isdigit():
        return published[:4]
    retrieved = (source.verification or {}).get("retrieved_at", "")
    return retrieved[:4] if retrieved[:4].isdigit() else "unknown"


def _key(source: SourceRecord, index: int) -> str:
    if source.doi:
        return re.sub(r"[^A-Za-z0-9]+", "_", source.doi).strip("_")
    if source.arxiv_id:
        return "arxiv_" + re.sub(r"[^A-Za-z0-9]+", "_", source.arxiv_id).strip("_")
    slug = re.sub(r"[^A-Za-z0-9]+", "_", source.title).strip("_")[:40]
    return slug or f"source_{index}"


def source_keys(values: Iterable[SourceRecord | dict[str, Any]]) -> list[str]:
    return [_key(coerce_source(value), index) for index, value in enumerate(values, 1)]


def sources_to_bib(values: Iterable[SourceRecord | dict[str, Any]]) -> str:
    entries: list[str] = []
    for index, value in enumerate(values, 1):
        source = coerce_source(value)
        key = _key(source, index)
        entry_type = "article" if source.doi else "misc"
        fields = [f"  title = {{{latex_escape(source.title)}}}"]
        authors = source.metadata.get("authors", []) if source.metadata else []
        if authors:
            fields.append(f"  author = {{{latex_escape(' and '.join(authors))}}}")
        fields.append(f"  year = {{{_year(source)}}}")
        if source.doi:
            fields.append(f"  doi = {{{latex_escape(source.doi)}}}")
        if source.arxiv_id:
            fields.extend([
                f"  eprint = {{{latex_escape(source.arxiv_id)}}}",
                "  archivePrefix = {arXiv}",
            ])
        if source.url:
            fields.append(f"  url = {{{latex_escape(source.url)}}}")
        note = f"Verified: {source.verified}; License: {source.license or 'not recorded'}"
        fields.append(f"  note = {{{latex_escape(note)}}}")
        entries.append(f"@{entry_type}{{{key},\n" + ",\n".join(fields) + "\n}")
    return "\n\n".join(entries) + ("\n" if entries else "")
