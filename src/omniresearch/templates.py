"""LaTeX templates, venue presets, and deterministic Markdown rendering."""

from __future__ import annotations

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
        "geometry": "\\usepackage[margin=0.75in]{geometry}",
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


def resolve_conference_venue(venue: str | None) -> dict[str, str]:
    key = (venue or "default").strip().lower()
    return CONFERENCE_VENUE_PRESETS.get(key, CONFERENCE_VENUE_PRESETS["default"])


def resolve_journal_venue(venue: str | None) -> dict[str, str]:
    key = (venue or "elsarticle").strip().lower()
    return JOURNAL_VENUE_PRESETS.get(key, JOURNAL_VENUE_PRESETS["elsarticle"])


def _table_environment(rows: list[dict[str, Any]], caption: str, *, label: str | None = None) -> str:
    if not rows:
        return ""
    headers = list(rows[0].keys())
    separator = " " + "\\" * 2
    lines = [
        "\\begin{table}[htbp]",
        "\\centering",
        f"\\caption{{{latex_escape(caption)}}}",
    ]
    if label:
        lines.append(f"\\label{{{label}}}")
    lines.extend([
        "\\begin{tabular}{" + "l" * len(headers) + "}",
        "\\toprule",
        " & ".join(latex_escape(str(header)) for header in headers) + separator,
        "\\midrule",
    ])
    for row in rows:
        lines.append(
            " & ".join(latex_escape(str(row.get(header, ""))) for header in headers) + separator
        )
    lines.extend(["\\bottomrule", "\\end{tabular}", "\\end{table}"])
    return "\n".join(lines)


def _markdown_parts(markdown: str) -> list[str]:
    parts: list[str] = []
    in_itemize = False
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped == "## References":
            break
        if stripped.startswith("# "):
            if in_itemize:
                parts.append("\\end{itemize}")
                in_itemize = False
            parts.append(f"\\section{{{latex_escape(stripped[2:])}}}")
        elif stripped.startswith("## "):
            if in_itemize:
                parts.append("\\end{itemize}")
                in_itemize = False
            parts.append(f"\\subsection{{{latex_escape(stripped[3:])}}}")
        elif stripped.startswith("- "):
            if not in_itemize:
                parts.append("\\begin{itemize}")
                in_itemize = True
            parts.append(f"\\item {latex_escape(stripped[2:])}")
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
            parts.append(latex_escape(stripped))
    if in_itemize:
        parts.append("\\end{itemize}")
    return parts


def _append_table_and_figure(
    parts: list[str],
    figure: dict[str, Any] | None,
    table: dict[str, Any] | None,
    table_rows: list[dict[str, Any]] | None,
    *,
    extra_figures: list[dict[str, Any]] | None = None,
    extra_tables: list[dict[str, Any]] | None = None,
) -> None:
    ref_items: list[str] = []
    if table_rows:
        ref_items.append("Table~\\ref{tab:main}")
    for item in extra_tables or []:
        if item.get("rows") and item.get("label"):
            ref_items.append(f"Table~\\ref{{{item['label']}}}")
    if figure and figure.get("pdf"):
        ref_items.append("Figure~\\ref{fig:main}")
    for item in extra_figures or []:
        if item.get("label"):
            ref_items.append(f"Figure~\\ref{{{item['label']}}}")
    if ref_items:
        parts.append(
            "\\noindent\\textbf{Supporting tables and figures:} "
            + ", ".join(ref_items)
            + ".\\par"
        )
    if table_rows:
        caption = (table or {}).get("caption", "Data table")
        parts.append(_table_environment(table_rows, caption, label="tab:main"))
    for item in extra_tables or []:
        rows = item.get("rows") or []
        if not rows:
            continue
        parts.append(
            _table_environment(
                rows,
                item.get("caption", item.get("id", "Table")),
                label=item.get("label"),
            )
        )
    if figure:
        pdf_path = figure.get("pdf")
        caption = figure.get("caption", "Figure")
        if pdf_path:
            parts.extend([
                "\\begin{figure}[htbp]",
                "\\centering",
                f"\\includegraphics[width=\\linewidth]{{{pdf_path}}}",
                f"\\caption{{{latex_escape(caption)}}}",
                "\\label{fig:main}",
                "\\end{figure}",
            ])
        else:
            svg_path = figure.get("path", "figures/figure.svg")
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
                f"\\includegraphics[width=\\linewidth]{{{pdf_path}}}",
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
            extras.append(f"ORCID: {latex_escape(orcid)}")
        if author.get("corresponding"):
            extras.append("Corresponding author")
        rendered.append(f"{name} ({', '.join(extras)})" if extras else name)
    return " \\and ".join(rendered) if rendered else "OmniResearch"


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
    parts.append("\\section{Declarations}")
    parts.append("\\begin{itemize}")
    for label, value in items:
        parts.append(f"\\item \\textbf{{{latex_escape(label)}:}} {latex_escape(value)}")
    parts.append("\\end{itemize}")


def _append_citations(parts: list[str], reference_keys: list[str] | None) -> None:
    keys = reference_keys or []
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
    authors: list[dict[str, Any]] | None = None,
    keywords: list[str] | None = None,
    declarations: dict[str, Any] | None = None,
) -> str:
    """Render the pipeline manuscript using the selected conference venue preset."""

    preset = resolve_conference_venue(venue)
    parts = [
        preset["comment"],
        preset["documentclass"],
        preset["geometry"],
        "\\usepackage{graphicx}",
        "\\usepackage{booktabs}",
        "\\usepackage{natbib}",
        f"\\title{{{latex_escape(title)}}}",
        f"\\author{{{_format_authors_tex(authors)}}}",
        "\\date{}",
        "\\begin{document}",
        "\\maketitle",
    ]
    if keywords:
        keyword_text = ", ".join(latex_escape(str(item)) for item in keywords)
        parts.append(f"\\noindent\\textbf{{Keywords:}} {keyword_text}\\par")
    parts.extend(_markdown_parts(markdown))
    _append_table_and_figure(parts, figure, table, table_rows, extra_figures=extra_figures, extra_tables=extra_tables)
    if declarations:
        _append_declarations(parts, declarations)
    if references:
        _append_citations(parts, reference_keys)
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
    authors: list[dict[str, Any]] | None = None,
    declarations: dict[str, Any] | None = None,
) -> str:
    """Render a journal manuscript using the selected journal venue preset."""

    preset = resolve_journal_venue(venue)
    keyword_text = ", ".join(latex_escape(str(item)) for item in (keywords or ["systematic review", "metadata"]))
    parts = [preset["comment"], preset["documentclass"]]
    if preset["geometry"]:
        parts.append(preset["geometry"])
    parts.extend([
        "\\usepackage{graphicx}",
        "\\usepackage{booktabs}",
        "\\begin{document}",
    ])
    if preset["frontmatter"] == "elsarticle":
        parts.extend([
            "\\begin{frontmatter}",
            f"\\title{{{latex_escape(title)}}}",
            f"\\author{{{_format_authors_tex(authors)}}}",
            f"\\begin{{abstract}}\n{latex_escape(abstract)}\n\\end{{abstract}}",
            f"\\begin{{keyword}}\n{keyword_text}\n\\end{{keyword}}",
            "\\end{frontmatter}",
        ])
    else:
        parts.extend([
            f"\\title{{{latex_escape(title)}}}",
            f"\\author{{{_format_authors_tex(authors)}}}",
            "\\date{}",
            "\\maketitle",
            f"\\begin{{abstract}}\n{latex_escape(abstract)}\n\\end{{abstract}}",
            f"\\noindent\\textbf{{Keywords:}} {keyword_text}\\par",
        ])
    parts.extend(_markdown_parts(markdown))
    if prisma is not None:
        parts.extend([
            "\\section{PRISMA review flow}",
            f"\\noindent Identified records: {latex_escape(str(prisma.get('identification', 0)))}\\par",
            f"\\noindent Screened records: {latex_escape(str(prisma.get('screening', 0)))}\\par",
            f"\\noindent Included metadata records: {latex_escape(str(prisma.get('included', 0)))}\\par",
            "\\noindent Fulltext eligibility assessment: not performed\\par",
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
    _append_table_and_figure(parts, figure, table, table_rows, extra_figures=extra_figures, extra_tables=extra_tables)
    _append_declarations(parts, declarations)
    if references:
        _append_citations(parts, reference_keys)
        parts.extend([f"\\bibliographystyle{{{preset['bibstyle']}}}", "\\bibliography{references}"])
    parts.append("\\end{document}")
    return "\n".join(parts) + "\n"
