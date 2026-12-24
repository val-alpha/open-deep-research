"""Deterministic writing normalization used by the MVP writing pipeline."""

import re


def naturalize_text(text: str) -> str:
    """Normalize prose whitespace while preserving Markdown code blocks."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    output: list[str] = []
    in_fence = False
    blank_lines = 0
    for line in normalized.split("\n"):
        if line.lstrip().startswith("```"):
            output.append(line)
            in_fence = not in_fence
            blank_lines = 0
            continue
        if in_fence:
            output.append(line)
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
