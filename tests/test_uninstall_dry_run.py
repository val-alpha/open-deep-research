import json

import pytest
import yaml

from omniresearch.install_cli import main, uninstall_plugins
from omniresearch.install_cli import uninstall_main

CATALOG = {
    "plugins": [
        {"name": "alpha", "url": "https://plugins.example/mcp", "tools": ["echo"]},
        {"name": "beta", "url": "https://plugins.example/beta"},
        {"name": "gamma", "url": "https://plugins.example/gamma"},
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


def test_uninstall_dry_run_does_not_modify_file(tmp_path, capsys):
    installed = setup_installed(tmp_path)
    before = installed.read_text(encoding="utf-8")
    rc = uninstall_main(["--installed", str(installed), "beta", "--dry-run"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "beta" in out
    assert "dry-run" in out
    assert installed.read_text(encoding="utf-8") == before


def test_uninstall_dry_run_still_validates_names(tmp_path):
    installed = setup_installed(tmp_path)
    with pytest.raises(SystemExit) as excinfo:
        uninstall_main(["--installed", str(installed), "delta", "--dry-run"])
    assert excinfo.value.code == 2


def test_uninstall_plugins_dry_run_returns_names(tmp_path):
    installed = setup_installed(tmp_path)
    removed = uninstall_plugins(installed, ["alpha", "gamma"], dry_run=True)
    assert removed == ["alpha", "gamma"]
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    assert [s["name"] for s in data["mcp_servers"]] == ["alpha", "beta", "gamma"]


def test_uninstall_plugins_dry_run_rejects_non_boolean(tmp_path):
    installed = setup_installed(tmp_path)
    with pytest.raises(Exception, match="boolean"):
        uninstall_plugins(installed, ["alpha"], dry_run="yes")


def test_uninstall_plugins_dry_run_rejects_removing_last_plugin(tmp_path):
    installed = setup_installed(tmp_path)
    uninstall_plugins(installed, ["alpha", "beta"])
    with pytest.raises(Exception, match="last plugin"):
        uninstall_plugins(installed, ["gamma"], dry_run=True)


def test_uninstall_plugins_real_run_still_works(tmp_path):
    installed = setup_installed(tmp_path)
    removed = uninstall_plugins(installed, ["beta"])
    assert removed == ["beta"]
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    assert [s["name"] for s in data["mcp_servers"]] == ["alpha", "gamma"]
