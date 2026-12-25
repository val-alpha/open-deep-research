"""Offline plugin installation planning from a validated remote catalog.

This module turns validated catalog metadata into registry-ready remote
plugin configuration and a renderable YAML document. It performs no
network access and executes no plugin code. Installation to disk is an
explicit caller action and is not part of this increment.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import Any

import yaml

from .plugins import PluginConfigError, RemotePluginConfig, _parse_config
from .remote_plugins import (
    RemoteCatalogError,
    RemotePluginMetadata,
    _normalize_allowed_hosts,
    _validate_url,
)


class PluginInstallError(ValueError):
    """Raised when a plugin installation plan is invalid."""


def plan_remote_install(
    metadata: RemotePluginMetadata,
    allowed_hosts: set[str] | frozenset[str],
) -> RemotePluginConfig:
    """Convert catalog metadata into a validated RemotePluginConfig."""

    if not isinstance(metadata, RemotePluginMetadata):
        raise PluginInstallError("metadata must be RemotePluginMetadata")
    normalized_hosts = _normalize_allowed_hosts(allowed_hosts)
    try:
        url = _validate_url(metadata.url, normalized_hosts, "plugin URL")
    except RemoteCatalogError as exc:
        raise PluginInstallError(str(exc)) from exc

    raw = {
        "name": metadata.name,
        "type": "remote",
        "url": url,
        "enabled": metadata.enabled,
        "timeout_seconds": metadata.timeout_seconds,
        "allowed_hosts": sorted(normalized_hosts),
    }
    if metadata.tools is not None:
        raw["tools"] = list(metadata.tools)
    try:
        configs = _parse_config({"mcp_servers": [raw]})
    except PluginConfigError as exc:
        raise PluginInstallError(str(exc)) from exc
    if len(configs) != 1 or not isinstance(configs[0], RemotePluginConfig):
        raise PluginInstallError("installation plan did not produce one remote config")
    return configs[0]


def plan_catalog_install(
    entries: list[RemotePluginMetadata],
    allowed_hosts: set[str] | frozenset[str],
) -> list[RemotePluginConfig]:
    """Plan installation for every catalog entry, failing closed on duplicates."""

    if not isinstance(entries, list):
        raise PluginInstallError("entries must be a list")
    configs: list[RemotePluginConfig] = []
    seen: set[str] = set()
    for entry in entries:
        config = plan_remote_install(entry, allowed_hosts)
        if config.name in seen:
            raise PluginInstallError(f"duplicate plugin name: {config.name}")
        seen.add(config.name)
        configs.append(config)
    return configs


def _yaml_value(value: Any) -> Any:
    if isinstance(value, frozenset):
        return sorted(value)
    if isinstance(value, tuple):
        return list(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise PluginInstallError("YAML values must be finite")
        return value
    return value


def render_install_yaml(configs: list[RemotePluginConfig]) -> str:
    """Render registry configuration without executing or installing anything."""

    if not isinstance(configs, list) or not configs:
        raise PluginInstallError("configs must be a non-empty list")
    servers: list[dict[str, Any]] = []
    seen: set[str] = set()
    for config in configs:
        if not isinstance(config, RemotePluginConfig):
            raise PluginInstallError("configs must contain RemotePluginConfig")
        if config.name in seen:
            raise PluginInstallError(f"duplicate plugin name: {config.name}")
        seen.add(config.name)
        entry: dict[str, Any] = {
            "name": config.name,
            "type": "remote",
            "url": config.url,
            "enabled": config.enabled,
            "timeout_seconds": config.timeout_seconds,
        }
        if config.tools is not None:
            entry["tools"] = list(config.tools)
        if config.allowed_hosts is not None:
            entry["allowed_hosts"] = sorted(config.allowed_hosts)
        servers.append({key: _yaml_value(value) for key, value in entry.items()})
    try:
        return yaml.safe_dump({"mcp_servers": servers}, allow_unicode=True, sort_keys=False)
    except yaml.YAMLError as exc:
        raise PluginInstallError("could not render installation YAML") from exc

def write_install_yaml(
    configs: list[RemotePluginConfig],
    target: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    """Write the rendered registry YAML to an explicit target file.

    The write is atomic within the target directory and fails closed when
    the destination already exists, is a symlink, or escapes the directory.
    No plugin is installed or executed by this function.
    """
    if not isinstance(configs, list) or not configs:
        raise PluginInstallError("configs must be a non-empty list")
    if not isinstance(overwrite, bool):
        raise PluginInstallError("overwrite must be a boolean")
    destination = Path(target)
    if destination.name != "mcp_servers.yaml":
        raise PluginInstallError("target must be named mcp_servers.yaml")
    parent = destination.parent
    if not parent.is_dir():
        raise PluginInstallError("target parent directory must already exist")
    if parent.is_symlink():
        raise PluginInstallError("target parent symlink is not allowed")
    if destination.is_symlink():
        raise PluginInstallError("target symlink is not allowed")
    if destination.exists() and not overwrite:
        raise PluginInstallError("target already exists; set overwrite to replace it")
    if os.path.realpath(parent) != str(parent.resolve()):
        raise PluginInstallError("target parent path must resolve directly")
    if os.path.realpath(destination) != str(destination.resolve()):
        raise PluginInstallError("target path must resolve directly")
    if destination.parent.resolve() != destination.resolve().parent:
        raise PluginInstallError("target must live directly inside its parent")
    text = render_install_yaml(configs)
    temporary = parent / (destination.name + ".tmp")
    if temporary.is_symlink():
        raise PluginInstallError("temporary symlink is not allowed")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    except OSError as exc:
        try:
            if temporary.exists() and not temporary.is_symlink():
                temporary.unlink()
        except OSError:
            pass
        raise PluginInstallError("could not write installation YAML") from exc
    return destination
