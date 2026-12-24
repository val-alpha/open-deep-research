import base64
import subprocess

import pytest

from omniresearch.compiler import compile_tex_document, compile_tex_tool
from omniresearch.export import export_pdf


def successful_runner(command, cwd, timeout):
    export_pdf("Compiled PDF", cwd / "main.pdf")
    return subprocess.CompletedProcess(command, 0, stdout="ok", stderr="")


def test_compile_tex_document_returns_pdf():
    result = compile_tex_document("Hello", runner=successful_runner, engine="tectonic")

    assert result["status"] == "success"
    assert result["engine"] == "tectonic"
    assert base64.b64decode(result["pdf_base64"]).startswith(b"%PDF")
    assert "added_documentclass" in result["normalization_errors"]


def test_compile_tex_tool_writes_within_output_root(tmp_path, monkeypatch):
    root = tmp_path / "allowed"
    monkeypatch.setenv("OMNIRESEARCH_OUTPUT_DIR", str(root))
    monkeypatch.setattr(
        "omniresearch.compiler.compile_tex_document",
        lambda *args, **kwargs: {
            "status": "success",
            "pdf_base64": base64.b64encode(b"%PDF-fake").decode("ascii"),
            "errors": [],
        },
    )

    result = compile_tex_tool("Hello", output_path="nested/compiled.pdf")

    assert result["status"] == "success"
    target = root / "nested" / "compiled.pdf"
    assert target.read_bytes() == b"%PDF-fake"
    assert result["pdf_path"] == str(target)


def test_compile_tex_tool_rejects_output_outside_root(tmp_path, monkeypatch):
    root = tmp_path / "allowed"
    monkeypatch.setenv("OMNIRESEARCH_OUTPUT_DIR", str(root))
    outside = tmp_path / "escape.pdf"
    monkeypatch.setattr(
        "omniresearch.compiler.compile_tex_document",
        lambda *args, **kwargs: {
            "status": "success",
            "pdf_base64": base64.b64encode(b"%PDF-fake").decode("ascii"),
            "errors": [],
        },
    )

    result = compile_tex_tool("Hello", output_path=str(outside))

    assert result["status"] == "error"
    assert result["errors"][0]["stage"] == "output"
    assert not outside.exists()


def test_compile_tex_document_returns_structured_failure():
    def failing_runner(command, cwd, timeout):
        return subprocess.CompletedProcess(command, 1, stdout="bad tex", stderr="")

    result = compile_tex_document("Hello", runner=failing_runner)

    assert result["status"] == "error"
    assert result["errors"][0]["stage"] == "compile"
    assert "bad tex" in result["errors"][0]["message"]


def test_compile_tex_document_reports_missing_engine():
    result = compile_tex_document("Hello", engine="definitely-not-a-tex-engine")

    assert result["status"] == "error"
    assert result["errors"][0]["stage"] == "engine"


def test_compile_tex_document_rejects_engine_path():
    result = compile_tex_document(
        "Hello",
        engine="C:/Windows/System32/notepad.exe",
        runner=successful_runner,
    )

    assert result["status"] == "error"
    assert result["errors"][0]["stage"] == "engine"


def test_compile_tex_document_rejects_unsafe_tex():
    result = compile_tex_document("\\input{secret}", runner=successful_runner)

    assert result["status"] == "error"
    assert result["errors"][0]["stage"] == "unsafe_tex"


def test_compile_tex_document_rejects_csname_commands():
    for source in ("\\csname input\\endcsname{secret}", "\\csname write18\\endcsname{id}"):
        result = compile_tex_document(source, runner=successful_runner)

        assert result["status"] == "error"
        assert result["errors"][0]["stage"] == "unsafe_tex"


def test_mcp_compile_rejects_client_numeric_bounds():
    with pytest.raises(TypeError):
        compile_tex_tool("Hello", timeout=10**9)


def test_compile_tex_document_allows_declared_assets(tmp_path):
    figure = tmp_path / "figure.pdf"
    export_pdf("Figure", figure)
    bibliography = tmp_path / "references.bib"
    bibliography.write_text("@misc{example, title={Example}}\n", encoding="utf-8")

    def runner(command, cwd, timeout):
        assert (cwd / "figures" / "figure.pdf").exists()
        assert (cwd / "references.bib").exists()
        return successful_runner(command, cwd, timeout)

    source = "\\documentclass{article}\n\\begin{document}\n\\includegraphics{figures/figure.pdf}\n\\bibliography{references}\n\\end{document}\n"
    result = compile_tex_document(
        source,
        runner=runner,
        assets={"figures/figure.pdf": figure, "references.bib": bibliography},
    )

    assert result["status"] == "success"


def test_compile_tex_document_rejects_undeclared_graphics():
    result = compile_tex_document("\\includegraphics{figures/figure.pdf}", runner=successful_runner)

    assert result["status"] == "error"
    assert result["errors"][0]["stage"] == "unsafe_tex"


@pytest.mark.parametrize(
    "source",
    [
        "\\includegraphics {/etc/secret.pdf}",
        "\\includegraphics[width=1cm] {/etc/secret.pdf}",
        "\\includegraphics% comment\n{/etc/secret.pdf}",
        "\\bibliography {/etc/secret}",
    ],
)
def test_compile_tex_document_rejects_asset_command_bypasses(source):
    result = compile_tex_document(source, runner=successful_runner)

    assert result["status"] == "error"
    assert result["errors"][0]["stage"] == "unsafe_tex"
