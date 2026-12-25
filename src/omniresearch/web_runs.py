"""Read-only run summaries for the web backend (F4b).

Scans a runs root (the CLI ``--output`` directory) for per-run
``run_manifest.json`` and ``spec/research_spec.json`` files and builds
JSON-safe summaries. No writes, no network access, no LLM calls.

Manifests do not store topic or mode, so those come from the persisted
spec when available. Status is derived from stage records: any failed
stage means failed, a done S15 means done, otherwise running.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 1024 * 1024
RUN_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]+")
STAGE_DONE = "S15"
FIGURE_FILES = {
    "svg": "figures/figure.svg",
    "png": "figures/figure.png",
    "json": "figures/figure.json",
}
TABLE_FILES = {
    "table-csv": "figures/table.csv",
    "table-json": "figures/table.json",
    "table-md": "figures/table.md",
}
CONTENT_TYPES = {
    "svg": "image/svg+xml",
    "png": "image/png",
    "json": "application/json; charset=utf-8",
    "table-csv": "text/csv; charset=utf-8",
    "table-json": "application/json; charset=utf-8",
    "table-md": "text/markdown; charset=utf-8",
}
DETAIL_FILES = {
    "gates": "audit/gates.json",
    "quality": "literature/quality.json",
}
GRAPH_SOURCES = {
    "sections": "spec/research_spec.json",
    "sources": "literature/sources.json",
}
MAX_GRAPH_NODES = 64


def run_graph(root: Path, run_id: str) -> dict[str, Any] | None:
    """Build a research graph payload from actual run artifacts.

    The graph is deterministic and read-only. Nodes come from the spec
    sections (one per section plus a topic root) and from verified
    literature sources. Edges follow the spec ``depends_on`` order for
    sections and connect every source to the root. Missing artifacts
    simply yield fewer nodes; the shape stays valid.
    """

    summary = summarize_run(root, run_id)
    if summary is None:
        return None
    run_dir = _run_dir(root, run_id)
    assert run_dir is not None
    spec = _read_json(run_dir / "spec" / "research_spec.json") or {}
    sections = spec.get("sections") if isinstance(spec.get("sections"), list) else []
    topic = spec.get("topic") if isinstance(spec.get("topic"), str) else run_id

    nodes: list[dict[str, Any]] = [{"id": "topic", "label": topic, "kind": "topic"}]
    edges: list[dict[str, str]] = []
    section_index: dict[str, int] = {}
    for section in sections:
        if not isinstance(section, dict):
            continue
        section_id = section.get("id")
        if not isinstance(section_id, str) or not section_id or section_id in section_index:
            continue
        if len(nodes) >= MAX_GRAPH_NODES:
            break
        title = section.get("title") if isinstance(section.get("title"), str) else section_id
        section_index[section_id] = len(nodes)
        nodes.append({"id": f"section:{section_id}", "label": title, "kind": "section"})
    for section in sections:
        if not isinstance(section, dict):
            continue
        section_id = section.get("id")
        if not isinstance(section_id, str) or section_id not in section_index:
            continue
        depends = section.get("depends_on") if isinstance(section.get("depends_on"), list) else []
        for dep in depends:
            if isinstance(dep, str) and dep in section_index:
                edges.append({"from": f"section:{dep}", "to": f"section:{section_id}"})
            elif isinstance(dep, str) and dep == "topic":
                edges.append({"from": "topic", "to": f"section:{section_id}"})

    sources_payload = _read_json(run_dir / "literature" / "sources.json")
    if isinstance(sources_payload, list):
        source_items = sources_payload
    else:
        source_items = _read_json_list(run_dir / "literature" / "sources.json")
    source_count = 0
    for index, source in enumerate(source_items):
        if not isinstance(source, dict) or len(nodes) >= MAX_GRAPH_NODES:
            continue
        title = source.get("title") if isinstance(source.get("title"), str) else None
        if not title:
            continue
        node_id = f"source:{index}"
        nodes.append({"id": node_id, "label": title, "kind": "source"})
        edges.append({"from": node_id, "to": "topic"})
        source_count += 1

    gates = _read_json(run_dir / "audit" / "gates.json")
    gate_items = gates if isinstance(gates, dict) else {}
    gate_count = 0
    gate_passed = 0
    for gate_name, gate_result in gate_items.items():
        if not isinstance(gate_result, dict) or len(nodes) >= MAX_GRAPH_NODES:
            continue
        passed = gate_result.get("passed")
        if not isinstance(passed, bool):
            continue
        failures = gate_result.get("failures")
        failure_count = len(failures) if isinstance(failures, list) else 0
        node_id = f"gate:{gate_name}"
        nodes.append({"id": node_id, "label": gate_name, "kind": "gate", "passed": passed})
        edges.append({"from": "topic", "to": node_id})
        gate_count += 1
        if passed:
            gate_passed += 1
        elif failure_count:
            edges.append({"from": node_id, "to": "topic", "kind": "failure"})
    return {
        "id": run_id,
        "title": summary.get("title"),
        "mode": summary.get("mode"),
        "status": summary.get("status"),
        "nodes": nodes,
        "edges": edges,
        "counts": {
            "topics": 1,
            "sections": sum(1 for node in nodes if node["kind"] == "section"),
            "sources": source_count,
            "gates": gate_count,
            "gates_passed": gate_passed,
            "edges": len(edges),
        },
        "truncated": len(nodes) >= MAX_GRAPH_NODES,
    }


def run_detail(root: Path, run_id: str) -> dict[str, Any] | None:
    """Build the detail payload for one run, or None when unreadable.

    Extends the run summary with gate results, quality details, and a
    cost snapshot when present. All auxiliary files are read-only and
    fail closed; missing files become null fields.
    """

    summary = summarize_run(root, run_id)
    if summary is None:
        return None
    run_dir = _run_dir(root, run_id)
    assert run_dir is not None
    gates = _read_json(run_dir / "audit" / "gates.json")
    quality = _read_json(run_dir / "literature" / "quality.json")
    cost = _read_json(run_dir / "audit" / "cost_log.json")
    summary["gates"] = gates.get("gates") if isinstance(gates, dict) and isinstance(gates.get("gates"), dict) else (
        {key: value for key, value in gates.items() if isinstance(value, dict) and set(value) <= {"passed", "failures"}}
        if isinstance(gates, dict) else None
    )
    summary["quality_detail"] = {
        "aggregate": quality.get("aggregate"),
        "passed": quality.get("passed"),
        "threshold": quality.get("threshold"),
        "issues": quality.get("issues"),
    } if isinstance(quality, dict) else None
    summary["cost"] = cost if isinstance(cost, dict) else None
    return summary


def read_run_file(root: Path, run_id: str, relative: str) -> tuple[bytes, str] | None:
    """Read one allowlisted file from a run directory, fail-closed.

    Only paths in FIGURE_FILES and TABLE_FILES are served; the resolved
    path must stay inside the run directory. Returns
    (bytes, content_type) or None.
    """

    allowed = FIGURE_FILES | TABLE_FILES
    if relative not in allowed:
        return None
    run_dir = _run_dir(root, run_id)
    if run_dir is None:
        return None
    target = (run_dir / allowed[relative]).resolve()
    if run_dir not in target.parents:
        return None
    try:
        if not target.is_file() or target.stat().st_size > MAX_FILE_BYTES:
            return None
        data = target.read_bytes()
    except OSError:
        return None
    return data, CONTENT_TYPES[relative]


def _read_json(path: Path) -> dict[str, Any] | None:
    """Read a bounded JSON object, returning None on any failure."""

    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _read_json_list(path: Path) -> list[Any]:
    """Read a bounded JSON array, returning [] on any failure or non-array."""

    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return []
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def _run_dir(root: Path, run_id: str) -> Path | None:
    if not RUN_ID_PATTERN.fullmatch(run_id):
        return None
    run_dir = (root / run_id).resolve()
    if run_dir.parent != root or not run_dir.is_dir():
        return None
    return run_dir


def _status(stages: dict[str, Any]) -> str:
    if any(isinstance(value, dict) and value.get("status") == "failed" for value in stages.values()):
        return "failed"
    done = all(
        isinstance(value, dict) and value.get("status") in {"done", "skipped"}
        for value in stages.values()
    )
    s15 = stages.get(STAGE_DONE)
    if stages and done and isinstance(s15, dict) and s15.get("status") == "done":
        return "done"
    return "running"


def _quality(run_dir: Path) -> str:
    quality = _read_json(run_dir / "literature" / "quality.json")
    if quality is None:
        return "-"
    aggregate = quality.get("aggregate")
    if isinstance(aggregate, bool) or not isinstance(aggregate, (int, float)):
        return "-"
    return f"{float(aggregate):.2f}"


def summarize_run(root: Path, run_id: str) -> dict[str, Any] | None:
    """Build one detailed run summary, or None when the run is invalid or unreadable."""

    run_dir = _run_dir(root, run_id)
    if run_dir is None:
        return None
    manifest = _read_json(run_dir / "run_manifest.json")
    if manifest is None or manifest.get("run_id") != run_id:
        return None
    if not isinstance(manifest.get("artifacts", []), list):
        return None
    stages = manifest.get("stages")
    if not isinstance(stages, dict):
        stages = {}
    spec = _read_json(run_dir / "spec" / "research_spec.json") or {}
    artifacts = manifest.get("artifacts", [])
    return {
        "id": run_id,
        "title": spec.get("topic") if isinstance(spec.get("topic"), str) else run_id,
        "mode": spec.get("mode") if isinstance(spec.get("mode"), str) else "report",
        "status": _status(stages),
        "quality": _quality(run_dir),
        "artifact_count": len(artifacts),
        "stage_list": sorted(stages),
        "stages": stages,
        "artifacts": [
            {
                "path": item.get("path"),
                "kind": item.get("kind"),
                "produced_by_stage": item.get("produced_by_stage"),
                "size": item.get("size"),
            }
            for item in artifacts
            if isinstance(item, dict) and isinstance(item.get("path"), str)
        ],
    }


def run_list_summary(run: dict[str, Any]) -> dict[str, Any]:
    """Compact list shape for /api/runs, keeping artifacts as a count."""

    return {
        "id": run["id"],
        "title": run["title"],
        "mode": run["mode"],
        "status": run["status"],
        "quality": run["quality"],
        "artifacts": run["artifact_count"],
        "stages": run["stage_list"],
    }


def list_runs(root: str | os.PathLike[str]) -> list[dict[str, Any]]:
    """List compact run summaries sorted by run id; missing root yields []."""

    base = Path(root).resolve()
    if not base.is_dir():
        return []
    runs: list[dict[str, Any]] = []
    for child in sorted(base.iterdir(), key=lambda path: path.name):
        if not child.is_dir():
            continue
        summary = summarize_run(base, child.name)
        if summary is not None:
            runs.append(run_list_summary(summary))
    return runs
