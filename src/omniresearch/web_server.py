"""Minimal offline web backend for the M4 Web UI (F4a/F4b).

A stdlib-only HTTP server exposing a deterministic health check, the
run list, and a chat endpoint with an SSE streaming variant. It binds
to 127.0.0.1 by default, performs no network egress, and never calls
an LLM. The chat reply is deterministic so tests stay offline.

With runs_dir configured, /api/runs lists actual runs by reading each
run_manifest.json inside that directory instead of the built-in demo
data. Unreadable or invalid manifests are skipped.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .web_runs import RUN_ID_PATTERN, list_runs as list_manifest_runs, run_detail, run_graph, summarize_run
from .workflows import get_run_status, launch_run

MAX_RUN_BODY_BYTES = 1280 * 1024

MAX_BODY_BYTES = 64 * 1024
RUNS = [
    {"id": "bert-journal", "title": "BERT systematic review", "mode": "journal", "status": "done", "quality": "0.93"},
    {"id": "agents-report", "title": "AI agents report", "mode": "report", "status": "running", "quality": "-"},
    {"id": "bert-paper", "title": "BERT paper", "mode": "paper", "status": "failed", "quality": "-"},
]


def chat_reply(message: str) -> str:
    """Deterministic offline agent reply for a user message."""

    cleaned = " ".join(message.split())
    return f"Backend offline: menerima {len(cleaned)} karakter. {cleaned}"


def sse_events(message: str) -> list[str]:
    """Deterministic SSE event list streamed for a chat message."""

    reply = chat_reply(message)
    return [
        "event: start\ndata: {\"status\": \"started\"}\n\n",
        f"event: message\ndata: {json.dumps({'text': reply}, ensure_ascii=False)}\n\n",
        "event: done\ndata: {}\n\n",
    ]


class WebRequestHandler(BaseHTTPRequestHandler):
    server_version = "OmniResearchWeb/0.1"
    runs_dir: str | None = None

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "omniresearch-web"})
            return
        if path == "/api/runs":
            if self.runs_dir is not None:
                self._send_json(200, {"runs": list_manifest_runs(self.runs_dir), "source": "manifests"})
            else:
                self._send_json(200, {"runs": RUNS, "source": "demo"})
            return
        if path.startswith("/api/runs/"):
            parts = path[len("/api/runs/"):].split("/")
            if len(parts) == 3 and parts[1] == "figure" and parts[2] in ("svg", "png", "json", "table-csv", "table-json", "table-md"):
                if self.runs_dir is None:
                    self._send_json(404, {"error": "run not found"})
                    return
                from .web_runs import read_run_file

                served = read_run_file(Path(self.runs_dir), parts[0], parts[2])
                if served is None:
                    self._send_json(404, {"error": "run or figure not found"})
                    return
                body, content_type = served
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if len(parts) == 2 and parts[1] not in ("detail", "graph", "status"):
                self._send_json(404, {"error": "run not found"})
                return
            if len(parts) > 2:
                self._send_json(404, {"error": "run not found"})
                return
            run_id = parts[0]
            if self.runs_dir is None or not RUN_ID_PATTERN.fullmatch(run_id):
                self._send_json(404, {"error": "run not found"})
                return
            if len(parts) == 2 and parts[1] in ("detail", "graph", "status"):
                if parts[1] == "status":
                    try:
                        status_payload = get_run_status(run_id, Path(self.runs_dir))
                    except (FileNotFoundError, ValueError):
                        self._send_json(404, {"error": "run not found"})
                        return
                    ws_path = Path(self.runs_dir) / run_id / "audit" / "writer_status.json"
                    if ws_path.is_file():
                        try:
                            status_payload["writer_status"] = json.loads(ws_path.read_text(encoding="utf-8"))
                        except (OSError, json.JSONDecodeError):
                            pass
                    self._send_json(200, status_payload)
                    return
                if parts[1] == "graph":
                    graph = run_graph(Path(self.runs_dir), run_id)
                    if graph is None:
                        self._send_json(404, {"error": "run not found"})
                        return
                    self._send_json(200, graph)
                    return
                detail = run_detail(Path(self.runs_dir), run_id)
                if detail is None:
                    self._send_json(404, {"error": "run not found"})
                    return
                self._send_json(200, detail)
                return
            summary = summarize_run(Path(self.runs_dir), run_id)
            if summary is None:
                self._send_json(404, {"error": "run not found"})
                return
            self._send_json(200, summary)
            return
        if path == "/api/chat/stream":
            query = self.path.split("?", 1)[1] if "?" in self.path else ""
            message = _query_param(query, "message")
            if message is None:
                self._send_json(400, {"error": "message query parameter is required"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            for event in sse_events(message):
                self.wfile.write(event.encode("utf-8"))
            return
        self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path == "/api/runs":
            self._handle_launch_run()
            return
        if path != "/api/chat":
            self._send_json(404, {"error": "not found"})
            return
        length_header = self.headers.get("Content-Length")
        try:
            length = int(length_header or "0")
        except ValueError:
            self._send_json(400, {"error": "invalid Content-Length"})
            return
        if length <= 0 or length > MAX_BODY_BYTES:
            self._send_json(400, {"error": "request body must be between 1 and 65536 bytes"})
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "request body must be valid JSON"})
            return
        if not isinstance(payload, dict) or set(payload) != {"message"}:
            self._send_json(400, {"error": "request must contain only the message key"})
            return
        message = payload["message"]
        if not isinstance(message, str) or not message.strip():
            self._send_json(400, {"error": "message must be a non-empty string"})
            return
        self._send_json(200, {"reply": chat_reply(message)})

    def _handle_launch_run(self) -> None:
        if self.runs_dir is None:
            self._send_json(400, {"error": "runs_dir is not configured"})
            return
        length_header = self.headers.get("Content-Length")
        try:
            length = int(length_header or "0")
        except ValueError:
            self._send_json(400, {"error": "invalid Content-Length"})
            return
        if length <= 0 or length > MAX_RUN_BODY_BYTES:
            self._send_json(400, {"error": f"request body must be between 1 and {MAX_RUN_BODY_BYTES} bytes"})
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "request body must be valid JSON"})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "request body must be a JSON object"})
            return
        allowed_keys = {
            "mode",
            "topic",
            "run_id",
            "language",
            "source_language",
            "data",
            "dataset_content",
            "dataset_filename",
            "formats",
            "academic_sections",
            "venue",
            "use_native_class",
            "reporting_guideline",
            "authors",
            "keywords",
            "declarations",
            "min_papers",
            "fulltext_records",
            "live",
            "max_sources",
            "writer_model",
            "writer_endpoint",
        }
        unknown = set(payload) - allowed_keys
        if unknown:
            self._send_json(400, {"error": f"unknown keys: {sorted(unknown)}"})
            return
        topic = payload.get("topic")
        mode = payload.get("mode", "report")
        if not isinstance(topic, str) or not topic.strip():
            self._send_json(400, {"error": "topic must be a non-empty string"})
            return
        try:
            result = launch_run(
                mode=mode,
                topic=topic.strip(),
                run_id=payload.get("run_id"),
                runs_dir=self.runs_dir,
                language=payload.get("language", "en"),
                source_language=payload.get("source_language", "auto"),
                data=payload.get("data"),
                dataset_content=payload.get("dataset_content"),
                dataset_filename=payload.get("dataset_filename", "upload.csv"),
                formats=payload.get("formats"),
                academic_sections=bool(payload.get("academic_sections", True)),
                venue=payload.get("venue", "none"),
                use_native_class=bool(payload.get("use_native_class", False)),
                reporting_guideline=payload.get("reporting_guideline", "auto"),
                authors=payload.get("authors"),
                keywords=payload.get("keywords"),
                declarations=payload.get("declarations"),
                min_papers=int(payload.get("min_papers", 1)),
                fulltext_records=payload.get("fulltext_records"),
                live=bool(payload.get("live", False)),
                max_sources=int(payload.get("max_sources", 5)),
                writer_model=payload.get("writer_model"),
                writer_endpoint=payload.get("writer_endpoint"),
            )
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
            return
        except Exception as exc:
            self._send_json(500, {"error": f"run failed: {exc}"})
            return
        self._send_json(201, result)


def _query_param(query: str, name: str) -> str | None:
    for pair in query.split("&"):
        if not pair:
            continue
        key, _, value = pair.partition("=")
        if key == name and value:
            return value.replace("+", " ").replace("%20", " ")
    return None


class WebServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(host: str = "127.0.0.1", port: int = 8765, runs_dir: str | None = None) -> WebServer:
    handler = type("BoundWebRequestHandler", (WebRequestHandler,), {"runs_dir": runs_dir})
    return WebServer((host, port), handler)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        prog="omni-web",
        description="Serve the M4 Web UI backend (health, runs, chat SSE) on localhost",
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    parser.add_argument(
        "--runs-dir",
        default=None,
        help="Directory containing run_manifest.json files; /api/runs lists real runs instead of demo data",
    )
    args = parser.parse_args(argv)
    if not args.host.startswith("127."):
        parser.error("host must be a loopback address (127.x.x.x)")
    if not (0 < args.port < 65536):
        parser.error("port must be between 1 and 65535")
    if args.runs_dir is not None and not Path(args.runs_dir).is_dir():
        parser.error("--runs-dir must be an existing directory")
    server = create_server(args.host, args.port, runs_dir=args.runs_dir)
    print(f"omni-web listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
