"""Fulltext retrieval with local-path jails and SSRF protection."""

from __future__ import annotations

from html.parser import HTMLParser
from io import BytesIO
import ipaddress
import os
from pathlib import Path
import socket
import tempfile
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .adapters import AdapterError, _redact_url


class _HTMLTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.ignored = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style"}:
            self.ignored += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style"} and self.ignored:
            self.ignored -= 1

    def handle_data(self, data: str) -> None:
        if not self.ignored and data.strip():
            self.parts.append(data.strip())


class _ValidatingRedirectHandler(HTTPRedirectHandler):
    def __init__(self, validator: Callable[[str], None]) -> None:
        super().__init__()
        self.validator = validator

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.validator(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _validate_target(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise AdapterError(f"unsupported URL target from {_redact_url(url)}")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
        infos = socket.getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, ValueError) as exc:
        raise AdapterError(f"invalid URL target from {_redact_url(url)}") from exc
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if not address.is_global:
            raise AdapterError(f"URL target is not allowed from {_redact_url(url)}")


def _html_to_text(value: str) -> str:
    parser = _HTMLTextParser()
    parser.feed(value)
    parser.close()
    return "\n".join(parser.parts)


def _pdf_to_text(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    try:
        if reader.is_encrypted:
            reader.decrypt("")
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:
        message = "encrypted PDF cannot be read" if reader.is_encrypted else "PDF text extraction failed"
        raise ValueError(message) from exc
    if not text.strip():
        raise ValueError("no text extracted from PDF")
    return text


def _decode_content(data: bytes, content_type: str, source: str) -> str:
    path = urlsplit(source).path.lower()
    media_type = content_type.lower()
    if data.startswith(b"%PDF") or "pdf" in media_type or path.endswith(".pdf"):
        text = _pdf_to_text(data)
    else:
        text = data.decode("utf-8", errors="replace")
        looks_html = (
            "html" in media_type
            or path.endswith((".html", ".htm"))
            or text.lstrip().lower().startswith("<!doctype html")
            or "<html" in text[:500].lower()
        )
        if looks_html:
            text = _html_to_text(text)
    if not text.strip():
        raise ValueError("no text extracted")
    return text


def _resolve_local_path(source: str | Path, input_root: str | Path | None) -> Path:
    root = Path(input_root or Path.cwd()).resolve()
    candidate = Path(source)
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("local path must stay within the configured input root")
    if not candidate.is_file():
        raise FileNotFoundError(candidate)
    return candidate


def fetch_fulltext(
    source: str | Path,
    *,
    max_bytes: int = 20_000_000,
    max_chars: int = 200_000,
    timeout: float = 30.0,
    opener: Callable[..., Any] | None = None,
    input_root: str | Path | None = None,
    target_validator: Callable[[str], None] | None = None,
) -> str:
    """Read a jailed local file or download an allowed HTTP fulltext resource."""

    if max_bytes < 1 or max_chars < 1:
        raise ValueError("max_bytes and max_chars must be positive")
    source_text = str(source)
    is_url = source_text.startswith(("http://", "https://"))
    if is_url:
        validator = target_validator or _validate_target
        validator(source_text)
        request = Request(
            source_text,
            headers={
                "User-Agent": "OmniResearch/0.1 fulltext-client",
                "Accept": "text/html, application/pdf, text/plain, */*",
            },
        )
        try:
            if opener is not None:
                response_context = opener(request, timeout=timeout)
            else:
                response_context = build_opener(_ValidatingRedirectHandler(validator)).open(request, timeout=timeout)
            with response_context as response:
                status = int(getattr(response, "status", None) or response.getcode())
                headers = {
                    key.lower(): value
                    for key, value in (dict(response.headers.items()) if getattr(response, "headers", None) else {}).items()
                }
                if status >= 400:
                    raise AdapterError(
                        f"HTTP {status} from {_redact_url(source_text)}",
                        status=status,
                        url=_redact_url(source_text),
                    )
                data = response.read(max_bytes + 1)
        except HTTPError as exc:
            raise AdapterError(
                f"HTTP {exc.code} from {_redact_url(source_text)}",
                status=exc.code,
                url=_redact_url(source_text),
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise AdapterError(
                f"request failed from {_redact_url(source_text)}: {exc}",
                url=_redact_url(source_text),
            ) from exc
        if len(data) > max_bytes:
            raise AdapterError(f"response exceeds {max_bytes} bytes from {_redact_url(source_text)}")
        content_type = headers.get("content-type", "")
    else:
        path = _resolve_local_path(source, input_root)
        with path.open("rb") as handle:
            data = handle.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError(f"file exceeds {max_bytes} bytes")
        content_type = ""

    text = _decode_content(data, content_type, source_text)
    if len(text) > max_chars:
        return text[:max_chars] + "\n[truncated]"
    return text


def fetch_fulltext_tool(source: str) -> str:
    """MCP boundary with root and numeric bounds fixed by the server."""

    default_root = Path(tempfile.gettempdir()) / "omniresearch-input"
    input_root = os.getenv("OMNIRESEARCH_INPUT_DIR", str(default_root))
    return fetch_fulltext(source, input_root=input_root)
