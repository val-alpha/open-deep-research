import copy
import json

from omniresearch.cli import main
from omniresearch.pipeline import ResearchPipeline
from omniresearch.store import ArtifactStore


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
