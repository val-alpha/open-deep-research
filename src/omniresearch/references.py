"""Canonical BibTeX references for paper and journal modes."""

from __future__ import annotations

import re
from typing import Any, Iterable

from .export import latex_escape
from .tools import SourceRecord, coerce_source


def _meta_str(metadata: dict[str, Any], *keys: str) -> str:
    for key in keys:
        val = metadata.get(key)
        if isinstance(val, list):
            val = val[0] if val else ""
        if isinstance(val, dict):
            val = val.get("display_name") or val.get("name") or ""
        text = str(val or "").strip()
        if text:
            return text
    return ""


def _year_from_arxiv_id(arxiv_id: str) -> str | None:
    cleaned = re.sub(r"^arxiv:\s*", "", str(arxiv_id or "").strip(), flags=re.IGNORECASE)
    match = re.match(r"^(\d{2})(0[1-9]|1[0-2])\.\d{4,5}(?:v\d+)?$", cleaned)
    if match:
        yy = int(match.group(1))
        return f"{2000 + yy if yy < 90 else 1900 + yy}"
    old_match = re.match(
        r"^[a-z\-]+(?:\.[a-z\-]+)?/(\d{2})(0[1-9]|1[0-2])\d{3}(?:v\d+)?$",
        cleaned,
        flags=re.IGNORECASE,
    )
    if old_match:
        yy = int(old_match.group(1))
        return f"{2000 + yy if yy < 90 else 1900 + yy}"
    return None


def _protect_bib_title(title: str) -> str:
    """Protect acronyms and mixed-case tokens from BibTeX plain-style lowercasing."""
    escaped = latex_escape(title)

    def _wrap(match: re.Match[str]) -> str:
        token = match.group(0)
        if re.search(r"[A-Z]{2,}", token) or re.search(r"[a-z][A-Z]", token):
            return "{" + token + "}"
        return token

    return re.sub(r"\b[A-Za-z][A-Za-z0-9]*\b", _wrap, escaped)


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
    if source.arxiv_id:
        arxiv_year = _year_from_arxiv_id(source.arxiv_id)
        if arxiv_year:
            return arxiv_year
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


def _entry_type(source: SourceRecord, journal: str, booktitle: str) -> str:
    meta = source.metadata or {}
    raw_type = str(meta.get("type") or "").lower()
    if booktitle or "proceedings" in raw_type or "conference" in raw_type:
        return "inproceedings"
    if journal or source.doi:
        return "article"
    return "misc"


def sources_to_bib(values: Iterable[SourceRecord | dict[str, Any]]) -> str:
    entries: list[str] = []
    for index, value in enumerate(values, 1):
        source = coerce_source(value)
        meta = source.metadata or {}
        key = _key(source, index)
        journal = _meta_str(meta, "journal", "container-title", "venue")
        booktitle = _meta_str(meta, "booktitle")
        volume = _meta_str(meta, "volume")
        number = _meta_str(meta, "number", "issue")
        pages = _meta_str(meta, "pages", "page")
        publisher = _meta_str(meta, "publisher")
        raw_type = str(meta.get("type") or "").lower()
        if not booktitle and journal and ("proceedings" in raw_type or "conference" in raw_type):
            booktitle, journal = journal, ""

        entry_type = _entry_type(source, journal, booktitle)
        fields = [f"  title = {{{_protect_bib_title(source.title)}}}"]
        authors = meta.get("authors", [])
        if authors:
            fields.append(f"  author = {{{latex_escape(' and '.join(authors))}}}")
        if journal and entry_type == "article":
            fields.append(f"  journal = {{{latex_escape(journal)}}}")
        if booktitle and entry_type == "inproceedings":
            fields.append(f"  booktitle = {{{latex_escape(booktitle)}}}")
        if volume:
            fields.append(f"  volume = {{{latex_escape(volume)}}}")
        if number:
            fields.append(f"  number = {{{latex_escape(number)}}}")
        if pages:
            fields.append(f"  pages = {{{latex_escape(pages)}}}")
        if publisher:
            fields.append(f"  publisher = {{{latex_escape(publisher)}}}")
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
        notes: list[str] = []
        if source.arxiv_id:
            notes.append(f"arXiv:{latex_escape(source.arxiv_id)}")
        if source.url and not source.doi:
            notes.append(f"\\url{{{source.url}}}")
        elif source.doi:
            notes.append(f"DOI: {latex_escape(source.doi)}")
        if source.license:
            notes.append(latex_escape(f"License: {source.license}"))
        if notes:
            fields.append(f"  note = {{{', '.join(notes)}}}")
        entries.append(f"@{entry_type}{{{key},\n" + ",\n".join(fields) + "\n}")
    return "\n\n".join(entries) + ("\n" if entries else "")
