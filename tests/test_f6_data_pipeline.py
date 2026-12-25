"""Tests for F6.2 analysis, F6.3 multi-figure generation, and F6.4 tables/export bundling."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from omniresearch.analysis import analyze_dataset
from omniresearch.cli import main as cli_main
from omniresearch.dataset import load_dataset
from omniresearch.figures import make_dataset_figures


def _write_sample_csv(path: Path) -> Path:
    path.write_text(
        "group,score,latency_ms\n"
        "baseline,10,100\n"
        "baseline,12,120\n"
        "candidate,18,180\n"
        "candidate,20,200\n",
        encoding="utf-8",
    )
    return path


def test_analyze_dataset_computes_stats_correlations_and_groups(tmp_path: Path) -> None:
    dataset = load_dataset(_write_sample_csv(tmp_path / "sample.csv"))
    metrics = analyze_dataset(dataset)

    assert metrics["primary_numeric_column"] == "score"
    assert metrics["primary_group_column"] == "group"
    assert metrics["count"] == 4
    assert metrics["mean"] == 15.0
    assert metrics["descriptive"]["score"]["median"] == 15.0
    assert metrics["descriptive"]["score"]["iqr"] == 7.0
    assert metrics["descriptive"]["score"]["min"] == 10.0
    assert metrics["descriptive"]["score"]["max"] == 20.0
    assert metrics["correlations"]["score__latency_ms"] == 1.0
    assert metrics["group_summaries"]["group"]["baseline"]["numeric_means"]["score"] == 11.0
    assert metrics["group_summaries"]["group"]["candidate"]["numeric_means"]["score"] == 19.0
    assert len(metrics["summary_rows"]) == 2
    assert len(metrics["correlation_rows"]) == 1
    assert len(metrics["group_rows"]) == 2


def test_make_dataset_figures_emits_multiple_plots_and_metadata(tmp_path: Path) -> None:
    dataset = load_dataset(_write_sample_csv(tmp_path / "sample.csv"))
    metrics = analyze_dataset(dataset)
    figures_dir = tmp_path / "figures"

    generated = make_dataset_figures(dataset, metrics, figures_dir, topic="F6 test")
    kinds = {item["kind"] for item in generated}

    assert {"line", "histogram", "bar", "scatter"}.issubset(kinds)
    assert (figures_dir / "figures_index.json").is_file()
    assert (figures_dir / "reproduce_figures.py").is_file()
    for item in generated:
        assert (tmp_path / item["path"]).is_file()
        assert (tmp_path / item["pdf"]).is_file()
        assert (tmp_path / item["png"]).is_file()
        meta = json.loads((figures_dir / f"{item['id']}.json").read_text(encoding="utf-8"))
        assert meta["label"] == f"fig:{item['id']}"


def test_cli_paper_f6_end_to_end_and_export_bundle(tmp_path: Path) -> None:
    csv_path = _write_sample_csv(tmp_path / "sample.csv")
    out_dir = tmp_path / "runs"

    code = cli_main([
        "--mode",
        "paper",
        "--topic",
        "F6 full pipeline",
        "--run-id",
        "f6-run",
        "--output",
        str(out_dir),
        "--data-file",
        str(csv_path),
        "--formats",
        "md,tex,pdf,docx,pptx",
    ])
    assert code == 0

    run_dir = out_dir / "f6-run"
    metrics = json.loads((run_dir / "analysis" / "metrics.json").read_text(encoding="utf-8"))
    assert "descriptive" in metrics and "correlations" in metrics and "group_summaries" in metrics

    tables_index = json.loads((run_dir / "figures" / "tables_index.json").read_text(encoding="utf-8"))
    assert len(tables_index) >= 3
    for name in ("table_summary", "table_correlations", "table_groups"):
        assert (run_dir / "figures" / f"{name}.tex").is_file()
        assert "\\toprule" in (run_dir / "figures" / f"{name}.tex").read_text(encoding="utf-8")

    figures_index = json.loads((run_dir / "figures" / "figures_index.json").read_text(encoding="utf-8"))
    assert len(figures_index) >= 4

    export_dir = run_dir / "export"
    assert (export_dir / "paper.tex").is_file()
    assert (export_dir / "paper.pdf").is_file()
    assert (export_dir / "paper.docx").is_file()
    assert (export_dir / "slides.pptx").is_file()
    assert (export_dir / "references.bib").is_file()
    assert (export_dir / "figures" / "figure.pdf").is_file()
    assert (export_dir / "figures" / "figure_trend.pdf").is_file()

    tectonic = shutil.which("tectonic")
    if tectonic:
        compiled = subprocess.run(
            [tectonic, "paper.tex"],
            cwd=export_dir,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert compiled.returncode == 0, compiled.stderr
        assert (export_dir / "paper.pdf").is_file()
