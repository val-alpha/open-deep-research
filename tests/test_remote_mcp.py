import json

import pytest

from omniresearch.adapters import HttpClient, HttpResponse
from omniresearch.remote_mcp import HTTP_PROTOCOL_VERSION, RemoteMcpClient, RemoteMcpError
from omniresearch.remote_plugins import RemotePluginMetadata


PLUGIN_URL = "https://plugins.example/mcp"


class FakeHttpClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, url, payload, headers=None):
        self.calls.append({"url": url, "payload": payload, "headers": headers or {}})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def json_response(payload, status=200, content_type="application/json"):
    return HttpResponse(status=status, body=json.dumps(payload), headers={"Content-Type": content_type})


def result_response(request_id, result, content_type="application/json", body=None):
    if body is not None:
        return HttpResponse(status=200, body=body, headers={"Content-Type": content_type})
    return json_response({"jsonrpc": "2.0", "id": request_id, "result": result}, content_type=content_type)


def notification_response():
    return HttpResponse(status=202, body="", headers={})


def resolve_public(host, port):
    return ["93.184.216.34"]


def make_client(responses, resolver=resolve_public, pinned_addresses=None, max_response_bytes=None):
    http = FakeHttpClient(responses)
    plugin = RemotePluginMetadata(name="alpha", url=PLUGIN_URL)
    client = RemoteMcpClient(
        plugin,
        {"plugins.example"},
        http_client=http,
        resolver=resolver,
        pinned_addresses=pinned_addresses,
        max_response_bytes=max_response_bytes,
    )
    return client, http


def initialize_result(request_id=1):
    return {
        "protocolVersion": HTTP_PROTOCOL_VERSION,
        "capabilities": {"tools": {}},
        "serverInfo": {"name": "fake", "version": "1.0.0"},
    }


def tool_definition():
    return {"name": "echo", "description": "Echo", "inputSchema": {"type": "object"}}


def test_remote_mcp_json_flow_and_headers():
    client, http = make_client(
        [
            result_response(1, initialize_result()),
            notification_response(),
            result_response(2, {"tools": [tool_definition()]}),
            result_response(3, {"content": [{"type": "text", "text": "hello"}], "isError": False}),
        ]
    )
    tools = client.list_tools()
    assert [tool["name"] for tool in tools] == ["echo"]
    result = client.call_tool("echo", {"value": "hello"})
    assert result["isError"] is False
    assert len(http.calls) == 4
    assert http.calls[0]["payload"]["method"] == "initialize"
    assert http.calls[0]["payload"]["params"]["protocolVersion"] == HTTP_PROTOCOL_VERSION
    assert http.calls[1]["payload"]["method"] == "notifications/initialized"
    assert http.calls[2]["payload"]["method"] == "tools/list"
    assert http.calls[3]["payload"]["method"] == "tools/call"
    for call in http.calls:
        assert call["headers"]["Accept"] == "application/json, text/event-stream"
        assert call["headers"]["MCP-Protocol-Version"] == HTTP_PROTOCOL_VERSION


def test_remote_mcp_accepts_sse_notifications_and_final_response():
    sse_body = (
        ": comment\n"
        "event: message\n"
        "data: {\"jsonrpc\":\"2.0\",\"method\":\"notifications/message\",\"params\":{}}\n\n"
        "data: {\"jsonrpc\":\"2.0\",\"id\":2,\"result\":{\"tools\":[{\"name\":\"echo\",\"inputSchema\":{\"type\":\"object\"}}]}}\n\n"
    )
    client, _ = make_client(
        [
            result_response(1, initialize_result()),
            notification_response(),
            result_response(2, None, content_type="text/event-stream", body=sse_body),
        ]
    )
    assert [tool["name"] for tool in client.list_tools()] == ["echo"]


def test_remote_mcp_rejects_mismatched_response_id():
    client, _ = make_client([result_response(99, initialize_result())])
    with pytest.raises(RemoteMcpError, match="id did not match"):
        client.initialize()


def test_remote_mcp_rejects_json_rpc_error():
    client, _ = make_client(
        [HttpResponse(status=200, body=json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": -32601}}), headers={"Content-Type": "application/json"})]
    )
    with pytest.raises(RemoteMcpError, match="JSON-RPC error -32601"):
        client.initialize()


def test_remote_mcp_rejects_redirect_and_invalid_json():
    redirect_client, _ = make_client([HttpResponse(status=302, body="", headers={})])
    with pytest.raises(RemoteMcpError, match="redirect"):
        redirect_client.initialize()
    invalid_client, _ = make_client([HttpResponse(status=200, body="not-json", headers={"Content-Type": "application/json"})])
    with pytest.raises(RemoteMcpError, match="invalid JSON"):
        invalid_client.initialize()


def test_remote_mcp_rejects_unaccepted_notification():
    client, _ = make_client(
        [result_response(1, initialize_result()), HttpResponse(status=200, body="", headers={})]
    )
    with pytest.raises(RemoteMcpError, match="notification"):
        client.initialize()


def test_remote_mcp_requires_initialization_and_close_is_terminal():
    client, _ = make_client([])
    with pytest.raises(RemoteMcpError, match="not initialized"):
        client.request("tools/list")
    client.close()
    with pytest.raises(RemoteMcpError, match="closed"):
        client.initialize()


def test_remote_mcp_rejects_private_dns_before_post():
    client, http = make_client([], resolver=lambda host, port: ["10.0.0.8"])
    with pytest.raises(RemoteMcpError, match="non-public"):
        client.initialize()
    assert http.calls == []


def test_remote_mcp_rejects_invalid_tool_result():
    client, _ = make_client(
        [
            result_response(1, initialize_result()),
            notification_response(),
            result_response(2, "not-an-mcp-result"),
        ]
    )
    client.initialize()
    with pytest.raises(RemoteMcpError, match="invalid tool result"):
        client.call_tool("echo", {})


def test_remote_mcp_rejects_invalid_initialize_result():
    client, _ = make_client([result_response(1, {"protocolVersion": "2024-11-05"})])
    with pytest.raises(RemoteMcpError, match="invalid initialize result"):
        client.initialize()


def test_remote_mcp_rejects_duplicate_tool_names():
    client, _ = make_client(
        [
            result_response(1, initialize_result()),
            notification_response(),
            result_response(2, {"tools": [tool_definition(), tool_definition()]}),
        ]
    )
    client.initialize()
    with pytest.raises(RemoteMcpError, match="duplicate tool names"):
        client.list_tools()


def test_remote_mcp_rejects_unsafe_plugin_url():
    plugin = RemotePluginMetadata(name="alpha", url="http://plugins.example/mcp")
    with pytest.raises(RemoteMcpError, match="HTTPS"):
        RemoteMcpClient(
            plugin,
            {"plugins.example"},
            http_client=FakeHttpClient([]),
            resolver=resolve_public,
        )


def test_http_client_post_returns_status_body_and_headers():
    class FakeResponse:
        status = 200
        headers = {"Content-Type": "application/json"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"ok": true}'

    def opener(request, timeout):
        assert request.method == "POST"
        assert timeout == 10
        return FakeResponse()

    response = HttpClient(timeout=10, opener=opener).post("https://plugins.example/mcp", {"jsonrpc": "2.0"})
    assert response.status == 200
    assert response.body == '{"ok": true}'
    assert response.headers["Content-Type"] == "application/json"
    assert response.url == "https://plugins.example/mcp"


def test_http_client_post_tracks_final_url_on_redirect():
    class FakeResponse:
        status = 302
        headers = {"Content-Type": "application/json"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"{}"

        def geturl(self):
            return "https://plugins.example/redirected"

    def opener(request, timeout):
        assert request.method == "POST"
        return FakeResponse()

    response = HttpClient(timeout=10, opener=opener).post("https://plugins.example/mcp", {"jsonrpc": "2.0"})
    assert response.status == 302
    assert response.url == "https://plugins.example/redirected"


def test_remote_mcp_rejects_boolean_response_id():
    client, _ = make_client(
        [HttpResponse(status=200, body=json.dumps({"jsonrpc": "2.0", "id": True, "result": {}}), headers={"Content-Type": "application/json"})]
    )
    with pytest.raises(RemoteMcpError, match="id did not match"):
        client.initialize()


def test_remote_mcp_rejects_string_response_id():
    client, _ = make_client(
        [HttpResponse(status=200, body=json.dumps({"jsonrpc": "2.0", "id": "1", "result": {}}), headers={"Content-Type": "application/json"})]
    )
    with pytest.raises(RemoteMcpError, match="id did not match"):
        client.initialize()


def test_remote_mcp_rejects_invalid_error_code():
    client, _ = make_client(
        [HttpResponse(status=200, body=json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": "not-an-int"}}), headers={"Content-Type": "application/json"})]
    )
    with pytest.raises(RemoteMcpError, match="error code"):
        client.initialize()


def test_remote_mcp_rejects_unsupported_server_method():
    sse_body = (
        ": comment\n"
        "event: message\n"
        'data: {"jsonrpc":"2.0","method":"sampling/createMessage","params":{}}\n\n'
    )
    client, _ = make_client(
        [
            result_response(1, initialize_result()),
            notification_response(),
            result_response(2, None, content_type="text/event-stream", body=sse_body),
        ]
    )
    with pytest.raises(RemoteMcpError, match="unsupported method"):
        client.list_tools()


def test_remote_mcp_sse_multiple_data_lines_and_blank_lines():
    sse_body = (
        ": comment\n"
        "data: {\"jsonrpc\":\"2.0\",\"id\":2,\n"
        "data: \"result\":{\"tools\":[{\"name\":\"echo\",\"inputSchema\":{\"type\":\"object\"}}]}}\n"
        "\n"
    )
    client, _ = make_client(
        [
            result_response(1, initialize_result()),
            notification_response(),
            result_response(2, None, content_type="text/event-stream", body=sse_body),
        ]
    )
    assert [tool["name"] for tool in client.list_tools()] == ["echo"]


def test_remote_mcp_rejects_initialize_missing_capabilities():
    client, _ = make_client(
        [result_response(1, {"protocolVersion": HTTP_PROTOCOL_VERSION, "serverInfo": {"name": "fake"}})]
    )
    with pytest.raises(RemoteMcpError, match="invalid initialize result"):
        client.initialize()


def test_remote_mcp_rejects_initialize_missing_server_info():
    client, _ = make_client(
        [result_response(1, {"protocolVersion": HTTP_PROTOCOL_VERSION, "capabilities": {}})]
    )
    with pytest.raises(RemoteMcpError, match="invalid initialize result"):
        client.initialize()


def test_remote_mcp_rejects_missing_result():
    client, _ = make_client(
        [HttpResponse(status=200, body=json.dumps({"jsonrpc": "2.0", "id": 1}), headers={"Content-Type": "application/json"})]
    )
    with pytest.raises(RemoteMcpError, match="invalid response"):
        client.initialize()


def test_http_client_dns_pin_allows_pinned_host() -> None:
    class FakeResponse:
        status = 200
        headers = {"Content-Type": "application/json"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"{}"

    def opener(request, timeout):
        assert request.method == "POST"
        return FakeResponse()

    response = HttpClient(
        timeout=10,
        opener=opener,
        pinned_addresses={"plugins.example": ["93.184.216.34"]},
    ).post("https://plugins.example/mcp", {"jsonrpc": "2.0"})
    assert response.status == 200


def test_http_client_dns_pin_rejects_unpinned_host() -> None:
    def opener(request, timeout):
        return None

    client = HttpClient(
        timeout=10,
        opener=opener,
        pinned_addresses={"other.example": ["93.184.216.34"]},
    )
    from omniresearch.adapters import AdapterError

    with pytest.raises(AdapterError, match="is not DNS-pinned"):
        client.post("https://plugins.example/mcp", {"jsonrpc": "2.0"})


def test_http_client_max_response_bytes_allows_sized_body() -> None:
    class FakeResponse:
        status = 200
        headers = {"Content-Type": "application/json"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"{}"

    def opener(request, timeout):
        return FakeResponse()

    response = HttpClient(
        timeout=10,
        opener=opener,
        max_response_bytes=1024,
    ).post("https://plugins.example/mcp", {"jsonrpc": "2.0"})
    assert response.status == 200


def test_http_client_max_response_bytes_rejects_oversized_body() -> None:
    class FakeResponse:
        status = 200
        headers = {"Content-Type": "application/json"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"x" * 2048

    def opener(request, timeout):
        return FakeResponse()

    client = HttpClient(
        timeout=10,
        opener=opener,
        max_response_bytes=1024,
    )
    from omniresearch.adapters import AdapterError

    with pytest.raises(AdapterError, match="response too large"):
        client.post("https://plugins.example/mcp", {"jsonrpc": "2.0"})


def test_remote_mcp_pinned_addresses_rejects_unpinned() -> None:
    client, _ = make_client(
        [],
        resolver=lambda host, port: ["93.184.216.34"],
        pinned_addresses={"other.example": ["93.184.216.34"]},
    )
    with pytest.raises(RemoteMcpError):
        client.initialize()


def test_validate_url_accepts_ipv6_literal() -> None:
    from omniresearch.remote_plugins import _validate_url

    url = _validate_url("https://[2001:4860:4860::8888]/mcp", {"2001:4860:4860::8888"}, "url")
    assert url == "https://[2001:4860:4860::8888]/mcp"


def test_validate_url_rejects_non_global_ipv6() -> None:
    from omniresearch.remote_plugins import _validate_url
    from omniresearch.remote_plugins import RemoteCatalogError

    with pytest.raises(RemoteCatalogError, match="non-public"):
        _validate_url("https://[::1]/mcp", {"::1"}, "url")

def test_http_client_builds_proxy_opener(monkeypatch):
    built = {}

    class FakeProxyOpener:
        def open(self, request, timeout=None):
            built["url"] = request.full_url
            return FakeRedirectResponse()

    class FakeRedirectResponse:
        status = 200
        headers = {"Content-Type": "application/json"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"ok": true}'

        def geturl(self):
            return "https://plugins.example/mcp"

    def fake_build_opener(handler):
        built["handler"] = handler
        return FakeProxyOpener()

    import urllib.request
    monkeypatch.setattr(urllib.request, "build_opener", fake_build_opener)

    client = HttpClient(timeout=5, proxies={"https": "http://127.0.0.1:8080"})
    assert client.proxies == {"https": "http://127.0.0.1:8080"}
    assert isinstance(built["handler"], urllib.request.ProxyHandler)

    response = client.post("https://plugins.example/mcp", {"jsonrpc": "2.0"})
    assert response.status == 200
    assert built["url"] == "https://plugins.example/mcp"


def test_http_client_explicit_opener_overrides_proxies():
    class FakeResponse:
        status = 200
        headers = {"Content-Type": "application/json"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"ok": true}'

        def geturl(self):
            return "https://plugins.example/mcp"

    def opener(request, timeout):
        return FakeResponse()

    client = HttpClient(timeout=5, opener=opener, proxies={"https": "http://127.0.0.1:8080"})
    assert client.opener is opener
    assert client.proxies == {"https": "http://127.0.0.1:8080"}

    response = client.post("https://plugins.example/mcp", {"jsonrpc": "2.0"})
    assert response.status == 200


def test_remote_mcp_passes_proxies_to_http_client():
    plugin = RemotePluginMetadata(name="alpha", url=PLUGIN_URL)
    client = RemoteMcpClient(
        plugin,
        {"plugins.example"},
        resolver=resolve_public,
        proxies={"https": "http://127.0.0.1:8080"},
    )
    assert client.http.proxies == {"https": "http://127.0.0.1:8080"}


def test_remote_mcp_injected_client_keeps_proxies_empty():
    plugin = RemotePluginMetadata(name="alpha", url=PLUGIN_URL)
    http = FakeHttpClient([result_response(1, initialize_result())])
    client = RemoteMcpClient(
        plugin,
        {"plugins.example"},
        http_client=http,
        resolver=resolve_public,
        proxies={"https": "http://127.0.0.1:8080"},
    )
    assert client.http is http
