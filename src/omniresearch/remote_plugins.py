"""Validated metadata catalog for remote MCP plugins."""

from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import json
import math
import re
import socket
from typing import Any, Callable, Iterable
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

from .adapters import HttpClient


_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_TOOL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_HOST_PATTERN = re.compile(r"^[a-z0-9.-]+$")
_ALLOWED_ENTRY_KEYS = {"name", "url", "description", "version", "tools", "timeout_seconds", "enabled"}


class RemoteCatalogError(ValueError):
    """Raised when a remote catalog or its URL policy is invalid."""


@dataclass(frozen=True)
class RemotePluginMetadata:
    name: str
    url: str
    description: str = ""
    version: str = ""
    tools: tuple[str, ...] | None = None
    timeout_seconds: float = 10.0
    enabled: bool = True


def _text(value: Any, label: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value) or "\x00" in value:
        raise RemoteCatalogError(f"{label} must be a string without null bytes")
    return value


def _normalize_host(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
        raise RemoteCatalogError(f"{label} has an invalid host")
    host = value.lower()
    if host.endswith(".") or any(ord(char) < 32 or ord(char) == 127 for char in host):
        raise RemoteCatalogError(f"{label} has an invalid host")
    if not host:
        raise RemoteCatalogError(f"{label} has an invalid host")

    # Literal IPv6 dikembalikan urlsplit tanpa kurung siku (contoh 2001:db8::1).
    if ":" in host:
        try:
            address = ipaddress.IPv6Address(host)
        except ValueError as exc:
            raise RemoteCatalogError(f"{label} has an invalid host") from exc
        if not address.is_global:
            raise RemoteCatalogError(f"{label} has a non-public IPv6 address")
        return value

    if any(char in host for char in "/:@?#"):
        raise RemoteCatalogError(f"{label} has an invalid host")

    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if not _HOST_PATTERN.fullmatch(host) or host.startswith(".") or ".." in host:
            raise RemoteCatalogError(f"{label} has an invalid host") from None
        if host == "localhost" or host.endswith(".localhost"):
            raise RemoteCatalogError(f"{label} has an invalid host")
    else:
        if not address.is_global:
            raise RemoteCatalogError(f"{label} has a non-public host")
    return host


def _normalize_allowed_hosts(allowed_hosts: Any) -> frozenset[str]:
    if isinstance(allowed_hosts, str) or not allowed_hosts:
        raise RemoteCatalogError("allowed_hosts must not be empty")
    try:
        hosts = frozenset(_normalize_host(host, "allowed_hosts[]") for host in allowed_hosts)
    except TypeError as exc:
        raise RemoteCatalogError("allowed_hosts must be an iterable of hosts") from exc
    if not hosts:
        raise RemoteCatalogError("allowed_hosts must not be empty")
    return hosts


def _validate_url(url: Any, allowed_hosts: frozenset[str], label: str) -> str:
    if not isinstance(url, str) or not url or "\x00" in url:
        raise RemoteCatalogError(f"{label} must be a non-empty string")
    if any(ord(char) < 32 or ord(char) == 127 for char in url):
        raise RemoteCatalogError(f"{label} contains control characters")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise RemoteCatalogError(f"{label} is invalid") from exc
    if parts.scheme.lower() != "https":
        raise RemoteCatalogError(f"{label} must use HTTPS")
    if not parts.hostname or parts.username is not None or parts.password is not None:
        raise RemoteCatalogError(f"{label} must not contain credentials")
    if parts.query or parts.fragment or "?" in url or "#" in url:
        raise RemoteCatalogError(f"{label} must not contain query or fragment")
    if port not in (None, 443):
        raise RemoteCatalogError(f"{label} must use port 443")
    host = _normalize_host(parts.hostname, label)
    if host not in allowed_hosts:
        raise RemoteCatalogError(f"{label} host is not allowlisted")
    return url


def _default_resolver(host: str, port: int) -> list[str]:
    return [item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]


def _validate_resolution(
    url: str,
    resolver: Callable[[str, int], Iterable[str]],
    label: str,
) -> None:
    parts = urlsplit(url)
    host = parts.hostname
    if host is None:
        raise RemoteCatalogError(f"{label} has an invalid host")
    try:
        addresses = list(resolver(host, parts.port or 443))
    except Exception as exc:
        raise RemoteCatalogError(f"{label} host could not be resolved") from exc
    if not addresses:
        raise RemoteCatalogError(f"{label} host could not be resolved")
    for address in addresses:
        try:
            parsed = ipaddress.ip_address(address)
        except (TypeError, ValueError) as exc:
            raise RemoteCatalogError(f"{label} resolver returned an invalid address") from exc
        if not parsed.is_global:
            raise RemoteCatalogError(f"{label} resolves to a non-public address")


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _default_http_client(timeout: float) -> HttpClient:
    opener = build_opener(_NoRedirectHandler())
    return HttpClient(timeout=timeout, opener=opener.open)


def _parse_catalog(
    payload: Any,
    allowed_hosts: frozenset[str],
    resolver: Callable[[str, int], Iterable[str]],
) -> list[RemotePluginMetadata]:
    if not isinstance(payload, dict) or set(payload) != {"plugins"} or not isinstance(payload["plugins"], list):
        raise RemoteCatalogError("remote catalog schema is invalid")
    entries: list[RemotePluginMetadata] = []
    seen: set[str] = set()
    for index, raw in enumerate(payload["plugins"]):
        label = f"plugins[{index}]"
        if not isinstance(raw, dict):
            raise RemoteCatalogError(f"{label} must be an object")
        if set(raw) - _ALLOWED_ENTRY_KEYS:
            raise RemoteCatalogError(f"{label} contains unsupported keys")
        if "name" not in raw or "url" not in raw:
            raise RemoteCatalogError(f"{label} requires name and url")
        name = _text(raw["name"], f"{label}.name")
        if not _NAME_PATTERN.fullmatch(name) or "__" in name:
            raise RemoteCatalogError(f"{label}.name has an invalid format")
        if name in seen:
            raise RemoteCatalogError(f"{label}.name must be unique")
        seen.add(name)
        url = _validate_url(raw["url"], allowed_hosts, f"{label}.url")
        _validate_resolution(url, resolver, f"{label}.url")
        description = _text(raw.get("description", ""), f"{label}.description", allow_empty=True)
        version = _text(raw.get("version", ""), f"{label}.version", allow_empty=True)
        raw_tools = raw.get("tools")
        tools: tuple[str, ...] | None = None
        if raw_tools is not None:
            if not isinstance(raw_tools, list):
                raise RemoteCatalogError(f"{label}.tools must be a list")
            tools = tuple(_text(tool, f"{label}.tools[]") for tool in raw_tools)
            if any(not _TOOL_PATTERN.fullmatch(tool) for tool in tools):
                raise RemoteCatalogError(f"{label}.tools contains an invalid tool name")
            if len(tools) != len(set(tools)):
                raise RemoteCatalogError(f"{label}.tools must be unique")
        timeout = raw.get("timeout_seconds", 10.0)
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(float(timeout))
            or timeout <= 0
            or timeout > 60
        ):
            raise RemoteCatalogError(f"{label}.timeout_seconds must be greater than 0 and at most 60")
        enabled = raw.get("enabled", True)
        if not isinstance(enabled, bool):
            raise RemoteCatalogError(f"{label}.enabled must be a boolean")
        entries.append(
            RemotePluginMetadata(
                name=name,
                url=url,
                description=description,
                version=version,
                tools=tools,
                timeout_seconds=float(timeout),
                enabled=enabled,
            )
        )
    return entries


class RemotePluginCatalog:
    """Fetch and validate a remote plugin metadata catalog."""

    def __init__(
        self,
        catalog_url: str,
        allowed_hosts: set[str] | frozenset[str],
        http_client: HttpClient | None = None,
        timeout: float = 10.0,
        resolver: Callable[[str, int], Iterable[str]] | None = None,
    ) -> None:
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(float(timeout))
            or timeout <= 0
            or timeout > 60
        ):
            raise RemoteCatalogError("timeout must be greater than 0 and at most 60")
        self.allowed_hosts = _normalize_allowed_hosts(allowed_hosts)
        self.catalog_url = _validate_url(catalog_url, self.allowed_hosts, "catalog URL")
        self.http = http_client or _default_http_client(float(timeout))
        self.resolver = resolver or _default_resolver

    def fetch(self) -> list[RemotePluginMetadata]:
        _validate_resolution(self.catalog_url, self.resolver, "catalog URL")
        try:
            response = self.http.get(self.catalog_url)
        except Exception as exc:
            raise RemoteCatalogError("remote catalog request failed") from exc
        if not isinstance(response.status, int) or isinstance(response.status, bool):
            raise RemoteCatalogError("remote catalog returned an invalid response")
        if response.url is not None and response.url != self.catalog_url:
            raise RemoteCatalogError("remote catalog redirect is not allowed")
        if 300 <= response.status < 400:
            raise RemoteCatalogError("remote catalog redirect is not allowed")
        if response.status != 200:
            raise RemoteCatalogError("remote catalog request failed")
        if not isinstance(response.body, str):
            raise RemoteCatalogError("remote catalog returned an invalid response")
        try:
            payload = json.loads(response.body)
        except json.JSONDecodeError as exc:
            raise RemoteCatalogError("remote catalog returned invalid JSON") from exc
        return _parse_catalog(payload, self.allowed_hosts, self.resolver)
