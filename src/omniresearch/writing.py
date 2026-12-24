"""Deterministic writing normalization used by the MVP writing pipeline."""

import re


def _parse_fence(line: str) -> tuple[str, int, str] | None:
    match = re.match(r"^[ \t]*(`{3,}|~{3,})(.*)$", line)
    if match is None:
        return None
    marker = match.group(1)
    remainder = match.group(2)
    if marker[0] == "`" and "`" in remainder:
        return None
    return marker[0], len(marker), remainder


def _is_closing_fence(parsed: tuple[str, int, str] | None, current: tuple[str, int]) -> bool:
    return (
        parsed is not None
        and parsed[0] == current[0]
        and parsed[1] >= current[1]
        and not parsed[2].strip()
    )


def naturalize_text(text: str) -> str:
    """Normalize prose whitespace while preserving Markdown code blocks."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    output: list[str] = []
    fence: tuple[str, int] | None = None
    blank_lines = 0
    for line in normalized.split("\n"):
        parsed = _parse_fence(line)
        if fence is None:
            if parsed is not None:
                fence = (parsed[0], parsed[1])
                output.append(line)
                blank_lines = 0
                continue
        else:
            output.append(line)
            if _is_closing_fence(parsed, fence):
                fence = None
            continue
        if not line.strip():
            blank_lines += 1
            if blank_lines <= 2:
                output.append("")
            continue
        blank_lines = 0
        leading = line[: len(line) - len(line.lstrip(" \t"))]
        body = line.lstrip(" \t").replace("\u2014", "-")
        body = re.sub(r"[ \t]+", " ", body).rstrip()
        output.append(leading + body)
    normalized = "\n".join(output)
    return normalized.strip("\n") + "\n"
