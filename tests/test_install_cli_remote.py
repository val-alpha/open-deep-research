import json

import pytest
import yaml

from omniresearch.install_cli import main, _write_snapshot
from omniresearch.remote_plugins import RemotePluginCatalog, RemotePluginMetadata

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
        }
    ]
}


def write_catalog(tmp_path, payload):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def test_install_cli_remote_fetch_uses_catalog_class(tmp_path, monkeypatch):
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
                )
            ]

    monkeypatch.setattr(RemotePluginCatalog, "__init__", FakeCatalog.__init__)
    monkeypatch.setattr(RemotePluginCatalog, "fetch", FakeCatalog.fetch)

    out_dir = tmp_path / "out"
    out_dir.mkdir()
    snapshot = tmp_path / "snapshot.json"
    rc = main([
        "--catalog-url", "https://plugins.example/catalog.json",
        "--output-dir", str(out_dir),
        "--allowed-hosts", "plugins.example",
        "--snapshot-out", str(snapshot),
    ])
    assert rc == 0
    assert calls["url"] == "https://plugins.example/catalog.json"
    assert calls["hosts"] == {"plugins.example"}
    assert (out_dir / "mcp_servers.yaml").is_file()
    saved = json.loads(snapshot.read_text(encoding="utf-8"))
    assert saved["plugins"][0]["name"] == "alpha"
    assert saved["plugins"][0]["tools"] == ["echo"]


def test_install_cli_rejects_non_https_catalog_url(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main([
            "--catalog-url", "http://plugins.example/catalog.json",
            "--output-dir", str(out_dir),
            "--allowed-hosts", "plugins.example",
        ])
    assert excinfo.value.code == 2


def test_install_cli_rejects_mutually_exclusive_sources(tmp_path):
    catalog = write_catalog(tmp_path, CATALOG)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main([
            "--catalog", catalog,
            "--catalog-url", "https://plugins.example/catalog.json",
            "--output-dir", str(out_dir),
            "--allowed-hosts", "plugins.example",
        ])
    assert excinfo.value.code == 2


def test_write_snapshot_writes_valid_json(tmp_path):
    entries = [
        RemotePluginMetadata(name="alpha", url="https://plugins.example/mcp", tools=("echo",)),
    ]
    target = tmp_path / "snap.json"
    _write_snapshot(target, entries)
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["plugins"][0]["name"] == "alpha"
    assert data["plugins"][0]["tools"] == ["echo"]
    assert data["plugins"][0]["enabled"] is True
