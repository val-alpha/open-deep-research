import io
import json

from omniresearch.mcp_server.server import McpServer, _configure_standard_streams
from omniresearch.tools import ToolRegistry


def test_initialize_list_and_tool_call():
    server = McpServer()
    initialized = server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert initialized["result"]["protocolVersion"] == "2024-11-05"
    assert initialized["result"]["serverInfo"]["name"] == "omni-core"
    tools = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert "run_analysis" in {tool["name"] for tool in tools["result"]["tools"]}
    called = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "run_analysis", "arguments": {"values": [1, 2, 3]}},
        }
    )
    assert called["result"]["isError"] is False
    payload = json.loads(called["result"]["content"][0]["text"])
    assert payload["mean"] == 2


def test_stdio_handshake_and_notification():
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "make_table", "arguments": {"rows": [{"name": "A", "value": 1}]}},
        },
        {"jsonrpc": "2.0", "method": "exit"},
    ]
    input_stream = io.StringIO("\n".join(json.dumps(message) for message in messages) + "\n")
    output_stream = io.StringIO()
    McpServer().serve_stdio(input_stream, output_stream)
    responses = [json.loads(line) for line in output_stream.getvalue().splitlines()]
    assert len(responses) == 3
    assert responses[0]["id"] == 1
    assert responses[1]["id"] == 2
    table = json.loads(responses[2]["result"]["content"][0]["text"])
    assert "| name | value |" in table


def test_method_and_tool_errors_are_structured():
    server = McpServer()
    unknown = server.handle({"jsonrpc": "2.0", "id": 9, "method": "unknown/method"})
    assert unknown["error"]["code"] == -32601
    failed = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": "not_a_tool", "arguments": {}},
        }
    )
    assert failed["result"]["isError"] is True


def test_stdio_invalid_params_returns_error_and_keeps_server_alive():
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": "invalid"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "method": "exit"},
    ]
    input_stream = io.StringIO("\n".join(json.dumps(message) for message in messages) + "\n")
    output_stream = io.StringIO()

    McpServer().serve_stdio(input_stream, output_stream)

    responses = [json.loads(line) for line in output_stream.getvalue().splitlines()]
    assert len(responses) == 2
    assert responses[0]["error"]["code"] == -32602
    assert responses[1]["id"] == 2
    assert responses[1]["result"] == {}


def test_tool_status_error_marks_mcp_result_as_error():
    registry = ToolRegistry()
    registry.register("compile_tex", lambda **kwargs: {"status": "error", "errors": ["bad"]})
    server = McpServer(registry)

    response = server.handle({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {"name": "compile_tex", "arguments": {"source": "Hello"}},
    })

    assert response["result"]["isError"] is True
    assert "bad" in response["result"]["content"][0]["text"]


def test_stdio_output_is_ascii_escaped():
    registry = ToolRegistry()
    registry.register("search_web", lambda **kwargs: [{"title": "Café’s"}])
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "search_web", "arguments": {}}},
        {"jsonrpc": "2.0", "method": "exit"},
    ]
    input_stream = io.StringIO("\n".join(json.dumps(message) for message in messages) + "\n")
    output_stream = io.StringIO()

    McpServer(registry).serve_stdio(input_stream, output_stream)

    assert output_stream.getvalue().isascii()
    response = json.loads(output_stream.getvalue())
    payload = json.loads(response["result"]["content"][0]["text"])
    assert payload[0]["title"] == "Café’s"


def test_standard_streams_are_configured_for_utf8(monkeypatch):
    class FakeStream:
        def __init__(self):
            self.options = None

        def reconfigure(self, **kwargs):
            self.options = kwargs

    stdin = FakeStream()
    stdout = FakeStream()
    monkeypatch.setattr("sys.stdin", stdin)
    monkeypatch.setattr("sys.stdout", stdout)

    _configure_standard_streams()

    assert stdin.options == {"encoding": "utf-8"}
    assert stdout.options == {"encoding": "utf-8"}


def test_unknown_notification_has_no_response():
    server = McpServer()
    assert server.handle({"jsonrpc": "2.0", "method": "bogus"}) is None
    response = server.handle({"jsonrpc": "2.0", "id": 9, "method": "bogus"})
    assert response["error"]["code"] == -32601


def test_core_tool_exception_is_sanitized():
    registry = ToolRegistry()

    def boom():
        raise RuntimeError("secret-path")

    registry.register("boom", boom)
    server = McpServer(registry)
    response = server.handle(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": "boom", "arguments": {}},
        }
    )
    assert response["result"]["isError"] is True
    assert response["result"]["content"][0]["text"] == "tool call failed"
    assert "secret-path" not in json.dumps(response)
