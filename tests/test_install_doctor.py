import json
from pathlib import Path

import pytest
import yaml

from omniresearch.install_cli import check_installed, doctor_main, main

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

HOSTS = "plugins.example"


def setup_installed(tmp_path, catalog_payload=CATALOG):
    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(catalog_payload), encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    rc = main([
        "--catalog", str(catalog),
        "--output-dir", str(out_dir),
        "--allowed-hosts", HOSTS,
    ])
    assert rc == 0
    return catalog, out_dir / "mcp_servers.yaml"


def test_check_installed_healthy_after_install(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    report = check_installed(installed, catalog, {"plugins.example"})
    assert report == {"healthy": True, "missing": [], "extra": [], "mismatched": []}


def test_check_installed_detects_missing_plugin(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    data["mcp_servers"] = [s for s in data["mcp_servers"] if s["name"] != "beta"]
    installed.write_text(yaml.safe_dump(data), encoding="utf-8")
    report = check_installed(installed, catalog, {"plugins.example"})
    assert report["healthy"] is False
    assert report["missing"] == ["beta"]
    assert report["extra"] == []
    assert report["mismatched"] == []


def test_check_installed_detects_extra_plugin(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    data["mcp_servers"].append({
        "name": "gamma",
        "type": "remote",
        "url": "https://plugins.example/gamma",
        "allowed_hosts": ["plugins.example"],
    })
    installed.write_text(yaml.safe_dump(data), encoding="utf-8")
    report = check_installed(installed, catalog, {"plugins.example"})
    assert report["healthy"] is False
    assert report["extra"] == ["gamma"]


def test_check_installed_detects_mismatched_url(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    for server in data["mcp_servers"]:
        if server["name"] == "alpha":
            server["url"] = "https://plugins.example/changed"
    installed.write_text(yaml.safe_dump(data), encoding="utf-8")
    report = check_installed(installed, catalog, {"plugins.example"})
    assert report["healthy"] is False
    assert report["mismatched"] == ["alpha"]


def test_check_installed_rejects_corrupt_installed_file(tmp_path):
    from omniresearch.install import PluginInstallError

    catalog = tmp_path / "catalog.json"
    catalog.write_text(json.dumps(CATALOG), encoding="utf-8")
    installed = tmp_path / "mcp_servers.yaml"
    installed.write_text("{not yaml: [", encoding="utf-8")
    with pytest.raises(PluginInstallError, match="YAML is invalid"):
        check_installed(installed, catalog, {"plugins.example"})


def test_doctor_main_exit_codes(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    assert doctor_main([
        "--installed", str(installed),
        "--snapshot", str(catalog),
        "--allowed-hosts", HOSTS,
    ]) == 0
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    data["mcp_servers"] = data["mcp_servers"][:1]
    installed.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert doctor_main([
        "--installed", str(installed),
        "--snapshot", str(catalog),
        "--allowed-hosts", HOSTS,
    ]) == 1


def test_doctor_main_error_exit_code(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        doctor_main([
            "--installed", str(tmp_path / "missing.yaml"),
            "--snapshot", str(tmp_path / "missing.json"),
            "--allowed-hosts", HOSTS,
        ])
    assert excinfo.value.code == 2


def test_doctor_main_rejects_empty_hosts(tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        doctor_main([
            "--installed", str(tmp_path / "x.yaml"),
            "--snapshot", str(tmp_path / "x.json"),
            "--allowed-hosts", " , ",
        ])
    assert excinfo.value.code == 2


STDIO_SERVER = {
    "name": "local-stdio",
    "type": "stdio",
    "command": "python -m fake_plugin",
    "tools": ["echo"],
}


def test_check_installed_detects_stdio_entry_not_in_catalog(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    data["mcp_servers"].append(dict(STDIO_SERVER))
    installed.write_text(yaml.safe_dump(data), encoding="utf-8")
    report = check_installed(installed, catalog, {"plugins.example"})
    assert report["healthy"] is False
    assert report["extra"] == ["local-stdio"]
    assert report["missing"] == []


def test_check_installed_detects_stdio_type_change(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    data["mcp_servers"][0] = {"name": "alpha", "type": "stdio", "command": "python", "tools": ["echo"]}
    installed.write_text(yaml.safe_dump(data), encoding="utf-8")
    report = check_installed(installed, catalog, {"plugins.example"})
    assert report["healthy"] is False
    assert report["mismatched"] == ["alpha"]
    assert report["missing"] == []
    assert report["extra"] == []


@pytest.mark.parametrize("field,value", [
    ("tools", ["different"]),
    ("enabled", False),
    ("timeout_seconds", 30.0),
    ("allowed_hosts", ["other.example"]),
])
def test_check_installed_detects_field_mismatch(tmp_path, field, value):
    catalog, installed = setup_installed(tmp_path)
    data = yaml.safe_load(installed.read_text(encoding="utf-8"))
    for server in data["mcp_servers"]:
        if server["name"] == "alpha":
            server[field] = value
    installed.write_text(yaml.safe_dump(data), encoding="utf-8")
    report = check_installed(installed, catalog, {"plugins.example"})
    assert report["healthy"] is False
    assert report["mismatched"] == ["alpha"]


def test_doctor_main_remote_catalog_url(tmp_path, monkeypatch):
    from omniresearch.remote_plugins import RemotePluginCatalog, RemotePluginMetadata

    catalog, installed = setup_installed(tmp_path)
    calls = {}

    class FakeCatalog:
        def __init__(self, url, hosts):
            calls["url"] = url
            calls["hosts"] = set(hosts)

        def fetch(self):
            return [
                RemotePluginMetadata(
                    name="alpha",
                    url="https://plugins.example/mcp",
                    tools=("echo",),
                ),
                RemotePluginMetadata(
                    name="beta",
                    url="https://plugins.example/beta",
                    tools=None,
                ),
            ]

    monkeypatch.setattr(RemotePluginCatalog, "__init__", FakeCatalog.__init__)
    monkeypatch.setattr(RemotePluginCatalog, "fetch", FakeCatalog.fetch)

    assert doctor_main([
        "--installed", str(installed),
        "--catalog-url", "https://plugins.example/catalog.json",
        "--allowed-hosts", HOSTS,
    ]) == 0
    assert calls["url"] == "https://plugins.example/catalog.json"
    assert calls["hosts"] == {"plugins.example"}


def test_doctor_main_remote_url_rejects_non_https(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    with pytest.raises(SystemExit) as excinfo:
        doctor_main([
            "--installed", str(installed),
            "--catalog-url", "http://plugins.example/catalog.json",
            "--allowed-hosts", HOSTS,
        ])
    assert excinfo.value.code == 2


def test_doctor_main_requires_exactly_one_source(tmp_path):
    catalog, installed = setup_installed(tmp_path)
    with pytest.raises(SystemExit) as excinfo:
        doctor_main([
            "--installed", str(installed),
            "--allowed-hosts", HOSTS,
        ])
    assert excinfo.value.code == 2
    with pytest.raises(SystemExit) as excinfo:
        doctor_main([
            "--installed", str(installed),
            "--snapshot", str(catalog),
            "--catalog-url", "https://plugins.example/catalog.json",
            "--allowed-hosts", HOSTS,
        ])
    assert excinfo.value.code == 2


def test_doctor_main_remote_url_reports_mismatch(tmp_path, monkeypatch):
    from omniresearch.remote_plugins import RemotePluginCatalog, RemotePluginMetadata

    catalog, installed = setup_installed(tmp_path)

    class FakeCatalog:
        def __init__(self, url, hosts):
            pass

        def fetch(self):
            return [
                RemotePluginMetadata(
                    name="alpha",
                    url="https://plugins.example/changed",
                    tools=("echo",),
                ),
                RemotePluginMetadata(
                    name="beta",
                    url="https://plugins.example/beta",
                    tools=None,
                ),
            ]

    monkeypatch.setattr(RemotePluginCatalog, "__init__", FakeCatalog.__init__)
    monkeypatch.setattr(RemotePluginCatalog, "fetch", FakeCatalog.fetch)

    assert doctor_main([
        "--installed", str(installed),
        "--catalog-url", "https://plugins.example/catalog.json",
        "--allowed-hosts", HOSTS,
    ]) == 1
