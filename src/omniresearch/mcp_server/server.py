"""Minimal MCP-compatible tool registry facade."""

from typing import Any

from ..tools import build_default_registry

registry = build_default_registry()


def list_tools() -> list[str]:
    return registry.names()


def call_tool(name: str, **kwargs: Any) -> Any:
    return registry.call(name, **kwargs)
