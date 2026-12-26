"""MCP JSON-RPC stdio server for OmniResearch tools."""

from __future__ import annotations

import json
import os
import sys
from typing import Any, TextIO

from ..plugins import PluginConfigError, PluginRegistry
from ..tools import ToolRegistry, build_default_registry
from ..workflows import generate_journal, generate_paper, get_run_artifact, get_run_status, run_research


registry = build_default_registry()
registry.register("run_research", run_research)
registry.register("generate_paper", generate_paper)
registry.register("generate_journal", generate_journal)
registry.register("get_run_status", get_run_status)
registry.register("get_run_artifact", get_run_artifact)
PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "omni-core", "version": "0.1.0"}
TOOL_INPUT_SCHEMAS = {
    "run_research": {
        "type": "object",
        "properties": {
            "topic": {"type": "string"},
            "run_id": {"type": "string"},
            "runs_dir": {"type": "string"},
            "language": {"type": "string"},
            "formats": {"type": "array", "items": {"type": "string"}},
            "venue": {"type": "string"},
            "use_native_class": {"type": "boolean"},
            "reporting_guideline": {"type": "string"},
            "authors": {"type": "array", "items": {"type": "object"}},
            "keywords": {"type": "array", "items": {"type": "string"}},
            "declarations": {"type": "object"},
            "min_papers": {"type": "integer"},
            "fulltext_records": {"type": "array", "items": {"type": "object"}},
            "live": {"type": "boolean"},
            "max_sources": {"type": "integer"},
            "writer_model": {"type": "string"},
            "writer_endpoint": {"type": "string"},
        },
        "required": ["topic"],
        "additionalProperties": False,
    },
    "generate_paper": {
        "type": "object",
        "properties": {
            "topic": {"type": "string"},
            "run_id": {"type": "string"},
            "runs_dir": {"type": "string"},
            "language": {"type": "string"},
            "data": {"type": "array", "items": {"type": "number"}},
            "data_file": {"type": "string"},
            "dataset_content": {"type": "string"},
            "dataset_filename": {"type": "string"},
            "formats": {"type": "array", "items": {"type": "string"}},
            "venue": {"type": "string"},
            "use_native_class": {"type": "boolean"},
            "reporting_guideline": {"type": "string"},
            "authors": {"type": "array", "items": {"type": "object"}},
            "keywords": {"type": "array", "items": {"type": "string"}},
            "declarations": {"type": "object"},
            "min_papers": {"type": "integer"},
            "fulltext_records": {"type": "array", "items": {"type": "object"}},
            "live": {"type": "boolean"},
            "max_sources": {"type": "integer"},
            "writer_model": {"type": "string"},
            "writer_endpoint": {"type": "string"},
        },
        "required": ["topic"],
        "additionalProperties": False,
    },
    "generate_journal": {
        "type": "object",
        "properties": {
            "topic": {"type": "string"},
            "run_id": {"type": "string"},
            "runs_dir": {"type": "string"},
            "language": {"type": "string"},
            "data": {"type": "array", "items": {"type": "number"}},
            "data_file": {"type": "string"},
            "dataset_content": {"type": "string"},
            "dataset_filename": {"type": "string"},
            "formats": {"type": "array", "items": {"type": "string"}},
            "venue": {"type": "string"},
            "use_native_class": {"type": "boolean"},
            "reporting_guideline": {"type": "string"},
            "authors": {"type": "array", "items": {"type": "object"}},
            "keywords": {"type": "array", "items": {"type": "string"}},
            "declarations": {"type": "object"},
            "min_papers": {"type": "integer"},
            "fulltext_records": {"type": "array", "items": {"type": "object"}},
            "live": {"type": "boolean"},
            "max_sources": {"type": "integer"},
            "writer_model": {"type": "string"},
            "writer_endpoint": {"type": "string"},
        },
        "required": ["topic"],
        "additionalProperties": False,
    },
    "get_run_status": {
        "type": "object",
        "properties": {"run_id": {"type": "string"}, "runs_dir": {"type": "string"}},
        "required": ["run_id"],
        "additionalProperties": False,
    },
    "get_run_artifact": {
        "type": "object",
        "properties": {
            "run_id": {"type": "string"},
            "artifact_path": {"type": "string"},
            "runs_dir": {"type": "string"},
        },
        "required": ["run_id", "artifact_path"],
        "additionalProperties": False,
    },
    "search_web": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "num_results": {"type": "integer"}},
        "required": ["query"],
        "additionalProperties": False,
    },
    "search_literature": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}},
        "required": ["query"],
        "additionalProperties": False,
    },
    "fetch_fulltext": {
        "type": "object",
        "properties": {"source": {"type": "string"}},
        "required": ["source"],
        "additionalProperties": False,
    },
    "compile_tex": {
        "type": "object",
        "properties": {
            "source": {"type": "string"},
            "output_path": {"type": "string"},
            "engine": {"type": "string"},
        },
        "required": ["source"],
        "additionalProperties": False,
    },
}


def list_tools() -> list[str]:
    return registry.names()


def call_tool(name: str, **kwargs: Any) -> Any:
    return registry.call(name, **kwargs)


def _error(message_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": message_id, "error": {"code": code, "message": message}}


class McpServer:
    """Minimal MCP server speaking newline-delimited JSON-RPC over stdio."""

    def __init__(
        self,
        tool_registry: ToolRegistry | None = None,
        plugin_registry: PluginRegistry | None = None,
    ) -> None:
        self.registry = tool_registry or registry
        self.plugins = plugin_registry

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return _error(message.get("id") if isinstance(message, dict) else None, -32600, "invalid request")
        method = message.get("method")
        message_id = message.get("id")
        if method == "exit" or (isinstance(method, str) and method.startswith("notifications/")):
            return None
        if method == "initialize":
            result = {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            }
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": self._tool_definitions()}
            if self.plugins is not None:
                errors = self.plugins.errors()
                if errors:
                    result["pluginErrors"] = errors
        elif method == "plugins/list":
            result = {"servers": self.plugins.server_status() if self.plugins is not None else []}
        elif method == "tools/call":
            params = message.get("params")
            if params is None:
                params = {}
            if not isinstance(params, dict):
                if message_id is None:
                    return None
                return _error(message_id, -32602, "invalid params")
            result = self._call_tool(params)
        elif method == "shutdown":
            result = None
        else:
            if message_id is None:
                return None
            return _error(message_id, -32601, f"method not found: {method}")
        if message_id is None:
            return None
        return {"jsonrpc": "2.0", "id": message_id, "result": result}

    def _tool_definitions(self) -> list[dict[str, Any]]:
        definitions = [
            {
                "name": name,
                "description": f"OmniResearch tool: {name}",
                "inputSchema": TOOL_INPUT_SCHEMAS.get(name, {
                    "type": "object",
                    "properties": {},
                    "additionalProperties": True,
                }),
            }
            for name in self.registry.names()
        ]
        if self.plugins is not None:
            definitions.extend(self.plugins.list_tools())
        return definitions

    def _call_tool(self, params: dict[str, Any]) -> dict[str, Any]:
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(arguments, dict):
            return {
                "content": [{"type": "text", "text": "invalid tool name or arguments"}],
                "isError": True,
            }
        if self.plugins is not None and self.plugins.has_tool(name):
            try:
                return self.plugins.call_tool(name, arguments)
            except Exception as exc:
                return {"content": [{"type": "text", "text": str(exc)}], "isError": True}
        try:
            result = self.registry.call(name, **arguments)
        except Exception:
            return {"content": [{"type": "text", "text": "tool call failed"}], "isError": True}
        is_error = isinstance(result, dict) and (
            result.get("isError") is True or result.get("status") in {"error", "failed"}
        )
        return {
            "content": [
                {
                    "type": "text",
                    "text": json.dumps(result, ensure_ascii=False, default=str),
                }
            ],
            "isError": is_error,
        }

    def serve_stdio(self, stdin: TextIO | None = None, stdout: TextIO | None = None) -> None:
        if stdin is None or stdout is None:
            _configure_standard_streams()
        input_stream = stdin or sys.stdin
        output_stream = stdout or sys.stdout
        try:
            for line in input_stream:
                if not line.strip():
                    continue
                message: dict[str, Any] | None = None
                try:
                    message = json.loads(line)
                except json.JSONDecodeError:
                    response = _error(None, -32700, "parse error")
                else:
                    response = self.handle(message)
                if response is not None:
                    output_stream.write(json.dumps(response, ensure_ascii=True, default=str) + "\n")
                    output_stream.flush()
                if isinstance(message, dict) and message.get("method") == "exit":
                    break
        finally:
            self.close()

    def close(self) -> None:
        if self.plugins is not None:
            self.plugins.close()


def _configure_standard_streams() -> None:
    for stream in (sys.stdin, sys.stdout):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def _plugins_from_environment() -> PluginRegistry:
    configured = os.environ.get("OMNIRESEARCH_MCP_CONFIG")
    if not configured:
        return PluginRegistry()
    return PluginRegistry.from_file(configured)


def main() -> int:
    try:
        plugins = _plugins_from_environment()
    except PluginConfigError as exc:
        print(f"plugin config error: {exc}", file=sys.stderr)
        return 2
    McpServer(plugin_registry=plugins).serve_stdio()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
