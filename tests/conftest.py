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
def offline_verifier():
    from omniresearch.tools import coerce_source

    def verify(value):
        source = coerce_source(value)
        if source.title == "Unverified":
            return {"status": "not_found", "source": source.__dict__}
        return {"status": "verified", "source": source.__dict__}

    return verify


@pytest.fixture
def pipeline_factory(offline_verifier):
    from omniresearch.export import export_pdf_base64
    from omniresearch.pipeline import ResearchPipeline

    def fake_pdf_compiler(source, **kwargs):
        return {"status": "success", "pdf_base64": export_pdf_base64(kwargs.get("markdown", source))}

    def factory(store, context, **kwargs):
        kwargs.setdefault("pdf_compiler", fake_pdf_compiler)
        kwargs.setdefault("citation_verifier", offline_verifier)
        return ResearchPipeline(store, context, **kwargs)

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
