"""Tests for F12.1 and F12.2 workflow parity and live hooks."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from omniresearch.workflows import build_run_spec, find_missing_tex_labels, launch_run


class _StubWriter:
    def write_section(self, section, topic, sources, **kwargs):
        return f"# {section.title}\n\nGrounded draft for {topic} (see Table \\ref{{tab:main}}).\n"


class _SecretFailingWriter:
    def write_section(self, section, topic, sources, **kwargs):
        raise RuntimeError("gateway error Bearer topsecret-token-999")


def test_build_run_spec_supports_f10_f11_fields_and_validates() -> None:
    spec = build_run_spec(
        run_id="f12-spec",
        mode="journal",
        topic="F12 Parity Test",
        venue="springer",
        reporting_guideline="strobe",
        authors=[{"name": "Val Alpha", "affiliation": "Val Labs", "corresponding": True}],
        keywords=["ontology", "MCP"],
        declarations={"funding": "Val Labs"},
        min_papers=2,
        academic_sections=True,
    )
    assert spec.venue == "springer"
    assert spec.reporting_guideline == "strobe"
    assert spec.authors[0].name == "Val Alpha"
    assert spec.keywords == ["ontology", "MCP"]
    assert spec.declarations.funding == "Val Labs"
    assert spec.required_sources["min_papers"] == 2

    with pytest.raises(ValueError, match="reporting_guideline"):
        build_run_spec(run_id="bad-gl", mode="journal", topic="Bad", reporting_guideline="unknown")
    with pytest.raises(ValueError, match="min_papers"):
        build_run_spec(run_id="bad-min", mode="journal", topic="Bad", min_papers=0)


def test_find_missing_tex_labels() -> None:
    tex_ok = "\\begin{table}\\label{tab:main}\\end{table} See Table \\ref{tab:main}."
    assert find_missing_tex_labels(tex_ok) == []
    tex_bad = "See Table \\ref{tab:missing} and Figure \\ref{fig:gone} and \\ref{tab:main} \\label{tab:main}."
    assert find_missing_tex_labels(tex_bad) == ["fig:gone", "tab:missing"]


def test_launch_run_live_journal_wires_sources_writer_fulltext_and_label_guard(tmp_path: Path) -> None:
    src = {
        "title": "Verified Ontology Study",
        "arxiv_id": "2602.03439",
        "verified": True,
        "url": "https://arxiv.org/abs/2602.03439",
        "metadata": {"authors": ["A. Author"], "published": {"year": "2026"}, "abstract": "Abstract."},
        "verification": {
            "status": "verified",
            "api_endpoint": "https://export.arxiv.org/api/query",
            "retrieved_at": "2026-12-26T00:00:00Z",
            "method": "arxiv_api_live",
        },
    }
    res = launch_run(
        mode="journal",
        topic="F12 Live Journal",
        run_id="f12-live-journal",
        runs_dir=tmp_path,
        venue="springer",
        reporting_guideline="strobe",
        authors=[{"name": "Val Alpha", "affiliation": "Val Labs", "corresponding": True}],
        keywords=["ontology", "MCP"],
        declarations={"funding": "Val Labs"},
        fulltext_records=[{"id": "r1", "title": "Verified Ontology Study", "fulltext": "evidence " * 80}],
        live=True,
        max_sources=3,
        source_fetcher=lambda q, limit: [src],
        section_writer=_StubWriter(),
        formats=["md", "tex"],
    )
    assert res["status"] == "done"
    assert res["live"] is True
    assert res["venue"] == "springer"
    assert res["reporting_guideline"] == "strobe"
    assert res["missing_labels"] == []
    assert all(v == "llm" for v in res["writer_status"]["sections"].values())

    run_dir = tmp_path / "f12-live-journal"
    assert (run_dir / "literature" / "strobe_checklist.json").is_file()
    assert (run_dir / "literature" / "fulltext_eligibility.json").is_file()
    tex = (run_dir / "manuscript" / "paper.tex").read_text(encoding="utf-8")
    assert "Val Alpha" in tex
    assert "Venue preset: springer" in tex
    assert "Funding:}" in tex or "\\textbf{Funding:}" in tex


def test_launch_run_live_sanitizes_writer_error_on_fallback(tmp_path: Path) -> None:
    src = {
        "title": "Verified Fallback Study",
        "doi": "10.1000/f12-fb",
        "verified": True,
        "url": "https://doi.org/10.1000/f12-fb",
        "metadata": {"authors": ["B. Author"], "published": {"year": "2026"}},
        "verification": {
            "status": "verified",
            "api_endpoint": "https://api.crossref.org",
            "retrieved_at": "2026-12-26T00:00:00Z",
        },
    }
    res = launch_run(
        mode="paper",
        topic="F12 Fallback Test",
        run_id="f12-fallback",
        runs_dir=tmp_path,
        live=True,
        source_fetcher=lambda q, limit: [src],
        section_writer=_SecretFailingWriter(),
        formats=["md", "tex"],
    )
    assert res["status"] == "done"
    ws_path = tmp_path / "f12-fallback" / "audit" / "writer_status.json"
    saved = ws_path.read_text(encoding="utf-8")
    assert "topsecret-token-999" not in saved
    assert "[REDACTED]" in saved
    assert json.loads(saved)["details"]["intro"]["mode"] == "fallback"
