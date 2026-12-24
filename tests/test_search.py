import pytest

from omniresearch.adapters import AdapterError
from omniresearch.search import ExaSearchAdapter, search_literature, search_web


class FakeClient:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def post_json(self, url, payload, headers=None):
        self.calls.append((url, payload, headers or {}))
        return self.payload


def test_exa_search_returns_metadata_without_leaking_key():
    client = FakeClient({
        "results": [{
            "id": "abc",
            "title": "BERT-ATTACK",
            "url": "https://example.org/paper",
            "author": "Example Author",
        }]
    })
    adapter = ExaSearchAdapter(client, api_key="secret-key")

    records = search_web("BERT", num_results=1, adapter=adapter)

    assert records[0]["title"] == "BERT-ATTACK"
    assert records[0]["url"] == "https://example.org/paper"
    assert records[0]["metadata"]["adapter"] == "exa"
    assert records[0]["metadata"]["retrieval_method"] == "web_search_api"
    assert client.calls[0][1]["numResults"] == 1
    assert client.calls[0][2]["x-api-key"] == "secret-key"
    assert "secret-key" not in str(records)


def test_exa_search_requires_api_key():
    adapter = ExaSearchAdapter(FakeClient({"results": []}), api_key="")

    with pytest.raises(AdapterError, match="EXA_API_KEY"):
        adapter.search("BERT")


class FakeLiteratureAdapter:
    def __init__(self, name, records=None, error=None):
        self.name = name
        self.records = records or []
        self.error = error

    def search(self, query, limit=5):
        if self.error:
            raise self.error
        return self.records


def test_search_literature_retains_partial_errors():
    good = FakeLiteratureAdapter("good", [{"title": "Paper", "doi": "10.1000/paper"}])
    failing = FakeLiteratureAdapter("failing", error=AdapterError("HTTP 429"))

    result = search_literature("BERT", adapters=[good, failing])

    assert result["status"] == "partial"
    assert result["sources"][0]["title"] == "Paper"
    assert result["errors"] == [{"adapter": "failing", "error": "HTTP 429"}]


def test_search_literature_reports_total_failure():
    failing = FakeLiteratureAdapter("failing", error=AdapterError("HTTP 429"))

    result = search_literature("BERT", adapters=[failing])

    assert result["status"] == "error"
    assert result["sources"] == []
    assert len(result["errors"]) == 1


def test_search_literature_retains_unexpected_adapter_errors():
    good = FakeLiteratureAdapter("good", [{"title": "Paper", "doi": "10.1000/paper"}])
    broken = FakeLiteratureAdapter("broken", error=AttributeError("bad payload"))

    result = search_literature("BERT", adapters=[good, broken])

    assert result["status"] == "partial"
    assert result["errors"] == [{"adapter": "broken", "error": "bad payload"}]


def test_search_limits_are_capped():
    adapter = ExaSearchAdapter(FakeClient({"results": []}), api_key="key")

    with pytest.raises(ValueError, match="exceed 50"):
        adapter.search("BERT", limit=51)
    with pytest.raises(ValueError, match="exceed 50"):
        search_literature("BERT", limit=51, adapters=[])
