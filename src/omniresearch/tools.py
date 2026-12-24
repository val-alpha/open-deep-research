"""Safe MVP tools and a canonical tool registry."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable
import re
import statistics

from .identifiers import canonical_tool


@dataclass
class SourceRecord:
    title: str
    doi: str | None = None
    arxiv_id: str | None = None
    pmid: str | None = None
    pmcid: str | None = None
    url: str | None = None
    verified: bool = False
    license: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    verification: dict[str, Any] = field(default_factory=dict)

    def dedup_key(self) -> str:
        if self.doi:
            return f"doi:{self.doi.lower()}"
        if self.arxiv_id:
            return f"arxiv:{self.arxiv_id.lower()}"
        if self.pmid:
            return f"pmid:{self.pmid}"
        if self.pmcid:
            return f"pmcid:{self.pmcid}"
        return f"title:{self.title.strip().lower()}"


def coerce_source(value: SourceRecord | dict[str, Any]) -> SourceRecord:
    if isinstance(value, SourceRecord):
        return value
    return SourceRecord(
        title=value.get("title", ""),
        doi=value.get("doi"),
        arxiv_id=value.get("arxiv_id"),
        pmid=value.get("pmid"),
        pmcid=value.get("pmcid"),
        url=value.get("url"),
        verified=bool(value.get("verified", False)),
        license=value.get("license"),
        metadata=value.get("metadata", {}),
        verification=value.get("verification", {}),
    )


def deduplicate_sources(values: Iterable[SourceRecord | dict[str, Any]]) -> list[SourceRecord]:
    unique: dict[str, SourceRecord] = {}
    for value in values:
        source = coerce_source(value)
        key = source.dedup_key()
        if key not in unique:
            unique[key] = source
        else:
            existing = unique[key]
            existing.verified = existing.verified or source.verified
            existing.metadata.update(source.metadata)
            if source.verification and not (
                existing.verification.get("status") == "verified"
                and source.verification.get("status") != "verified"
            ):
                existing.verification.update(source.verification)
            existing.license = existing.license or source.license
            existing.url = existing.url or source.url
    return list(unique.values())


def verify_citation(
    value: SourceRecord | dict[str, Any],
    adapters: Iterable[Any] | None = None,
) -> dict[str, Any]:
    """Verify through explicit evidence or scholarly metadata adapters."""

    from .citations import verify_citation as verify

    return verify(value, adapters=adapters)


def make_table(rows: list[dict[str, Any]], output_format: str = "markdown") -> str:
    if not rows:
        return ""
    headers = list(rows[0].keys())
    if output_format == "markdown":
        lines = [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join("---" for _ in headers) + " |",
        ]
        for row in rows:
            lines.append(
                "| "
                + " | ".join(str(row.get(header, "")).replace("|", "\\|") for header in headers)
                + " |"
            )
        return "\n".join(lines) + "\n"
    if output_format == "booktabs":
        lines = [
            "\\begin{table}",
            "\\centering",
            "\\begin{tabular}{" + "l" * len(headers) + "}",
            "\\toprule",
            " & ".join(headers) + " \\\\",
            "\\midrule",
        ]
        for row in rows:
            lines.append(" & ".join(str(row.get(header, "")) for header in headers) + " \\\\")
        lines.extend(["\\bottomrule", "\\end{tabular}", "\\end{table}"])
        return "\n".join(lines) + "\n"
    raise ValueError(f"unsupported table format: {output_format}")


def make_figure(values: list[float], output_path: str | Path) -> dict[str, str]:
    if not values:
        raise ValueError("figure data must not be empty")
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 640, 360
    minimum, maximum = min(values), max(values)
    span = maximum - minimum or 1
    points = []
    for index, value in enumerate(values):
        x = 50 + index * (width - 100) / max(1, len(values) - 1)
        y = height - 50 - (value - minimum) * (height - 100) / span
        points.append(f"{x:.2f},{y:.2f}")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
        '<rect width="100%" height="100%" fill="white"/>'
        '<line x1="50" y1="50" x2="50" y2="310" stroke="black"/>'
        '<line x1="50" y1="310" x2="590" y2="310" stroke="black"/>'
        f'<polyline points="{" ".join(points)}" fill="none" stroke="#1f77b4" stroke-width="2"/>'
        "</svg>"
    )
    path.write_text(svg, encoding="utf-8")
    return {"path": str(path), "format": "svg"}


def run_analysis(values: list[float]) -> dict[str, float | int]:
    if not values:
        raise ValueError("analysis data must not be empty")
    if any(not isinstance(value, (int, float)) for value in values):
        raise TypeError("analysis values must be numeric")
    return {
        "count": len(values),
        "sum": sum(values),
        "mean": statistics.mean(values),
        "min": min(values),
        "max": max(values),
    }


def compile_tex(source: str, max_retries: int = 3) -> dict[str, Any]:
    if max_retries < 0:
        raise ValueError("max_retries must not be negative")
    errors: list[str] = []
    fixed = source
    retries = 0
    if "\\documentclass" not in fixed:
        fixed = "\\documentclass{article}\n" + fixed
        errors.append("added_documentclass")
        retries += 1
    if "\\begin{document}" not in fixed:
        fixed = fixed.replace("\\documentclass{article}\n", "\\documentclass{article}\n\\begin{document}\n", 1)
        if "\\begin{document}" not in fixed:
            fixed = "\\begin{document}\n" + fixed
        errors.append("added_begin_document")
        retries += 1
    if "\\end{document}" not in fixed:
        fixed += "\n\\end{document}\n"
        errors.append("added_end_document")
        retries += 1
    status = "failed" if retries > max_retries else ("fixed" if errors else "ok")
    return {"status": status, "tex": fixed, "errors": errors, "retries": retries}


def style_check(text: str) -> dict[str, Any]:
    issues: list[str] = []
    lowered = text.lower()
    for phrase in ("dalam rangka", "secara komprehensif", "delve"):
        if phrase in lowered:
            issues.append(f"filler_phrase:{phrase}")
    repeated = re.findall(r"\b(\w+)\s+\1\b", text, flags=re.IGNORECASE)
    if repeated:
        issues.append("repeated_words:" + ",".join(sorted(set(repeated))))
    sentences = [part for part in re.split(r"[.!?]+", text) if part.strip()]
    average_length = sum(len(sentence.split()) for sentence in sentences) / max(1, len(sentences))
    if average_length > 35:
        issues.append("long_sentences")
    return {"score": max(0, 100 - 10 * len(issues)), "issues": issues}


def fetch_fulltext(source: str | Path, **kwargs: Any) -> str:
    from .fetcher import fetch_fulltext as fetch

    return fetch(source, **kwargs)


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., Any]] = {}

    def register(self, name: str, function: Callable[..., Any]) -> None:
        self._tools[canonical_tool(name)] = function

    def call(self, name: str, *args: Any, **kwargs: Any) -> Any:
        canonical = canonical_tool(name)
        if canonical not in self._tools:
            raise KeyError(f"unknown tool: {name}")
        return self._tools[canonical](*args, **kwargs)

    def names(self) -> list[str]:
        return sorted(self._tools)


def build_default_registry() -> ToolRegistry:
    from .compiler import compile_tex_tool
    from .fetcher import fetch_fulltext_tool
    from .search import search_literature, search_web

    registry = ToolRegistry()
    registry.register("search_web", search_web)
    registry.register("search_literature", search_literature)
    registry.register("fetch_fulltext", fetch_fulltext_tool)
    registry.register("verify_citation", verify_citation)
    registry.register("run_analysis", run_analysis)
    registry.register("make_figure", make_figure)
    registry.register("make_table", make_table)
    registry.register("compile_tex", compile_tex_tool)
    registry.register("style_check", style_check)
    return registry
