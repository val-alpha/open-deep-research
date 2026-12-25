import json
from pathlib import Path

import pytest
import yaml

from omniresearch.install_cli import (
    check_installed,
    main,
    registry_main,
    uninstall_main,
    uninstall_plugins,
)
from omniresearch.install_cli import summarize_registry_config

CATALOG = {
    "plugins": [
        {
            "name": "alpha",
            "url": "https://plugins.example/mcp",
            "tools": ["echo"],
        }
    ]
}


def write_catalog(tmp_path, payload=CATALOG):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def install(tmp_path):
    catalog = write_catalog(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    rc = main([
        "--catalog", catalog,
        "--output-dir", str(out_dir),
        "--allowed-hosts", "plugins.example",
    ])
    assert rc == 0
    return out_dir / "mcp_servers.yaml", catalog


YAML_OBJECT_TAG = "!!python/object/apply:os.system ['echo pwned']"


def test_check_installed_rejects_python_object_tag(tmp_path):
    installed, catalog = install(tmp_path)
    installed.write_text(
        "mcp_servers:\n  - name: alpha\n    url: https://plugins.example/mcp\n    evil: "
        + YAML_OBJECT_TAG + "\n",
        encoding="utf-8",
    )
    with pytest.raises(Exception):
        check_installed(installed, catalog, {"plugins.example"})


def test_uninstall_plugins_rejects_python_object_tag(tmp_path):
    installed, _ = install(tmp_path)
    installed.write_text(YAML_OBJECT_TAG + "\n", encoding="utf-8")
    with pytest.raises(Exception):
        uninstall_plugins(installed, ["alpha"])


def test_summarize_registry_config_rejects_python_object_tag(tmp_path):
    installed, _ = install(tmp_path)
    installed.write_text(YAML_OBJECT_TAG + "\n", encoding="utf-8")
    with pytest.raises(Exception):
        summarize_registry_config(installed)


def test_plugin_registry_from_file_rejects_python_object_tag(tmp_path):
    from omniresearch.plugins import PluginRegistry

    bad = tmp_path / "mcp_servers.yaml"
    bad.write_text(YAML_OBJECT_TAG + "\n", encoding="utf-8")
    with pytest.raises(Exception):
        PluginRegistry.from_file(bad)


def test_uninstall_main_rejects_corrupt_yaml(tmp_path):
    installed, _ = install(tmp_path)
    installed.write_text("{not yaml: [", encoding="utf-8")
    with pytest.raises(SystemExit) as excinfo:
        uninstall_main(["--installed", str(installed), "alpha"])
    assert excinfo.value.code == 2


def test_registry_main_rejects_missing_file(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        registry_main(["--installed", str(tmp_path / "missing.yaml")])
    assert excinfo.value.code == 2


def test_check_installed_rejects_missing_snapshot(tmp_path):
    installed, _ = install(tmp_path)
    with pytest.raises(Exception):
        check_installed(installed, tmp_path / "missing.json", {"plugins.example"})


def test_doctor_detects_removed_allowed_hosts(tmp_path):
    catalog = write_catalog(tmp_path, {
        "plugins": [
            {
                "name": "alpha",
                "url": "https://plugins.example/mcp",
                "tools": ["echo"],
            }
        ]
    })
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    assert main([
        "--catalog", catalog,
        "--output-dir", str(out_dir),
        "--allowed-hosts", "plugins.example",
    ]) == 0
    installed = out_dir / "mcp_servers.yaml"
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    data["mcp_servers"][0]["allowed_hosts"] = ["evil.example"]
    installed.write_text(yaml.safe_dump(data), encoding="utf-8")
    report = check_installed(installed, catalog, {"plugins.example"})
    assert report["healthy"] is False
    assert report["mismatched"] == ["alpha"]


def test_install_rejects_snapshot_with_extra_keys(tmp_path):
    bad = write_catalog(tmp_path, {"plugins": [], "extra": "unexpected"})
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main([
            "--catalog", bad,
            "--output-dir", str(out_dir),
            "--allowed-hosts", "plugins.example",
        ])
    assert excinfo.value.code == 2


def test_install_rejects_snapshot_entry_outside_allowlist(tmp_path):
    bad = write_catalog(tmp_path, {
        "plugins": [
            {"name": "alpha", "url": "https://evil.example/mcp"}
        ]
    })
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main([
            "--catalog", bad,
            "--output-dir", str(out_dir),
            "--allowed-hosts", "plugins.example",
        ])
    assert excinfo.value.code == 2
