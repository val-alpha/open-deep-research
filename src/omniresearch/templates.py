"""Conference LaTeX template and deterministic Markdown rendering."""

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


def render_conference_tex(
    markdown: str,
    *,
    title: str,
    figure: dict[str, Any] | None = None,
    table: dict[str, Any] | None = None,
    table_rows: list[dict[str, Any]] | None = None,
    references: bool = True,
) -> str:
    """Render the pipeline manuscript as a conference LaTeX document."""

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

    if table_rows:
        caption = (table or {}).get("caption", "Data table")
        parts.append(_table_environment(table_rows, caption))
    if figure:
        pdf_path = figure.get("pdf", "figures/figure.pdf")
        caption = figure.get("caption", "Figure")
        parts.extend([
            "\\begin{figure}[htbp]",
            "\\centering",
            f"\\includegraphics[width=\\linewidth]{{{pdf_path}}}",
            f"\\caption{{{latex_escape(caption)}}}",
            "\\label{fig:main}",
            "\\end{figure}",
        ])
    if references:
        parts.extend(["\\bibliographystyle{plain}", "\\bibliography{references}"])
    parts.append("\\end{document}")
    return "\n".join(parts) + "\n"
