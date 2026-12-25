"""Safe configuration and stdio proxying for external MCP plugins."""

from __future__ import annotations

import copy
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import time
from typing import Any

import yaml

from .adapters import HttpClient, HttpResponse
from .compiler import _kill_process_tree
from .remote_plugins import RemoteCatalogError


PROTOCOL_VERSION = "2024-11-05"
_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_TOOL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_ENV_KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_ALLOWED_CONFIG_KEYS = {
    "name",
    "command",
    "args",
    "env",
    "enabled",
    "timeout_seconds",
    "tools",
    "type",
    "url",
    "allowed_hosts",
}


class PluginConfigError(ValueError):
    """Raised when plugin configuration is invalid."""


class PluginError(RuntimeError):
    """Raised when a plugin process cannot complete a request."""


@dataclass(frozen=True)
class PluginConfig:
    name: str
    command: str
    args: tuple[str, ...] = ()
    env: tuple[tuple[str, str], ...] = ()
    enabled: bool = True
    timeout_seconds: float = 10.0
    tools: tuple[str, ...] | None = None


@dataclass(frozen=True)
class RemotePluginConfig:
    name: str
    url: str
    tools: tuple[str, ...] | None = None
    enabled: bool = True
    timeout_seconds: float = 10.0
    allowed_hosts: frozenset[str] | None = None
    http_client: HttpClient | None = None
    resolver: Callable[[str, int], Iterable[str]] | None = None


def _text(value: Any, label: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value) or "\x00" in value:
        raise PluginConfigError(f"{label} must be a string without null bytes")
    return value


def _parse_config(data: Any) -> list[PluginConfig | RemotePluginConfig]:
    if not isinstance(data, dict) or set(data) != {"mcp_servers"}:
        raise PluginConfigError("config must contain only the mcp_servers key")
    raw_servers = data["mcp_servers"]
    if not isinstance(raw_servers, list):
        raise PluginConfigError("mcp_servers must be a list")

    configs: list[PluginConfig | RemotePluginConfig] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_servers):
        label = f"mcp_servers[{index}]"
        if not isinstance(raw, dict):
            raise PluginConfigError(f"{label} must be an object")
        unknown = set(raw) - _ALLOWED_CONFIG_KEYS
        if unknown:
            raise PluginConfigError(f"{label} contains unsupported keys")
        if "name" not in raw:
            raise PluginConfigError(f"{label} requires name")

        name = _text(raw["name"], f"{label}.name")
        if not _NAME_PATTERN.fullmatch(name) or "__" in name:
            raise PluginConfigError(f"{label}.name has an invalid format")
        if name in seen:
            raise PluginConfigError(f"{label}.name must be unique")
        seen.add(name)

        plugin_type = raw.get("type", "stdio")
        if not isinstance(plugin_type, str) or plugin_type not in ("stdio", "remote"):
            raise PluginConfigError(f"{label}.type must be 'stdio' or 'remote'")

        if plugin_type == "stdio":
            if "command" not in raw:
                raise PluginConfigError(f"{label} requires command for stdio type")
            command = _text(raw["command"], f"{label}.command")

            raw_args = raw.get("args", [])
            if not isinstance(raw_args, list):
                raise PluginConfigError(f"{label}.args must be a list")
            args = tuple(_text(value, f"{label}.args[]", allow_empty=True) for value in raw_args)

            raw_env = raw.get("env", {})
            if not isinstance(raw_env, dict):
                raise PluginConfigError(f"{label}.env must be an object")
            env_items: list[tuple[str, str]] = []
            for key, value in raw_env.items():
                if not isinstance(key, str) or not _ENV_KEY_PATTERN.fullmatch(key):
                    raise PluginConfigError(f"{label}.env contains an invalid key")
                env_items.append((key, _text(value, f"{label}.env.{key}", allow_empty=True)))

            enabled = raw.get("enabled", True)
            if not isinstance(enabled, bool):
                raise PluginConfigError(f"{label}.enabled must be a boolean")
            timeout = raw.get("timeout_seconds", 10.0)
            if (
                isinstance(timeout, bool)
                or not isinstance(timeout, (int, float))
                or not math.isfinite(float(timeout))
                or timeout <= 0
                or timeout > 60
            ):
                raise PluginConfigError(f"{label}.timeout_seconds must be greater than 0 and at most 60")

            raw_tools = raw.get("tools")
            tools: tuple[str, ...] | None = None
            if raw_tools is not None:
                if not isinstance(raw_tools, list):
                    raise PluginConfigError(f"{label}.tools must be a list")
                tools = tuple(_text(value, f"{label}.tools[]") for value in raw_tools)
                if any(not _TOOL_PATTERN.fullmatch(tool) for tool in tools):
                    raise PluginConfigError(f"{label}.tools contains an invalid tool name")
                if len(tools) != len(set(tools)):
                    raise PluginConfigError(f"{label}.tools must be unique")

            configs.append(
                PluginConfig(
                    name=name,
                    command=command,
                    args=args,
                    env=tuple(env_items),
                    enabled=enabled,
                    timeout_seconds=float(timeout),
                    tools=tools,
                )
            )
        else:
            if "url" not in raw:
                raise PluginConfigError(f"{label} requires url for remote type")
            url = _text(raw["url"], f"{label}.url")

            enabled = raw.get("enabled", True)
            if not isinstance(enabled, bool):
                raise PluginConfigError(f"{label}.enabled must be a boolean")
            timeout = raw.get("timeout_seconds", 10.0)
            if (
                isinstance(timeout, bool)
                or not isinstance(timeout, (int, float))
                or not math.isfinite(float(timeout))
                or timeout <= 0
                or timeout > 60
            ):
                raise PluginConfigError(f"{label}.timeout_seconds must be greater than 0 and at most 60")

            raw_tools = raw.get("tools")
            tools: tuple[str, ...] | None = None
            if raw_tools is not None:
                if not isinstance(raw_tools, list):
                    raise PluginConfigError(f"{label}.tools must be a list")
                tools = tuple(_text(value, f"{label}.tools[]") for value in raw_tools)
                if any(not _TOOL_PATTERN.fullmatch(tool) for tool in tools):
                    raise PluginConfigError(f"{label}.tools contains an invalid tool name")
                if len(tools) != len(set(tools)):
                    raise PluginConfigError(f"{label}.tools must be unique")

            allowed_hosts: frozenset[str] | None = None
            allowed_hosts_raw = raw.get("allowed_hosts")
            if allowed_hosts_raw is not None:
                if not isinstance(allowed_hosts_raw, (list, tuple, set, frozenset)):
                    raise PluginConfigError(f"{label}.allowed_hosts must be a list of hosts")
                try:
                    from .remote_plugins import _normalize_allowed_hosts

                    allowed_hosts = _normalize_allowed_hosts(allowed_hosts_raw)
                except RemoteCatalogError as exc:
                    raise PluginConfigError(f"{label}.allowed_hosts: {exc}") from exc
            configs.append(
                RemotePluginConfig(
                    name=name,
                    url=url,
                    tools=tools,
                    enabled=enabled,
                    timeout_seconds=float(timeout),
                    allowed_hosts=allowed_hosts,
                )
            )
    return configs


def _plugin_environment(config: PluginConfig) -> dict[str, str]:
    env: dict[str, str] = {}
    for key in ("PATH", "PATHEXT", "SYSTEMROOT", "COMSPEC", "HOME", "USERPROFILE", "TEMP", "TMP", "LANG", "LC_ALL"):
        value = os.environ.get(key)
        if value is not None:
            env[key] = value
    env.update(dict(config.env))
    return env


def _validate_tool_result(result: Any) -> None:
    if not isinstance(result, dict) or not isinstance(result.get("content"), list):
        raise PluginError("plugin returned an invalid tool result")
    for item in result["content"]:
        if not isinstance(item, dict) or not isinstance(item.get("type"), str):
            raise PluginError("plugin returned an invalid tool result")
        if item["type"] == "text" and not isinstance(item.get("text"), str):
            raise PluginError("plugin returned an invalid tool result")
    if "isError" in result and not isinstance(result["isError"], bool):
        raise PluginError("plugin returned an invalid tool result")


class _PluginConnection:
    def __init__(self, config: PluginConfig) -> None:
        self.config = config
        self.process: subprocess.Popen[bytes] | None = None
        self.lines: queue.Queue = queue.Queue()
        self.reader: threading.Thread | None = None
        self.next_id = 0
        self._lock = threading.RLock()

    def start(self) -> None:
        with self._lock:
            if self.process is not None and self.process.poll() is None:
                return
            self.close()
            popen_kwargs: dict[str, Any] = {}
            if os.name == "nt":
                popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
            else:
                popen_kwargs["start_new_session"] = True
            self.process = subprocess.Popen(
                [self.config.command, *self.config.args],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=_plugin_environment(self.config),
                **popen_kwargs,
            )
            self.lines = queue.Queue()
            self.reader = threading.Thread(target=self._read_stdout, args=(self.process, self.lines), daemon=True)
            self.reader.start()
            try:
                self.request(
                    "initialize",
                    {
                        "protocolVersion": PROTOCOL_VERSION,
                        "capabilities": {},
                        "clientInfo": {"name": "omniresearch-plugin-client", "version": "0.1.0"},
                    },
                )
                self.notify("notifications/initialized", {})
            except Exception:
                self.close()
                raise

    def _read_stdout(self, process: subprocess.Popen[bytes], lines: queue.Queue) -> None:
        try:
            if process.stdout is not None:
                for line in process.stdout:
                    lines.put(line.decode("utf-8"))
        except Exception as exc:
            lines.put(exc)
        finally:
            lines.put(None)

    def _write_message(self, message: dict[str, Any]) -> None:
        with self._lock:
            if self.process is None or self.process.stdin is None:
                raise PluginError("plugin process is not running")
            try:
                self.process.stdin.write((json.dumps(message, ensure_ascii=True) + "\n").encode("utf-8"))
                self.process.stdin.flush()
            except (BrokenPipeError, OSError) as exc:
                raise PluginError("plugin process is not writable") from exc

    def notify(self, method: str, params: dict[str, Any]) -> None:
        with self._lock:
            self._write_message({"jsonrpc": "2.0", "method": method, "params": params})

    def request(self, method: str, params: dict[str, Any]) -> Any:
        with self._lock:
            return self._request_impl(method, params)

    def _request_impl(self, method: str, params: dict[str, Any]) -> Any:
        if self.process is None or self.process.stdin is None or self.process.poll() is not None:
            raise PluginError("plugin process is not running")
        self.next_id += 1
        request_id = self.next_id
        message = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        try:
            self._write_message(message)
        except PluginError:
            self.close()
            raise

        deadline = time.monotonic() + self.config.timeout_seconds
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise PluginError("plugin request timed out")
                try:
                    item = self.lines.get(timeout=remaining)
                except queue.Empty as exc:
                    raise PluginError("plugin request timed out") from exc
                if item is None:
                    raise PluginError("plugin process ended")
                if isinstance(item, Exception):
                    raise PluginError("plugin output could not be read")
                try:
                    response = json.loads(item)
                except json.JSONDecodeError as exc:
                    raise PluginError("plugin returned invalid JSON") from exc
                if not isinstance(response, dict):
                    continue
                if "method" in response:
                    if "id" in response:
                        self._write_message(
                            {
                                "jsonrpc": "2.0",
                                "id": response["id"],
                                "error": {"code": -32601, "message": "method not found"},
                            }
                        )
                    continue
                if response.get("id") != request_id:
                    continue
                if "error" in response:
                    error = response["error"]
                    code = error.get("code") if isinstance(error, dict) else None
                    if not isinstance(code, int):
                        code = None
                    raise PluginError(f"plugin returned JSON-RPC error {code}")
                if "result" not in response:
                    raise PluginError("plugin returned an invalid response")
                return response["result"]
        except Exception:
            self.close()
            raise

    def call_tool(self, remote_name: str, arguments: dict[str, Any]) -> Any:
        with self._lock:
            try:
                self.start()
                result = self.request("tools/call", {"name": remote_name, "arguments": arguments})
                _validate_tool_result(result)
                return result
            except Exception as exc:
                self.close()
                raise PluginError(f"plugin {self.config.name} call failed") from exc

    def close(self) -> None:
        with self._lock:
            self._close_impl()

    def _close_impl(self) -> None:
        process = self.process
        if process is not None:
            if process.poll() is None and process.stdin is not None:
                try:
                    process.stdin.write((json.dumps({"jsonrpc": "2.0", "method": "exit"}) + "\n").encode("utf-8"))
                    process.stdin.flush()
                except (BrokenPipeError, OSError):
                    pass
                try:
                    process.wait(timeout=0.2)
                except (subprocess.TimeoutExpired, OSError):
                    pass
            if process.poll() is None:
                _kill_process_tree(process)
            try:
                process.wait(timeout=1)
            except (subprocess.TimeoutExpired, OSError):
                pass
            for stream in (process.stdin, process.stdout):
                if stream is not None:
                    try:
                        stream.close()
                    except OSError:
                        pass
        if self.reader is not None:
            self.reader.join(timeout=1)
        self.process = None
        self.lines = queue.Queue()
        self.reader = None


class _RemotePluginConnection:
    """HTTP-backed connection for a remote MCP plugin."""

    def __init__(self, config: RemotePluginConfig, allowed_hosts: frozenset[str]) -> None:
        self.config = config
        self.allowed_hosts = allowed_hosts
        self.client: RemoteMcpClient | None = None
        self._lock = threading.RLock()

    def start(self) -> None:
        from .remote_mcp import RemoteMcpClient, RemoteMcpError
        from .remote_plugins import RemotePluginMetadata

        with self._lock:
            if self.client is not None:
                return
            metadata = RemotePluginMetadata(
                name=self.config.name,
                url=self.config.url,
                tools=self.config.tools,
                timeout_seconds=self.config.timeout_seconds,
                enabled=self.config.enabled,
            )
            self.client = RemoteMcpClient(
                plugin=metadata,
                allowed_hosts=self.allowed_hosts,
                http_client=self.config.http_client,
                resolver=self.config.resolver,
                timeout=self.config.timeout_seconds,
            )
            self.client.initialize()

    def request(self, method: str, params: dict[str, Any]) -> Any:
        with self._lock:
            if self.client is None:
                raise PluginError("remote plugin client is not started")
            return self.client.request(method, params)

    def call_tool(self, remote_name: str, arguments: dict[str, Any]) -> Any:
        with self._lock:
            if self.client is None:
                self.start()
            assert self.client is not None
            return self.client.call_tool(remote_name, arguments)

    def close(self) -> None:
        with self._lock:
            if self.client is not None:
                self.client.close()
                self.client = None


class PluginRegistry:
    def __init__(
        self,
        configs: list[PluginConfig | RemotePluginConfig] | tuple[PluginConfig | RemotePluginConfig, ...] = (),
    ) -> None:
        config_list = list(configs)
        names = [config.name for config in config_list]
        if len(names) != len(set(names)):
            raise PluginConfigError("plugin names must be unique")
        self._configs = {config.name: config for config in config_list}
        self._connections: dict[str, _PluginConnection | _RemotePluginConnection] = {}
        for config in config_list:
            if isinstance(config, RemotePluginConfig):
                allowed_hosts = config.allowed_hosts or frozenset()
                self._connections[config.name] = _RemotePluginConnection(config, allowed_hosts)
            else:
                self._connections[config.name] = _PluginConnection(config)
        self._definitions: list[dict[str, Any]] | None = None
        self._tool_map: dict[str, tuple[PluginConfig | RemotePluginConfig, str]] = {}
        self._errors: dict[str, str] = {}
        self._lock = threading.Lock()
        self._idle = threading.Condition(self._lock)
        self._active_calls: set[object] = set()
        self._closing = False
        self._closed = False
        self._close_error: BaseException | None = None
        self._local = threading.local()

    @classmethod
    def from_file(cls, path: str | Path) -> "PluginRegistry":
        try:
            content = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise PluginConfigError("plugin config could not be read") from exc
        try:
            data = yaml.safe_load(content)
        except yaml.YAMLError:
            raise PluginConfigError("plugin config YAML is invalid") from None
        return cls(_parse_config(data))

    def _ensure_discovered(self) -> None:
        """Check lifecycle state while the caller holds the registry lock."""
        if not self._lock.locked():
            raise RuntimeError("plugin registry lock is not held")
        if self._closed:
            raise PluginError("plugin registry is closed")
        if self._closing:
            raise PluginError("plugin registry is closing")
        self._ensure_discovered_impl()

    def _ensure_discovered_impl(self) -> None:
        if self._definitions is not None:
            return
        definitions: list[dict[str, Any]] = []
        tool_map: dict[str, tuple[PluginConfig | RemotePluginConfig, str]] = {}
        errors: dict[str, str] = {}
        for config in self._configs.values():
            if not config.enabled:
                continue
            connection = self._connections[config.name]
            try:
                connection.start()
                result = connection.request("tools/list", {})
                if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
                    raise PluginError("plugin returned an invalid tool list")
                allowed = set(config.tools) if config.tools is not None else None
                discovered: set[str] = set()
                plugin_definitions: list[dict[str, Any]] = []
                for tool in result["tools"]:
                    if not isinstance(tool, dict):
                        raise PluginError("plugin returned an invalid tool definition")
                    name = tool.get("name")
                    schema = tool.get("inputSchema")
                    if not isinstance(name, str) or not _TOOL_PATTERN.fullmatch(name) or not isinstance(schema, dict):
                        raise PluginError("plugin returned an invalid tool definition")
                    if allowed is not None and name not in allowed:
                        continue
                    full_name = f"{config.name}__{name}"
                    if full_name in tool_map:
                        raise PluginError("plugin tool names must be unique")
                    discovered.add(name)
                    plugin_definitions.append(
                        {
                            "name": full_name,
                            "description": f"Plugin {config.name}: {name}",
                            "inputSchema": schema,
                        }
                    )
                    tool_map[full_name] = (config, name)
                if allowed is not None and allowed - discovered:
                    raise PluginError("configured tool allowlist was not found")
                definitions.extend(plugin_definitions)
            except Exception:
                errors[config.name] = "discovery failed"
                connection.close()
                for full_name in list(tool_map):
                    if tool_map[full_name][0].name == config.name:
                        del tool_map[full_name]
        self._definitions = definitions
        self._tool_map = tool_map
        self._errors = errors

    def list_tools(self) -> list[dict[str, Any]]:
        with self._lock:
            self._ensure_discovered()
            assert self._definitions is not None
            return copy.deepcopy(self._definitions)

    def has_tool(self, name: str) -> bool:
        with self._lock:
            self._ensure_discovered()
            return name in self._tool_map

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        token = object()
        try:
            with self._lock:
                self._ensure_discovered()
                if name not in self._tool_map:
                    raise KeyError(f"unknown plugin tool: {name}")
                config, remote_name = self._tool_map[name]
                connection = self._connections[config.name]
                self._active_calls.add(token)
                active_tokens = getattr(self._local, "active_tokens", None)
                if active_tokens is None:
                    active_tokens = set()
                    self._local.active_tokens = active_tokens
                active_tokens.add(token)
            return connection.call_tool(remote_name, arguments)
        finally:
            with self._idle:
                self._active_calls.discard(token)
                active_tokens = getattr(self._local, "active_tokens", None)
                if active_tokens is not None:
                    active_tokens.discard(token)
                if not self._active_calls:
                    self._idle.notify_all()

    def errors(self) -> list[dict[str, str]]:
        with self._lock:
            self._ensure_discovered()
            return [{"plugin": name, "error": message} for name, message in sorted(self._errors.items())]

    def server_status(self) -> list[dict[str, Any]]:
        with self._lock:
            self._ensure_discovered()
            status: list[dict[str, Any]] = []
            for config in self._configs.values():
                if not config.enabled:
                    state = "disabled"
                elif config.name in self._errors:
                    state = "error"
                else:
                    state = "ready"
                tools = [
                    full_name
                    for full_name, (plugin, _) in self._tool_map.items()
                    if plugin.name == config.name
                ]
                status.append(
                    {
                        "name": config.name,
                        "enabled": config.enabled,
                        "status": state,
                        "tools": sorted(tools),
                        "timeout_seconds": config.timeout_seconds,
                    }
                )
            return status

    def close(self) -> None:
        with self._idle:
            if getattr(self._local, "active_tokens", None):
                raise PluginError("plugin registry cannot close during its own call")
            if self._closed:
                if self._close_error is not None:
                    raise PluginError("plugin registry close failed") from self._close_error
                return
            if self._closing:
                while self._closing:
                    self._idle.wait()
                if self._close_error is not None:
                    raise PluginError("plugin registry close failed") from self._close_error
                return
            try:
                self._closing = True
                while self._active_calls:
                    self._idle.wait()
                for connection in self._connections.values():
                    connection.close()
                self._definitions = None
                self._tool_map = {}
                self._errors = {}
            except BaseException as exc:
                self._close_error = exc
                raise
            finally:
                self._closed = True
                self._closing = False
                self._idle.notify_all()
