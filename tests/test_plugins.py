import io
import json
from pathlib import Path
import sys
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
