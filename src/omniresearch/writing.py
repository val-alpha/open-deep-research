"""Deterministic writing normalization used by the MVP writing pipeline."""

import re


def naturalize_text(text: str) -> str:
    """Normalize whitespace and enforce the project no-em-dash rule."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\u2014", "-")
    normalized = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n"))
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip() + "\n"
