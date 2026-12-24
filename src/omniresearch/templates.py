"""LaTeX templates and deterministic Markdown rendering."""

from __future__ import annotations

from typing import Any

from .export import latex_escape


def _table_environment(rows: list[dict[str, Any]], caption: str) -> str:
    if not rows:
        return ""
    headers = list(rows[0].keys())
    separator = " " + "\\" * 2
    lines = [
        "\\begin{table}[htbp]",
        "\\centering",
        f"\\caption{{{latex_escape(caption)}}}",
        "\\begin{tabular}{" + "l" * len(headers) + "}",
        "\\toprule",
        " & ".join(latex_escape(str(header)) for header in headers) + separator,
        "\\midrule",
    ]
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
) -> None:
    if table_rows:
        caption = (table or {}).get("caption", "Data table")
        parts.append(_table_environment(table_rows, caption))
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
    figure: dict[str, Any] | None = None,
    table: dict[str, Any] | None = None,
    table_rows: list[dict[str, Any]] | None = None,
    references: bool = True,
    reference_keys: list[str] | None = None,
) -> str:
    """Render the pipeline manuscript as a generic conference document."""

    parts = [
        "\\documentclass{article}",
        "\\usepackage[margin=1in]{geometry}",
        "\\usepackage{graphicx}",
        "\\usepackage{booktabs}",
        "\\usepackage{natbib}",
        f"\\title{{{latex_escape(title)}}}",
        "\\author{OmniResearch}",
        "\\date{}",
        "\\begin{document}",
        "\\maketitle",
    ]
    parts.extend(_markdown_parts(markdown))
    _append_table_and_figure(parts, figure, table, table_rows)
    if references:
        _append_citations(parts, reference_keys)
        parts.extend(["\\bibliographystyle{plain}", "\\bibliography{references}"])
    parts.append("\\end{document}")
    return "\n".join(parts) + "\n"


def render_journal_tex(
    markdown: str,
    *,
    title: str,
    abstract: str = "",
    keywords: list[str] | None = None,
    figure: dict[str, Any] | None = None,
    table: dict[str, Any] | None = None,
    table_rows: list[dict[str, Any]] | None = None,
    references: bool = True,
    quality: dict[str, Any] | None = None,
    prisma: dict[str, Any] | None = None,
    reference_keys: list[str] | None = None,
) -> str:
    """Render a journal manuscript using the elsarticle document class."""

    keyword_text = ", ".join(latex_escape(str(item)) for item in (keywords or ["systematic review", "metadata"]))
    parts = [
        "\\documentclass[preprint,12pt]{elsarticle}",
        "\\usepackage{graphicx}",
        "\\usepackage{booktabs}",
        "\\begin{document}",
        "\\begin{frontmatter}",
        f"\\title{{{latex_escape(title)}}}",
        "\\author{OmniResearch}",
        f"\\begin{{abstract}}\n{latex_escape(abstract)}\n\\end{{abstract}}",
        f"\\begin{{keyword}}\n{keyword_text}\n\\end{{keyword}}",
        "\\end{frontmatter}",
    ]
    parts.extend(_markdown_parts(markdown))
    if prisma is not None:
        parts.extend([
            "\\section{PRISMA review flow}",
            f"\\noindent Identified records: {latex_escape(str(prisma.get('identification', 0)))}\\par",
            f"\\noindent Screened records: {latex_escape(str(prisma.get('screening', 0)))}\\par",
            f"\\noindent Included metadata records: {latex_escape(str(prisma.get('included', 0)))}\\par",
            "\\noindent Fulltext eligibility assessment: not performed\\par",
        ])
    if quality is not None:
        parts.extend([
            "\\section{Quality assessment}",
            f"Aggregate metadata quality score: {latex_escape(str(quality.get('aggregate', 'not available')))}.",
            f"Threshold: {latex_escape(str(quality.get('threshold', 'not available')))}.",
            f"Passed: {latex_escape(str(bool(quality.get('passed'))))}.",
            "Fulltext methodological appraisal was not performed.",
        ])
    _append_table_and_figure(parts, figure, table, table_rows)
    if references:
        _append_citations(parts, reference_keys)
        parts.extend(["\\bibliographystyle{elsarticle-num}", "\\bibliography{references}"])
    parts.append("\\end{document}")
    return "\n".join(parts) + "\n"
