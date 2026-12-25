"""Streamable HTTP client for remote MCP plugin metadata."""

from __future__ import annotations

import copy
import json
import math
import re
import threading
from typing import Any, Callable, Iterable

from .adapters import HttpClient, HttpResponse
from .plugins import _validate_tool_result
from .remote_plugins import (
    RemoteCatalogError,
    RemotePluginMetadata,
    _default_http_client,
    _default_resolver,
    _normalize_allowed_hosts,
    _validate_resolution,
    _validate_url,
)


HTTP_PROTOCOL_VERSION = "2025-06-18"
_TOOL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_UNSUPPORTED_METHODS = frozenset(
    {
        "sampling/createMessage",
        "roots/list",
        "roots/listChanged",
        "completion/complete",
    }
)


class RemoteMcpError(RuntimeError):
    """Raised when a remote MCP exchange cannot be completed safely."""


def _parse_sse(body: str) -> list[Any]:
    messages: list[Any] = []
    data_lines: list[str] = []

    def flush() -> None:
        nonlocal data_lines
        if not data_lines:
            return
        raw = "\n".join(data_lines)
        data_lines = []
        try:
            messages.append(json.loads(raw))
        except json.JSONDecodeError as exc:
            raise RemoteMcpError("remote MCP returned invalid SSE JSON") from exc

    for line in re.split(r"\r\n|\r|\n", body):
        if not line:
            flush()
            continue
        if line.startswith(":"):
            continue
        field, separator, value = line.partition(":")
        if not separator:
            field = line
            value = ""
        if value.startswith(" "):
            value = value[1:]
        if field == "data":
            data_lines.append(value)
    flush()
    return messages


def _content_type(headers: dict[str, str]) -> str:
    for key, value in headers.items():
        if key.lower() == "content-type":
            return value.split(";", 1)[0].strip().lower()
    return ""


class RemoteMcpClient:
    """Small JSON-RPC client for one remote MCP endpoint."""

    def __init__(
        self,
        plugin: RemotePluginMetadata,
        allowed_hosts: set[str] | frozenset[str],
        http_client: HttpClient | None = None,
        resolver: Callable[[str, int], Iterable[str]] | None = None,
        timeout: float | None = None,
        pinned_addresses: dict[str, list[str]] | None = None,
        max_response_bytes: int | None = None,
        proxies: dict[str, str] | None = None,
    ) -> None:
        if not plugin.enabled:
            raise RemoteMcpError("remote plugin is disabled")
        selected_timeout = plugin.timeout_seconds if timeout is None else timeout
        if (
            isinstance(selected_timeout, bool)
            or not isinstance(selected_timeout, (int, float))
            or not math.isfinite(float(selected_timeout))
            or selected_timeout <= 0
            or selected_timeout > 60
        ):
            raise RemoteMcpError("timeout must be greater than 0 and at most 60")
        try:
            self.allowed_hosts = _normalize_allowed_hosts(allowed_hosts)
            self.url = _validate_url(plugin.url, self.allowed_hosts, "plugin URL")
        except RemoteCatalogError as exc:
            raise RemoteMcpError(str(exc)) from exc
        if http_client is not None:
            self.http = http_client
        else:
            base = _default_http_client(float(selected_timeout))
            self.http = HttpClient(
                timeout=base.timeout,
                opener=base.opener,
                user_agent=base.user_agent,
                pinned_addresses=pinned_addresses,
                max_response_bytes=max_response_bytes,
                proxies=proxies,
            )
        self.resolver = resolver or _default_resolver
        self.next_id = 0
        self._lock = threading.RLock()
        self.initialized = False
        self.closed = False
        self._initialize_result: Any = None

    @staticmethod
    def _headers() -> dict[str, str]:
        return {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": HTTP_PROTOCOL_VERSION,
        }

    def _post(self, message: dict[str, Any], *, expect_response: bool) -> HttpResponse | None:
        if self.closed:
            raise RemoteMcpError("remote MCP client is closed")
        try:
            _validate_resolution(self.url, self.resolver, "plugin URL")
        except RemoteCatalogError as exc:
            raise RemoteMcpError(str(exc)) from exc
        try:
            response = self.http.post(self.url, message, headers=self._headers())
        except Exception as exc:
            raise RemoteMcpError("remote MCP request failed") from exc
        if not isinstance(response, HttpResponse):
            raise RemoteMcpError("remote MCP returned an invalid response")
        if isinstance(response.status, bool) or not isinstance(response.status, int):
            raise RemoteMcpError("remote MCP returned an invalid response")
        if response.url is not None and response.url != self.url:
            raise RemoteMcpError("remote MCP redirect is not allowed")
        if 300 <= response.status < 400:
            raise RemoteMcpError("remote MCP redirect is not allowed")
        if not isinstance(response.body, str) or not isinstance(response.headers, dict):
            raise RemoteMcpError("remote MCP returned an invalid response")
        if expect_response:
            if response.status != 200:
                raise RemoteMcpError("remote MCP request failed")
            return response
        if response.status != 202 or response.body:
            raise RemoteMcpError("remote MCP notification was not accepted")
        return None

    def _decode_response(self, response: HttpResponse, request_id: int) -> Any:
        content_type = _content_type(response.headers)
        if content_type == "application/json":
            try:
                messages = [json.loads(response.body)]
            except json.JSONDecodeError as exc:
                raise RemoteMcpError("remote MCP returned invalid JSON") from exc
        elif content_type == "text/event-stream":
            messages = _parse_sse(response.body)
        else:
            raise RemoteMcpError("remote MCP returned an unsupported content type")
        for message in messages:
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                raise RemoteMcpError("remote MCP returned an invalid JSON-RPC message")
            if "method" in message:
                method = message["method"]
                if not isinstance(method, str):
                    raise RemoteMcpError("remote MCP returned an invalid method")
                if method in _UNSUPPORTED_METHODS:
                    raise RemoteMcpError("remote MCP server requested an unsupported method")
                continue
            message_id = message.get("id")
            if (
                isinstance(message_id, bool)
                or not isinstance(message_id, int)
                or message_id != request_id
            ):
                raise RemoteMcpError("remote MCP response id did not match")
            if "error" in message:
                error = message["error"]
                if not isinstance(error, dict):
                    raise RemoteMcpError("remote MCP returned an invalid JSON-RPC error")
                code = error.get("code")
                if isinstance(code, bool) or not isinstance(code, int):
                    raise RemoteMcpError("remote MCP returned an invalid JSON-RPC error code")
                raise RemoteMcpError(f"remote MCP returned JSON-RPC error {code}")
            if "result" not in message:
                raise RemoteMcpError("remote MCP returned an invalid response")
            return message["result"]
        raise RemoteMcpError("remote MCP response id did not match")

    def _request(self, method: str, params: dict[str, Any]) -> Any:
        self.next_id += 1
        request_id = self.next_id
        message = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        response = self._post(message, expect_response=True)
        assert response is not None
        return self._decode_response(response, request_id)

    def initialize(self) -> Any:
        with self._lock:
            return self._initialize_impl()

    def _initialize_impl(self) -> Any:
        if self.closed:
            raise RemoteMcpError("remote MCP client is closed")
        if self.initialized:
            return copy.deepcopy(self._initialize_result)
        self.next_id += 1
        request_id = self.next_id
        message = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "initialize",
            "params": {
                "protocolVersion": HTTP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "omniresearch-remote-client", "version": "0.1.0"},
            },
        }
        response = self._post(message, expect_response=True)
        assert response is not None
        result = self._decode_response(response, request_id)
        if not isinstance(result, dict) or result.get("protocolVersion") != HTTP_PROTOCOL_VERSION:
            raise RemoteMcpError("remote MCP returned an invalid initialize result")
        if not isinstance(result.get("capabilities"), dict):
            raise RemoteMcpError("remote MCP returned an invalid initialize result")
        if not isinstance(result.get("serverInfo"), dict):
            raise RemoteMcpError("remote MCP returned an invalid initialize result")
        self._post(
            {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
            expect_response=False,
        )
        self._initialize_result = result
        self.initialized = True
        return copy.deepcopy(result)

    def request(self, method: str, params: dict[str, Any] | None = None) -> Any:
        with self._lock:
            if self.closed:
                raise RemoteMcpError("remote MCP client is closed")
            if not self.initialized:
                raise RemoteMcpError("remote MCP client is not initialized")
            if not isinstance(method, str) or not method or (not isinstance(params, dict) and params is not None):
                raise RemoteMcpError("remote MCP request is invalid")
            return self._request(method, params or {})

    def list_tools(self) -> list[dict[str, Any]]:
        if not self.initialized:
            self.initialize()
        result = self.request("tools/list", {})
        if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
            raise RemoteMcpError("remote MCP returned an invalid tool list")
        tools = result["tools"]
        for tool in tools:
            if (
                not isinstance(tool, dict)
                or not isinstance(tool.get("name"), str)
                or not _TOOL_PATTERN.fullmatch(tool["name"])
                or not isinstance(tool.get("inputSchema"), dict)
            ):
                raise RemoteMcpError("remote MCP returned an invalid tool definition")
        names = [tool["name"] for tool in tools]
        if len(names) != len(set(names)):
            raise RemoteMcpError("remote MCP returned duplicate tool names")
        return copy.deepcopy(tools)

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if not self.initialized:
            self.initialize()
        if not isinstance(name, str) or not _TOOL_PATTERN.fullmatch(name) or not isinstance(arguments, dict):
            raise RemoteMcpError("remote MCP tool call is invalid")
        result = self.request("tools/call", {"name": name, "arguments": arguments})
        try:
            _validate_tool_result(result)
        except Exception as exc:
            raise RemoteMcpError("remote MCP returned an invalid tool result") from exc
        return copy.deepcopy(result)

    def close(self) -> None:
        with self._lock:
            self.closed = True
            self.initialized = False
