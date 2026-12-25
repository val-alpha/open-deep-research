import json
from pathlib import Path

import pytest
import yaml

from omniresearch.install_cli import main, registry_main, summarize_registry_config
from omniresearch.plugins import PluginRegistry

CATALOG = {
    "plugins": [
        {
            "name": "alpha",
            "url": "https://plugins.example/mcp",
            "description": "Demo",
            "version": "1.0.0",
            "tools": ["echo"],
            "timeout_seconds": 10.0,
            "enabled": True,
        },
        {
            "name": "beta",
            "url": "https://plugins.example/beta",
            "enabled": False,
        },
    ]
}


def setup_installed(tmp_path):
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(CATALOG), encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    rc = main([
        "--catalog", str(catalog),
        "--output-dir", str(out_dir),
        "--allowed-hosts", "plugins.example",
    ])
    assert rc == 0
    return out_dir / "mcp_servers.yaml"


def test_summarize_registry_config_lists_remote_plugins(tmp_path):
    installed = setup_installed(tmp_path)
    summary = summarize_registry_config(installed)
    assert [entry["name"] for entry in summary] == ["alpha", "beta"]
    assert all(entry["type"] == "remote" for entry in summary)
    alpha = summary[0]
    assert alpha["enabled"] is True
    assert alpha["tools_declared"] == ["echo"]
    assert alpha["url"] == "https://plugins.example/mcp"
    assert alpha["allowed_hosts"] == ["plugins.example"]
    beta = summary[1]
    assert beta["enabled"] is False
    assert beta["tools_declared"] is None


def test_registry_main_outputs_json(tmp_path, capsys):
    installed = setup_installed(tmp_path)
    capsys.readouterr()
    assert registry_main(["--installed", str(installed)]) == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert [entry["name"] for entry in data] == ["alpha", "beta"]


def test_registry_main_rejects_invalid_file(tmp_path):
    bad = tmp_path / "mcp_servers.yaml"
    bad.write_text("{not yaml: [", encoding="utf-8")
    with pytest.raises(SystemExit) as excinfo:
        registry_main(["--installed", str(bad)])
    assert excinfo.value.code == 2


def test_registry_config_loads_through_plugin_registry(tmp_path):
    installed = setup_installed(tmp_path)
    registry = PluginRegistry.from_file(installed)
    try:
        assert set(registry._configs) == {"alpha", "beta"}
    finally:
        registry.close()
