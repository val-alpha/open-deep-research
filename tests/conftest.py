import pytest

from omniresearch.spec import BudgetSpec, ResearchSpec, SectionSpec


@pytest.fixture
def spec_factory():
    def factory(run_id="test-run", mode="report", **overrides):
        values = {
            "run_id": run_id,
            "mode": mode,
            "topic": "Test research topic",
            "language": "en",
            "venue": "none",
            "sections": [
                SectionSpec(id="intro", title="Introduction", word_target=200),
                SectionSpec(id="method", title="Method", word_target=400, depends_on=["intro"]),
            ],
            "budget": BudgetSpec(usd_max=1.0, tokens_max=10_000),
        }
        values.update(overrides)
        return ResearchSpec(**values)

    return factory


@pytest.fixture
def valid_context():
    source = {
        "title": "Verified example source",
        "doi": "10.0000/example",
        "verified": True,
        "url": "https://example.org/source",
    }
    return {
        "sources": [source],
        "citations": [source],
        "numeric_claims": [{"value": 3, "provenance": "analysis/metrics.json"}],
        "claims": [{"text": "Example claim", "evidence_artifact": "analysis/metrics.json"}],
        "data": [1, 2, 3],
        "result_fitness": True,
        "export_formats": ["md", "tex"],
    }
