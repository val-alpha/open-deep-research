import zipfile

from omniresearch.export import export_docx, export_pdf, export_pptx
from omniresearch.tools import (
    SourceRecord,
    ToolRegistry,
    build_default_registry,
    compile_tex,
    deduplicate_sources,
    make_figure,
    make_table,
    run_analysis,
    style_check,
    verify_citation,
)


def test_deduplicate_sources_and_verify_citation():
    first = SourceRecord(title="Example", doi="10.0000/EXAMPLE", verified=False)
    duplicate = SourceRecord(title="Example duplicate", doi="10.0000/example", verified=True)
    unique = deduplicate_sources([first, duplicate])
    assert len(unique) == 1
    assert unique[0].verified is True
    assert verify_citation(unique[0], adapters=[])["status"] == "not_found"
    evidenced = SourceRecord(
        title="Example",
        verification={
            "status": "verified",
            "api_endpoint": "https://example.org/verify",
            "retrieved_at": "2026-01-01T00:00:00Z",
        },
    )
    assert verify_citation(evidenced, adapters=[])["status"] == "verified"
    assert verify_citation(SourceRecord(title="Unknown"), adapters=[])["status"] == "not_found"
    assert verify_citation(SourceRecord(title=""), adapters=[])["status"] == "invalid"


def test_dedup_does_not_downgrade_verified_evidence():
    first = SourceRecord(
        title="Example",
        doi="10.0000/example",
        verified=True,
        verification={
            "status": "verified",
            "api_endpoint": "https://example.org/verify",
            "retrieved_at": "2026-01-01T00:00:00Z",
        },
    )
    duplicate = SourceRecord(
        title="Example duplicate",
        doi="10.0000/example",
        verification={
            "status": "metadata_retrieved",
            "api_endpoint": "https://example.org/search",
            "retrieved_at": "2026-01-02T00:00:00Z",
        },
    )

    unique = deduplicate_sources([first, duplicate])

    assert unique[0].verified is True
    assert unique[0].verification["status"] == "verified"
    assert unique[0].verification["api_endpoint"] == "https://example.org/verify"


def test_table_figure_and_analysis(tmp_path):
    rows = [{"name": "A", "value": 1}, {"name": "B", "value": 2}]
    markdown = make_table(rows)
    booktabs = make_table(rows, output_format="booktabs")
    assert "| name | value |" in markdown
    assert "\\begin{table}" in booktabs
    figure = make_figure([1, 2, 3], tmp_path / "figure.svg")
    assert (tmp_path / "figure.svg").read_text(encoding="utf-8").startswith("<svg")
    assert figure["format"] == "svg"
    metrics = run_analysis([1, 2, 3])
    assert metrics["mean"] == 2
    assert metrics["count"] == 3


def test_compile_tex_fix_loop_and_style_check():
    result = compile_tex("Hello")
    assert result["status"] == "fixed"
    assert "\\documentclass{article}" in result["tex"]
    assert "\\begin{document}" in result["tex"]
    assert "\\end{document}" in result["tex"]
    valid = compile_tex("\\documentclass{article}\n\\begin{document}\nHello\n\\end{document}")
    assert valid["status"] == "ok"
    assert style_check("Dalam rangka melakukan analisis")["issues"]


def test_registry_aliases_and_exports(tmp_path):
    registry = build_default_registry()
    assert "search_web" in registry.names()
    alias_registry = ToolRegistry()
    alias_registry.register("search_web", lambda values: deduplicate_sources(values))
    assert alias_registry.call("search_web_multi", [{"title": "A"}])[0].title == "A"
    docx = export_docx("Hello", tmp_path / "paper.docx")
    pptx = export_pptx(["One", "Two"], tmp_path / "slides.pptx")
    pdf = export_pdf("Hello", tmp_path / "paper.pdf")
    with zipfile.ZipFile(docx) as archive:
        assert "word/document.xml" in archive.namelist()
    with zipfile.ZipFile(pptx) as archive:
        assert "ppt/slides/slide2.xml" in archive.namelist()
    assert pdf.read_bytes().startswith(b"%PDF")
