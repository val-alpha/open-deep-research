import base64
import builtins
import copy
import hashlib
import json
import zipfile

from pptx import Presentation

from omniresearch.cli import main
from omniresearch.journal import (
    build_prisma_checklist,
    build_prisma_flow,
    normalize_screening_decisions,
    score_journal_quality,
)
from omniresearch.store import ArtifactStore


def _zip_text(path, name):
    with zipfile.ZipFile(path) as archive:
        return archive.read(name).decode("utf-8")


def test_prisma_flow_records_limits_and_missing_reasons():
    decisions = normalize_screening_decisions([], [
        {"title": "Keep", "identifier": "doi:keep", "included": True, "score": 1.0, "reasons": []},
        {"title": "Drop", "identifier": "doi:drop", "included": False, "score": 0.0, "reasons": []},
    ])

    flow = build_prisma_flow(decisions, identified_count=4)

    assert flow["identification"] == 4
    assert flow["duplicates_removed"] == 2
    assert flow["screening"] == 2
    assert flow["records_excluded"] == 1
    assert flow["included"] == 1
    assert flow["fulltext_status"] == "not_performed"
    assert flow["studies_included"] == 0
    assert flow["valid"] is False
    assert "missing_exclusion_reasons" in flow["issues"]
    checklist = build_prisma_checklist(flow)
    assert checklist["status"] == "partial"
    assert any(item["status"] == "not_performed" for item in checklist["items"])
    fulltext_item = next(item for item in checklist["items"] if item["item"] == "Fulltext eligibility assessment")
    assert fulltext_item["evidence"] == "literature/prisma_flow.json"
    partial_flow = build_prisma_flow(decisions, identified_count=5, deduplication_complete=False)
    assert partial_flow["duplicates_removed"] is None
    assert partial_flow["unscreened_records"] == 3
    assert partial_flow["deduplication_status"] == "not_assessed"


def test_quality_score_uses_actual_verification_and_screening():
    source = {
        "title": "BERT review",
        "doi": "10.0000/bert",
        "url": "https://example.org/bert",
        "metadata": {
            "authors": ["A. Author"],
            "abstract": "BERT systematic review",
            "year": 2024,
            "venue": "Example Journal",
        },
    }
    decisions = normalize_screening_decisions([source], [{
        "title": source["title"],
        "identifier": "doi:10.0000/bert",
        "included": True,
        "score": 1.5,
        "reasons": [],
    }])

    verified = score_journal_quality([source], [{"status": "verified", "source": source}], decisions)
    unverified = score_journal_quality([source], [{"status": "not_found", "source": source}], decisions)

    assert verified["passed"] is True
    assert verified["aggregate"] >= verified["threshold"]
    assert unverified["passed"] is False
    assert "unverified_citation" in unverified["issues"]
    perfect = score_journal_quality(
        [source],
        [{"status": "verified", "source": source}],
        decisions,
        threshold=1.0,
    )
    assert perfect["aggregate"] == 1.0
    assert perfect["passed"] is True


def test_journal_pipeline_writes_prisma_quality_and_all_exports(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["export_formats"] = ["md", "tex", "pdf", "docx", "pptx"]

    result = pipeline_factory(ArtifactStore(tmp_path / "journal"), context).run(
        spec_factory(run_id="journal-f3", mode="journal")
    )

    assert result["status"] == "done"
    run_dir = tmp_path / "journal" / "journal-f3"
    flow = json.loads((run_dir / "literature" / "prisma_flow.json").read_text(encoding="utf-8"))
    quality = json.loads((run_dir / "literature" / "quality.json").read_text(encoding="utf-8"))
    checklist = json.loads((run_dir / "literature" / "prisma_checklist.json").read_text(encoding="utf-8"))
    assert flow["valid"] is True
    assert flow["status"] == "metadata_only"
    assert flow["fulltext_status"] == "not_performed"
    assert quality["passed"] is True
    assert quality["sources"][0]["verified"] is True
    assert checklist["status"] == "partial"
    tex = (run_dir / "manuscript" / "paper.tex").read_text(encoding="utf-8")
    assert "\\documentclass[preprint,12pt]{elsarticle}" in tex
    assert "\\bibliographystyle{elsarticle-num}" in tex
    assert "PRISMA review flow" in tex
    assert "Quality assessment" in tex
    assert "Evidence sources" in tex
    assert "\\cite{" in tex
    manifest = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    paths = [artifact["path"] for artifact in manifest["artifacts"]]
    assert len(paths) == len(set(paths))
    for artifact in manifest["artifacts"]:
        data = (run_dir / artifact["path"]).read_bytes()
        assert artifact["sha256"] == hashlib.sha256(data).hexdigest()
    for name in ("paper.md", "paper.tex", "paper.pdf", "paper.docx", "slides.pptx"):
        assert (run_dir / "export" / name).exists()
    document = _zip_text(run_dir / "export" / "paper.docx", "word/document.xml")
    styles = _zip_text(run_dir / "export" / "paper.docx", "word/styles.xml")
    assert "PRISMA review audit" in document
    assert "Quality review audit" in document
    assert "Times New Roman" in styles
    slides = "".join(
        _zip_text(run_dir / "export" / "slides.pptx", f"ppt/slides/slide{index}.xml")
        for index in range(1, 5)
    )
    assert "PRISMA" in slides
    assert "Quality assessment" in slides
    assert "fulltext=not_performed" in slides
    presentation = Presentation(str(run_dir / "export" / "slides.pptx"))
    assert len(presentation.slides) == 4
    consumer_text = " ".join(
        shape.text
        for slide in presentation.slides
        for shape in slide.shapes
        if hasattr(shape, "text")
    )
    assert "PRISMA" in consumer_text
    assert "Quality assessment" in consumer_text


def test_journal_quality_gate_rejects_low_score(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["screening"] = [{
        "title": "Verified example source",
        "identifier": "doi:10.0000/example",
        "included": True,
        "score": 0.0,
        "reasons": [],
    }]
    context["export_formats"] = ["md", "tex"]

    result = pipeline_factory(
        ArtifactStore(tmp_path / "low-quality"),
        context,
        max_review_rounds=0,
    ).run(spec_factory(run_id="low-quality", mode="journal"))

    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"
    gates = json.loads((tmp_path / "low-quality" / "low-quality" / "audit" / "gates.json").read_text(encoding="utf-8"))
    assert gates["quality"]["passed"] is False
    assert "quality_below_threshold" in gates["quality"]["failures"]


def test_journal_prisma_gate_rejects_missing_exclusion_reason(spec_factory, valid_context, tmp_path, pipeline_factory):
    context = copy.deepcopy(valid_context)
    context["screening"] = [
        {
            "title": "Verified example source",
            "identifier": "doi:10.0000/example",
            "included": True,
            "score": 1.0,
            "reasons": [],
        },
        {"title": "Drop", "identifier": "doi:drop", "included": False, "score": 0.0, "reasons": []},
    ]
    context["export_formats"] = ["md", "tex"]

    result = pipeline_factory(
        ArtifactStore(tmp_path / "bad-prisma"),
        context,
        max_review_rounds=0,
    ).run(spec_factory(run_id="bad-prisma", mode="journal"))

    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"
    gates = json.loads((tmp_path / "bad-prisma" / "bad-prisma" / "audit" / "gates.json").read_text(encoding="utf-8"))
    assert gates["prisma"]["passed"] is False
    assert "missing_exclusion_reasons" in gates["prisma"]["failures"]


def test_journal_svg_fallback_omits_missing_pdf_asset(spec_factory, valid_context, tmp_path, pipeline_factory, monkeypatch):
    context = copy.deepcopy(valid_context)
    context["data"] = [1, 2]
    context["export_formats"] = ["tex", "pdf"]
    captured = {}

    def compiler(source, **kwargs):
        captured["source"] = source
        captured["assets"] = kwargs.get("assets", {})
        return {"status": "success", "pdf_base64": base64.b64encode(b"%PDF-fake").decode("ascii")}

    original_import = builtins.__import__

    def without_matplotlib(name, *args, **kwargs):
        if name.startswith("matplotlib"):
            raise ImportError("matplotlib unavailable")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_matplotlib)
    result = pipeline_factory(
        ArtifactStore(tmp_path / "svg-journal"),
        context,
        pdf_compiler=compiler,
    ).run(spec_factory(run_id="svg-journal", mode="journal"))

    assert result["status"] == "done"
    assert "figures/figure.svg" in captured["source"]
    assert "figures/figure.pdf" not in captured["source"]
    assert "\\includegraphics" not in captured["source"]
    assert "figures/figure.pdf" not in captured["assets"]


def test_demo_journal_cli_uses_default_export_set(tmp_path, capsys):
    status = main([
        "--mode", "journal",
        "--run-id", "demo-journal",
        "--output", str(tmp_path),
    ])

    assert status == 0
    assert "done" in capsys.readouterr().out
    run_dir = tmp_path / "demo-journal"
    for name in ("paper.md", "paper.tex", "paper.pdf", "paper.docx", "slides.pptx"):
        assert (run_dir / "export" / name).exists()
