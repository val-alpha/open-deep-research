"""LaTeX templates, venue presets, and publication-grade Markdown-to-LaTeX rendering."""

from __future__ import annotations

import re
from typing import Any

from .export import latex_escape


CONFERENCE_VENUE_PRESETS: dict[str, dict[str, str]] = {
    "default": {
        "documentclass": "\\documentclass{article}",
        "geometry": "\\usepackage[margin=1in]{geometry}",
        "bibstyle": "plain",
        "comment": "% Venue preset: default conference article",
    },
    "none": {
        "documentclass": "\\documentclass{article}",
        "geometry": "\\usepackage[margin=1in]{geometry}",
        "bibstyle": "plain",
        "comment": "% Venue preset: default conference article",
    },
    "ieee": {
        "documentclass": "\\documentclass[twocolumn,10pt]{article}",
        "geometry": "\\usepackage[margin=0.65in]{geometry}",
        "bibstyle": "plain",
        "comment": "% Venue preset: ieee (IEEEtran-compatible two-column layout)",
    },
    "acm": {
        "documentclass": "\\documentclass[twocolumn,10pt]{article}",
        "geometry": "\\usepackage[margin=0.8in]{geometry}",
        "bibstyle": "plain",
        "comment": "% Venue preset: acm (ACM-compatible two-column layout)",
    },
}

JOURNAL_VENUE_PRESETS: dict[str, dict[str, str]] = {
    "elsarticle": {
        "documentclass": "\\documentclass[preprint,12pt]{elsarticle}",
        "geometry": "",
        "bibstyle": "elsarticle-num",
        "frontmatter": "elsarticle",
        "comment": "% Venue preset: elsarticle",
    },
    "none": {
        "documentclass": "\\documentclass[preprint,12pt]{elsarticle}",
        "geometry": "",
        "bibstyle": "elsarticle-num",
        "frontmatter": "elsarticle",
        "comment": "% Venue preset: elsarticle",
    },
    "default": {
        "documentclass": "\\documentclass[preprint,12pt]{elsarticle}",
        "geometry": "",
        "bibstyle": "elsarticle-num",
        "frontmatter": "elsarticle",
        "comment": "% Venue preset: elsarticle",
    },
    "springer": {
        "documentclass": "\\documentclass[12pt]{article}",
        "geometry": "\\usepackage[margin=1in]{geometry}",
        "bibstyle": "plain",
        "frontmatter": "article",
        "comment": "% Venue preset: springer (sn-jnl compatible layout)",
    },
    "generic": {
        "documentclass": "\\documentclass[11pt]{article}",
        "geometry": "\\usepackage[margin=1in]{geometry}",
        "bibstyle": "plain",
        "frontmatter": "article",
        "comment": "% Venue preset: generic journal article",
    },
}

_TOP_LEVEL_HEADINGS = {
    "abstract",
    "introduction",
    "related work",
    "methodology",
    "method",
    "results",
    "discussion",
    "conclusion",
    "conclusions",
}

_INLINE_TOKEN_RE = re.compile(
    r"(\\(?:ref|cite)\{[A-Za-z0-9_:\-.,]+\})"
    r"|(\[(?:doi|arxiv|pmid|pmcid|title):[^\]]+\])"
    r"|(\*\*[^*\n]+\*\*)"
    r"|(\*[^*\n]+\*)"
    r"|(`[^`\n]+`)"
)


NATIVE_CONFERENCE_CLASSES: dict[str, dict[str, str]] = {
    "ieee": {
        "class_name": "IEEEtran",
        "documentclass": "\\documentclass[conference]{IEEEtran}",
        "geometry": "",
        "bibstyle": "IEEEtran",
        "comment": "% Venue preset: ieee (native IEEEtran class)",
    },
    "acm": {
        "class_name": "acmart",
        "documentclass": "\\documentclass[sigconf]{acmart}",
        "geometry": "",
        "bibstyle": "ACM-Reference-Format",
        "comment": "% Venue preset: acm (native acmart class)",
    },
}

NATIVE_JOURNAL_CLASSES: dict[str, dict[str, str]] = {
    "springer": {
        "class_name": "sn-jnl",
        "documentclass": "\\documentclass[sn-basic]{sn-jnl}",
        "geometry": "",
        "bibstyle": "sn-basic",
        "frontmatter": "article",
        "comment": "% Venue preset: springer (native sn-jnl class)",
    },
}


def detect_latex_class(class_name: str) -> bool:
    """Return True if kpsewhich reports `<class_name>.cls` as installed."""
    import shutil
    import subprocess

    kpsewhich = shutil.which("kpsewhich")
    if not kpsewhich or not class_name.strip():
        return False
    try:
        proc = subprocess.run(
            [kpsewhich, f"{class_name.strip()}.cls"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return proc.returncode == 0 and bool(proc.stdout.strip())
    except Exception:
        return False


def resolve_conference_venue(venue: str | None, *, use_native_class: bool = False) -> dict[str, str]:
    key = (venue or "default").strip().lower()
    if use_native_class and key in NATIVE_CONFERENCE_CLASSES:
        return NATIVE_CONFERENCE_CLASSES[key]
    return CONFERENCE_VENUE_PRESETS.get(key, CONFERENCE_VENUE_PRESETS["default"])


def resolve_journal_venue(venue: str | None, *, use_native_class: bool = False) -> dict[str, str]:
    key = (venue or "elsarticle").strip().lower()
    if use_native_class and key in NATIVE_JOURNAL_CLASSES:
        return NATIVE_JOURNAL_CLASSES[key]
    return JOURNAL_VENUE_PRESETS.get(key, JOURNAL_VENUE_PRESETS["elsarticle"])


def _normalize_lookup(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _resolve_bib_key(raw_token: str, cite_map: dict[str, str] | None, reference_keys: list[str] | None) -> str | None:
    inner = raw_token.strip()[1:-1].strip()
    lowered = inner.lower()
    stripped = re.sub(r"^(doi|arxiv|pmid|pmcid|title):", "", lowered).strip()
    if cite_map:
        if lowered in cite_map:
            return cite_map[lowered]
        if stripped in cite_map:
            return cite_map[stripped]
        norm_stripped = _normalize_lookup(stripped)
        for key, bib_key in cite_map.items():
            norm_key = _normalize_lookup(key)
            if norm_stripped and (norm_stripped == norm_key or norm_stripped in norm_key or norm_key in norm_stripped):
                return bib_key
    if reference_keys:
        norm_stripped = _normalize_lookup(stripped)
        for bib_key in reference_keys:
            norm_bib = _normalize_lookup(bib_key)
            if norm_stripped and (norm_stripped == norm_bib or norm_stripped in norm_bib or norm_bib in norm_stripped):
                return bib_key
        if len(reference_keys) == 1:
            return reference_keys[0]
    return None


def _render_inline_tex(
    text: str,
    *,
    cite_map: dict[str, str] | None = None,
    reference_keys: list[str] | None = None,
) -> tuple[str, bool]:
    """Convert safe inline Markdown/LaTeX tokens without double-escaping \\ref or \\cite."""
    out: list[str] = []
    pos = 0
    has_cite = False
    for match in _INLINE_TOKEN_RE.finditer(text):
        start, end = match.span()
        if start > pos:
            out.append(latex_escape(text[pos:start]))
        latex_cmd, raw_cite, bold, italic, code = match.groups()
        if latex_cmd is not None:
            out.append(latex_cmd)
            if latex_cmd.startswith("\\cite{"):
                has_cite = True
        elif raw_cite is not None:
            bib_key = _resolve_bib_key(raw_cite, cite_map, reference_keys)
            if bib_key:
                out.append(f"\\cite{{{bib_key}}}")
                has_cite = True
            else:
                out.append(latex_escape(raw_cite))
        elif bold is not None:
            out.append(f"\\textbf{{{latex_escape(bold[2:-2])}}}")
        elif italic is not None:
            out.append(f"\\textit{{{latex_escape(italic[1:-1])}}}")
        elif code is not None:
            out.append(f"\\texttt{{{latex_escape(code[1:-1])}}}")
        pos = end
    if pos < len(text):
        out.append(latex_escape(text[pos:]))
    rendered = "".join(out)
    # Merge adjacent citations like "\cite{a} \cite{b}" -> "\cite{a,b}"
    while True:
        merged = re.sub(r"\\cite\{([^}]+)\}\s*\\cite\{([^}]+)\}", r"\\cite{\1,\2}", rendered)
        if merged == rendered:
            break
        rendered = merged
    return rendered, has_cite


def _format_header(header: str) -> str:
    cleaned = str(header).replace("_", " ").strip()
    acronyms = {"kb": "KB", "mb": "MB", "gb": "GB", "iqr": "IQR", "std": "SD", "ci95": "95% CI", "n": "n"}
    words = []
    for i, part in enumerate(cleaned.split()):
        low = part.lower()
        if low in acronyms:
            words.append(acronyms[low])
        elif i == 0:
            words.append(part.capitalize())
        else:
            words.append(low)
    return " ".join(words)


def _format_cell(value: Any, *, header: str = "") -> str:
    is_year = header.strip().lower() == "year"
    if isinstance(value, bool) or value is None:
        return "" if value is None else str(value)
    if isinstance(value, int):
        return str(value) if is_year or abs(value) < 1000 else f"{value:,}"
    if isinstance(value, float):
        if value.is_integer():
            iv = int(value)
            return str(iv) if is_year or abs(iv) < 1000 else f"{iv:,}"
        if abs(value) >= 0.01:
            return f"{value:,.2f}" if abs(value) >= 1000 else f"{value:.2f}"
        return f"{value:.4g}"
    raw = str(value).strip()
    if raw == "no_ext":
        return "(no ext)"
    if header.strip().lower() == "column":
        if raw.lower() == "kb":
            return "KB"
        if raw.lower() == "mb":
            return "MB"
        if raw.lower() == "gb":
            return "GB"
        if raw.lower() == "bytes":
            return "Bytes"
    if re.fullmatch(r"-?\d+\.0+", raw):
        iv = int(float(raw))
        return str(iv) if is_year or abs(iv) < 1000 else f"{iv:,}"
    if re.fullmatch(r"-?\d+\.\d{4,}", raw):
        try:
            num = float(raw)
            if abs(num) >= 1000:
                return f"{num:,.2f}"
            return f"{num:.2f}" if abs(num) >= 0.01 else f"{num:.4g}"
        except ValueError:
            pass
    return raw


def _table_environment(
    rows: list[dict[str, Any]],
    caption: str,
    *,
    label: str | None = None,
    twocolumn: bool = False,
) -> str:
    if not rows:
        return ""
    raw_headers = list(rows[0].keys())
    if "group_column" in raw_headers and "group" in raw_headers:
        headers = [h for h in raw_headers if h != "group_column"]
    else:
        headers = raw_headers
    wide = twocolumn and len(headers) >= 4
    env = "table*" if wide else "table"
    fit_width = "\\textwidth" if wide else "\\columnwidth"
    separator = " " + "\\" * 2
    lines = [
        f"\\begin{{{env}}}[htbp]",
        "\\centering",
        f"\\caption{{{latex_escape(caption)}}}",
    ]
    if label:
        lines.append(f"\\label{{{label}}}")
    lines.extend([
        "\\sbox0{%",
        "\\begin{tabular}{" + "l" * len(headers) + "}",
        "\\toprule",
        " & ".join(latex_escape(_format_header(str(header))) for header in headers) + separator,
        "\\midrule",
    ])
    for row in rows:
        lines.append(
            " & ".join(
                latex_escape(_format_cell(row.get(header, ""), header=str(header))) for header in headers
            )
            + separator
        )
    lines.extend([
        "\\bottomrule",
        "\\end{tabular}}",
        f"\\ifdim\\wd0>{fit_width}\\resizebox{{{fit_width}}}{{!}}{{\\usebox0}}\\else\\usebox0\\fi",
        f"\\end{{{env}}}",
    ])
    return "\n".join(lines)


def _markdown_parts(
    markdown: str,
    *,
    cite_map: dict[str, str] | None = None,
    reference_keys: list[str] | None = None,
    skip_abstract: bool = False,
) -> tuple[list[str], bool]:
    parts: list[str] = []
    in_itemize = False
    body_has_cite = False
    seen_subsection = False
    skipping_abstract = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped == "## References":
            break
        if stripped.startswith("### "):
            if skipping_abstract:
                continue
            if in_itemize:
                parts.append("\\end{itemize}")
                in_itemize = False
            heading = stripped[4:].strip()
            cmd = "\\subsubsection" if seen_subsection else "\\subsection"
            parts.append(f"{cmd}{{{latex_escape(heading)}}}")
        elif stripped.startswith("## "):
            if in_itemize:
                parts.append("\\end{itemize}")
                in_itemize = False
            heading = stripped[3:].strip()
            norm = heading.lower()
            if norm == "abstract":
                skipping_abstract = skip_abstract
                seen_subsection = False
                if not skip_abstract:
                    parts.append("\\section*{Abstract}")
            elif norm in _TOP_LEVEL_HEADINGS:
                skipping_abstract = False
                seen_subsection = False
                parts.append(f"\\section{{{latex_escape(heading)}}}")
            else:
                skipping_abstract = False
                seen_subsection = True
                parts.append(f"\\subsection{{{latex_escape(heading)}}}")
        elif stripped.startswith("# "):
            if in_itemize:
                parts.append("\\end{itemize}")
                in_itemize = False
            heading = stripped[2:].strip()
            if heading.lower() == "abstract":
                skipping_abstract = skip_abstract
                seen_subsection = False
                if not skip_abstract:
                    parts.append("\\section*{Abstract}")
            else:
                skipping_abstract = False
                seen_subsection = False
                parts.append(f"\\section{{{latex_escape(heading)}}}")
        elif skipping_abstract:
            continue
        elif stripped.startswith("- "):
            if not in_itemize:
                parts.append("\\begin{itemize}")
                in_itemize = True
            rendered, cited = _render_inline_tex(
                stripped[2:], cite_map=cite_map, reference_keys=reference_keys
            )
            body_has_cite = body_has_cite or cited
            parts.append(f"\\item {rendered}")
        elif stripped.startswith("|"):
            if in_itemize:
                parts.append("\\end{itemize}")
                in_itemize = False
            parts.append(latex_escape(stripped))
        elif not stripped:
            if in_itemize:
                parts.append("\\end{itemize}")
                in_itemize = False
            parts.append("")
        else:
            if in_itemize:
                parts.append("\\end{itemize}")
                in_itemize = False
            rendered, cited = _render_inline_tex(
                stripped, cite_map=cite_map, reference_keys=reference_keys
            )
            body_has_cite = body_has_cite or cited
            parts.append(rendered)
    if in_itemize:
        parts.append("\\end{itemize}")
    return parts, body_has_cite


def _append_table_and_figure(
    parts: list[str],
    figure: dict[str, Any] | None,
    table: dict[str, Any] | None,
    table_rows: list[dict[str, Any]] | None,
    *,
    extra_figures: list[dict[str, Any]] | None = None,
    extra_tables: list[dict[str, Any]] | None = None,
    twocolumn: bool = False,
) -> None:
    has_trend = any(
        item.get("id") == "figure_trend" or item.get("label") == "fig:figure_trend"
        for item in extra_figures or []
    )
    primary_figure = None if has_trend else figure
    ref_items: list[str] = []
    if table_rows:
        ref_items.append("Table~\\ref{tab:main}")
    for item in extra_tables or []:
        if item.get("rows") and item.get("label"):
            ref_items.append(f"Table~\\ref{{{item['label']}}}")
    if primary_figure and primary_figure.get("pdf"):
        ref_items.append("Figure~\\ref{fig:main}")
    for item in extra_figures or []:
        if item.get("label"):
            ref_items.append(f"Figure~\\ref{{{item['label']}}}")
    if ref_items:
        parts.extend([
            "",
            "\\noindent\\textbf{Supporting tables and figures:} "
            + ", ".join(ref_items)
            + ".\\par",
            "",
        ])
    if table_rows:
        caption = (table or {}).get("caption", "Data table")
        parts.append(_table_environment(table_rows, caption, label="tab:main", twocolumn=twocolumn))
    for item in extra_tables or []:
        rows = item.get("rows") or []
        if not rows:
            continue
        parts.append(
            _table_environment(
                rows,
                item.get("caption", item.get("id", "Table")),
                label=item.get("label"),
                twocolumn=twocolumn,
            )
        )
    if primary_figure:
        pdf_path = primary_figure.get("pdf")
        caption = primary_figure.get("caption", "Figure")
        if pdf_path:
            parts.extend([
                "\\begin{figure}[htbp]",
                "\\centering",
                f"\\includegraphics[width=0.96\\columnwidth]{{{pdf_path}}}",
                f"\\caption{{{latex_escape(caption)}}}",
                "\\label{fig:main}",
                "\\end{figure}",
            ])
        else:
            svg_path = primary_figure.get("path", "figures/figure.svg")
            parts.append(
                f"Figure artifact: {latex_escape(str(svg_path))}. "
                "PDF figure rendering requires the figures extra."
            )
    for item in extra_figures or []:
        label = item.get("label") or f"fig:{item.get('id', 'extra')}"
        caption = item.get("caption", item.get("id", "Figure"))
        pdf_path = item.get("pdf")
        if pdf_path:
            parts.extend([
                "\\begin{figure}[htbp]",
                "\\centering",
                f"\\includegraphics[width=0.96\\columnwidth]{{{pdf_path}}}",
                f"\\caption{{{latex_escape(caption)}}}",
                f"\\label{{{label}}}",
                "\\end{figure}",
            ])
        else:
            svg_path = item.get("path", "")
            parts.append(
                f"Figure artifact ({latex_escape(label)}): {latex_escape(str(svg_path))}."
            )


def _format_authors_tex(authors: list[dict[str, Any]] | None) -> str:
    if not authors:
        return "OmniResearch"
    rendered: list[str] = []
    for author in authors:
        name = latex_escape(str(author.get("name", "")).strip())
        if not name:
            continue
        extras: list[str] = []
        affiliation = str(author.get("affiliation", "")).strip()
        orcid = str(author.get("orcid", "")).strip()
        if affiliation:
            extras.append(latex_escape(affiliation))
        if orcid:
            clean_orcid = orcid.strip().removeprefix("https://orcid.org/").removeprefix("http://orcid.org/")
            extras.append(f"ORCID: \\href{{https://orcid.org/{latex_escape(clean_orcid)}}}{{{latex_escape(clean_orcid)}}}")
        if author.get("corresponding"):
            extras.append("Corresponding author")
        rendered.append(f"{name} ({', '.join(extras)})" if extras else name)
    return " \\and ".join(rendered) if rendered else "OmniResearch"



def sanitize_abstract_text(text: str, *, max_words: int = 250) -> str:
    """Normalize abstract prose: remove citations and enforce a word budget (F13.1)."""
    cleaned = re.sub(r"^#{1,3}\s+abstract\s*$", "", text or "", flags=re.IGNORECASE | re.MULTILINE)
    cleaned = re.sub(r"\\cite[pt]?\*?\{[^}]*\}", "", cleaned)
    cleaned = re.sub(r"\s*\[[^\]]*(?:arxiv|doi|\d{4}|\d+)[^\]]*\]", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+([.,;:])", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    words = cleaned.split()
    if max_words > 0 and len(words) > max_words:
        trimmed = " ".join(words[:max_words])
        sentence_end = max(trimmed.rfind("."), trimmed.rfind("!"), trimmed.rfind("?"))
        if sentence_end >= len(trimmed) // 2:
            cleaned = trimmed[: sentence_end + 1].strip()
        else:
            cleaned = trimmed.rstrip(",;:") + "."
    return cleaned


def extract_abstract_from_markdown(markdown: str) -> str:
    """Extract the Abstract section body from a full markdown manuscript (F13.1)."""
    lines = (markdown or "").splitlines()
    capturing = False
    collected: list[str] = []
    for line in lines:
        stripped = line.strip()
        if re.match(r"^#{1,3}\s+abstract\s*$", stripped, flags=re.IGNORECASE):
            capturing = True
            continue
        if capturing and re.match(r"^#{1,3}\s+", stripped):
            break
        if capturing:
            collected.append(line)
    return "\n".join(collected).strip()


def _append_declarations(parts: list[str], declarations: dict[str, Any] | None) -> None:
    data = declarations or {}
    items = [
        ("Funding", str(data.get("funding") or "").strip() or "Not applicable."),
        ("Conflict of interest", str(data.get("conflicts_of_interest") or "").strip() or "Not applicable."),
        ("Ethics approval", str(data.get("ethics_approval") or "").strip() or "Not applicable."),
        ("Consent", str(data.get("consent") or "").strip() or "Not applicable."),
        ("Data availability", str(data.get("data_availability") or "").strip() or "Not applicable."),
        ("Code availability", str(data.get("code_availability") or "").strip() or "Not applicable."),
    ]
    contrib = str(data.get("author_contributions") or "").strip()
    if contrib:
        items.append(("Author contributions (CRediT)", contrib))
    parts.extend([
        "\\FloatBarrier",
        "\\begin{samepage}",
        "\\section{Declarations}",
        "\\begin{itemize}",
    ])
    def _render_decl_value(val: str) -> str:
        url_re = re.compile(r"https?://[^\s,;]+")
        out_parts: list[str] = []
        pos = 0
        for m in url_re.finditer(val):
            if m.start() > pos:
                out_parts.append(latex_escape(val[pos:m.start()]))
            url = m.group(0).rstrip(".")
            trail = m.group(0)[len(url):]
            out_parts.append(f"\\url{{{url}}}{latex_escape(trail)}")
            pos = m.end()
        if pos < len(val):
            out_parts.append(latex_escape(val[pos:]))
        return "".join(out_parts)

    for label, value in items:
        parts.append(f"\\item \\textbf{{{latex_escape(label)}:}} {_render_decl_value(value)}")
    parts.extend(["\\end{itemize}", "\\end{samepage}"])
    ack = str(data.get("acknowledgements") or "").strip()
    if ack:
        parts.extend(["\\section*{Acknowledgements}", latex_escape(ack)])


def _append_citations(
    parts: list[str],
    reference_keys: list[str] | None,
    *,
    body_has_cite: bool = False,
) -> None:
    keys = reference_keys or []
    if body_has_cite:
        if keys:
            parts.append("\\nocite{" + ",".join(keys) + "}")
        return
    if keys:
        parts.extend(["\\section{Evidence sources}", "\\cite{" + ",".join(keys) + "}"])
    else:
        parts.append("\\nocite{*}")


def render_conference_tex(
    markdown: str,
    *,
    title: str,
    venue: str = "default",
    figure: dict[str, Any] | None = None,
    extra_figures: list[dict[str, Any]] | None = None,
    extra_tables: list[dict[str, Any]] | None = None,
    table: dict[str, Any] | None = None,
    table_rows: list[dict[str, Any]] | None = None,
    references: bool = True,
    reference_keys: list[str] | None = None,
    cite_map: dict[str, str] | None = None,
    authors: list[dict[str, Any]] | None = None,
    keywords: list[str] | None = None,
    declarations: dict[str, Any] | None = None,
    abstract: str = "",
    appendix: str = "",
    use_native_class: bool = False,
) -> str:
    """Render the pipeline manuscript using the selected conference venue preset."""

    preset = resolve_conference_venue(venue, use_native_class=use_native_class)
    twocolumn = "twocolumn" in preset["documentclass"]
    raw_abs = (abstract or "").strip() or extract_abstract_from_markdown(markdown)
    clean_abs = sanitize_abstract_text(raw_abs, max_words=250) if raw_abs else ""
    parts = [
        preset["comment"],
        preset["documentclass"],
        preset["geometry"],
        "\\usepackage{graphicx}",
        "\\usepackage{booktabs}",
        "\\usepackage{placeins}",
        "\\usepackage[numbers,sort&compress]{natbib}",
        "\\usepackage{url}",
        "\\usepackage[hidelinks]{hyperref}",
        "\\setlength{\\textfloatsep}{10pt plus 2pt minus 2pt}",
        "\\sloppy",
        f"\\title{{{latex_escape(title)}}}",
        f"\\author{{{_format_authors_tex(authors)}}}",
        "\\date{}",
        "\\begin{document}",
        "\\maketitle",
    ]
    if clean_abs:
        parts.extend([f"\\begin{{abstract}}\n{latex_escape(clean_abs)}\n\\end{{abstract}}", ""])
    if keywords:
        keyword_text = ", ".join(latex_escape(str(item)) for item in keywords)
        parts.extend(["", f"\\par\\medskip\\noindent\\textbf{{Keywords:}} {keyword_text}\\par\\medskip", ""])
    body_parts, body_has_cite = _markdown_parts(
        markdown, cite_map=cite_map, reference_keys=reference_keys, skip_abstract=bool(clean_abs)
    )
    parts.extend(body_parts)
    _append_table_and_figure(
        parts,
        figure,
        table,
        table_rows,
        extra_figures=extra_figures,
        extra_tables=extra_tables,
        twocolumn=twocolumn,
    )
    if declarations:
        _append_declarations(parts, declarations)
    if appendix and appendix.strip():
        app_parts, _ = _markdown_parts(appendix, cite_map=cite_map, reference_keys=reference_keys)
        parts.append("\\appendix")
        parts.extend(app_parts)
    if references:
        _append_citations(parts, reference_keys, body_has_cite=body_has_cite)
        parts.extend([f"\\bibliographystyle{{{preset['bibstyle']}}}", "\\bibliography{references}"])
    parts.append("\\end{document}")
    return "\n".join(parts) + "\n"


def render_journal_tex(
    markdown: str,
    *,
    title: str,
    venue: str = "elsarticle",
    abstract: str = "",
    keywords: list[str] | None = None,
    figure: dict[str, Any] | None = None,
    extra_figures: list[dict[str, Any]] | None = None,
    extra_tables: list[dict[str, Any]] | None = None,
    prisma_figure: dict[str, Any] | None = None,
    table: dict[str, Any] | None = None,
    table_rows: list[dict[str, Any]] | None = None,
    references: bool = True,
    quality: dict[str, Any] | None = None,
    prisma: dict[str, Any] | None = None,
    reference_keys: list[str] | None = None,
    cite_map: dict[str, str] | None = None,
    authors: list[dict[str, Any]] | None = None,
    declarations: dict[str, Any] | None = None,
    appendix: str = "",
    use_native_class: bool = False,
) -> str:
    """Render a journal manuscript using the selected journal venue preset."""

    preset = resolve_journal_venue(venue, use_native_class=use_native_class)
    twocolumn = "twocolumn" in preset["documentclass"]
    extracted_abs = extract_abstract_from_markdown(markdown)
    provided_abs = (abstract or "").strip()
    if provided_abs and not provided_abs.startswith("Metadata-based systematic review of "):
        resolved_abs = sanitize_abstract_text(provided_abs, max_words=250)
    elif extracted_abs:
        resolved_abs = sanitize_abstract_text(extracted_abs, max_words=250)
    else:
        resolved_abs = sanitize_abstract_text(provided_abs, max_words=250)
    keyword_text = ", ".join(latex_escape(str(item)) for item in (keywords or ["systematic review", "metadata"]))
    parts = [preset["comment"], preset["documentclass"]]
    if preset["geometry"]:
        parts.append(preset["geometry"])
    parts.extend([
        "\\usepackage{graphicx}",
        "\\usepackage{booktabs}",
        "\\usepackage{placeins}",
        "\\usepackage[numbers,sort&compress]{natbib}",
        "\\usepackage{url}",
        "\\usepackage[hidelinks]{hyperref}",
        "\\setlength{\\textfloatsep}{10pt plus 2pt minus 2pt}",
        "\\sloppy",
        "\\begin{document}",
    ])
    if preset["frontmatter"] == "elsarticle":
        parts.extend([
            "\\begin{frontmatter}",
            f"\\title{{{latex_escape(title)}}}",
            f"\\author{{{_format_authors_tex(authors)}}}",
            f"\\begin{{abstract}}\n{latex_escape(resolved_abs)}\n\\end{{abstract}}",
            f"\\begin{{keyword}}\n{keyword_text}\n\\end{{keyword}}",
            "\\end{frontmatter}",
        ])
    else:
        parts.extend([
            f"\\title{{{latex_escape(title)}}}",
            f"\\author{{{_format_authors_tex(authors)}}}",
            "\\date{}",
            "\\maketitle",
            f"\\begin{{abstract}}\n{latex_escape(resolved_abs)}\n\\end{{abstract}}",
            "",
            f"\\par\\medskip\\noindent\\textbf{{Keywords:}} {keyword_text}\\par\\medskip",
            "",
        ])
    body_parts, body_has_cite = _markdown_parts(
        markdown, cite_map=cite_map, reference_keys=reference_keys, skip_abstract=True
    )
    parts.extend(body_parts)
    if prisma is not None:
        ft_status = str(prisma.get("fulltext_status") or "not_performed")
        ft_line = (
            f"\\noindent Fulltext eligibility assessment: {latex_escape(ft_status.replace('_', ' '))}"
            + (
                f" (retrieved: {latex_escape(str(prisma.get('fulltext_retrieved', 0)))}, "
                f"excluded: {latex_escape(str(prisma.get('fulltext_excluded', 0)))})"
                if ft_status == "performed"
                else ""
            )
            + "\\par"
        )
        parts.extend([
            "\\section{PRISMA review flow}",
            f"\\noindent Identified records: {latex_escape(str(prisma.get('identification', 0)))}\\par",
            f"\\noindent Duplicates removed: {latex_escape(str(prisma.get('duplicates_removed', 0)))}\\par",
            f"\\noindent Screened records: {latex_escape(str(prisma.get('screening', 0)))}\\par",
            f"\\noindent Records excluded: {latex_escape(str(prisma.get('records_excluded', 0)))}\\par",
            f"\\noindent Included records: {latex_escape(str(prisma.get('included', 0)))}\\par",
            ft_line,
        ])
        if prisma_figure and prisma_figure.get("pdf"):
            parts.extend([
                "\\begin{figure}[htbp]",
                "\\centering",
                f"\\includegraphics[width=\\linewidth]{{{prisma_figure['pdf']}}}",
                f"\\caption{{{latex_escape(prisma_figure.get('caption', 'PRISMA 2020 metadata screening flow diagram.'))}}}",
                "\\label{fig:prisma}",
                "\\end{figure}",
            ])
        elif prisma_figure and prisma_figure.get("path"):
            parts.append(
                f"PRISMA flow diagram artifact: {latex_escape(str(prisma_figure['path']))}."
            )
    if quality is not None:
        parts.extend([
            "\\section{Quality assessment}",
            f"Aggregate metadata quality score: {latex_escape(str(quality.get('aggregate', 'not available')))}.",
            f"Threshold: {latex_escape(str(quality.get('threshold', 'not available')))}.",
            f"Passed: {latex_escape(str(bool(quality.get('passed'))))}.",
            "Fulltext methodological appraisal was not performed.",
        ])
    _append_table_and_figure(
        parts,
        figure,
        table,
        table_rows,
        extra_figures=extra_figures,
        extra_tables=extra_tables,
        twocolumn=twocolumn,
    )
    _append_declarations(parts, declarations)
    if appendix and appendix.strip():
        app_parts, _ = _markdown_parts(appendix, cite_map=cite_map, reference_keys=reference_keys)
        parts.append("\\appendix")
        parts.extend(app_parts)
    if references:
        _append_citations(parts, reference_keys, body_has_cite=body_has_cite)
        parts.extend([f"\\bibliographystyle{{{preset['bibstyle']}}}", "\\bibliography{references}"])
    parts.append("\\end{document}")
    return "\n".join(parts) + "\n"
