"""Tests for F10.1 author metadata/Declarations and F10.2 data-grounded writing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from omniresearch.llm_writer import (
    DeterministicSectionWriter,
    GroundedSectionWriter,
    LlmSectionWriter,
    LlmWriterError,
    WriterSource,
    default_academic_sections,
)
from omniresearch.pipeline import ResearchPipeline
from omniresearch.spec import AuthorSpec, DeclarationsSpec, ResearchSpec, SectionSpec
from omniresearch.store import ArtifactStore
from omniresearch.templates import render_conference_tex, render_journal_tex
from omniresearch.tools import SourceRecord


class _FakeHttpClient:
    def __init__(self, text: str) -> None:
        self.text = text
        self.calls: list[dict] = []

    def post_json(self, url, payload, headers=None):
        self.calls.append({"url": url, "payload": payload, "headers": headers})
        return {"choices": [{"message": {"content": json.dumps({"text": self.text})}}]}


class _SecretLeakingWriter:
    def write_section(self, section, topic, sources, **kwargs):
        raise RuntimeError("auth failed with Bearer supersecret123 and sk-abcdefgh12345")


def test_research_spec_accepts_authors_keywords_and_declarations() -> None:
    spec = ResearchSpec(
        run_id="f10-spec",
        mode="journal",
        topic="Academic metadata test",
        sections=[SectionSpec(id="intro", title="Introduction")],
        authors=[
            AuthorSpec(
                name="Alice Example",
                affiliation="Test University",
                orcid="0000-0000-0000-0001",
                corresponding=True,
            )
        ],
        keywords=["ontology", "MCP"],
        declarations=DeclarationsSpec(
            funding="Self-funded",
            conflicts_of_interest="None declared.",
            data_availability="Available at https://example.org/data",
            code_availability="Available at https://example.org/code",
        ),
    )
    assert spec.authors[0].corresponding is True
    assert spec.keywords == ["ontology", "MCP"]
    assert spec.declarations.funding == "Self-funded"


def test_render_conference_tex_renders_authors_and_keywords() -> None:
    tex = render_conference_tex(
        "# Introduction\n\nBody text.\n",
        title="Conf Paper",
        authors=[{"name": "Bob Doe", "affiliation": "Lab X", "orcid": "0000-0001-0002-0003"}],
        keywords=["NLP", "SQL"],
    )
    assert "Bob Doe" in tex
    assert "Lab X" in tex
    assert "0000-0001-0002-0003" in tex
    assert "\\textbf{Keywords:}" in tex
    assert "NLP, SQL" in tex


def test_render_journal_tex_always_renders_declarations_with_defaults() -> None:
    tex = render_journal_tex(
        "# Introduction\n\nBody text.\n",
        title="Journal Article",
        abstract="Abstract text.",
        authors=[{"name": "Carol Roe", "affiliation": "Dept Y", "corresponding": True}],
        declarations={"funding": "Grant 123"},
    )
    assert "Carol Roe" in tex
    assert "Corresponding author" in tex
    assert "\\section{Declarations}" in tex
    assert "Grant 123" in tex
    for label in (
        "Funding",
        "Conflict of interest",
        "Ethics approval",
        "Consent",
        "Data availability",
        "Code availability",
    ):
        assert f"\\textbf{{{label}:}}" in tex
    assert "Not applicable." in tex


def test_llm_writer_injects_metrics_and_labels_and_passes_numeric_guard() -> None:
    sources = [WriterSource(key="doi:10.1000/a", title="Study A", identifier="doi:10.1000/a", year="2025")]
    metrics = {"count": 12, "mean": 4.25, "summary_rows": [{"metric": "accuracy", "value": 0.87}]}
    client = _FakeHttpClient(
        "The dataset has 12 observations with mean 4.25 and accuracy 0.87 "
        "(see \\ref{fig:trend} and \\ref{tab:summary}) [doi:10.1000/a]."
    )
    writer = LlmSectionWriter(api_key="test-key", http_client=client)
    text = writer.write_section(
        SectionSpec(id="results", title="Results"),
        "Ontology MCP",
        sources,
        metrics=metrics,
        figure_labels=["fig:trend"],
        table_labels=["tab:summary"],
    )
    assert "4.25" in text
    user_payload = json.loads(client.calls[0]["payload"]["messages"][1]["content"])
    assert user_payload["metrics_summary"]["count"] == 12
    assert user_payload["figure_labels"] == ["fig:trend"]
    assert user_payload["table_labels"] == ["tab:summary"]
    sys_prompt = client.calls[0]["payload"]["messages"][0]["content"]
    assert "fig:trend" in sys_prompt
    assert "tab:summary" in sys_prompt


def test_llm_writer_numeric_guard_rejects_ungrounded_numbers() -> None:
    sources = [WriterSource(key="doi:10.1000/a", title="Study A", identifier="doi:10.1000/a", year="2025")]
    metrics = {"count": 10, "mean": 2.5}
    client = _FakeHttpClient("Observed accuracy reached 99.7 across 10 runs [doi:10.1000/a].")
    writer = LlmSectionWriter(api_key="test-key", http_client=client)
    with pytest.raises(LlmWriterError, match="ungrounded numbers"):
        writer.write_section(
            SectionSpec(id="results", title="Results"),
            "Ontology MCP",
            sources,
            metrics=metrics,
        )


def test_grounded_writer_status_report_sanitizes_secrets() -> None:
    raw = [SourceRecord(title="Ref", doi="10.1000/ref", verified=True)]
    facade = GroundedSectionWriter(primary=_SecretLeakingWriter(), raw_sources=raw)
    facade.write_section(SectionSpec(id="intro", title="Introduction"), "Topic", [])
    report = facade.status_report()
    assert report["sections"]["intro"] == "fallback: RuntimeError"
    detail = report["details"]["intro"]
    assert detail["mode"] == "fallback"
    assert detail["error_type"] == "RuntimeError"
    assert "supersecret123" not in detail["reason"]
    assert "sk-abcdefgh12345" not in detail["reason"]
    assert "[REDACTED]" in detail["reason"]


def test_academic_sections_and_deterministic_structure() -> None:
    paper_ids = [s.id for s in default_academic_sections(mode="paper")]
    assert paper_ids == ["abstract", "intro", "related_work", "method", "results", "discussion", "conclusion"]

    det = DeterministicSectionWriter([SourceRecord(title="Prior Study", doi="10.1000/prior", verified=True)])
    rw = det.write_section(SectionSpec(id="related_work", title="Related Work"), "Topic", [])
    method = det.write_section(SectionSpec(id="method", title="Methodology"), "Topic", [])
    disc = det.write_section(SectionSpec(id="discussion", title="Discussion"), "Topic", [])
    assert "Prior Study" in rw
    assert "## Reproducibility" in method
    assert "## Limitations" in disc


def test_pipeline_writes_writer_status_artifact(tmp_path: Path) -> None:
    spec = ResearchSpec(
        run_id="f10-writer-status",
        mode="report",
        topic="Writer audit test",
        sections=[SectionSpec(id="intro", title="Introduction")],
    )
    status_payload = {"sections": {"intro": "deterministic"}, "details": {"intro": {"mode": "deterministic"}}}
    store = ArtifactStore(tmp_path / "runs")
    result = ResearchPipeline(store, {"writer_status": status_payload}).run(spec)
    assert result["status"] == "done"
    saved = tmp_path / "runs" / "f10-writer-status" / "audit" / "writer_status.json"
    assert saved.is_file()
    assert json.loads(saved.read_text(encoding="utf-8")) == status_payload


def test_venue_presets_for_conference_and_journal() -> None:
    ieee = render_conference_tex("# Intro\n\nText.\n", title="IEEE Paper", venue="ieee")
    acm = render_conference_tex("# Intro\n\nText.\n", title="ACM Paper", venue="acm")
    springer = render_journal_tex("# Intro\n\nText.\n", title="Springer Art", venue="springer")
    generic = render_journal_tex("# Intro\n\nText.\n", title="Generic Art", venue="generic")
    assert "Venue preset: ieee" in ieee
    assert "twocolumn" in ieee
    assert "Venue preset: acm" in acm
    assert "Venue preset: springer" in springer
    assert "Venue preset: generic" in generic
    assert "\\begin{frontmatter}" not in springer
    assert "\\begin{frontmatter}" not in generic


def test_prisma_flow_diagram_and_reporting_checklists(tmp_path: Path) -> None:
    from omniresearch.journal import (
        build_reporting_checklist,
        make_prisma_flow_figure,
        reporting_checklist_markdown,
    )

    flow = {
        "identification": 25,
        "duplicates_removed": 5,
        "screening": 20,
        "records_excluded": 12,
        "included": 8,
        "fulltext_status": "not_performed",
        "valid": True,
    }
    meta = make_prisma_flow_figure(flow, tmp_path / "figures")
    assert (tmp_path / meta["path"]).is_file()
    svg = (tmp_path / meta["path"]).read_text(encoding="utf-8")
    assert "PRISMA 2020 Metadata Screening Flow" in svg
    assert "n = 25" in svg

    tex = render_journal_tex(
        "# Intro\n\nText.\n",
        title="Journal PRISMA",
        prisma=flow,
        prisma_figure=meta,
    )
    if meta.get("pdf"):
        assert "\\label{fig:prisma}" in tex
    else:
        assert "figures/prisma_flow.svg" in tex

    for name in ("prisma", "strobe", "consort"):
        chk = build_reporting_checklist(name, flow)
        assert chk["guideline"] == name.upper()
        md = reporting_checklist_markdown(chk)
        assert f"# {name.upper()} checklist" in md
        assert "\u2014" not in md


def test_pipeline_journal_emits_prisma_diagram_and_strobe_checklist(tmp_path: Path) -> None:
    spec = ResearchSpec(
        run_id="f10-journal-strobe",
        mode="journal",
        venue="springer",
        reporting_guideline="strobe",
        topic="STROBE journal test",
        sections=[SectionSpec(id="intro", title="Introduction")],
    )
    source = {
        "title": "Grounded Ontology Study",
        "doi": "10.1000/ont-2026",
        "verified": True,
        "url": "https://doi.org/10.1000/ont-2026",
        "metadata": {"authors": ["A. Author"], "published": {"year": 2026}, "abstract": "Summary."},
        "verification": {"status": "verified", "api_endpoint": "https://example.org", "retrieved_at": "2026-01-01T00:00:00Z"},
    }
    store = ArtifactStore(tmp_path / "runs")
    result = ResearchPipeline(
        store,
        {
            "sources": [source],
            "citations": [source],
            "data": [1.0, 2.0, 3.0],
            "export_formats": ["md", "tex"],
        },
    ).run(spec)
    assert result["status"] == "done"
    run_dir = tmp_path / "runs" / "f10-journal-strobe"
    assert (run_dir / "figures" / "prisma_flow.svg").is_file()
    assert (run_dir / "literature" / "strobe_checklist.json").is_file()
    assert (run_dir / "literature" / "strobe_checklist.md").is_file()
    tex = (run_dir / "manuscript" / "paper.tex").read_text(encoding="utf-8")
    assert "Venue preset: springer" in tex
    assert "\\section{Declarations}" in tex


def test_pipeline_paper_cross_references_and_supplementary_package(tmp_path: Path) -> None:
    from omniresearch.dataset import load_dataset

    csv_path = tmp_path / "bench.csv"
    csv_path.write_text("group,score,latency\nbase,10,100\ncand,18,160\nbase,12,110\ncand,20,170\n", encoding="utf-8")
    dataset = load_dataset(csv_path)

    spec = ResearchSpec(
        run_id="f10-supp",
        mode="paper",
        venue="ieee",
        topic="Supplementary material test",
        sections=default_academic_sections(mode="paper"),
    )
    source = {
        "title": "Grounded Ontology Benchmark",
        "doi": "10.1000/ont-bench",
        "verified": True,
        "url": "https://doi.org/10.1000/ont-bench",
        "metadata": {"authors": ["B. Author"], "published": {"year": 2026}, "abstract": "Bench summary."},
        "verification": {"status": "verified", "api_endpoint": "https://example.org", "retrieved_at": "2026-01-01T00:00:00Z"},
    }
    store = ArtifactStore(tmp_path / "runs")
    result = ResearchPipeline(
        store,
        {
            "sources": [source],
            "citations": [source],
            "data": dataset["numeric_values"],
            "dataset": dataset,
            "export_formats": ["md", "tex"],
        },
    ).run(spec)
    assert result["status"] == "done"
    run_dir = tmp_path / "runs" / "f10-supp"
    tex = (run_dir / "manuscript" / "paper.tex").read_text(encoding="utf-8")
    assert "Supporting tables and figures:" in tex
    assert "\\label{tab:main}" in tex
    assert "\\ref{tab:main}" in tex
    supp = run_dir / "export" / "supplementary"
    assert (supp / "dataset_snapshot.json").is_file()
    assert (supp / "metrics.json").is_file()
    assert (supp / "README_REPRODUCE.md").is_file()
    assert any(p.suffix == ".csv" for p in supp.iterdir())
    readme = (supp / "README_REPRODUCE.md").read_text(encoding="utf-8")
    assert "\u2014" not in readme


def test_tex_renderer_fixes_markdown_leaks_and_wide_tables() -> None:
    md = (
        "## Abstract\n\n"
        "Summary of ontology-mcp design and evaluation.\n\n"
        "## Introduction\n\n"
        "The agent acts as *the brain* citing [title:val-alpha/ontology-mcp github repository] with stats in \\ref{tab:table_summary} and \\ref{fig:figure_histogram}.\n\n"
        "## Methodology\n\n"
        "### Study design\n\n"
        "Details here.\n"
    )
    tex = render_conference_tex(
        md,
        title="Leak Fix Test",
        venue="ieee",
        table_rows=[
            {"group": "src", "count": 10, "mean": 6228.244898, "std": 9073.175093},
        ],
        reference_keys=["val_alpha_ontology_mcp"],
        cite_map={"title:val-alpha/ontology-mcp github repository": "val_alpha_ontology_mcp"},
    )
    assert "### " not in tex
    assert "\\subsection{Study design}" in tex
    assert "\\begin{abstract}" in tex
    assert "\\section{Introduction}" in tex
    assert "\\ref{tab:table_summary}" in tex
    assert "\\ref{fig:figure_histogram}" in tex
    assert "\\textbackslash{}ref" not in tex
    assert "\\cite{val_alpha_ontology_mcp}" in tex
    assert "\\textit{the brain}" in tex
    assert "*the brain*" not in tex
    assert "\\section{Evidence sources}" not in tex
    assert "\\begin{table*}[htbp]" in tex
    assert "\\ifdim\\wd0>\\textwidth" in tex
    assert "6,228.24" in tex
    assert "6228.244898" not in tex


def test_journal_deduplicates_abstract_and_uses_float_barrier() -> None:
    md = "# Abstract\n\nDuplicate abstract body.\n\n# Introduction\n\nBody text.\n"
    tex = render_journal_tex(
        md,
        title="Journal F11 Test",
        abstract="Primary frontmatter abstract.",
        declarations={"funding": "Val Labs"},
    )
    assert tex.count("\\begin{abstract}") == 1
    assert "\\section*{Abstract}" not in tex
    assert "Duplicate abstract body." not in tex
    assert "Primary frontmatter abstract." in tex
    assert "\\usepackage{placeins}" in tex
    assert "\\FloatBarrier" in tex
    assert "\\sloppy" in tex


def test_f115_filters_trivial_correlations_and_duplicate_main_figure(tmp_path: Path) -> None:
    from omniresearch.analysis import analyze_dataset
    from omniresearch.dataset import load_dataset
    from omniresearch.figures import make_dataset_figures

    csv_path = tmp_path / "sizes.csv"
    csv_path.write_text(
        "group,bytes,kb\nsrc,1024,1.0\nsrc,2048,2.0\ndocs,4096,4.0\ntests,512,0.5\n",
        encoding="utf-8",
    )
    dataset = load_dataset(csv_path)
    metrics = analyze_dataset(dataset)
    assert metrics["correlation_rows"] == []
    assert "bytes__kb" in metrics["skipped_trivial_correlations"]

    figs = make_dataset_figures(dataset, metrics, tmp_path / "figs", topic="Sizes")
    ids = [item["id"] for item in figs]
    assert "figure_trend" in ids
    assert "figure_scatter" not in ids

    tex = render_conference_tex(
        "# Intro\n\nBody.\n",
        title="No Dup Plot",
        figure={"pdf": "figures/figure.pdf", "caption": "Legacy main"},
        extra_figures=[{**item, "label": f"fig:{item['id']}"} for item in figs],
    )
    assert "\\label{fig:main}" not in tex
    assert "\\label{fig:figure_trend}" in tex


def test_export_journal_docx_includes_authors_orcid_and_declarations(tmp_path: Path) -> None:
    import zipfile
    from omniresearch.export import export_journal_docx

    out = tmp_path / "journal.docx"
    export_journal_docx(
        "# Introduction\n\n### Scope\n\nBody text.\n",
        out,
        title="DOCX Parity Test",
        authors=[{"name": "Val Alpha", "affiliation": "Val Labs", "orcid": "0000-0000-0000-0001", "corresponding": True}],
        keywords=["ontology", "MCP"],
        declarations={"funding": "Val Labs"},
    )
    with zipfile.ZipFile(out) as zf:
        xml = zf.read("word/document.xml").decode("utf-8")
        core = zf.read("docProps/core.xml").decode("utf-8")
    assert "Val Alpha" in xml
    assert "Val Labs" in xml
    assert "0000-0000-0000-0001" in xml
    assert "Keywords: ontology, MCP" in xml
    assert "Declarations" in xml
    assert "Funding: Val Labs" in xml
    assert "Conflict of interest: Not applicable." in xml
    assert "### " not in xml
    assert "<dc:creator>Val Alpha</dc:creator>" in core


def test_build_prisma_flow_fulltext_evaluation() -> None:
    from omniresearch.eval import evaluate_fulltext_eligibility
    from omniresearch.journal import build_prisma_flow

    decisions = [{"included": True}, {"included": False, "reasons": ["off_topic"]}]
    ft_eval = evaluate_fulltext_eligibility(
        [{"id": "r1", "title": "Paper 1", "fulltext": "word " * 80}],
        min_words=50,
    )
    flow = build_prisma_flow(decisions, 2, fulltext_evaluation=ft_eval)
    assert flow["fulltext_status"] == "assessed"
    assert flow["fulltext_assessed"] == 1
    assert flow["studies_included"] == 1
    assert flow["status"] == "fulltext_assessed"


def test_pipeline_journal_fulltext_eligibility_and_native_class_presets(tmp_path: Path) -> None:
    from omniresearch.templates import resolve_conference_venue, resolve_journal_venue

    ieee_native = resolve_conference_venue("ieee", use_native_class=True)
    acm_native = resolve_conference_venue("acm", use_native_class=True)
    sn_native = resolve_journal_venue("springer", use_native_class=True)
    assert "IEEEtran" in ieee_native["documentclass"]
    assert "acmart" in acm_native["documentclass"]
    assert "sn-jnl" in sn_native["documentclass"]

    spec = ResearchSpec(
        run_id="f11-fulltext-prisma",
        mode="journal",
        venue="springer",
        topic="Fulltext PRISMA test",
        sections=[SectionSpec(id="intro", title="Introduction")],
    )
    source = {
        "title": "Eligible Study",
        "doi": "10.1000/eligible-2026",
        "verified": True,
        "url": "https://doi.org/10.1000/eligible-2026",
        "metadata": {"authors": ["A. Author"], "published": {"year": 2026}, "abstract": "Summary."},
        "verification": {"status": "verified", "api_endpoint": "https://example.org", "retrieved_at": "2026-01-01T00:00:00Z"},
    }
    long_text = " ".join(["evidence"] * 220)
    store = ArtifactStore(tmp_path / "runs")
    result = ResearchPipeline(
        store,
        {
            "sources": [{**source, "fulltext": long_text}],
            "citations": [source],
            "data": [1.0, 2.0, 3.0],
            "export_formats": ["md", "tex"],
        },
    ).run(spec)
    assert result["status"] == "done"
    run_dir = tmp_path / "runs" / "f11-fulltext-prisma"
    ft_path = run_dir / "literature" / "fulltext_eligibility.json"
    flow_path = run_dir / "literature" / "prisma_flow.json"
    assert ft_path.is_file()
    flow = json.loads(flow_path.read_text(encoding="utf-8"))
    assert flow["fulltext_status"] == "assessed"
    assert flow["studies_included"] == 1
    assert flow["status"] == "fulltext_assessed"


def test_journal_pipeline_resolves_all_extra_figure_and_table_refs(tmp_path: Path) -> None:
    import re
    from omniresearch.dataset import load_dataset

    csv_path = tmp_path / "repo.csv"
    csv_path.write_text("group,bytes,kb\nsrc,1024,1.0\ndocs,4096,4.0\ntests,2048,2.0\n", encoding="utf-8")
    dataset = load_dataset(csv_path)
    spec = ResearchSpec(
        run_id="f11-journal-refs",
        mode="journal",
        venue="springer",
        topic="Journal Cross-Ref Test",
        sections=[SectionSpec(id="results", title="Results")],
    )
    source = {
        "title": "Grounded Ontology Study",
        "doi": "10.1000/ont-ref",
        "verified": True,
        "url": "https://doi.org/10.1000/ont-ref",
        "metadata": {"authors": ["A. Author"], "published": {"year": 2026}, "abstract": "Summary."},
        "verification": {"status": "verified", "api_endpoint": "https://example.org", "retrieved_at": "2026-01-01T00:00:00Z"},
    }
    draft = (
        "# Results\n\n"
        "Summary in Table \\ref{tab:table_summary} and groups in Table \\ref{tab:table_groups}. "
        "Plots: Figure \\ref{fig:figure_histogram}, Figure \\ref{fig:figure_bar}, Figure \\ref{fig:figure_trend}, "
        "and Figure \\ref{fig:prisma}.\n"
    )
    store = ArtifactStore(tmp_path / "runs")
    result = ResearchPipeline(
        store,
        {
            "sources": [source],
            "citations": [source],
            "data": dataset["numeric_values"],
            "dataset": dataset,
            "section_drafts": {"results": draft},
            "export_formats": ["md", "tex"],
        },
    ).run(spec)
    assert result["status"] == "done"
    tex = (tmp_path / "runs" / "f11-journal-refs" / "manuscript" / "paper.tex").read_text(encoding="utf-8")
    refs = set(re.findall(r"\\ref\{([^}]+)\}", tex))
    labels = set(re.findall(r"\\label\{([^}]+)\}", tex))
    missing = sorted(refs - labels)
    assert missing == [], f"unresolved LaTeX refs: {missing}"
