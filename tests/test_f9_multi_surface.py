"""Tests for F9.1 MCP workflow tools, F9.2/F9.3 omni-web run launcher & status, and F9.4 spec parity."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from urllib import error, request

import pytest

from omniresearch.mcp_server.server import McpServer
from omniresearch.web_server import create_server
from omniresearch.workflows import build_run_spec


def _post_json(url: str, payload: dict) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def _get_json(url: str) -> tuple[int, dict]:
    try:
        with request.urlopen(url, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_build_run_spec_academic_parity() -> None:
    spec = build_run_spec(
        run_id="parity-paper",
        mode="paper",
        topic="Unified workflows",
        language="id",
        academic_sections=True,
    )
    assert spec.mode == "paper"
    assert spec.language == "id"
    assert [s.id for s in spec.sections] == [
        "abstract",
        "intro", "related_work",
        "method",
        "results",
        "discussion",
        "conclusion",
    ]


def test_mcp_high_level_workflow_tools(tmp_path: Path) -> None:
    server = McpServer()
    listed = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = {item["name"] for item in listed["result"]["tools"]}
    assert {
        "run_research",
        "generate_paper",
        "generate_journal",
        "get_run_status",
        "get_run_artifact",
    }.issubset(names)

    csv_text = "group,score,latency\nbase,10,100\ncand,18,160\n"
    paper_res = server.handle({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "generate_paper",
            "arguments": {
                "topic": "MCP Auto Paper",
                "run_id": "mcp-paper",
                "runs_dir": str(tmp_path),
                "dataset_content": csv_text,
                "dataset_filename": "bench.csv",
                "formats": ["md", "tex", "pdf"],
            },
        },
    })
    assert paper_res["result"]["isError"] is False
    paper_payload = json.loads(paper_res["result"]["content"][0]["text"])
    assert paper_payload["status"] == "done"
    assert "data/dataset_snapshot.json" in paper_payload["artifacts"]
    assert "figures/figures_index.json" in paper_payload["artifacts"]
    assert "literature/iterations.json" in paper_payload["artifacts"]

    status_res = server.handle({
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "get_run_status",
            "arguments": {"run_id": "mcp-paper", "runs_dir": str(tmp_path)},
        },
    })
    assert status_res["result"]["isError"] is False
    status_payload = json.loads(status_res["result"]["content"][0]["text"])
    assert status_payload["mode"] == "paper"
    assert "S0" in status_payload["stages"]

    artifact_res = server.handle({
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {
            "name": "get_run_artifact",
            "arguments": {
                "run_id": "mcp-paper",
                "artifact_path": "analysis/metrics.json",
                "runs_dir": str(tmp_path),
            },
        },
    })
    assert artifact_res["result"]["isError"] is False
    artifact_payload = json.loads(artifact_res["result"]["content"][0]["text"])
    assert "descriptive" in artifact_payload["content"]

    traversal_res = server.handle({
        "jsonrpc": "2.0",
        "id": 5,
        "method": "tools/call",
        "params": {
            "name": "get_run_artifact",
            "arguments": {
                "run_id": "mcp-paper",
                "artifact_path": "../secret.txt",
                "runs_dir": str(tmp_path),
            },
        },
    })
    assert traversal_res["result"]["isError"] is True


def test_web_server_launch_run_and_status_polling(tmp_path: Path) -> None:
    server = create_server("127.0.0.1", 0, runs_dir=str(tmp_path))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        bad_code, bad_body = _post_json(f"{base}/api/runs", {"topic": "", "mode": "paper"})
        assert bad_code == 400
        assert "error" in bad_body

        csv_text = "group,score\nA,5\nB,9\n"
        status_code, created = _post_json(
            f"{base}/api/runs",
            {
                "mode": "paper",
                "topic": "Web Launched Paper",
                "run_id": "web-paper",
                "dataset_content": csv_text,
                "dataset_filename": "scores.csv",
                "formats": ["md", "tex", "pdf"],
            },
        )
        assert status_code == 201, created
        assert created["run_id"] == "web-paper"
        assert created["status"] == "done"

        poll_code, polled = _get_json(f"{base}/api/runs/web-paper/status")
        assert poll_code == 200
        assert polled["run_id"] == "web-paper"
        assert "S15" in polled["stages"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
