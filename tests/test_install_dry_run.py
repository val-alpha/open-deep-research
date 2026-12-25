import json

import pytest
import yaml

from omniresearch.install_cli import main

CATALOG = {
    "plugins": [
        {
            "name": "alpha",
            "url": "https://plugins.example/mcp",
            "description": "Demo",
            "tools": ["echo"],
        },
        {
            "name": "beta",
            "url": "https://plugins.example/beta",
        },
    ]
}


def write_catalog(tmp_path):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(CATALOG), encoding="utf-8")
    return str(path)


def test_dry_run_prints_plan_without_writing(tmp_path, capsys):
    catalog = write_catalog(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    rc = main([
        "--catalog", catalog,
        "--output-dir", str(out_dir),
        "--allowed-hosts", "plugins.example",
        "--dry-run",
    ])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["dry_run"] is True
    assert data["target"].endswith("mcp_servers.yaml")
    assert [p["name"] for p in data["plugins"]] == ["alpha", "beta"]
    assert data["plugins"][0]["tools"] == ["echo"]
    assert data["plugins"][0]["allowed_hosts"] == ["plugins.example"]
    assert not (out_dir / "mcp_servers.yaml").exists()


def test_dry_run_then_real_install(tmp_path, capsys):
    catalog = write_catalog(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    args = ["--catalog", catalog, "--output-dir", str(out_dir), "--allowed-hosts", "plugins.example"]
    assert main(args + ["--dry-run"]) == 0
    capsys.readouterr()
    assert main(args) == 0
    target = out_dir / "mcp_servers.yaml"
    assert target.is_file()
    configs = yaml.safe_load(target.read_text(encoding="utf-8"))
    assert [c["name"] for c in configs["mcp_servers"]] == ["alpha", "beta"]


def test_dry_run_skips_snapshot_write(tmp_path, capsys):
    catalog = write_catalog(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    snapshot = tmp_path / "snapshot.json"
    rc = main([
        "--catalog", catalog,
        "--output-dir", str(out_dir),
        "--allowed-hosts", "plugins.example",
        "--snapshot-out", str(snapshot),
        "--dry-run",
    ])
    assert rc == 0
    assert not snapshot.exists()


def test_dry_run_rejects_invalid_catalog(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main([
            "--catalog", str(bad),
            "--output-dir", str(out_dir),
            "--allowed-hosts", "plugins.example",
            "--dry-run",
        ])
    assert excinfo.value.code == 2


def test_dry_run_rejects_remote_catalog_url(tmp_path, capsys):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main([
            "--catalog-url", "https://plugins.example/catalog.json",
            "--output-dir", str(out_dir),
            "--allowed-hosts", "plugins.example",
            "--dry-run",
        ])
    assert excinfo.value.code == 2
    assert "dry-run" in capsys.readouterr().err


def test_dry_run_rejects_disallowed_host(tmp_path):
    catalog = write_catalog(tmp_path)
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    with pytest.raises(SystemExit) as excinfo:
        main([
            "--catalog", catalog,
            "--output-dir", str(out_dir),
            "--allowed-hosts", "evil.example",
            "--dry-run",
        ])
    assert excinfo.value.code == 2
