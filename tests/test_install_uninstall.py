import json
from pathlib import Path

import pytest
import yaml

from omniresearch.install_cli import main, uninstall_main, uninstall_plugins
from omniresearch.plugins import _parse_config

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
            "tools": None,
        },
        {
            "name": "gamma",
            "url": "https://plugins.example/gamma",
            "tools": None,
        },
    ]
}


def setup_installed(tmp_path):
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(CATALOG), encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    rc = main(["--catalog", str(catalog), "--output-dir", str(out_dir), "--allowed-hosts", "plugins.example"])
    assert rc == 0
    return out_dir / "mcp_servers.yaml"


def test_uninstall_plugins_removes_only_named_entries(tmp_path):
    installed = setup_installed(tmp_path)
    removed = uninstall_plugins(installed, ["beta"])
    assert removed == ["beta"]
    configs = _parse_config(yaml.safe_load(installed.read_text(encoding="utf-8")))
    names = [c.name for c in configs]
    assert names == ["alpha", "gamma"]
    assert not (tmp_path / "out" / "mcp_servers.yaml.tmp").exists()


def test_uninstall_plugins_removes_multiple_names(tmp_path):
    installed = setup_installed(tmp_path)
    removed = uninstall_plugins(installed, ["alpha", "gamma"])
    assert removed == ["alpha", "gamma"]
    configs = _parse_config(yaml.safe_load(installed.read_text(encoding="utf-8")))
    assert [c.name for c in configs] == ["beta"]


def test_uninstall_plugins_fails_on_unknown_name(tmp_path):
    installed = setup_installed(tmp_path)
    with pytest.raises(Exception, match="unknown"):
        uninstall_plugins(installed, ["delta"])
    # File unchanged
    configs = _parse_config(yaml.safe_load(installed.read_text(encoding="utf-8")))
    assert len(configs) == 3


def test_uninstall_plugins_fails_on_duplicates(tmp_path):
    installed = setup_installed(tmp_path)
    with pytest.raises(Exception, match="duplicates"):
        uninstall_plugins(installed, ["alpha", "alpha"])


def test_uninstall_plugins_fails_on_empty_names(tmp_path):
    installed = setup_installed(tmp_path)
    with pytest.raises(Exception, match="non-empty"):
        uninstall_plugins(installed, [])


def test_uninstall_plugins_fails_on_removing_last_plugin(tmp_path):
    installed = setup_installed(tmp_path)
    uninstall_plugins(installed, ["alpha", "beta"])
    with pytest.raises(Exception, match="last plugin"):
        uninstall_plugins(installed, ["gamma"])


def test_uninstall_main_success_and_error_exit(tmp_path):
    installed = setup_installed(tmp_path)
    assert uninstall_main(["--installed", str(installed), "beta"]) == 0
    with pytest.raises(SystemExit) as excinfo:
        uninstall_main(["--installed", str(installed), "delta"])
    assert excinfo.value.code == 2
