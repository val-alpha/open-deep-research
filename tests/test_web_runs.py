"""Tests for run summaries backing /api/runs (F4b)."""

import json
from pathlib import Path

from omniresearch.web_runs import list_runs, run_list_summary, summarize_run


def make_run(root: Path, run_id: str, *, topic="Topik uji", mode="report", stages=None, artifacts=None, aggregate=None):
    run_dir = root / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"run_id": run_id, "artifacts": artifacts or [], "stages": stages or {}}
    (run_dir / "run_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    if topic is not None:
        spec_dir = run_dir / "spec"
        spec_dir.mkdir(exist_ok=True)
        spec = {"topic": topic, "mode": mode, "sections": [{"id": "intro"}]}
        (spec_dir / "research_spec.json").write_text(json.dumps(spec), encoding="utf-8")
    if aggregate is not None:
        lit = run_dir / "literature"
        lit.mkdir(exist_ok=True)
        quality = {"threshold": 0.6, "aggregate": aggregate, "passed": aggregate >= 0.6, "issues": []}
        (lit / "quality.json").write_text(json.dumps(quality), encoding="utf-8")
    return run_dir


ALL_DONE = {f"S{i}": {"status": "done"} for i in range(1, 16)}
RUNNING = {"S1": {"status": "done"}, "S2": {"status": "done"}}


def test_summarize_run_full_journal_done(tmp_path):
    make_run(
        tmp_path, "demo-journal",
        topic="BERT review", mode="journal",
        stages=ALL_DONE, aggregate=0.93,
        artifacts=[{"path": "report.md", "kind": "text", "produced_by_stage": "S10", "size": 12}],
    )
    summary = summarize_run(tmp_path, "demo-journal")
    assert summary is not None
    assert summary["id"] == "demo-journal"
    assert summary["title"] == "BERT review"
    assert summary["mode"] == "journal"
    assert summary["status"] == "done"
    assert summary["quality"] == "0.93"
    assert summary["artifact_count"] == 1
    assert summary["artifacts"][0]["path"] == "report.md"


def test_summarize_run_status_variants(tmp_path):
    make_run(tmp_path, "run-failed", stages={"S1": {"status": "done"}, "S2": {"status": "failed", "error": "gate"}})
    make_run(tmp_path, "run-running", stages=RUNNING)
    assert summarize_run(tmp_path, "run-failed")["status"] == "failed"
    assert summarize_run(tmp_path, "run-running")["status"] == "running"


def test_summarize_run_without_spec_falls_back(tmp_path):
    make_run(tmp_path, "bare", topic=None, stages=RUNNING)
    summary = summarize_run(tmp_path, "bare")
    assert summary["title"] == "bare"
    assert summary["mode"] == "report"
    assert summary["quality"] == "-"


def test_summarize_run_rejects_invalid(tmp_path):
    (tmp_path / "bad name!").mkdir()
    (tmp_path / "no-manifest").mkdir()
    broken = tmp_path / "run-broken"
    broken.mkdir()
    (broken / "run_manifest.json").write_text("{not json", encoding="utf-8")
    mismatch = tmp_path / "run-mismatch"
    mismatch.mkdir()
    (mismatch / "run_manifest.json").write_text(json.dumps({"run_id": "other"}), encoding="utf-8")
    traversal = tmp_path / ".."
    assert summarize_run(tmp_path, "bad name!") is None
    assert summarize_run(tmp_path, "no-manifest") is None
    assert summarize_run(tmp_path, "run-broken") is None
    assert summarize_run(tmp_path, "run-mismatch") is None
    assert summarize_run(tmp_path, "..") is None


def test_list_runs_sorted_and_compact(tmp_path):
    make_run(tmp_path, "beta", stages=ALL_DONE, aggregate=0.8)
    make_run(tmp_path, "alpha", stages=RUNNING)
    (tmp_path / "not-a-run").mkdir()
    runs = list_runs(tmp_path)
    assert [r["id"] for r in runs] == ["alpha", "beta"]
    compact = runs[0]
    assert compact["status"] == "running"
    assert compact["artifacts"] == 0
    assert compact["stages"] == ["S1", "S2"]
    assert "artifacts_list" not in compact
    full = summarize_run(tmp_path, "beta")
    assert run_list_summary(full)["artifacts"] == 0


def test_list_runs_missing_root(tmp_path):
    assert list_runs(tmp_path / "missing") == []
