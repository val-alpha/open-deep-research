from omniresearch.identifiers import (
    aliases_for_tool,
    canonical_skill,
    canonical_tool,
    skill_for_venue,
)


def test_tool_aliases_resolve_to_canonical_names():
    assert canonical_tool("search_web_multi") == "search_web"
    assert canonical_tool("search_openalex") == "search_literature"
    assert canonical_tool("verify_doi") == "verify_citation"
    assert canonical_tool("plagiarism_style_check") == "style_check"
    assert "search_web_multi" in aliases_for_tool("search_web")


def test_skill_aliases_and_venue_mapping():
    assert canonical_skill("paper-neurips") == "paper-conference"
    assert canonical_skill("paper-ieee") == "paper-conference"
    assert skill_for_venue("neurips") == "paper-neurips"
    assert skill_for_venue("ieee") == "paper-ieee"
    assert skill_for_venue("icml") == "paper-conference"
    assert skill_for_venue("elsevier") == "journal-elsarticle"
