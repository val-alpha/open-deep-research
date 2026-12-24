import copy
import json

import pytest

from omniresearch.cli import _numbers, main
from omniresearch.pipeline import ResearchPipeline
from omniresearch.store import ArtifactStore
from omniresearch.templates import render_conference_tex


def test_golden_runs_have_artifacts_and_consistent_manuscript(spec_factory, valid_context, tmp_path, pipeline_factory):
    outputs = []
    for mode in ("report", "paper", "journal"):
        context = copy.deepcopy(valid_context)
        context["export_formats"] = ["md", "tex"]
        result = pipeline_factory(ArtifactStore(tmp_path / mode), context).run(
            spec_factory(run_id=f"golden-{mode}", mode=mode)
        )
        assert result["status"] == "done"
        run_dir = tmp_path / mode / f"golden-{mode}"
        assert (run_dir / "manuscript" / "paper.md").exists()
        assert (run_dir / "audit" / "gates.json").exists()
        assert json.loads((run_dir / "audit" / "run_summary.json").read_text(encoding="utf-8"))["status"] == "done"
        outputs.append((run_dir / "manuscript" / "paper.md").read_text(encoding="utf-8"))
    assert outputs[0] == outputs[1] == outputs[2]


def test_negative_export_format_is_rejected(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["export_formats"] = ["unknown"]
    result = pipeline_factory(ArtifactStore(tmp_path), context).run(spec_factory())
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S14"


def test_empty_formats_uses_default_exports(tmp_path, capsys):
    status = main([
        "--mode", "report",
        "--run-id", "empty-formats",
        "--output", str(tmp_path),
        "--formats", "",
    ])

    assert status == 0
    assert "done" in capsys.readouterr().out
    assert (tmp_path / "empty-formats" / "export" / "paper.md").exists()
    assert (tmp_path / "empty-formats" / "export" / "paper.tex").exists()


def test_numbers_parser():
    assert _numbers("1,2.5,3") == [1.0, 2.5, 3.0]
    with pytest.raises(ValueError, match="comma-separated"):
        _numbers("not-a-number")
    for value in ("nan", "inf", "-inf"):
        with pytest.raises(ValueError, match="finite"):
            _numbers(value)


def test_demo_paper_uses_requested_data_and_renders_markdown_pdf(tmp_path):
    status = main([
        "--mode", "paper",
        "--run-id", "demo-custom-data",
        "--output", str(tmp_path),
        "--data", "5,6,7",
        "--formats", "md,tex,pdf",
    ])

    assert status == 0
    run_dir = tmp_path / "demo-custom-data"
    values = json.loads((run_dir / "data" / "values.json").read_text(encoding="utf-8"))
    assert values == {"values": [5.0, 6.0, 7.0]}
    from pypdf import PdfReader
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(run_dir / "export" / "paper.pdf")).pages)
    assert "Introduction" in text
    assert "\\documentclass" not in text


def test_conference_tex_preserves_markdown_table_content():
    tex = render_conference_tex(
        "# Introduction\n\n| A | B |\n| --- | --- |\n| one | two |\n",
        title="Test",
        references=False,
    )

    assert "one" in tex
    assert "two" in tex
    assert "| A | B |" in tex
