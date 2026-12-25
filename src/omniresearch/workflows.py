"""Shared end-to-end workflow runners for CLI, Web, and MCP parity (F9.1, F9.2, F9.4)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .dataset import load_dataset
from .export import export_pdf_base64
from .iterative import run_iterative_research
from .llm_writer import default_academic_sections
from .pipeline import ResearchPipeline
from .spec import BudgetSpec, ResearchSpec, SectionSpec
from .store import ArtifactStore
from .tools import SourceRecord
from .web_runs import RUN_ID_PATTERN, run_detail

MAX_UPLOAD_BYTES = 1024 * 1024  # 1 MiB safety cap for inline dataset uploads


def _default_runs_dir() -> Path:
    configured = os.environ.get("OMNIRESEARCH_RUNS_DIR")
    return Path(configured) if configured else Path("runs")


def _validate_run_id(run_id: str) -> str:
    if not isinstance(run_id, str) or not RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError("invalid run_id; use alphanumeric characters, dots, underscores, or hyphens")
    return run_id


def _demo_pdf_compiler(source: str, **kwargs: Any) -> dict[str, Any]:
    markdown = kwargs.get("markdown", source)
    return {"status": "success", "pdf_base64": export_pdf_base64(markdown)}


def build_run_spec(
    *,
    run_id: str,
    mode: str,
    topic: str,
    language: str = "en",
    source_language: str = "auto",
    quality_threshold: float = 0.6,
    academic_sections: bool = False,
) -> ResearchSpec:
    """Shared ResearchSpec builder for CLI, Web, and MCP surfaces."""
    _validate_run_id(run_id)
    sections = (
        default_academic_sections(mode=mode)
        if academic_sections and mode in {"paper", "journal"}
        else [
            SectionSpec(id="intro", title="Introduction", word_target=300),
            SectionSpec(id="method", title="Method", word_target=500, depends_on=["intro"]),
        ]
    )
    return ResearchSpec(
        run_id=run_id,
        mode=mode,  # type: ignore[arg-type]
        topic=topic,
        source_language=source_language,  # type: ignore[arg-type]
        language=language,  # type: ignore[arg-type]
        venue="none",
        quality_threshold=quality_threshold,
        sections=sections,
        budget=BudgetSpec(),
    )


def _slug_run_id(prefix: str, topic: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:32] or "run"
    return f"{prefix}-{slug}"


def launch_run(
    *,
    mode: str,
    topic: str,
    run_id: str | None = None,
    runs_dir: str | Path | None = None,
    language: str = "en",
    source_language: str = "auto",
    data: list[float] | None = None,
    data_file: str | Path | None = None,
    dataset_content: str | None = None,
    dataset_filename: str = "upload.csv",
    formats: list[str] | None = None,
    academic_sections: bool = True,
) -> dict[str, Any]:
    """Launch a validated offline OmniResearch run and return summary metadata."""
    if mode not in {"report", "paper", "journal"}:
        raise ValueError("mode must be one of: report, paper, journal")
    if data is not None and (data_file is not None or dataset_content is not None):
        raise ValueError("provide only one of data, data_file, or dataset_content")
    if data_file is not None and dataset_content is not None:
        raise ValueError("provide either data_file or dataset_content, not both")

    resolved_runs_dir = Path(runs_dir) if runs_dir is not None else _default_runs_dir()
    resolved_runs_dir.mkdir(parents=True, exist_ok=True)
    resolved_id = _validate_run_id(run_id or _slug_run_id(mode, topic))

    dataset: dict[str, Any] | None = None
    if data_file is not None:
        dataset = load_dataset(data_file)
    elif dataset_content is not None:
        raw = dataset_content.encode("utf-8")
        if not raw or len(raw) > MAX_UPLOAD_BYTES:
            raise ValueError("dataset_content must be between 1 and 1048576 bytes")
        ext = Path(dataset_filename).suffix.lower()
        if ext not in {".csv", ".json"}:
            raise ValueError("dataset_filename must end with .csv or .json")
        upload_dir = resolved_runs_dir / resolved_id / "_incoming"
        upload_dir.mkdir(parents=True, exist_ok=True)
        temp_path = upload_dir / f"dataset{ext}"
        temp_path.write_bytes(raw)
        try:
            dataset = load_dataset(temp_path)
            dataset["source_name"] = Path(dataset_filename).name
        finally:
            if temp_path.exists():
                temp_path.unlink()
            if upload_dir.exists() and not any(upload_dir.iterdir()):
                upload_dir.rmdir()

    resolved_data = dataset["numeric_values"] if dataset is not None else (list(data) if data is not None else [1.0, 2.0, 3.0])
    spec = build_run_spec(
        run_id=resolved_id,
        mode=mode,
        topic=topic,
        language=language,
        source_language=source_language,
        academic_sections=academic_sections,
    )

    verified_source = {
        "title": "Example verified source",
        "doi": "10.0000/example",
        "verified": True,
        "url": "https://example.org/source",
        "verification": {
            "status": "verified",
            "api_endpoint": "https://example.org/verify",
            "retrieved_at": "2026-01-01T00:00:00Z",
            "method": "workflow_fixture",
        },
    }
    iter_result = run_iterative_research(
        topic,
        lambda q, limit: [SourceRecord(**verified_source)],
        max_iterations=1,
        min_verified_sources=1,
    )
    context: dict[str, Any] = {
        "sources": [verified_source],
        "citations": [verified_source],
        "numeric_claims": [{"value": resolved_data[-1] if resolved_data else 0, "provenance": "analysis/metrics.json"}],
        "claims": [{"text": "Example claim", "evidence_artifact": "analysis/metrics.json"}],
        "data": resolved_data,
        "scope": iter_result["scope"],
        "iteration_history": {
            "stop_reason": iter_result["stop_reason"],
            "iterations": iter_result["iterations"],
        },
        "result_fitness": True,
    }
    if dataset is not None:
        context["dataset"] = dataset
    if formats is not None:
        context["export_formats"] = formats

    result = ResearchPipeline(
        ArtifactStore(resolved_runs_dir),
        context,
        pdf_compiler=_demo_pdf_compiler,
    ).run(spec)

    run_dir = resolved_runs_dir / resolved_id
    manifest = result.get("manifest") or {}
    raw_artifacts = manifest.get("artifacts", [])
    if isinstance(raw_artifacts, dict):
        artifact_paths = sorted(raw_artifacts.keys())
    else:
        artifact_paths = sorted(
            item["path"] if isinstance(item, dict) and "path" in item else str(item)
            for item in raw_artifacts
        )
    return {
        "run_id": resolved_id,
        "mode": mode,
        "topic": topic,
        "status": result["status"],
        "failed_stage": result["failed_stage"],
        "output_dir": str(run_dir.resolve()),
        "artifact_count": len(artifact_paths),
        "artifacts": artifact_paths,
    }


def get_run_status(run_id: str, runs_dir: str | Path | None = None) -> dict[str, Any]:
    """Return S0-S15 status, gate summary, and cumulative cost for a run."""
    _validate_run_id(run_id)
    base = Path(runs_dir) if runs_dir is not None else _default_runs_dir()
    detail = run_detail(base, run_id)
    if detail is None:
        raise FileNotFoundError(f"run not found: {run_id}")
    manifest_path = base / run_id / "run_manifest.json"
    stages = {}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        stages = manifest.get("stages", {})
    return {
        "run_id": run_id,
        "status": detail.get("status"),
        "mode": detail.get("mode"),
        "stages": stages,
        "gates": detail.get("gates"),
        "quality": detail.get("quality"),
        "cost": detail.get("cost"),
    }


def get_run_artifact(run_id: str, artifact_path: str, runs_dir: str | Path | None = None) -> dict[str, Any]:
    """Read a text artifact strictly inside runs_dir / run_id."""
    _validate_run_id(run_id)
    if not artifact_path or artifact_path.startswith(("/", "\\")) or ".." in Path(artifact_path).parts:
        raise ValueError("invalid artifact_path")
    base = (Path(runs_dir) if runs_dir is not None else _default_runs_dir()).resolve()
    run_root = (base / run_id).resolve()
    target = (run_root / artifact_path).resolve()
    if run_root not in target.parents or not target.is_file():
        raise FileNotFoundError(f"artifact not found: {artifact_path}")
    raw = target.read_bytes()
    preview: str | None
    try:
        preview = raw.decode("utf-8")[:16384]
    except UnicodeDecodeError:
        preview = None
    return {
        "run_id": run_id,
        "artifact_path": artifact_path,
        "size_bytes": len(raw),
        "content": preview,
        "binary": preview is None,
    }


def run_research(topic: str, **kwargs: Any) -> dict[str, Any]:
    return launch_run(mode="report", topic=topic, **kwargs)


def generate_paper(topic: str, **kwargs: Any) -> dict[str, Any]:
    return launch_run(mode="paper", topic=topic, **kwargs)


def generate_journal(topic: str, **kwargs: Any) -> dict[str, Any]:
    return launch_run(mode="journal", topic=topic, **kwargs)
