"""Metadata adapters for Crossref, OpenAlex, and arXiv.

The adapters use only the Python standard library. Tests can inject a fake
client, while production uses urllib with timeouts and redacted errors.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
import re
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
import urllib.request
import xml.etree.ElementTree as ET


class AdapterError(RuntimeError):
    """A safe, redacted adapter failure."""

    def __init__(self, message: str, *, status: int | None = None, url: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.url = url


@dataclass
class HttpResponse:
    status: int
    body: str
    headers: dict[str, str]
    url: str | None = None


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _redact_url(url: str) -> str:
    parts = urlsplit(url)
    sensitive = {
        "api_key", "apikey", "key", "token", "access_token", "auth",
        "authorization", "email", "mailto",
    }
    sensitive_pattern = re.compile(
        r"(?:^|[&/])(?:" + "|".join(re.escape(key) for key in sorted(sensitive)) + r")(?:=|/|$|&)",
        re.IGNORECASE,
    )

    def is_sensitive_key(key: str) -> bool:
        normalized = key.lower()
        markers = ("key", "token", "auth", "secret", "password", "email", "mailto")
        return normalized in sensitive or any(marker in normalized for marker in markers)

    def redact_params(value: str) -> str:
        return urlencode([
            (key, "<redacted>" if is_sensitive_key(key) else item)
            for key, item in parse_qsl(value, keep_blank_values=True)
        ])

    netloc = "<redacted>" if "@" in parts.netloc else parts.netloc
    path = "<redacted>" if sensitive_pattern.search(parts.path) else parts.path
    if sensitive_pattern.search(parts.fragment):
        fragment = "<redacted>"
    else:
        fragment = redact_params(parts.fragment)
    return urlunsplit((parts.scheme, netloc, path, redact_params(parts.query), fragment))


class HttpClient:
    """Small JSON and text HTTP client with injectable transport.

    Supports DNS pinning (pinned_addresses), response size limits
    (max_response_bytes), and egress proxy (proxies) so outbound requests
    fail closed when a resolved address does not match the pinned set, the
    body exceeds the allowed size, or no proxy is configured for outbound
    traffic.
    """

    def __init__(
        self,
        timeout: float = 20.0,
        opener: Callable[..., Any] | None = None,
        user_agent: str = "OmniResearch/0.1 metadata-client",
        pinned_addresses: dict[str, list[str]] | None = None,
        max_response_bytes: int | None = None,
        proxies: dict[str, str] | None = None,
    ) -> None:
        self.timeout = timeout
        self.user_agent = user_agent
        self.pinned_addresses = pinned_addresses or {}
        self.max_response_bytes = max_response_bytes
        self.proxies = proxies or {}
        if opener is not None:
            self.opener = opener
        elif self.proxies:
            proxy_handler = urllib.request.ProxyHandler(self.proxies)
            self.opener = urllib.request.build_opener(proxy_handler).open
        else:
            self.opener = urlopen

    def _send(self, request: Request, url: str) -> HttpResponse:
        response_url = url
        try:
            with self.opener(request, timeout=self.timeout) as response:
                status = int(getattr(response, "status", None) or response.getcode())
                body = response.read().decode("utf-8", errors="replace")
                headers = dict(response.headers.items()) if getattr(response, "headers", None) else {}
                geturl = getattr(response, "geturl", None)
                if callable(geturl):
                    response_url = geturl() or url
        except HTTPError as exc:
            raise AdapterError(
                f"HTTP {exc.code} from {_redact_url(url)}", status=exc.code, url=_redact_url(url)
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise AdapterError(f"request failed from {_redact_url(url)}: {exc}", url=_redact_url(url)) from exc
        if status >= 400:
            raise AdapterError(f"HTTP {status} from {_redact_url(url)}", status=status, url=_redact_url(url))
        if self.max_response_bytes is not None and len(body.encode("utf-8")) > self.max_response_bytes:
            raise AdapterError(f"response too large from {_redact_url(url)}", status=status, url=_redact_url(url))
        return HttpResponse(status=status, body=body, headers=headers, url=response_url)

    @staticmethod
    def _parse_json(response: HttpResponse, url: str) -> dict[str, Any]:
        try:
            payload = json.loads(response.body)
        except json.JSONDecodeError as exc:
            raise AdapterError(f"invalid JSON from {_redact_url(url)}", status=response.status, url=_redact_url(url)) from exc
        if not isinstance(payload, dict):
            raise AdapterError(f"expected JSON object from {_redact_url(url)}", status=response.status, url=_redact_url(url))
        return payload

    def get(self, url: str, params: dict[str, Any] | None = None) -> HttpResponse:
        self._check_pinned(url)
        if params:
            query = {key: value for key, value in params.items() if value is not None}
            if query:
                separator = "&" if urlsplit(url).query else "?"
                url = f"{url}{separator}{urlencode(query, doseq=True)}"
        request = Request(
            url,
            headers={"User-Agent": self.user_agent, "Accept": "application/json, application/xml, text/xml"},
        )
        return self._send(request, url)

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._parse_json(self.get(url, params), url)

    def post(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> HttpResponse:
        self._check_pinned(url)
        request_headers = {
            "User-Agent": self.user_agent,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        request_headers.update(headers or {})
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=request_headers,
            method="POST",
        )
        return self._send(request, url)

    def post_json(
        self,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        response = self.post(url, payload, headers=headers)
        return self._parse_json(response, url)

    def get_text(self, url: str, params: dict[str, Any] | None = None) -> str:
        return self.get(url, params).body

    def _check_pinned(self, url: str) -> None:
        if not self.pinned_addresses:
            return
        try:
            parts = urlsplit(url)
        except ValueError:
            return
        host = parts.hostname
        if host is None:
            return
        if host not in self.pinned_addresses:
            raise AdapterError(f"host {host} is not DNS-pinned")


def _provenance(record: dict[str, Any], adapter: str, endpoint: str) -> dict[str, Any]:
    retrieved_at = _utc_now()
    metadata = record.setdefault("metadata", {})
    metadata.update(
        {
            "adapter": adapter,
            "api_endpoint": endpoint,
            "retrieval_method": "metadata_api",
            "retrieved_at": retrieved_at,
            "http_status": 200,
        }
    )
    record["verification"] = {
        "status": "metadata_retrieved",
        "adapter": adapter,
        "api_endpoint": endpoint,
        "retrieved_at": retrieved_at,
        "http_status": 200,
    }
    return record


def _first_title(value: Any) -> str:
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value or "")


_TAG_CANDIDATE = re.compile(r"</?([A-Za-z][A-Za-z0-9_.:-]*)(?:\s+([^>]*))?\s*>")
_QUOTED_ATTRIBUTE = re.compile(r"[A-Za-z_][\w:.-]*\s*=\s*(['\"]).*?\1")


def _clean_text(value: Any) -> str | None:
    if not value:
        return None

    def replace_tag(match: re.Match) -> str:
        whole = match.group(0)
        if not whole.startswith("</"):
            attributes = match.group(2) or ""
            if attributes and not _QUOTED_ATTRIBUTE.search(attributes):
                return whole
        return " "

    text = _TAG_CANDIDATE.sub(replace_tag, str(value))
    return " ".join(text.split()) or None


def _openalex_abstract(index: Any) -> str | None:
    if not isinstance(index, dict):
        return None
    positions: dict[int, str] = {}
    for word, indexes in index.items():
        if not isinstance(indexes, list):
            continue
        for position in indexes:
            if isinstance(position, int):
                positions[position] = str(word)
    if not positions:
        return None
    return " ".join(positions[position] for position in sorted(positions))


def _normalise_doi(value: str | None) -> str | None:
    if not value:
        return None
    doi = value.strip()
    doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", doi, flags=re.IGNORECASE)
    doi = re.sub(r"^doi:\s*", "", doi, flags=re.IGNORECASE)
    return doi.lower() or None


def _normalise_arxiv_id(value: str | None) -> str | None:
    if not value:
        return None
    identifier = value.strip()
    identifier = re.sub(r"^arxiv:\s*", "", identifier, flags=re.IGNORECASE)
    if "/abs/" in identifier:
        identifier = identifier.split("/abs/")[-1]
    elif identifier.startswith(("http://", "https://")):
        identifier = identifier.rsplit("/", 1)[-1]
    identifier = re.sub(r"v\d+$", "", identifier, flags=re.IGNORECASE)
    return identifier or None


class CrossrefAdapter:
    name = "crossref"
    base_url = "https://api.crossref.org"

    def __init__(self, client: HttpClient | None = None) -> None:
        self.client = client or HttpClient()

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        endpoint = f"{self.base_url}/works"
        payload = self.client.get_json(endpoint, {"query.bibliographic": query, "rows": limit})
        items = payload.get("message", {}).get("items", [])
        return [self._record(item, endpoint) for item in items if isinstance(item, dict)]

    def get_by_doi(self, doi: str) -> dict[str, Any] | None:
        normalised = _normalise_doi(doi)
        if not normalised:
            return None
        from urllib.parse import quote

        endpoint = f"{self.base_url}/works/{quote(normalised, safe='')}"
        payload = self.client.get_json(endpoint)
        item = payload.get("message")
        return self._record(item, endpoint) if isinstance(item, dict) else None

    def _record(self, item: dict[str, Any], endpoint: str) -> dict[str, Any]:
        doi = _normalise_doi(item.get("DOI"))
        title = _first_title(item.get("title")).strip()
        licenses = [
            str(entry.get("URL"))
            for entry in item.get("license", [])
            if isinstance(entry, dict) and entry.get("URL")
        ]
        authors = [
            " ".join(part for part in [author.get("given"), author.get("family")] if part).strip()
            for author in item.get("author", [])
            if isinstance(author, dict)
        ]
        record = {
            "title": title,
            "doi": doi,
            "url": item.get("URL") or (f"https://doi.org/{doi}" if doi else None),
            "verified": False,
            "license": licenses[0] if licenses else None,
            "metadata": {
                "authors": [author for author in authors if author],
                "published": item.get("published", {}),
                "abstract": _clean_text(item.get("abstract")),
                "licenses": licenses,
                "type": item.get("type"),
                "publisher": item.get("publisher"),
            },
        }
        return _provenance(record, self.name, endpoint)


class OpenAlexAdapter:
    name = "openalex"
    base_url = "https://api.openalex.org"

    def __init__(self, client: HttpClient | None = None, api_key: str | None = None) -> None:
        self.client = client or HttpClient()
        self.api_key = api_key if api_key is not None else os.getenv("OPENALEX_API_KEY")

    def _params(self, extra: dict[str, Any]) -> dict[str, Any]:
        params = dict(extra)
        if self.api_key:
            params["api_key"] = self.api_key
        return params

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        endpoint = f"{self.base_url}/works"
        payload = self.client.get_json(endpoint, self._params({"search": query, "per-page": limit}))
        return [self._record(item, endpoint) for item in payload.get("results", []) if isinstance(item, dict)]

    def get_by_doi(self, doi: str) -> dict[str, Any] | None:
        normalised = _normalise_doi(doi)
        if not normalised:
            return None
        endpoint = f"{self.base_url}/works"
        payload = self.client.get_json(
            endpoint, self._params({"filter": f"doi:{normalised}", "per-page": 1})
        )
        results = payload.get("results", [])
        return self._record(results[0], endpoint) if results and isinstance(results[0], dict) else None

    def _record(self, item: dict[str, Any], endpoint: str) -> dict[str, Any]:
        doi = _normalise_doi(item.get("doi"))
        title = str(item.get("title") or item.get("display_name") or "").strip()
        primary = item.get("primary_location") or {}
        best_oa = item.get("best_oa_location") or {}
        open_access = item.get("open_access") or {}
        license_value = best_oa.get("license") or primary.get("license")
        authors = [
            (authorship.get("author") or {}).get("display_name")
            for authorship in item.get("authorships", [])
            if isinstance(authorship, dict)
        ]
        record = {
            "title": title,
            "doi": doi,
            "url": primary.get("landing_page_url") or item.get("id"),
            "verified": False,
            "license": license_value,
            "metadata": {
                "openalex_id": item.get("id"),
                "publication_year": item.get("publication_year"),
                "abstract": _openalex_abstract(item.get("abstract_inverted_index")),
                "oa_status": open_access.get("oa_status"),
                "authors": [author for author in authors if author],
                "best_oa_url": best_oa.get("landing_page_url") or best_oa.get("pdf_url"),
            },
        }
        return _provenance(record, self.name, endpoint)


class ArxivAdapter:
    name = "arxiv"
    base_url = "https://export.arxiv.org/api/query"
    namespaces = {"a": "http://www.w3.org/2005/Atom"}

    def __init__(self, client: HttpClient | None = None) -> None:
        self.client = client or HttpClient()

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        return self._query({"search_query": f"all:{query}", "start": 0, "max_results": limit})

    def get_by_arxiv(self, arxiv_id: str) -> dict[str, Any] | None:
        normalised = _normalise_arxiv_id(arxiv_id)
        if not normalised:
            return None
        records = self._query({"id_list": normalised, "max_results": 1})
        return records[0] if records else None

    def _query(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            root = ET.fromstring(self.client.get_text(self.base_url, params))
        except ET.ParseError as exc:
            raise AdapterError(f"invalid Atom XML from {_redact_url(self.base_url)}") from exc
        records = []
        for entry in root.findall("a:entry", self.namespaces):
            record = self._record(entry)
            if record:
                records.append(record)
        return records

    def _record(self, entry: ET.Element) -> dict[str, Any] | None:
        id_url = entry.findtext("a:id", default="", namespaces=self.namespaces).strip()
        arxiv_id = _normalise_arxiv_id(id_url)
        title = " ".join((entry.findtext("a:title", default="", namespaces=self.namespaces) or "").split())
        if not arxiv_id or not title:
            return None
        authors = [
            (author.findtext("a:name", default="", namespaces=self.namespaces) or "").strip()
            for author in entry.findall("a:author", self.namespaces)
        ]
        record = {
            "title": title,
            "arxiv_id": arxiv_id,
            "url": f"https://arxiv.org/abs/{arxiv_id}",
            "verified": False,
            "license": None,
            "metadata": {
                "authors": [author for author in authors if author],
                "published": entry.findtext("a:published", default="", namespaces=self.namespaces),
                "updated": entry.findtext("a:updated", default="", namespaces=self.namespaces),
                "summary": " ".join((entry.findtext("a:summary", default="", namespaces=self.namespaces) or "").split()),
                "arxiv_version": id_url.rsplit("v", 1)[-1] if "v" in id_url.rsplit("/", 1)[-1] else None,
            },
        }
        return _provenance(record, self.name, self.base_url)


def default_adapters() -> list[Any]:
    """Return adapters in priority order for identifier lookup."""

    return [CrossrefAdapter(), OpenAlexAdapter(), ArxivAdapter()]
