import copy
import json

from omniresearch.pipeline import ResearchPipeline
from omniresearch.store import ArtifactStore


def test_report_skips_optional_data_stages(spec_factory, valid_context, tmp_path):
    context = copy.deepcopy(valid_context)
    context["data"] = []
    result = ResearchPipeline(ArtifactStore(tmp_path), context).run(spec_factory())
    assert result["status"] == "done"
    stages = result["manifest"]["stages"]
    assert stages["S7"]["status"] == "skipped"
    assert stages["S8"]["status"] == "skipped"
    assert stages["S11"]["status"] == "done"


def test_paper_export_and_journal_prisma(spec_factory, valid_context, tmp_path):
    paper_context = copy.deepcopy(valid_context)
    paper_context["export_formats"] = ["md", "tex", "pdf", "docx", "pptx"]
    paper = ResearchPipeline(ArtifactStore(tmp_path / "paper"), paper_context).run(spec_factory(run_id="paper", mode="paper"))
    assert paper["status"] == "done"
    for name in ("paper.pdf", "paper.docx", "slides.pptx"):
        assert (tmp_path / "paper" / "paper" / "export" / name).exists()
    journal = ResearchPipeline(ArtifactStore(tmp_path / "journal"), copy.deepcopy(valid_context)).run(
        spec_factory(run_id="journal", mode="journal")
    )
    assert journal["status"] == "done"
    assert (tmp_path / "journal" / "journal" / "literature" / "prisma_flow.json").exists()
    assert (tmp_path / "journal" / "journal" / "literature" / "prisma_checklist.md").exists()


def test_gate_failure_is_not_silently_dropped(spec_factory, valid_context, tmp_path):
    context = copy.deepcopy(valid_context)
    context["citations"] = [{"title": "Unverified", "verified": False}]
    result = ResearchPipeline(ArtifactStore(tmp_path), context, max_review_rounds=0).run(spec_factory())
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"
    gates = json.loads((tmp_path / "test-run" / "audit" / "gates.json").read_text(encoding="utf-8"))
    assert gates["citation"]["passed"] is False


def test_numeric_provenance_is_enforced(spec_factory, valid_context, tmp_path):
    context = copy.deepcopy(valid_context)
    context["numeric_claims"] = [{"value": 99}]
    result = ResearchPipeline(ArtifactStore(tmp_path), context, max_review_rounds=0).run(spec_factory())
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"


def test_budget_hard_stop(spec_factory, valid_context, tmp_path):
    spec = spec_factory(budget={"usd_max": 0.001, "tokens_max": 5})
    result = ResearchPipeline(ArtifactStore(tmp_path), copy.deepcopy(valid_context)).run(spec)
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S0"
