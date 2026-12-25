"""End-to-end offline tests: installed config drives PluginRegistry discovery.

These tests prove that a YAML file written by omni-install can be loaded
through PluginRegistry.from_file and drive remote plugin discovery using
an injected fake MCP client. No network access and no real plugin
processes are involved.
"""

import json
from pathlib import Path

import pytest

from omniresearch.install_cli import main as install_main
from omniresearch.plugins import PluginRegistry

CATALOG = {
    "plugins": [
        {
            "name": "alpha",
            "url": "https://plugins.example/mcp",
            "description": "Demo",
            "tools": ["echo"],
        }
    ]
}


class FakeRemoteMcpClient:
    def __init__(self, plugin, allowed_hosts, http_client=None, resolver=None, timeout=None):
        self.plugin = plugin
        self.allowed_hosts = allowed_hosts
        self._initialized = False
        self._closed = False

    def initialize(self):
        self._initialized = True
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "serverInfo": {"name": "alpha", "version": "1.0.0"},
        }

    def request(self, method, params):
        if not self._initialized:
            raise RuntimeError("remote MCP client is not initialized")
        if method == "tools/list":
            return {"tools": [
                {"name": "echo", "inputSchema": {"type": "object"}},
            ]}
        raise RuntimeError(f"unsupported method: {method}")

    def call_tool(self, name, arguments):
        if not self._initialized:
            raise RuntimeError("remote MCP client is not initialized")
        return {"content": [{"type": "text", "text": f"called {name}"}]}

    def close(self):
        self._closed = True


def setup_installed(tmp_path):
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(CATALOG), encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    rc = install_main([
        "--catalog", str(catalog),
        "--output-dir", str(out_dir),
        "--allowed-hosts", "plugins.example",
    ])
    assert rc == 0
    return out_dir / "mcp_servers.yaml"


def test_installed_config_drives_registry_discovery(tmp_path, monkeypatch):
    monkeypatch.setattr("omniresearch.remote_mcp.RemoteMcpClient", FakeRemoteMcpClient)
    installed = setup_installed(tmp_path)
    registry = PluginRegistry.from_file(installed)
    try:
        tools = registry.list_tools()
        assert [t["name"] for t in tools if "name" in t] == ["alpha__echo"]
        status = registry.server_status()
        states = {s["name"]: s["status"] for s in status}
        assert states["alpha"] == "ready"
        assert registry.errors() == []
    finally:
        registry.close()


def test_installed_config_tool_call_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr("omniresearch.remote_mcp.RemoteMcpClient", FakeRemoteMcpClient)
    installed = setup_installed(tmp_path)
    registry = PluginRegistry.from_file(installed)
    try:
        result = registry.call_tool("alpha__echo", {"message": "hi"})
        assert result == {"content": [{"type": "text", "text": "called echo"}]}
    finally:
        registry.close()


def test_installed_config_failure_is_recorded_not_raised(tmp_path, monkeypatch):
    class FailingClient(FakeRemoteMcpClient):
        def initialize(self):
            raise RuntimeError("boom")

    monkeypatch.setattr("omniresearch.remote_mcp.RemoteMcpClient", FailingClient)
    installed = setup_installed(tmp_path)
    registry = PluginRegistry.from_file(installed)
    try:
        tools = registry.list_tools()
        assert tools == []
        errors = registry.errors()
        assert errors == [{"plugin": "alpha", "error": "discovery failed"}]
        status = registry.server_status()
        states = {s["name"]: s["status"] for s in status}
        assert states["alpha"] == "error"
    finally:
        registry.close()
