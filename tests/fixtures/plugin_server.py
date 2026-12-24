"""Minimal external MCP stdio server used only by plugin tests."""

import json
import os
from pathlib import Path
import sys
import threading
import time


output_lock = threading.Lock()


def send(message):
    with output_lock:
        sys.stdout.write(json.dumps(message, ensure_ascii=True) + "\n")
        sys.stdout.flush()


def result(message_id, payload, is_error=False):
    send(
        {
            "jsonrpc": "2.0",
            "id": message_id,
            "result": {
                "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=True)}],
                "isError": is_error,
            },
        }
    )


def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        message = json.loads(line)
        method = message.get("method")
        if method == "exit":
            marker = os.environ.get("FAKE_PLUGIN_EXIT_MARKER")
            if marker:
                Path(marker).write_text("exit", encoding="utf-8")
            break
        if method == "initialize":
            if os.environ.get("FAKE_PLUGIN_SEND_ROOTS") == "1":
                send({"jsonrpc": "2.0", "id": message.get("id"), "method": "roots/list", "params": {}})
                for response_line in sys.stdin:
                    response = json.loads(response_line)
                    if response.get("id") == message.get("id") and "error" in response:
                        break
            send(
                {
                    "jsonrpc": "2.0",
                    "id": message.get("id"),
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "fake-plugin", "version": "1.0.0"},
                    },
                }
            )
            continue
        if method == "tools/list":
            schema = {
                "type": "object",
                "properties": {"value": {"type": "string"}},
                "additionalProperties": True,
            }
            send(
                {
                    "jsonrpc": "2.0",
                    "id": message.get("id"),
                    "result": {
                        "tools": [
                            {"name": "echo", "description": "Echo arguments", "inputSchema": schema},
                            {"name": "env", "description": "Read test environment", "inputSchema": schema},
                            {"name": "sleep", "description": "Sleep briefly", "inputSchema": schema},
                            {"name": "badshape", "description": "Return invalid shape", "inputSchema": schema},
                            {"name": "hidden", "description": "Not allowed", "inputSchema": schema},
                        ]
                    },
                }
            )
            continue
        if method == "tools/call":
            params = message.get("params") or {}
            name = params.get("name")
            arguments = params.get("arguments") or {}
            if name == "echo":
                delay = arguments.get("delay", 0)
                if isinstance(delay, (int, float)) and not isinstance(delay, bool) and delay > 0:
                    def delayed_result():
                        time.sleep(delay)
                        result(message.get("id"), {"arguments": arguments})

                    threading.Thread(target=delayed_result, daemon=True).start()
                else:
                    result(message.get("id"), {"arguments": arguments})
            elif name == "env":
                result(
                    message.get("id"),
                    {
                        "visible": os.environ.get("PLUGIN_VISIBLE"),
                        "parent_secret": os.environ.get("F5_PARENT_SECRET"),
                    },
                )
            elif name == "sleep":
                time.sleep(2)
                result(message.get("id"), {"slept": True})
            elif name == "badshape":
                send({"jsonrpc": "2.0", "id": message.get("id"), "result": "not-an-mcp-result"})
            elif name == "hidden":
                result(message.get("id"), {"hidden": True})
            else:
                result(message.get("id"), {"error": "unknown tool"}, is_error=True)


if __name__ == "__main__":
    main()
