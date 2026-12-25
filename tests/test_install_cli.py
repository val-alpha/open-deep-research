import json
from pathlib import Path

import pytest
import yaml

from omniresearch.install_cli import main
from omniresearch.plugins import RemotePluginConfig, _parse_config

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
    ]
}


def write_catalog(tmp_path, payload):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def test_install_cli_writes_valid_registry_config(tmp_path):
    catalog = write_catalog(tmp_path, CATALOG)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    rc = main(["--catalog", catalog, "--output-dir", str(out_dir), "--allowed-hosts", "plugins.example"])
    assert rc == 0
    target = out_dir / "mcp_servers.yaml"
    assert target.is_file()
    configs = _parse_config(yaml.safe_load(target.read_text(encoding="utf-8")))
    assert [c.name for c in configs] == ["alpha", "beta"]
    assert all(isinstance(c, RemotePluginConfig) for c in configs)
    assert all(c.allowed_hosts == frozenset({"plugins.example"}) for c in configs)


def test_install_cli_refuses_existing_output_without_overwrite(tmp_path):
    catalog = write_catalog(tmp_path, CATALOG)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    args = ["--catalog", catalog, "--output-dir", str(out_dir), "--allowed-hosts", "plugins.example"]
    assert main(args) == 0
    with pytest.raises(SystemExit) as excinfo:
        main(args)
    assert excinfo.value.code == 2


def test_install_cli_overwrite_flag_allows_replacement(tmp_path):
    catalog = write_catalog(tmp_path, CATALOG)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    args = ["--catalog", catalog, "--output-dir", str(out_dir), "--allowed-hosts", "plugins.example", "--overwrite"]
    assert main(args) == 0
    assert main(args) == 0


def test_install_cli_rejects_disallowed_host(tmp_path):
    catalog = write_catalog(tmp_path, CATALOG)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main(["--catalog", catalog, "--output-dir", str(out_dir), "--allowed-hosts", "evil.example"])
    assert excinfo.value.code == 2


def test_install_cli_rejects_invalid_snapshot(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main(["--catalog", str(bad), "--output-dir", str(out_dir), "--allowed-hosts", "plugins.example"])
    assert excinfo.value.code == 2


def test_install_cli_rejects_wrong_snapshot_schema(tmp_path):
    catalog = write_catalog(tmp_path, {"items": []})
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main(["--catalog", catalog, "--output-dir", str(out_dir), "--allowed-hosts", "plugins.example"])
    assert excinfo.value.code == 2


def test_install_cli_rejects_empty_allowed_hosts(tmp_path):
    catalog = write_catalog(tmp_path, CATALOG)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main(["--catalog", catalog, "--output-dir", str(out_dir), "--allowed-hosts", " , "])
    assert excinfo.value.code == 2


def test_install_cli_rejects_missing_output_dir(tmp_path):
    catalog = write_catalog(tmp_path, CATALOG)
    with pytest.raises(SystemExit) as excinfo:
        main(["--catalog", catalog, "--output-dir", str(tmp_path / "missing"), "--allowed-hosts", "plugins.example"])
    assert excinfo.value.code == 2
