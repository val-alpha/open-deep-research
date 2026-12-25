"""Minimal export helpers for Markdown, TeX, DOCX, PPTX, and optional PDF."""

import base64
from pathlib import Path
import tempfile
from xml.sax.saxutils import escape
import zipfile


def latex_escape(text: str) -> str:
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(char, char) for char in text)


def wrap_tex(markdown: str) -> str:
    body = latex_escape(markdown)
    return "\\documentclass{article}\n\\begin{document}\n" + body + "\n\\end{document}\n"


def export_docx(text: str, destination: str | Path) -> Path:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    paragraphs = "".join(f"<w:p><w:r><w:t>{escape(line)}</w:t></w:r></w:p>" for line in text.splitlines())
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{paragraphs}</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
    return path


def _journal_paragraph(text: str, style: str = "Normal") -> str:
    return (
        f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr>'
        f'<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'
    )


def _journal_styles() -> str:
    return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:line="360" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
  <w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>
  <w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>
</w:styles>'''


def export_journal_docx(
    text: str,
    destination: str | Path,
    *,
    title: str = "Journal review",
    authors: list[dict] | None = None,
    keywords: list[str] | None = None,
    declarations: dict | None = None,
    quality: dict | None = None,
    prisma: dict | None = None,
) -> Path:
    """Write a structured academic DOCX with an explicit review audit section."""

    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    paragraphs = [_journal_paragraph(title, "Title")]
    author_labels: list[str] = []
    for author in authors or []:
        name = str(author.get("name", "")).strip()
        if not name:
            continue
        extras: list[str] = []
        if str(author.get("affiliation", "")).strip():
            extras.append(str(author["affiliation"]).strip())
        if str(author.get("orcid", "")).strip():
            extras.append(f"ORCID: {str(author['orcid']).strip()}")
        if author.get("corresponding"):
            extras.append("Corresponding author")
        author_labels.append(f"{name} ({', '.join(extras)})" if extras else name)
    if author_labels:
        paragraphs.append(_journal_paragraph("; ".join(author_labels)))
    if keywords:
        paragraphs.append(_journal_paragraph("Keywords: " + ", ".join(str(k) for k in keywords)))
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("### "):
            paragraphs.append(_journal_paragraph(stripped[4:], "Heading2"))
        elif stripped.startswith("## "):
            paragraphs.append(_journal_paragraph(stripped[3:], "Heading2"))
        elif stripped.startswith("# "):
            paragraphs.append(_journal_paragraph(stripped[2:], "Heading1"))
        elif stripped.startswith("- "):
            paragraphs.append(_journal_paragraph("• " + stripped[2:]))
        else:
            paragraphs.append(_journal_paragraph(stripped))
    if prisma is not None:
        paragraphs.append(_journal_paragraph("PRISMA review audit", "Heading1"))
        paragraphs.append(_journal_paragraph(
            f"Identified={prisma.get('identification', 0)}; screened={prisma.get('screening', 0)}; "
            f"included={prisma.get('included', 0)}; fulltext=not_performed"
        ))
    if quality is not None:
        paragraphs.append(_journal_paragraph("Quality review audit", "Heading1"))
        paragraphs.append(_journal_paragraph(
            f"Aggregate={quality.get('aggregate', 'not available')}; "
            f"threshold={quality.get('threshold', 'not available')}; passed={quality.get('passed', False)}"
        ))
        paragraphs.append(_journal_paragraph(quality.get("limitations", "")))
    decl = declarations or {}
    paragraphs.append(_journal_paragraph("Declarations", "Heading1"))
    for label, key in (
        ("Funding", "funding"),
        ("Conflict of interest", "conflicts_of_interest"),
        ("Ethics approval", "ethics_approval"),
        ("Consent", "consent"),
        ("Data availability", "data_availability"),
        ("Code availability", "code_availability"),
    ):
        value = str(decl.get(key) or "").strip() or "Not applicable."
        paragraphs.append(_journal_paragraph(f"• {label}: {value}"))
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>' + ''.join(paragraphs) +
        '<w:sectPr><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>'
        '</w:body></w:document>'
    )
    content_types = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>'''
    root_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>'''
    document_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>'''
    core = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">
  <dc:title>{escape(title)}</dc:title><dc:creator>{escape('; '.join(str(a.get('name', '')).strip() for a in (authors or []) if str(a.get('name', '')).strip()) or 'OmniResearch')}</dc:creator>
</cp:coreProperties>'''
    app = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>OmniResearch</Application></Properties>'''
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("word/document.xml", document)
        archive.writestr("word/styles.xml", _journal_styles())
        archive.writestr("word/_rels/document.xml.rels", document_rels)
        archive.writestr("docProps/core.xml", core)
        archive.writestr("docProps/app.xml", app)
    return path


def export_pptx(slides: list[str], destination: str | Path) -> Path:
    if not slides:
        raise ValueError("at least one slide is required")
    try:
        from pptx import Presentation
        from pptx.util import Inches, Pt
    except ImportError as exc:
        raise RuntimeError("PPTX export requires python-pptx; install the project dependencies") from exc
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    presentation = Presentation()
    blank_layout = presentation.slide_layouts[6]
    for slide_text in slides:
        slide = presentation.slides.add_slide(blank_layout)
        lines = slide_text.splitlines() or [""]
        title_box = slide.shapes.add_textbox(Inches(0.6), Inches(0.4), Inches(8.8), Inches(1.0))
        title_frame = title_box.text_frame
        title_frame.text = lines[0]
        title_frame.word_wrap = True
        for paragraph in title_frame.paragraphs:
            for run in paragraph.runs:
                run.font.size = Pt(28)
                run.font.bold = True
        if len(lines) > 1:
            body_box = slide.shapes.add_textbox(Inches(0.6), Inches(1.6), Inches(8.8), Inches(5.2))
            body_frame = body_box.text_frame
            body_frame.text = "\n".join(lines[1:])
            body_frame.word_wrap = True
            for paragraph in body_frame.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(18)
    presentation.save(str(path))
    return path


def export_pdf(text: str, destination: str | Path) -> Path:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from xml.sax.saxutils import escape as xml_escape
    except ImportError as exc:
        raise RuntimeError("PDF export requires the reportlab optional dependency") from exc
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    story = []
    for line in text.splitlines() or [""]:
        story.append(Paragraph(xml_escape(line), styles["BodyText"]))
        story.append(Spacer(1, 4))
    document = SimpleDocTemplate(str(path), pagesize=A4)
    document.build(story)
    return path


def export_pdf_base64(text: str) -> str:
    with tempfile.TemporaryDirectory(prefix="omniresearch-pdf-") as temporary:
        path = Path(temporary) / "paper.pdf"
        export_pdf(text, path)
        return base64.b64encode(path.read_bytes()).decode("ascii")
