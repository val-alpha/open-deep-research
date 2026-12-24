from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace

import pytest
import yaml

from omniresearch.mcp_server.server import McpServer, _plugins_from_environment
from omniresearch.plugins import PluginConfig, PluginConfigError, PluginError, PluginRegistry, _PluginConnection, _validate_tool_result


FIXTURE = Path(__file__).parent / "fixtures" / "plugin_server.py"


def write_config(tmp_path, servers):
    path = tmp_path / "mcp_servers.yaml"
    path.write_text(yaml.safe_dump({"mcp_servers": servers}, sort_keys=False), encoding="utf-8")
    return path


def make_registry(tmp_path, *, tools=("echo", "env"), timeout=2.0, extra_env=None):
    path = write_config(
        tmp_path,
        [
            {
                "name": "fake",
                "command": sys.executable,
                "args": [str(FIXTURE)],
                "env": {"PLUGIN_VISIBLE": "visible", **(extra_env or {})},
                "timeout_seconds": timeout,
                "tools": list(tools),
            }
        ],
    )
    return PluginRegistry.from_file(path)


@pytest.mark.parametrize(
    "servers",
    [
        [{"name": "bad__name", "command": "python"}],
        [{"name": "ok", "command": "python", "extra": True}],
        [{"name": "ok", "command": "python", "timeout_seconds": float("inf")}],
        [{"name": "ok", "command": "python", "tools": ["_hidden"]}],
        [{"name": "ok", "command": "python"}, {"name": "ok", "command": "python"}],
    ],
)
def test_plugin_config_rejects_invalid_entries(tmp_path, servers):
    path = write_config(tmp_path, servers)
    with pytest.raises(PluginConfigError):
        PluginRegistry.from_file(path)


def test_plugin_config_rejects_extra_root_keys(tmp_path):
    path = tmp_path / "mcp_servers.yaml"
    path.write_text("mcp_servers: []\nextra: true\n", encoding="utf-8")
    with pytest.raises(PluginConfigError):
        PluginRegistry.from_file(path)


def test_mcp_plugin_discovery_status_and_call(tmp_path):
    registry = make_registry(tmp_path)
    server = McpServer(plugin_registry=registry)
    try:
        tools = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {tool["name"] for tool in tools["result"]["tools"]}
        assert "run_analysis" in names
        assert "fake__echo" in names
        assert "fake__env" in names
        assert "fake__hidden" not in names
        assert "pluginErrors" not in tools["result"]

        status = server.handle({"jsonrpc": "2.0", "id": 2, "method": "plugins/list"})
        assert status["result"]["servers"][0]["status"] == "ready"
        assert status["result"]["servers"][0]["tools"] == ["fake__echo", "fake__env"]
        assert "command" not in status["result"]["servers"][0]
        assert "env" not in status["result"]["servers"][0]

        called = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "fake__echo", "arguments": {"value": "hello"}},
            }
        )
        assert called["result"]["isError"] is False
        payload = json.loads(called["result"]["content"][0]["text"])
        assert payload["arguments"]["value"] == "hello"
    finally:
        server.close()


def test_plugin_environment_does_not_inherit_parent_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("F5_PARENT_SECRET", "parent-secret")
    registry = make_registry(tmp_path, tools=("env",))
    server = McpServer(plugin_registry=registry)
    try:
        called = server.handle(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "fake__env", "arguments": {}},
            }
        )
        payload = json.loads(called["result"]["content"][0]["text"])
        assert payload["visible"] == "visible"
        assert payload["parent_secret"] is None
    finally:
        server.close()


def test_plugin_discovery_failure_does_not_hide_core_tools(tmp_path):
    good = PluginConfig(name="good", command=sys.executable, args=(str(FIXTURE),), tools=("echo",))
    bad = PluginConfig(name="bad", command=str(tmp_path / "missing-plugin.exe"))
    registry = PluginRegistry([good, bad])
    server = McpServer(plugin_registry=registry)
    try:
        response = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {tool["name"] for tool in response["result"]["tools"]}
        assert "run_analysis" in names
        assert "good__echo" in names
        assert response["result"]["pluginErrors"] == [{"plugin": "bad", "error": "discovery failed"}]
        status = server.handle({"jsonrpc": "2.0", "id": 2, "method": "plugins/list"})
        states = {server["name"]: server["status"] for server in status["result"]["servers"]}
        assert states == {"good": "ready", "bad": "error"}
    finally:
        server.close()


def test_plugin_call_timeout_is_structured(tmp_path):
    registry = make_registry(tmp_path, tools=("sleep",), timeout=1.0)
    try:
        with pytest.raises(PluginError, match="plugin fake call failed"):
            registry.call_tool("fake__sleep", {})
    finally:
        registry.close()


def test_plugin_request_is_not_mistaken_for_response(tmp_path):
    registry = make_registry(tmp_path, tools=("echo",), extra_env={"FAKE_PLUGIN_SEND_ROOTS": "1"})
    server = McpServer(plugin_registry=registry)
    try:
        response = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = {tool["name"] for tool in response["result"]["tools"]}
        assert "fake__echo" in names
        assert "pluginErrors" not in response["result"]
    finally:
        server.close()


def test_plugin_tool_result_shape_is_validated(tmp_path):
    registry = make_registry(tmp_path, tools=("badshape",))
    try:
        with pytest.raises(PluginError, match="plugin fake call failed"):
            registry.call_tool("fake__badshape", {})
    finally:
        registry.close()


def test_text_content_requires_text_field():
    with pytest.raises(PluginError):
        _validate_tool_result({"content": [{"type": "text"}]})
    _validate_tool_result({"content": [{"type": "text", "text": "ok"}]})


def test_plugin_frames_use_lf_only():
    connection = _PluginConnection(PluginConfig(name="fake", command="python"))
    process = SimpleNamespace(stdin=io.BytesIO())
    connection.process = process
    connection._write_message({"jsonrpc": "2.0", "method": "ping"})
    assert process.stdin.getvalue() == b'{"jsonrpc": "2.0", "method": "ping"}\n'


def test_plugin_close_allows_graceful_exit(tmp_path):
    marker = tmp_path / "exit-marker.txt"
    registry = make_registry(tmp_path, tools=("echo",), extra_env={"FAKE_PLUGIN_EXIT_MARKER": str(marker)})
    registry.list_tools()
    registry.close()
    assert marker.read_text(encoding="utf-8") == "exit"


def test_default_config_is_not_loaded_from_cwd(tmp_path, monkeypatch):
    monkeypatch.delenv("OMNIRESEARCH_MCP_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "mcp_servers.yaml").write_text("mcp_servers: []\n", encoding="utf-8")
    registry = _plugins_from_environment()
    assert registry.server_status() == []


def test_plugin_discovery_is_single_when_threads_race(tmp_path, monkeypatch):
    registry = make_registry(tmp_path, tools=("echo",))
    original_start = _PluginConnection.start
    start_lock = threading.Lock()
    barrier = threading.Barrier(6)
    starts = 0

    def counting_start(connection):
        nonlocal starts
        with start_lock:
            starts += 1
        return original_start(connection)

    monkeypatch.setattr(_PluginConnection, "start", counting_start)

    def discover():
        barrier.wait()
        return registry.list_tools()

    try:
        with ThreadPoolExecutor(max_workers=6) as executor:
            results = list(executor.map(lambda _: discover(), range(6)))
        assert all(result == results[0] for result in results)
        assert starts == 1
    finally:
        registry.close()


def test_plugin_calls_are_serialized_without_response_mismatch(tmp_path):
    registry = make_registry(tmp_path, tools=("echo",), timeout=5.0)
    try:
        registry.list_tools()
        barrier = threading.Barrier(6)

        def call(index):
            barrier.wait()
            result = registry.call_tool("fake__echo", {"value": f"request-{index}", "delay": (6 - index) * 0.05})
            return json.loads(result["content"][0]["text"])["arguments"]["value"]

        with ThreadPoolExecutor(max_workers=6) as executor:
            values = list(executor.map(call, range(6)))
        assert sorted(values) == [f"request-{index}" for index in range(6)]
    finally:
        registry.close()


def test_plugin_close_waits_for_active_call(tmp_path, monkeypatch):
    registry = make_registry(tmp_path, tools=("echo",), timeout=5.0)
    original_call = _PluginConnection.call_tool
    call_started = threading.Event()
    release_call = threading.Event()

    def controlled_call(connection, remote_name, arguments):
        call_started.set()
        assert release_call.wait(5)
        return original_call(connection, remote_name, arguments)

    monkeypatch.setattr(_PluginConnection, "call_tool", controlled_call)
    registry.list_tools()
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            call_future = executor.submit(registry.call_tool, "fake__echo", {"value": "active"})
            assert call_started.wait(2)
            close_future = executor.submit(registry.close)
            deadline = time.monotonic() + 2
            while True:
                with registry._lock:
                    closing = registry._closing
                if closing:
                    break
                assert time.monotonic() < deadline
            assert not close_future.done()
            release_call.set()
            result = call_future.result(timeout=5)
            assert json.loads(result["content"][0]["text"])["arguments"]["value"] == "active"
            close_future.result(timeout=5)
    finally:
        release_call.set()
        registry.close()


def test_plugin_close_is_terminal_and_idempotent(tmp_path):
    registry = make_registry(tmp_path, tools=("echo",))
    registry.list_tools()
    registry.close()
    registry.close()
    with pytest.raises(PluginError, match="plugin registry is closed"):
        registry.list_tools()
    with pytest.raises(PluginError, match="plugin registry is closed"):
        registry.call_tool("fake__echo", {"value": "after-close"})


def test_plugin_close_failure_remains_terminal(tmp_path, monkeypatch):
    registry = make_registry(tmp_path, tools=("echo",))
    registry.list_tools()
    connection = registry._connections["fake"]
    original_close = connection.close

    def fail_after_close():
        original_close()
        raise OSError("close failed")

    monkeypatch.setattr(connection, "close", fail_after_close)
    with pytest.raises(OSError, match="close failed"):
        registry.close()
    with pytest.raises(PluginError, match="plugin registry is closed"):
        registry.list_tools()
    with pytest.raises(PluginError, match="plugin registry close failed"):
        registry.close()
