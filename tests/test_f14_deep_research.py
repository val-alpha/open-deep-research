"""Unit tests for F14 Deep Research hardening (F14.1 Adaptive Query Planning)."""

from __future__ import annotations

from omniresearch.iterative import (
    build_research_scope,
    plan_research_queries,
    run_iterative_research,
)
from omniresearch.tools import SourceRecord


def test_plan_research_queries_deterministic_multi_hop() -> None:
    plan = plan_research_queries(
        "Ontology MCP servers for SQL databases",
        max_queries=6,
    )
    assert plan["mode"] == "deterministic"
    assert len(plan["queries"]) >= 3
    assert len(plan["queries"]) <= 6
    # Ensure queries are concise search strings, not verbose raw questions
    assert all(not q.endswith("?") for q in plan["queries"])
    assert len(set(q.lower() for q in plan["queries"])) == len(plan["queries"])


def test_plan_research_queries_with_llm_planner_and_fallback() -> None:
    def good_planner(topic: str, sub_questions: list[str], gaps: list[str]) -> list[str]:
        return [
            f"{topic} benchmark accuracy",
            f"{topic} security vulnerabilities",
            f"{topic} benchmark accuracy",  # duplicate should be removed
        ]

    ok = plan_research_queries("Ontology MCP", llm_planner=good_planner, max_queries=5)
    assert ok["mode"] == "llm"
    assert ok["queries"] == ["Ontology MCP benchmark accuracy", "Ontology MCP security vulnerabilities"]

    def failing_planner(topic: str, sub_questions: list[str], gaps: list[str]) -> list[str]:
        raise RuntimeError("gateway 503")

    fb = plan_research_queries("Ontology MCP", llm_planner=failing_planner, max_queries=4)
    assert fb["mode"] == "deterministic_fallback"
    assert "gateway 503" in str(fb["error"])
    assert len(fb["queries"]) >= 2


def test_build_research_scope_and_iterative_audit_include_query_plan() -> None:
    scope = build_research_scope("Business ontology SQL agents")
    assert "query_plan" in scope
    assert scope["query_plan"]["mode"] == "deterministic"
    assert len(scope["query_plan"]["queries"]) >= 3

    seen_queries: list[str] = []

    def fake_search(query: str, limit: int) -> list[SourceRecord]:
        seen_queries.append(query)
        return [
            SourceRecord(
                title="Business ontology SQL agents benchmark",
                url=f"https://example.org/{len(seen_queries)}",
                doi=f"10.1000/f14.{len(seen_queries)}",
                verified=True,
                metadata={"abstract": "Empirical benchmark evaluation of business ontology SQL agents and limitations."},
            )
        ]

    res = run_iterative_research(
        "Business ontology SQL agents",
        fake_search,
        max_iterations=2,
        max_sources=4,
        min_verified_sources=1,
    )
    assert res["stop_reason"] == "sufficient_evidence"
    assert res["iterations"]
    assert res["iterations"][0]["planner_mode"] == "deterministic"
    assert all(not q.endswith("?") for q in seen_queries)
