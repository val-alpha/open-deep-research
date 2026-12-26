"""Tests for F13.1 and F13.2 global publication standards hardening."""

from __future__ import annotations

from omniresearch.llm_writer import default_academic_sections
from omniresearch.spec import DeclarationsSpec
from omniresearch.templates import (
    extract_abstract_from_markdown,
    render_conference_tex,
    render_journal_tex,
    sanitize_abstract_text,
)


def test_sanitize_abstract_strips_citations_and_caps_words() -> None:
    raw = (
        "# Abstract\n\n"
        "This study evaluates ontology-grounded MCP agents \\cite{arxiv_2602_03439} "
        "using reproducible pipelines [arxiv_2506_13538]. "
        + " ".join(["Evidence word."] * 140)
    )
    cleaned = sanitize_abstract_text(raw, max_words=250)
    assert "\\cite" not in cleaned
    assert "[arxiv_" not in cleaned
    assert len(cleaned.split()) <= 250
    assert cleaned.endswith(".")


def test_conference_tex_uses_abstract_env_keywords_after_orcid_credit_ack_appendix() -> None:
    md = (
        "# Abstract\n\n"
        "Concise summary without references \\cite{ref1} explaining the method and results.\n\n"
        "# Introduction\n\n"
        "Body prose citing \\cite{ref1}.\n"
    )
    tex = render_conference_tex(
        md,
        title="F13 Paper Title",
        venue="ieee",
        authors=[{"name": "Val Alpha", "affiliation": "Val Labs", "orcid": "0000-0001-2345-6789", "corresponding": True}],
        keywords=["ontology", "MCP"],
        declarations=DeclarationsSpec(
            funding="Val Labs",
            author_contributions="Val Alpha: Conceptualization, Software.",
            acknowledgements="We thank our reviewers.",
        ).model_dump(),
        appendix="# Supplementary Details\n\nExtra derivation notes.\n",
        reference_keys=["ref1"],
    )
    assert "\\usepackage[hidelinks]{hyperref}" in tex
    assert "\\begin{abstract}" in tex
    assert "\\section*{Abstract}" not in tex
    assert "\\cite{ref1}" not in tex.split("\\end{abstract}")[0]
    assert tex.index("\\end{abstract}") < tex.index("\\textbf{Keywords:}")
    assert "\\href{https://orcid.org/0000-0001-2345-6789}{0000-0001-2345-6789}" in tex
    assert "Author contributions (CRediT):" in tex
    assert "\\section*{Acknowledgements}" in tex
    assert "\\appendix" in tex


def test_journal_tex_replaces_placeholder_abstract_and_includes_natbib_hyperref() -> None:
    md = (
        "# Abstract\n\n"
        "Real LLM-written journal abstract describing scope and findings [arxiv_2602_03439].\n\n"
        "# Introduction\n\n"
        "Journal body citing [arxiv_2602_03439].\n"
    )
    extracted = extract_abstract_from_markdown(md)
    assert "Real LLM-written journal abstract" in extracted

    tex = render_journal_tex(
        md,
        title="F13 Journal Title",
        venue="springer",
        abstract="Metadata-based systematic review of F13 Journal Title. Fulltext eligibility assessment was not performed.",
        authors=[{"name": "Val Alpha", "affiliation": "Val Labs", "orcid": "https://orcid.org/0000-0001-2345-6789"}],
        keywords=["systematic review", "MCP"],
        declarations=DeclarationsSpec(
            funding="Val Labs",
            author_contributions="Val Alpha: Methodology, Writing.",
            acknowledgements="Thanks to open-source maintainers.",
        ).model_dump(),
        appendix="# Protocol Notes\n\nSearch string details.\n",
        reference_keys=["arxiv_2602_03439"],
    )
    assert "natbib}" in tex and "numbers,sort&compress" in tex
    assert "\\usepackage[hidelinks]{hyperref}" in tex
    assert "Real LLM-written journal abstract describing scope and findings." in tex
    assert "Fulltext eligibility assessment was not performed." not in tex.split("\\end{abstract}")[0]
    assert "\\href{https://orcid.org/0000-0001-2345-6789}{0000-0001-2345-6789}" in tex
    assert "Author contributions (CRediT):" in tex
    assert "\\section*{Acknowledgements}" in tex
    assert "\\appendix" in tex


def test_default_academic_sections_tight_conclusion_and_optional_threats() -> None:
    for mode in ("paper", "journal"):
        secs = default_academic_sections(mode=mode)
        conc = next(s for s in secs if s.id == "conclusion")
        assert 180 <= conc.word_target <= 300
        assert all(s.id != "threats_to_validity" for s in secs)

        secs_with = default_academic_sections(mode=mode, include_threats_to_validity=True)
        ids = [s.id for s in secs_with]
        assert "threats_to_validity" in ids
        assert ids.index("discussion") < ids.index("threats_to_validity") < ids.index("conclusion")


def test_sources_to_bib_emits_rich_fields_and_entry_types() -> None:
    from omniresearch.references import sources_to_bib

    bib = sources_to_bib([
        {
            "title": "Journal Article Study",
            "doi": "10.1000/j-2026",
            "url": "https://doi.org/10.1000/j-2026",
            "metadata": {
                "authors": ["A. Smith"],
                "container-title": ["Journal of AI"],
                "volume": "12",
                "issue": "3",
                "page": "45-67",
                "publisher": "Springer",
                "publication_year": 2026,
            },
        },
        {
            "title": "Conference Paper Study",
            "doi": "10.1000/c-2026",
            "metadata": {
                "authors": ["B. Jones"],
                "type": "proceedings-article",
                "container-title": ["Proc. NeurIPS"],
                "pages": "100-112",
                "publication_year": 2026,
            },
        },
    ])
    assert "@article{10_1000_j_2026," in bib
    assert "journal = {Journal of AI}" in bib
    assert "volume = {12}" in bib
    assert "number = {3}" in bib
    assert "pages = {45-67}" in bib
    assert "publisher = {Springer}" in bib
    assert "@inproceedings{10_1000_c_2026," in bib
    assert "booktitle = {Proc. NeurIPS}" in bib


def test_rank_sources_peer_reviewed_first_and_prisma_counts() -> None:
    from omniresearch.workflows import RECOMMENDED_MIN_PAPERS, rank_sources_peer_reviewed_first

    assert RECOMMENDED_MIN_PAPERS["paper"] >= 20
    assert RECOMMENDED_MIN_PAPERS["journal"] >= 30

    ranked = rank_sources_peer_reviewed_first([
        {"title": "Preprint Only", "arxiv_id": "2601.00001"},
        {"title": "Peer Reviewed DOI", "doi": "10.1000/pr", "metadata": {"journal": "Nature"}, "verified": True},
    ])
    assert ranked[0]["title"] == "Peer Reviewed DOI"

    tex = render_journal_tex(
        "# Abstract\n\nClean summary.\n\n# Introduction\n\nBody.\n",
        title="PRISMA Counts Test",
        prisma={
            "identification": 20,
            "duplicates_removed": 3,
            "screening": 17,
            "records_excluded": 5,
            "included": 12,
            "fulltext_status": "performed",
            "fulltext_retrieved": 12,
            "fulltext_excluded": 2,
        },
    )
    assert "Duplicates removed: 3" in tex
    assert "Records excluded: 5" in tex
    assert "Fulltext eligibility assessment: performed (retrieved: 12, excluded: 2)" in tex


def test_use_native_class_wired_into_conference_and_journal_renderers() -> None:
    md = "# Abstract\n\nClean summary.\n\n# Introduction\n\nBody.\n"
    ieee_tex = render_conference_tex(md, title="IEEE Native", venue="ieee", use_native_class=True)
    assert "IEEEtran" in ieee_tex

    acm_tex = render_conference_tex(md, title="ACM Native", venue="acm", use_native_class=True)
    assert "acmart" in acm_tex

    springer_tex = render_journal_tex(md, title="Springer Native", venue="springer", use_native_class=True)
    assert "sn-jnl" in springer_tex

    els_tex = render_journal_tex(md, title="Elsevier Native", venue="elsarticle", use_native_class=True)
    assert "elsarticle" in els_tex


def test_welch_t_test_and_analyze_dataset_inferential_stats() -> None:
    from omniresearch.analysis import analyze_dataset, welch_t_test

    wt = welch_t_test([10.0, 11.0, 12.0, 11.5], [5.0, 5.5, 6.0, 4.8])
    assert wt is not None
    assert wt["mean_diff"] > 5.0
    assert wt["cohens_d"] > 2.0
    assert wt["p_value"] < 0.01
    assert wt["ci95_low"] < wt["mean_diff"] < wt["ci95_high"]

    ds = {
        "rows": [
            {"group": "baseline", "score": 5.0},
            {"group": "baseline", "score": 5.5},
            {"group": "baseline", "score": 6.0},
            {"group": "proposed", "score": 10.0},
            {"group": "proposed", "score": 10.5},
            {"group": "proposed", "score": 11.0},
        ],
        "columns": {"group": "categorical", "score": "numeric"},
        "primary_numeric_column": "score",
    }
    res = analyze_dataset(ds)
    assert len(res["inferential_tests"]) == 1
    assert res["inferential_tests"][0]["metric_column"] == "score"
    assert res["inferential_tests"][0]["p_value"] < 0.01


def test_llm_writer_injects_omni_natural_writing_skills() -> None:
    from omniresearch.llm_writer import LlmSectionWriter, load_writing_skill_rules

    en_rules = load_writing_skill_rules("en")
    id_rules = load_writing_skill_rules("id")
    assert "one clear main idea" in en_rules.lower()
    assert "satu ide utama" in id_rules.lower()

    writer = LlmSectionWriter(api_key="test-key")
    en_prompt = writer.system_prompt(["ref1"], language="en")
    id_prompt = writer.system_prompt(["ref1"], language="id")
    assert "Natural writing style rules:" in en_prompt
    assert "one clear main idea" in en_prompt.lower()
    assert "Natural writing style rules:" in id_prompt
    assert "satu ide utama" in id_prompt.lower()

    no_skill = writer.system_prompt(["ref1"], language="en", use_writing_skill=False)
    assert "Natural writing style rules:" not in no_skill
