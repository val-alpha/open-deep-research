"""Tests for F8.1 scoping, F8.2 gap evaluation, F8.3 bounded loop, and F8.4 audit trail."""

from __future__ import annotations

import json
from pathlib import Path

from omniresearch.budget import BudgetTracker
from omniresearch.iterative import (
    build_research_scope,
    evaluate_evidence_gaps,
    run_iterative_research,
    write_iterations_audit,
)
from omniresearch.pipeline import ResearchPipeline
from omniresearch.store import ArtifactStore
from omniresearch.tools import SourceRecord


def test_build_research_scope_decomposes_and_handles_clarification() -> None:
    broad = build_research_scope("BERT", auto_accept=False)
    assert broad["needs_clarification"] is True
    assert broad["clarification_prompt"] is not None
    assert len(broad["sub_questions"]) == 3

    auto = build_research_scope("BERT", auto_accept=True)
    assert auto["needs_clarification"] is False
    assert auto["clarification_prompt"] is None


def test_evaluate_evidence_gaps_detects_missing_coverage() -> None:
    scope = build_research_scope(
        "retrieval augmented generation",
        sub_questions=[
            "How does dense retrieval work?",
            "What latency benchmarks exist?",
        ],
    )
    sources = [
        SourceRecord(title="Dense retrieval overview", doi="10.1000/dense", verified=True),
    ]
    gap = evaluate_evidence_gaps(scope, sources, min_verified_sources=2)

    assert gap["sufficient"] is False
    assert gap["verified_count"] == 1
    assert gap["uncovered_questions"] == ["What latency benchmarks exist?"]
    assert "What latency benchmarks exist?" in gap["follow_up_queries"]


def test_run_iterative_research_stops_when_sufficient_and_deduplicates(tmp_path: Path) -> None:
    calls: list[str] = []

    def fake_search(query: str, limit: int):
        calls.append(query)
        return [
            SourceRecord(title="Dense retrieval overview", doi="10.1000/dense", verified=True),  # duplicate
            SourceRecord(title="Latency benchmarks for RAG", doi="10.1000/lat", verified=True),
        ]

    initial = [SourceRecord(title="Dense retrieval overview", doi="10.1000/dense", verified=True)]
    result = run_iterative_research(
        "retrieval augmented generation",
        fake_search,
        initial_sources=initial,
        sub_questions=[
            "How does dense retrieval work?",
            "What latency benchmarks exist?",
        ],
        max_iterations=3,
        min_verified_sources=2,
    )

    assert result["stop_reason"] == "sufficient_evidence"
    assert len(result["iterations"]) == 1
    assert result["iterations"][0]["unique_added"] == 1
    assert result["iterations"][0]["duplicates_skipped"] == 1
    assert len(result["sources"]) == 2
    assert len(calls) == 1

    audit_path = write_iterations_audit(tmp_path / "iterations.json", result)
    payload = json.loads(audit_path.read_text(encoding="utf-8"))
    assert payload["stop_reason"] == "sufficient_evidence"
    assert payload["total_unique_sources"] == 2


def test_run_iterative_research_respects_max_iterations_and_budget() -> None:
    def empty_search(query: str, limit: int):
        return []

    cap_result = run_iterative_research(
        "rare topic xyz",
        empty_search,
        max_iterations=2,
        min_verified_sources=2,
    )
    assert cap_result["stop_reason"] == "max_iterations_reached"
    assert len(cap_result["iterations"]) == 2

    tight_budget = BudgetTracker(usd_max=0.05, tokens_max=1000)
    budget_result = run_iterative_research(
        "rare topic xyz",
        empty_search,
        max_iterations=5,
        budget=tight_budget,
        cost_per_iteration_usd=0.04,
        tokens_per_iteration=100,
    )
    assert budget_result["stop_reason"] == "budget_exceeded"
    assert len(budget_result["iterations"]) == 1


def test_pipeline_persists_scope_and_iteration_history(spec_factory, valid_context, tmp_path: Path, pipeline_factory) -> None:
    iter_result = run_iterative_research(
        "Test topic",
        lambda q, limit: [SourceRecord(title="Example verified source", doi="10.0000/example", verified=True)],
        max_iterations=1,
        min_verified_sources=1,
    )
    context = dict(valid_context)
    context["scope"] = iter_result["scope"]
    context["iteration_history"] = {
        "stop_reason": iter_result["stop_reason"],
        "iterations": iter_result["iterations"],
    }
    store = ArtifactStore(tmp_path)
    spec = spec_factory(run_id="f8-run")
    result = pipeline_factory(store, context).run(spec)

    assert result["status"] == "done"
    assert (tmp_path / "f8-run" / "spec" / "scope.json").is_file()
    assert (tmp_path / "f8-run" / "literature" / "iterations.json").is_file()
