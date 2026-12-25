"""Offline plugin installation CLI.

This module exposes a separate argparse subcommand for installing remote
plugins from an already validated catalog snapshot. It does not modify the
report CLI and performs no network access.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import yaml

from .install import (
    PluginInstallError,
    plan_catalog_install,
    write_install_yaml,
)
from .plugins import PluginConfig, PluginConfigError, RemotePluginConfig, _parse_config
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


def _snapshot_from_remote(
    catalog_url: str,
    allowed_hosts: set[str],
) -> list[RemotePluginMetadata]:
    """Fetch and validate a remote catalog through RemotePluginCatalog."""

    from .remote_plugins import RemotePluginCatalog

    catalog = RemotePluginCatalog(catalog_url, allowed_hosts)
    try:
        return catalog.fetch()
    except RemoteCatalogError as exc:
        raise PluginInstallError(f"remote catalog fetch failed: {exc}") from exc


def _write_snapshot(path: str | Path, entries: list[RemotePluginMetadata]) -> None:
    """Write validated catalog entries as a local JSON snapshot."""

    payload = {
        "plugins": [
            {
                "name": entry.name,
                "url": entry.url,
                "description": entry.description,
                "version": entry.version,
                "tools": list(entry.tools) if entry.tools is not None else None,
                "timeout_seconds": entry.timeout_seconds,
                "enabled": entry.enabled,
            }
            for entry in entries
        ]
    }
    target = Path(path)
    try:
        target.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        raise PluginInstallError("catalog snapshot could not be written") from exc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni-install",
        description="Install remote MCP plugins from a local or remote catalog",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--catalog", help="Path to a local catalog JSON snapshot")
    source.add_argument("--catalog-url", help="HTTPS URL of a remote catalog to fetch")
    parser.add_argument("--output-dir", required=True, help="Existing directory for mcp_servers.yaml")
    parser.add_argument(
        "--allowed-hosts",
        required=True,
        help="Comma-separated allowlist of plugin hosts",
    )
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing an existing file")
    parser.add_argument(
        "--snapshot-out",
        help="Optional path to save the validated catalog as a local JSON snapshot",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the installation plan as JSON without writing any file",
    )
    return parser


def check_installed(
    installed_yaml: str | Path,
    snapshot: str | Path,
    allowed_hosts: set[str],
) -> dict[str, object]:
    """Compare an installed mcp_servers.yaml against a catalog snapshot."""
    expected_entries = _load_catalog_snapshot(snapshot)
    return check_installed_entries(installed_yaml, expected_entries, allowed_hosts)


def check_installed_entries(
    installed_yaml: str | Path,
    expected_entries: list[RemotePluginMetadata],
    allowed_hosts: set[str],
) -> dict[str, object]:
    """Compare an installed mcp_servers.yaml against catalog entries.

    Accepting entries directly lets callers compare against a remote
    catalog fetched through RemotePluginCatalog without writing a
    snapshot file first.
    """
    try:
        data = yaml.safe_load(Path(installed_yaml).read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise PluginInstallError("installed config could not be read") from exc
    except yaml.YAMLError as exc:
        raise PluginInstallError("installed config YAML is invalid") from exc
    try:
        installed = _parse_config(data)
    except PluginConfigError as exc:
        raise PluginInstallError(f"installed config is invalid: {exc}") from exc
    expected = plan_catalog_install(expected_entries, allowed_hosts)

    expected_map = {config.name: config for config in expected}
    installed_map = {config.name: config for config in installed}
    missing = sorted(set(expected_map) - set(installed_map))
    extra = sorted(set(installed_map) - set(expected_map))
    mismatched: list[str] = []
    for name in sorted(set(expected_map) & set(installed_map)):
        expected_config = expected_map[name]
        installed_config = installed_map[name]
        if expected_config.__class__ is not installed_config.__class__:
            mismatched.append(name)
            continue
        if isinstance(expected_config, PluginConfig):
            if expected_config.command != installed_config.command:
                mismatched.append(name)
                continue
        if (
            expected_config.url != installed_config.url
            or expected_config.tools != installed_config.tools
            or expected_config.enabled != installed_config.enabled
            or expected_config.timeout_seconds != installed_config.timeout_seconds
            or expected_config.allowed_hosts != installed_config.allowed_hosts
        ):
            mismatched.append(name)
    healthy = not missing and not extra and not mismatched
    return {
        "healthy": healthy,
        "missing": missing,
        "extra": extra,
        "mismatched": mismatched,
    }


def uninstall_plugins(
    installed_yaml: str | Path,
    names: list[str],
    *,
    dry_run: bool = False,
) -> list[str]:
    """Remove named remote plugins from an installed mcp_servers.yaml.

    The file is re-validated, updated, and rewritten atomically through
    a temporary file. Unknown names fail closed. Other entries are
    preserved unchanged. Returns the names that would be removed; with
    dry_run=True nothing is written.
    """
    if not isinstance(dry_run, bool):
        raise PluginInstallError("dry_run must be a boolean")
    if not names or not all(isinstance(name, str) and name for name in names):
        raise PluginInstallError("names must be a non-empty list of strings")
    if len(names) != len(set(names)):
        raise PluginInstallError("names must not contain duplicates")
    path = Path(installed_yaml)
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        raise PluginInstallError("installed config could not be read") from exc
    except yaml.YAMLError as exc:
        raise PluginInstallError("installed config YAML is invalid") from exc
    try:
        configs = _parse_config(data)
    except PluginConfigError as exc:
        raise PluginInstallError(f"installed config is invalid: {exc}") from exc
    existing_names = {config.name for config in configs}
    unknown = [name for name in names if name not in existing_names]
    if unknown:
        raise PluginInstallError(f"unknown plugin names: {unknown}")
    name_set = set(names)
    remaining_servers = [entry for entry in data["mcp_servers"] if entry.get("name") not in name_set]
    if not remaining_servers:
        raise PluginInstallError("cannot remove the last plugin from the config")
    if dry_run:
        return sorted(names)
    text = yaml.safe_dump({"mcp_servers": remaining_servers}, allow_unicode=True, sort_keys=False)
    parent = path.parent
    temporary = parent / (path.name + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except OSError as exc:
        try:
            if temporary.exists() and not temporary.is_symlink():
                temporary.unlink()
        except OSError:
            pass
        raise PluginInstallError("could not rewrite the installation config") from exc
    return sorted(names)


def build_uninstall_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni-uninstall",
        description="Remove named plugins from an installed mcp_servers.yaml",
    )
    parser.add_argument("--installed", required=True, help="Path to the installed mcp_servers.yaml")
    parser.add_argument("names", nargs="+", help="Plugin names to remove")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and list the plugins that would be removed without writing",
    )
    return parser


def uninstall_main(argv: list[str] | None = None) -> int:
    parser = build_uninstall_parser()
    args = parser.parse_args(argv)
    try:
        removed = uninstall_plugins(args.installed, args.names, dry_run=args.dry_run)
    except (PluginInstallError, PluginConfigError, RemoteCatalogError) as exc:
        parser.exit(2, f"error: {exc}\n")
    if args.dry_run:
        print(",".join(removed) + " (dry-run: nothing written)")
    else:
        print(",".join(removed))
    return 0


def summarize_registry_config(installed_yaml: str | Path) -> list[dict[str, object]]:
    """Load an installed config and summarize each plugin without discovery."

    The file is validated through _parse_config and PluginRegistry so a
    malformed or duplicate config fails closed. No plugin process is
    started and no network request is made.
    """
    from .plugins import PluginRegistry

    registry = PluginRegistry.from_file(installed_yaml)
    try:
        summary: list[dict[str, object]] = []
        for config in registry._configs.values():
            entry: dict[str, object] = {
                "name": config.name,
                "type": "remote" if isinstance(config, RemotePluginConfig) else "stdio",
                "enabled": config.enabled,
                "tools_declared": list(config.tools) if config.tools is not None else None,
            }
            if isinstance(config, RemotePluginConfig):
                entry["url"] = config.url
                entry["allowed_hosts"] = sorted(config.allowed_hosts or frozenset())
            else:
                entry["command"] = config.command
            summary.append(entry)
        return summary
    finally:
        registry.close()


def build_registry_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni-registry",
        description="Summarize an installed plugin config without discovery",
    )
    parser.add_argument("--installed", required=True, help="Path to the installed mcp_servers.yaml")
    return parser


def registry_main(argv: list[str] | None = None) -> int:
    parser = build_registry_parser()
    args = parser.parse_args(argv)
    try:
        summary = summarize_registry_config(args.installed)
    except (PluginInstallError, PluginConfigError, RemoteCatalogError) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(json.dumps(summary, indent=2))
    return 0


def build_doctor_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="omni-doctor",
        description="Compare an installed plugin config against a catalog snapshot or remote catalog",
    )
    parser.add_argument("--installed", required=True, help="Path to the installed mcp_servers.yaml")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--snapshot", help="Path to the catalog JSON snapshot")
    source.add_argument(
        "--catalog-url",
        help="Fetch and validate a remote catalog through RemotePluginCatalog instead of a local snapshot",
    )
    parser.add_argument(
        "--allowed-hosts",
        required=True,
        help="Comma-separated allowlist of plugin hosts",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    hosts = [host.strip() for host in args.allowed_hosts.split(",") if host.strip()]
    if not hosts:
        parser.error("--allowed-hosts must not be empty")
    try:
        if args.dry_run:
            if args.catalog_url is not None:
                parser.exit(2, "error: --dry-run does not fetch a remote catalog; use --catalog with a local snapshot\n")
            entries = _load_catalog_snapshot(args.catalog)
        elif args.catalog_url is not None:
            entries = _snapshot_from_remote(args.catalog_url, set(hosts))
            if args.snapshot_out is not None:
                _write_snapshot(args.snapshot_out, entries)
        else:
            entries = _load_catalog_snapshot(args.catalog)
        configs = plan_catalog_install(entries, set(hosts))
        target = Path(args.output_dir) / "mcp_servers.yaml"
        if args.dry_run:
            plan = [
                {
                    "name": config.name,
                    "url": config.url,
                    "tools": list(config.tools) if config.tools is not None else None,
                    "enabled": config.enabled,
                    "timeout_seconds": config.timeout_seconds,
                    "allowed_hosts": sorted(config.allowed_hosts or frozenset()),
                }
                for config in configs
            ]
            print(json.dumps({"dry_run": True, "target": str(target), "plugins": plan}, indent=2))
            return 0
        write_install_yaml(configs, target, overwrite=args.overwrite)
    except (PluginInstallError, PluginConfigError, RemoteCatalogError) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(str(target))
    return 0


def doctor_main(argv: list[str] | None = None) -> int:
    parser = build_doctor_parser()
    args = parser.parse_args(argv)
    hosts = [host.strip() for host in args.allowed_hosts.split(",") if host.strip()]
    if not hosts:
        parser.error("--allowed-hosts must not be empty")
    try:
        if args.catalog_url is not None:
            entries = _snapshot_from_remote(args.catalog_url, set(hosts))
            report = check_installed_entries(args.installed, entries, set(hosts))
        else:
            report = check_installed(args.installed, args.snapshot, set(hosts))
    except (PluginInstallError, PluginConfigError, RemoteCatalogError) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(json.dumps(report, sort_keys=True))
    return 0 if report["healthy"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
