import copy
import json

import pytest

from omniresearch.pipeline import ResearchPipeline, STAGES
from omniresearch.store import ArtifactStore


def test_report_skips_optional_data_stages(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["data"] = []
    result = pipeline_factory(ArtifactStore(tmp_path), context).run(spec_factory())
    assert result["status"] == "done"
    stages = result["manifest"]["stages"]
    assert stages["S7"]["status"] == "skipped"
    assert stages["S8"]["status"] == "skipped"
    assert stages["S11"]["status"] == "done"


def test_paper_export_and_journal_prisma(spec_factory, valid_context, tmp_path, pipeline_factory):
    paper_context = copy.deepcopy(valid_context)
    paper_context["export_formats"] = ["md", "tex", "pdf", "docx", "pptx"]
    paper = pipeline_factory(ArtifactStore(tmp_path / "paper"), paper_context).run(spec_factory(run_id="paper", mode="paper"))
    assert paper["status"] == "done"
    for name in ("paper.pdf", "paper.docx", "slides.pptx"):
        assert (tmp_path / "paper" / "paper" / "export" / name).exists()
    run_dir = tmp_path / "paper" / "paper"
    for name in (
        "figure.svg", "figure.pdf", "figure.png", "reproduce_figure.py",
        "table.md", "table.tex", "table.csv", "figure.json", "table.json",
    ):
        assert (run_dir / "figures" / name).exists()
    assert (run_dir / "data" / "values.json").exists()
    bibliography = (run_dir / "manuscript" / "references.bib").read_text(encoding="utf-8")
    assert "10.0000/example" in bibliography
    tex = (run_dir / "manuscript" / "paper.tex").read_text(encoding="utf-8")
    assert "\\begin{figure}" in tex
    assert "\\begin{table}" in tex
    assert "\\bibliography{references}" in tex
    assert "Evidence sources" in tex
    assert "\\cite{" in tex
    assert (run_dir / "export" / "paper.tex").exists()
    journal = pipeline_factory(ArtifactStore(tmp_path / "journal"), copy.deepcopy(valid_context)).run(
        spec_factory(run_id="journal", mode="journal")
    )
    assert journal["status"] == "done"
    assert (tmp_path / "journal" / "journal" / "literature" / "prisma_flow.json").exists()
    assert (tmp_path / "journal" / "journal" / "literature" / "prisma_checklist.md").exists()


def test_prisma_uses_identified_count_before_deduplication(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["screening"] = [
        {
            "title": "Verified example source",
            "identifier": "doi:10.0000/example",
            "relevant": True,
            "included": True,
            "score": 1.0,
            "reasons": [],
        },
        {
            "title": "Excluded",
            "identifier": "title:excluded",
            "relevant": False,
            "included": False,
            "score": 0.0,
            "reasons": ["low_topic_relevance"],
        },
    ]
    context["identified_count"] = 5

    result = pipeline_factory(ArtifactStore(tmp_path / "prisma"), context).run(
        spec_factory(run_id="prisma-journal", mode="journal")
    )

    assert result["status"] == "done"
    flow = json.loads(
        (tmp_path / "prisma" / "prisma-journal" / "literature" / "prisma_flow.json").read_text(encoding="utf-8")
    )
    assert flow["identification"] == 5
    assert flow["screening"] == 2
    assert flow["included"] == 1
    assert flow["duplicates_removed"] == 3
    assert flow["records_excluded"] == 1
    assert flow["fulltext_status"] == "not_performed"
    assert flow["valid"] is True


def test_gate_failure_is_not_silently_dropped(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["citations"] = [{"title": "Unverified", "verified": False}]
    result = pipeline_factory(ArtifactStore(tmp_path), context, max_review_rounds=0).run(spec_factory())
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"
    gates = json.loads((tmp_path / "test-run" / "audit" / "gates.json").read_text(encoding="utf-8"))
    assert gates["citation"]["passed"] is False


def test_numeric_provenance_is_enforced(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["numeric_claims"] = [{"value": 99}]
    result = pipeline_factory(ArtifactStore(tmp_path), context, max_review_rounds=0).run(spec_factory())
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"


def test_budget_hard_stop(spec_factory, valid_context, tmp_path, pipeline_factory):
    spec = spec_factory(budget={"usd_max": 0.001, "tokens_max": 5})
    result = pipeline_factory(ArtifactStore(tmp_path), copy.deepcopy(valid_context)).run(spec)
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S0"
    cost_log = json.loads((tmp_path / "test-run" / "audit" / "cost_log.json").read_text(encoding="utf-8"))
    assert cost_log["entry_count"] == 0
    assert cost_log["spent_tokens"] == 0


def test_cost_log_records_each_executed_stage(spec_factory, valid_context, tmp_path, pipeline_factory):
    result = pipeline_factory(ArtifactStore(tmp_path), copy.deepcopy(valid_context)).run(
        spec_factory(run_id="cost-ledger")
    )
    assert result["status"] == "done"

    cost_log = json.loads((tmp_path / "cost-ledger" / "audit" / "cost_log.json").read_text(encoding="utf-8"))
    assert cost_log["entry_count"] == len(STAGES)
    assert [entry["stage"] for entry in cost_log["entries"]] == [stage for stage, _ in STAGES]
    assert all(entry["operation"] == "pipeline_stage" for entry in cost_log["entries"])
    assert all(entry["cost_basis"] == "demo_fixed_charge" for entry in cost_log["entries"])
    assert cost_log["spent_tokens"] == 10 * len(STAGES)
    assert cost_log["spent_usd"] == pytest.approx(0.001 * len(STAGES))
    assert any(
        artifact["path"] == "audit/cost_log.json"
        for artifact in result["manifest"]["artifacts"]
    )


def test_cost_log_write_failure_returns_failed_result(spec_factory, valid_context, tmp_path, pipeline_factory, monkeypatch):
    pipeline = pipeline_factory(ArtifactStore(tmp_path), copy.deepcopy(valid_context))
    original_write = pipeline.store.write_artifact

    def fail_cost_log(run_id, relative_path, *args, **kwargs):
        if relative_path == "audit/cost_log.json":
            raise OSError("disk full")
        return original_write(run_id, relative_path, *args, **kwargs)

    monkeypatch.setattr(pipeline.store, "write_artifact", fail_cost_log)
    result = pipeline.run(spec_factory(run_id="cost-io"))
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S15"
    assert "cost log write failed" in result["error"]


def test_cost_log_failure_preserves_original_stage_error(spec_factory, valid_context, tmp_path, pipeline_factory, monkeypatch):
    context = copy.deepcopy(valid_context)
    context["citations"] = [{"title": "Unverified", "verified": False}]
    pipeline = pipeline_factory(ArtifactStore(tmp_path), context, max_review_rounds=0)
    original_write = pipeline.store.write_artifact

    def fail_cost_log(run_id, relative_path, *args, **kwargs):
        if relative_path == "audit/cost_log.json":
            raise OSError("disk full")
        return original_write(run_id, relative_path, *args, **kwargs)

    monkeypatch.setattr(pipeline.store, "write_artifact", fail_cost_log)
    result = pipeline.run(spec_factory(run_id="cost-io-failed"))
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"
    assert "unverified citation" in result["error"]
    assert "cost log write failed" in result["error"]


def test_paper_requires_data_for_result_fitness(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["data"] = []
    context["export_formats"] = ["md", "tex"]

    result = pipeline_factory(ArtifactStore(tmp_path), context, max_review_rounds=0).run(
        spec_factory(run_id="paper-no-data", mode="paper")
    )

    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"
    gates = json.loads((tmp_path / "paper-no-data" / "audit" / "gates.json").read_text(encoding="utf-8"))
    assert gates["result_fitness"]["passed"] is False


def test_review_loop_records_unresolved_and_resolved_items(spec_factory, valid_context, tmp_path, pipeline_factory):
    failing_context = copy.deepcopy(valid_context)
    failing_context["citations"] = [{"title": "Unverified", "verified": False}]
    failing_context["export_formats"] = ["md", "tex"]
    failed = pipeline_factory(
        ArtifactStore(tmp_path / "review-failed"),
        failing_context,
        max_review_rounds=1,
    ).run(spec_factory(run_id="review-failed", mode="paper"))

    assert failed["status"] == "failed"
    run_dir = tmp_path / "review-failed" / "review-failed"
    reviews = json.loads((run_dir / "review" / "reviews.json").read_text(encoding="utf-8"))
    assert reviews[0]["severity"] == "major"
    assert reviews[0]["resolved"] is False
    intro = (run_dir / "sections" / "intro.md").read_text(encoding="utf-8")
    assert "Review note" in intro

    resolved_context = copy.deepcopy(valid_context)
    resolved_context["reviews"] = [{
        "run_id": "review-resolved",
        "reviewer": "deterministic-reviewer",
        "severity": "major",
        "section": "intro",
        "comment": "old comment",
        "resolved": False,
    }]
    resolved_context["export_formats"] = ["md", "tex"]
    resolved = pipeline_factory(ArtifactStore(tmp_path / "review-resolved"), resolved_context).run(
        spec_factory(run_id="review-resolved", mode="paper")
    )

    assert resolved["status"] == "done"
    resolved_reviews = json.loads(
        (tmp_path / "review-resolved" / "review-resolved" / "review" / "reviews.json").read_text(encoding="utf-8")
    )
    assert resolved_reviews[0]["resolved"] is True


def test_successful_review_removes_notes_from_shipped_artifacts(spec_factory, valid_context, tmp_path, pipeline_factory):
    calls = {"count": 0}

    def fail_once(value):
        calls["count"] += 1
        return {"status": "not_found" if calls["count"] == 1 else "verified"}

    context = copy.deepcopy(valid_context)
    context["citations"] = [{"title": "Unverified", "verified": False}]
    context["export_formats"] = ["md", "tex"]
    result = pipeline_factory(
        ArtifactStore(tmp_path / "review-recovered"),
        context,
        max_review_rounds=1,
        citation_verifier=fail_once,
    ).run(spec_factory(run_id="review-recovered", mode="paper"))

    assert result["status"] == "done"
    run_dir = tmp_path / "review-recovered" / "review-recovered"
    reviews = json.loads((run_dir / "review" / "reviews.json").read_text(encoding="utf-8"))
    assert reviews[0]["resolved"] is True
    for relative in (
        "sections/intro.md",
        "manuscript/paper.md",
        "manuscript/paper.tex",
        "export/paper.md",
        "export/paper.tex",
    ):
        assert "Review note" not in (run_dir / relative).read_text(encoding="utf-8")


def test_paper_tex_is_regenerated_after_paraphrase(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["section_drafts"] = {
        "intro": "# Introduction\n\nA claim \u2014 with dash",
        "method": "# Method\n\nA method \u2014 with dash",
    }
    context["export_formats"] = ["md", "tex"]
    result = pipeline_factory(ArtifactStore(tmp_path / "paraphrase"), context).run(
        spec_factory(run_id="paraphrase", mode="paper")
    )

    assert result["status"] == "done"
    tex = (tmp_path / "paraphrase" / "paraphrase" / "export" / "paper.tex").read_text(encoding="utf-8")
    assert "\u2014" not in tex
    assert "A claim - with dash" in tex
    assert "A method - with dash" in tex
