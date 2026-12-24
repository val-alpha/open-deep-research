"""Canonical tool and skill identifiers with legacy aliases."""

TOOL_ALIASES = {
    "search_web_multi": "search_web",
    "search_openalex": "search_literature",
    "search_s2": "search_literature",
    "search_arxiv": "search_literature",
    "verify_doi": "verify_citation",
    "plagiarism_style_check": "style_check",
}

SKILL_ALIASES = {
    "paper-neurips": "paper-conference",
    "paper-ieee": "paper-conference",
}

VENUE_SKILLS = {
    "neurips": "paper-neurips",
    "icml": "paper-conference",
    "iclr": "paper-conference",
    "ieee": "paper-ieee",
    "elsevier": "journal-elsarticle",
}


def canonical_tool(name: str) -> str:
    return TOOL_ALIASES.get(name, name)


def canonical_skill(name: str) -> str:
    return SKILL_ALIASES.get(name, name)


def aliases_for_tool(canonical: str) -> list[str]:
    return sorted([canonical] + [alias for alias, target in TOOL_ALIASES.items() if target == canonical])


def aliases_for_skill(canonical: str) -> list[str]:
    return sorted([canonical] + [alias for alias, target in SKILL_ALIASES.items() if target == canonical])


def skill_for_venue(venue: str) -> str:
    return VENUE_SKILLS.get(venue.lower(), "paper-conference")
