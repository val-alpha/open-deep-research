"""Web and scholarly literature search tools."""

from __future__ import annotations

import os
from typing import Any, Iterable

from .adapters import AdapterError, HttpClient, _provenance, default_adapters


class ExaSearchAdapter:
    name = "exa"
    endpoint = "https://api.exa.ai/search"

    def __init__(self, client: HttpClient | None = None, api_key: str | None = None) -> None:
        self.client = client or HttpClient()
        self.api_key = api_key if api_key is not None else os.getenv("EXA_API_KEY")

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        if not query.strip():
            raise ValueError("query must not be blank")
        if limit < 1:
            raise ValueError("limit must be positive")
        if limit > 50:
            raise ValueError("limit must not exceed 50")
        if not self.api_key:
            raise AdapterError("EXA_API_KEY is not set")
        payload = self.client.post_json(
            self.endpoint,
            {"query": query, "numResults": limit, "contents": {"text": False}},
            headers={"x-api-key": self.api_key},
        )
        records: list[dict[str, Any]] = []
        for item in payload.get("results", []):
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            url = item.get("url")
            if not title or not url:
                continue
            record = {
                "title": title,
                "url": url,
                "verified": False,
                "license": None,
                "metadata": {"author": item.get("author"), "exa_id": item.get("id")},
            }
            record = _provenance(record, self.name, self.endpoint)
            record["metadata"]["retrieval_method"] = "web_search_api"
            records.append(record)
        return records


def search_web(
    query: str,
    num_results: int = 5,
    adapter: ExaSearchAdapter | None = None,
) -> list[dict[str, Any]]:
    """Search the web through Exa and return metadata records."""

    return (adapter or ExaSearchAdapter()).search(query, limit=num_results)


def search_literature(
    query: str,
    limit: int = 5,
    adapters: Iterable[Any] | None = None,
) -> dict[str, Any]:
    """Search scholarly adapters and retain partial retrieval errors."""

    if limit < 1:
        raise ValueError("limit must be positive")
    if limit > 50:
        raise ValueError("limit must not exceed 50")
    adapter_list = list(adapters) if adapters is not None else default_adapters()
    records: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for adapter in adapter_list:
        if not hasattr(adapter, "search"):
            continue
        try:
            records.extend(adapter.search(query, limit=limit))
        except Exception as exc:
            errors.append({
                "adapter": getattr(adapter, "name", adapter.__class__.__name__),
                "error": str(exc),
            })
    from .tools import deduplicate_sources

    sources = [source.__dict__ for source in deduplicate_sources(records)]
    if not sources and errors:
        status = "error"
    elif errors:
        status = "partial"
    else:
        status = "success"
    return {"status": status, "sources": sources, "errors": errors}
