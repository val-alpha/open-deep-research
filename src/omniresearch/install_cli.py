"""Offline plugin installation CLI.

This module exposes a separate argparse subcommand for installing remote
plugins from an already validated catalog snapshot. It does not modify the
report CLI and performs no network access.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .install import (
    PluginInstallError,
    plan_catalog_install,
    write_install_yaml,
)
from .plugins import PluginConfigError, RemotePluginConfig
from .remote_plugins import RemoteCatalogError, RemotePluginMetadata


def _load_catalog_snapshot(path: str | Path) -> list[RemotePluginMetadata]:
    """Load catalog entries from a local JSON snapshot without fetching."""

    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise PluginInstallError("catalog snapshot could not be read") from exc
    except json.JSONDecodeError as exc:
        raise PluginInstallError("catalog snapshot is invalid JSON") from exc
    if not isinstance(raw, dict) or set(raw) != {"plugins"} or not isinstance(raw["plugins"], list):
        raise PluginInstallError("catalog snapshot schema is invalid")

    entries: list[RemotePluginMetadata] = []
    for index, item in enumerate(raw["plugins"]):
        if not isinstance(item, dict):
            raise PluginInstallError(f"plugins[{index}] must be an object")
        try:
            entry = RemotePluginMetadata(
                name=item["name"],
                url=item["url"],
                description=item.get("description", ""),
                version=item.get("version", ""),
                tools=tuple(item["tools"]) if item.get("tools") is not None else None,
                timeout_seconds=float(item.get("timeout_seconds", 10.0)),
                enabled=bool(item.get("enabled", True)),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise PluginInstallError(f"plugins[{index}] is invalid") from exc
        entries.append(entry)
    return entries


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni-install",
        description="Install remote MCP plugins from a local catalog snapshot",
    )
    parser.add_argument("--catalog", required=True, help="Path to a local catalog JSON snapshot")
    parser.add_argument("--output-dir", required=True, help="Existing directory for mcp_servers.yaml")
    parser.add_argument(
        "--allowed-hosts",
        required=True,
        help="Comma-separated allowlist of plugin hosts",
    )
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing an existing file")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    hosts = [host.strip() for host in args.allowed_hosts.split(",") if host.strip()]
    if not hosts:
        parser.error("--allowed-hosts must not be empty")
    try:
        entries = _load_catalog_snapshot(args.catalog)
        configs = plan_catalog_install(entries, set(hosts))
        target = Path(args.output_dir) / "mcp_servers.yaml"
        write_install_yaml(configs, target, overwrite=args.overwrite)
    except (PluginInstallError, PluginConfigError, RemoteCatalogError) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(str(target))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
