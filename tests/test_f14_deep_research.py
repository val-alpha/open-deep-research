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


def test_extract_html_excerpt_and_build_evidence_excerpt() -> None:
    from omniresearch.deep_research import build_evidence_excerpt, extract_html_excerpt

    html = "<html><head><style>body{color:red}</style><script>alert(1)</script></head><body><p>MCP servers enforce <b>catalog gating</b> over SQL tools.</p></body></html>"
    excerpt = extract_html_excerpt(html, max_chars=200)
    assert "alert(1)" not in excerpt
    assert "color:red" not in excerpt
    assert "MCP servers enforce catalog gating over SQL tools." in excerpt

    ev = build_evidence_excerpt(
        SourceRecord(title="Catalog Gating Doc", url="https://example.com/doc", verified=True),
        html,
        source_type="web",
        retrieved_at="2026-12-27T07:00:00Z",
    )
    assert ev["source_type"] == "web"
    assert len(ev["content_sha256"]) == 64
    assert ev["retrieved_at"] == "2026-12-27T07:00:00Z"


def test_hybrid_search_combines_academic_and_web_with_fault_isolation() -> None:
    from omniresearch.deep_research import build_hybrid_search_fn

    def acad_fn(query: str, limit: int) -> list[SourceRecord]:
        return [
            SourceRecord(
                title="Academic MCP Paper",
                doi="10.1000/mcp.2025.1",
                verified=True,
                metadata={"abstract": "Empirical study of MCP security."},
            )
        ]

    def web_fn(query: str, limit: int) -> list[SourceRecord]:
        return [
            SourceRecord(
                title="MCP Security Blog",
                url="https://example.org/blog",
                verified=True,
            )
        ]

    def fetcher(url: str) -> str:
        return "<html><body>Official guide describing schema validation and limits.</body></html>"

    hybrid = build_hybrid_search_fn(acad_fn, web_fn, page_fetcher=fetcher, max_web_ratio=0.5)
    results = hybrid("MCP security", 4)
    assert len(results) == 2
    types = {r.metadata["source_type"] for r in results}
    assert types == {"academic", "web"}
    web_rec = next(r for r in results if r.metadata["source_type"] == "web")
    assert "schema validation" in web_rec.metadata["evidence_excerpt"]["excerpt"]
    assert web_rec.verification["content_sha256"]
    assert hybrid.stats["excerpts_attached"] == 2

    def broken_web(query: str, limit: int) -> list[SourceRecord]:
        raise RuntimeError("web timeout")

    resilient = build_hybrid_search_fn(acad_fn, broken_web)
    fallback_results = resilient("MCP security", 4)
    assert len(fallback_results) == 1
    assert resilient.stats["errors"][0]["stage"] == "web_search"


def test_build_evidence_matrix_detects_support_contradiction_and_gaps() -> None:
    from omniresearch.deep_research import build_evidence_matrix

    sources = [
        SourceRecord(
            title="Ontology Grounded Data Agents",
            doi="10.1000/ogda.2026",
            verified=True,
            metadata={"abstract": "Ontology grounded agents improve SQL reliability on heterogeneous tables."},
        ),
        SourceRecord(
            title="MCP Security Survey",
            url="https://example.org/mcp-security",
            verified=True,
            metadata={"snippet": "Ontology grounded agents improve SQL reliability in enterprise analytics."},
        ),
        SourceRecord(
            title="Streaming Cache Benchmark",
            doi="10.1000/cache.2025",
            verified=True,
            metadata={"abstract": "Streaming cache compression does not improve SQL latency on small workloads."},
        ),
    ]
    claims = [
        "Ontology grounded agents improve SQL reliability",
        "Streaming cache compression improves SQL latency",
        "Quantum photonic interconnects accelerate SQL joins",
    ]
    matrix = build_evidence_matrix(claims, sources)
    assert matrix["summary"]["total_claims"] == 3
    assert matrix["summary"]["supported"] == 1
    assert matrix["summary"]["contradicted"] == 1
    assert matrix["summary"]["insufficient"] == 1

    c0, c1, c2 = matrix["claims"]
    assert c0["status"] == "supported"
    assert c0["confidence"] == "high"
    assert c0["academic_support_count"] == 1
    assert c0["web_support_count"] == 1

    assert c1["status"] == "contradicted"
    assert len(c1["contradicting_sources"]) == 1

    assert c2["status"] == "insufficient"
    assert c2["confidence"] == "low"
    assert len(matrix["knowledge_gaps"]) == 2


def test_render_deep_research_markdown_and_tex() -> None:
    from omniresearch.deep_research import (
        build_evidence_matrix,
        render_deep_research_markdown,
        render_deep_research_tex,
    )

    sources = [
        SourceRecord(
            title="MCP Security Empirical Study",
            doi="10.1000/mcp.sec.2025",
            verified=True,
            metadata={"abstract": "MCP servers benefit from catalog gating and explicit schemas."},
        ),
        SourceRecord(
            title="Ontology MCP Guide",
            url="https://example.org/guide",
            verified=True,
            metadata={"snippet": "Explicit schemas improve SQL accuracy."},
        ),
    ]
    matrix = build_evidence_matrix(
        ["MCP servers benefit from catalog gating", "Quantum routers speed up SQL joins"],
        sources,
    )
    iterations = [
        {
            "iteration": 1,
            "planner_mode": "deterministic",
            "queries": ["MCP catalog gating"],
            "unique_added": 2,
            "remaining_gaps": [],
        }
    ]
    md = render_deep_research_markdown(
        "MCP Security",
        executive_summary="Catalog gating reduces risk in MCP deployments.",
        key_findings=["Explicit schemas improve SQL accuracy."],
        evidence_matrix=matrix,
        sources=sources,
        iterations=iterations,
        stop_reason="sufficient_evidence",
    )
    assert "## Executive Summary" in md
    assert "## Evidence Matrix" in md
    assert "## Search Log" in md
    assert "sufficient_evidence" in md
    assert "\u2014" not in md

    tex = render_deep_research_tex(
        "MCP Security",
        executive_summary="Catalog gating reduces risk in MCP deployments.",
        key_findings=["Explicit schemas improve SQL accuracy."],
        evidence_matrix=matrix,
        sources=sources,
        iterations=iterations,
        stop_reason="sufficient_evidence",
    )
    assert "\\section{Executive Summary}" in tex
    assert "\\section{Evidence Matrix}" in tex
    assert "\\begin{tabularx}" in tex
    assert "\\url{https://example.org/guide}" in tex
    assert "\u2014" not in tex


def test_f14_end_to_end_pipeline_and_audit(tmp_path) -> None:
    from omniresearch.deep_research import (
        build_evidence_matrix,
        build_hybrid_search_fn,
        render_deep_research_markdown,
        render_deep_research_tex,
    )
    from omniresearch.iterative import write_iterations_audit

    def acad_fn(query: str, limit: int) -> list[SourceRecord]:
        return [
            SourceRecord(
                title="Ontology-Grounded SQL Agents Benchmark",
                doi="10.1000/f14.e2e.1",
                verified=True,
                metadata={"abstract": "Ontology grounded agents improve SQL reliability and reduce errors."},
            ),
            SourceRecord(
                title="MCP Ecosystem Security Analysis",
                arxiv_id="2506.13538",
                verified=True,
                metadata={"abstract": "Security analysis of MCP servers documents vulnerabilities and registry risks."},
            ),
        ]

    def web_fn(query: str, limit: int) -> list[SourceRecord]:
        return [
            SourceRecord(
                title="SQL Agent Caching Notes",
                url="https://example.org/sql-cache",
                verified=True,
            )
        ]

    def fetcher(url: str) -> str:
        return "<html><body><p>Cache compression does not improve SQL latency for small datasets.</p></body></html>"

    hybrid = build_hybrid_search_fn(acad_fn, web_fn, page_fetcher=fetcher, max_web_ratio=0.5)
    res = run_iterative_research(
        "Ontology SQL agents and MCP security",
        hybrid,
        max_iterations=2,
        max_sources=6,
        min_verified_sources=2,
    )
    audit_path = write_iterations_audit(tmp_path / "audit" / "iterations.json", res)
    assert audit_path.is_file()
    assert hybrid.stats["excerpts_attached"] >= 2

    matrix = build_evidence_matrix(
        [
            "Ontology grounded agents improve SQL reliability",
            "Cache compression improves SQL latency",
            "Photonic accelerators eliminate SQL parsing",
        ],
        res["sources"],
    )
    assert matrix["summary"]["supported"] == 1
    assert matrix["summary"]["contradicted"] == 1
    assert matrix["summary"]["insufficient"] == 1

    md = render_deep_research_markdown(
        "Ontology SQL agents and MCP security",
        executive_summary="Hybrid academic and web synthesis with explicit gap tracking.",
        key_findings=["Ontology grounding improves SQL reliability across benchmarks."],
        evidence_matrix=matrix,
        sources=res["sources"],
        iterations=res["iterations"],
        stop_reason=res["stop_reason"],
    )
    tex = render_deep_research_tex(
        "Ontology SQL agents and MCP security",
        executive_summary="Hybrid academic and web synthesis with explicit gap tracking.",
        key_findings=["Ontology grounding improves SQL reliability across benchmarks."],
        evidence_matrix=matrix,
        sources=res["sources"],
        iterations=res["iterations"],
        stop_reason=res["stop_reason"],
    )
    (tmp_path / "report.md").write_text(md, encoding="utf-8")
    (tmp_path / "report.tex").write_text(tex, encoding="utf-8")
    assert (tmp_path / "report.md").stat().st_size > 200
    assert (tmp_path / "report.tex").stat().st_size > 200


def test_run_research_workflow_emits_f14_artifacts(tmp_path) -> None:
    from omniresearch.workflows import run_research

    summary = run_research(
        "Ontology MCP SQL agents",
        run_id="f14-workflow-smoke",
        runs_dir=tmp_path,
        live=False,
    )
    assert summary["status"] == "done"
    assert "deep_research" in summary
    run_dir = tmp_path / "f14-workflow-smoke"
    assert (run_dir / "audit" / "evidence_matrix.json").is_file()
    assert (run_dir / "export" / "deep_research_report.md").is_file()
    assert (run_dir / "export" / "deep_research_report.tex").is_file()


def test_compact_query_strips_framing_phrases_topic_first() -> None:
    from omniresearch.iterative import _compact_query

    q1 = _compact_query("What are the core methods and definitions for Ontology-grounded MCP servers for SQL databases?")
    q2 = _compact_query("What empirical evidence and benchmarks evaluate Ontology-grounded MCP servers for SQL databases?")
    q3 = _compact_query("What are the main limitations and open challenges in Ontology-grounded MCP servers for SQL databases?")

    for q in (q1, q2, q3):
        assert q.lower().startswith("ontology-grounded mcp"), f"Unexpected prefix in {q!r}"
        assert "core methods" not in q.lower()
        assert "empirical evidence" not in q.lower()
        assert "main limitations" not in q.lower()


def test_llm_writer_rotates_model_pool_on_503() -> None:
    import json

    from omniresearch.adapters import AdapterError
    from omniresearch.llm_writer import LlmSectionWriter, WriterSource
    from omniresearch.spec import SectionSpec

    class FakeHttp:
        def __init__(self) -> None:
            self.models_called: list[str] = []

        def post_json(self, url: str, payload: dict, headers: dict | None = None) -> dict:
            self.models_called.append(payload["model"])
            if len(self.models_called) == 1:
                raise AdapterError("cooldown", status=503)
            return {
                "choices": [
                    {"message": {"content": json.dumps({"text": "# Intro\n\nGrounded synthesis [s1]."})}}
                ]
            }

    http = FakeHttp()
    writer = LlmSectionWriter(
        api_key="test-key",
        model="claude-fable-5-2",
        fallback_models=["claude-sonnet-5-5", "claude-mythos-5-2", "claude-haiku-5-5", "claude-opus-5-5"],
        min_interval_seconds=0.0,
        max_attempts=2,
        http_client=http,  # type: ignore[arg-type]
    )
    out = writer.write_section(
        SectionSpec(id="intro", title="Introduction", word_target=100),
        "MCP SQL",
        [WriterSource(key="s1", title="MCP Paper", identifier="s1")],
    )
    assert "Grounded synthesis [s1]" in out
    assert http.models_called == ["claude-fable-5-2", "claude-sonnet-5-5"]







