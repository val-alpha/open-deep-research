"""Tests for F7.1 full-section writer, F7.2 model router, F7.3 bilingual checks, and F7.4 eval."""

from __future__ import annotations

from pathlib import Path

from omniresearch.budget import BudgetTracker
from omniresearch.cli import main as cli_main
from omniresearch.eval import (
    GOLDEN_TOPICS,
    evaluate_fulltext_eligibility,
    evaluate_golden_summary,
    evaluate_run_dir,
)
from omniresearch.llm_writer import (
    DeterministicSectionWriter,
    GroundedSectionWriter,
    LlmSectionWriter,
    WriterSource,
    default_academic_sections,
)
from omniresearch.model_router import ModelRouter
from omniresearch.paraphrase import validate_paraphrase
from omniresearch.tools import SourceRecord


class _SelectiveFailingWriter:
    """Succeeds on abstract/intro and fails on later sections to test per-section fallback."""

    def write_section(self, section, topic, sources):
        if section.id in {"abstract", "intro"}:
            return f"# {section.title}\n\nLLM draft for {topic} [{sources[0].key}].\n"
        raise RuntimeError("gateway 503")


def test_default_academic_sections_and_per_section_fallback() -> None:
    sections = default_academic_sections()
    ids = [section.id for section in sections]
    assert ids == ["abstract", "intro", "method", "results", "discussion", "conclusion"]

    raw_sources = [SourceRecord(title="Grounded Study", doi="10.1000/test", verified=True)]
    writer_sources = [WriterSource(key="doi:10.1000/test", title="Grounded Study", identifier="doi:10.1000/test")]
    facade = GroundedSectionWriter(primary=_SelectiveFailingWriter(), raw_sources=raw_sources)

    drafts = {
        section.id: facade.write_section(section, "Academic AI", writer_sources)
        for section in sections
    }

    assert facade.last_status["abstract"] == "llm"
    assert facade.last_status["intro"] == "llm"
    for fallback_id in ("method", "results", "discussion", "conclusion"):
        assert facade.last_status[fallback_id].startswith("fallback:")
        assert drafts[fallback_id].startswith("# ")
        assert "\u2014" not in drafts[fallback_id]


def test_llm_writer_system_prompt_supports_bilingual_language() -> None:
    writer = LlmSectionWriter(api_key="test-key")
    en_prompt = writer.system_prompt(["doi:10.1000/a"], language="en")
    id_prompt = writer.system_prompt(["doi:10.1000/a"], language="id")
    assert "English academic prose" in en_prompt
    assert "Indonesian academic prose" in id_prompt


def test_model_router_separates_roles_and_records_cost(monkeypatch) -> None:
    monkeypatch.setenv("OMNIRESEARCH_MODEL_SUMMARIZATION", "fast-model")
    monkeypatch.setenv("OMNIRESEARCH_MODEL_WRITING", "strong-model")
    router = ModelRouter(
        pricing={
            "summarization": (0.2, 0.4),
            "writing": (2.0, 6.0),
        }
    )
    budget = BudgetTracker(usd_max=5.0, tokens_max=1_000_000)

    r_sum = router.record_usage(
        budget,
        stage="S5",
        role="summarization",
        prompt_tokens=1000,
        completion_tokens=500,
    )
    r_write = router.record_usage(
        budget,
        stage="S9",
        role="writing",
        prompt_tokens=2000,
        completion_tokens=1000,
    )

    assert r_sum["model"] == "fast-model"
    assert r_write["model"] == "strong-model"
    snapshot = budget.snapshot()
    assert snapshot["spent_tokens"] == 4500
    assert len(snapshot["entries"]) == 2
    assert snapshot["entries"][0]["operation"] == "llm_summarization:fast-model"
    assert snapshot["entries"][1]["operation"] == "llm_writing:strong-model"
    assert snapshot["spent_usd"] > 0


def test_bilingual_draft_passes_paraphrase_validator() -> None:
    raw = (
        "# Pendahuluan\n\n"
        "Evaluasi dilakukan pada 4 sampel dengan referensi 10.1000/example.\n"
    )
    paraphrased = (
        "# Pendahuluan\n\n"
        "Penelitian ini mengevaluasi 4 sampel yang merujuk pada 10.1000/example.\n"
    )
    validate_paraphrase(raw, paraphrased)

    # Also ensure deterministic drafts across all 6 sections are self-consistent under validator
    det = DeterministicSectionWriter([SourceRecord(title="Demo", doi="10.1000/demo", verified=True)])
    for section in default_academic_sections():
        text = det.write_section(section, "Demo topic", [])
        validate_paraphrase(text, text)


def test_prisma_fulltext_eligibility_classification() -> None:
    eligible_text = " ".join(["evidence"] * 220)
    short_text = " ".join(["brief"] * 40)
    result = evaluate_fulltext_eligibility(
        [
            {"id": "a", "title": "Full study", "fulltext": eligible_text},
            {"id": "b", "title": "Short abstract", "fulltext": short_text},
            {"id": "c", "title": "Missing text", "fulltext": ""},
        ],
        min_words=200,
    )

    assert result["assessed"] == 3
    assert result["eligible"] == 1
    assert result["excluded"] == 2
    reasons = {item["id"]: item["reason"] for item in result["decisions"]}
    assert reasons == {
        "a": "meets_threshold",
        "b": "insufficient_length",
        "c": "fulltext_missing",
    }


def test_golden_eval_harness_scores_completed_run(tmp_path: Path) -> None:
    assert len(GOLDEN_TOPICS) == 5
    out_dir = tmp_path / "runs"
    code = cli_main([
        "--mode",
        "paper",
        "--topic",
        GOLDEN_TOPICS[0]["topic"],
        "--run-id",
        "eval-run",
        "--output",
        str(out_dir),
        "--data",
        "1,2,3,4",
        "--formats",
        "md,tex",
    ])
    assert code == 0

    metrics = evaluate_run_dir(out_dir / "eval-run")
    assert metrics["citation_verified_ratio"] == 1.0
    assert metrics["gates_passed_ratio"] == 1.0
    assert metrics["em_dash_free"] is True
    assert metrics["quality_score"] == 1.0

    summary = evaluate_golden_summary([metrics])
    assert summary["count"] == 1
    assert summary["mean_quality_score"] == 1.0
    assert summary["all_em_dash_free"] is True
