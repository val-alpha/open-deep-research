"""Tests for the LLM section writer module."""

import json

import pytest

from omniresearch.adapters import AdapterError
from omniresearch.llm_writer import (
    DeterministicSectionWriter,
    GroundedSectionWriter,
    LlmWriterError,
    LlmSectionWriter,
    writer_sources_from_records,
)
from omniresearch.spec import SectionSpec
from omniresearch.tools import SourceRecord, coerce_source


def record(verified=True, doi="10.1000/example", title="Example paper", authors=None):
    return coerce_source(
        {
            "title": title,
            "doi": doi,
            "url": f"https://doi.org/{doi}",
            "verified": verified,
            "license": "cc-by",
            "metadata": {
                "adapter": "fake",
                "retrieved_at": "2026-01-01T00:00:00Z",
                "http_status": 200,
                "authors": authors or ["Jane Doe"],
                "published": {"year": 2024},
                "abstract": "An example abstract about the topic.",
            },
            "verification": {
                "status": "verified" if verified else "metadata_retrieved",
                "retrieved_at": "2026-01-01T00:00:00Z",
            },
        }
    )


SECTION = SectionSpec(id="intro", title="Introduction")


class FakeHttpClient:
    def __init__(self, response=None, error=None):
        self.response = response or {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "text": "Grounded prose citing [doi:10.1000/example] properly."
                            }
                        )
                    }
                }
            ]
        }
        self.error = error
        self.calls = []

    def post_json(self, url, payload, headers=None):
        self.calls.append({"url": url, "payload": payload, "headers": headers})
        if self.error is not None:
            raise self.error
        return self.response


def writer_sources():
    return writer_sources_from_records([record()])


def test_writer_sources_extracts_key_title_abstract():
    ws = writer_sources()
    assert ws[0].key == "doi:10.1000/example"
    assert ws[0].title == "Example paper"
    assert ws[0].abstract.startswith("An example abstract")
    assert ws[0].year == "2024"


def test_deterministic_writer_matches_legacy_template():
    drafts_writer = DeterministicSectionWriter([record(verified=False), record(verified=True, doi="10.1000/other")])
    text = drafts_writer.write_section(SECTION, "topic", writer_sources())
    assert "1 verified metadata record(s)" in text
    assert "2 metadata record(s)" in text


def test_llm_writer_success_with_grounded_citation(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    client = FakeHttpClient()
    writer = LlmSectionWriter(api_key="test-key", http_client=client)
    text = writer.write_section(SECTION, "topic", writer_sources())
    assert text.startswith("# Introduction")
    assert "[doi:10.1000/example]" in text
    assert client.calls[0]["payload"]["model"] == "mistral-small-latest"
    context = json.loads(client.calls[0]["payload"]["messages"][1]["content"])
    assert context["sources"][0]["key"] == "doi:10.1000/example"
    assert "doi:10.1000/example" in client.calls[0]["payload"]["messages"][0]["content"]


def test_llm_writer_rejects_unapproved_citation(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    client = FakeHttpClient(
        response={
            "choices": [
                {"message": {"content": json.dumps({"text": "Claims from [Smith et al., 1999] fabricated."})}}
            ]
        }
    )
    writer = LlmSectionWriter(api_key="test-key", http_client=client)
    with pytest.raises(LlmWriterError, match="unapproved"):
        writer.write_section(SECTION, "topic", writer_sources())


def test_llm_writer_requires_api_key(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    writer = LlmSectionWriter(api_key=None, http_client=FakeHttpClient())
    with pytest.raises(LlmWriterError, match="MISTRAL_API_KEY"):
        writer.write_section(SECTION, "topic", writer_sources())


def test_llm_writer_wraps_http_error(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    client = FakeHttpClient(error=AdapterError("boom", status=500))
    writer = LlmSectionWriter(api_key="test-key", http_client=client)
    with pytest.raises(LlmWriterError, match="HTTP 500"):
        writer.write_section(SECTION, "topic", writer_sources())


def test_grounded_writer_falls_back_on_llm_failure(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    client = FakeHttpClient(error=AdapterError("down", status=503))
    writer = GroundedSectionWriter(
        primary=LlmSectionWriter(api_key="test-key", http_client=client),
        fallback=DeterministicSectionWriter([record()]),
    )
    text = writer.write_section(SECTION, "topic", writer_sources())
    assert "1 verified metadata record(s)" in text
    assert writer.last_status["intro"].startswith("fallback:")


def test_grounded_writer_without_primary_is_deterministic():
    writer = GroundedSectionWriter(fallback=DeterministicSectionWriter([record()]))
    text = writer.write_section(SECTION, "topic", writer_sources())
    assert writer.last_status["intro"] == "deterministic"
    assert "# Introduction" in text
