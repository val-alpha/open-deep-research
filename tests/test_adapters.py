import io
from urllib.error import HTTPError

import pytest

from omniresearch.adapters import (
    AdapterError,
    ArxivAdapter,
    CrossrefAdapter,
    HttpClient,
    OpenAlexAdapter,
    _clean_text,
    _normalise_arxiv_id,
    _redact_url,
)


class FakeClient:
    def __init__(self, json_payload=None, text_payload=""):
        self.json_payload = json_payload
        self.text_payload = text_payload
        self.calls = []

    def get_json(self, url, params=None):
        self.calls.append((url, params or {}))
        return self.json_payload

    def get_text(self, url, params=None):
        self.calls.append((url, params or {}))
        return self.text_payload


def test_crossref_adapter_maps_metadata_and_provenance():
    client = FakeClient(
        {
            "message": {
                "items": [
                    {
                        "DOI": "10.1000/XYZ",
                        "title": ["Example paper"],
                        "URL": "https://doi.org/10.1000/xyz",
                        "abstract": "<jats:p>Example abstract</jats:p>",
                        "author": [{"given": "Ada", "family": "Lovelace"}],
                        "license": [{"URL": "https://creativecommons.org/licenses/by/4.0/"}],
                    }
                ]
            }
        }
    )
    record = CrossrefAdapter(client).search("example", limit=1)[0]
    assert record["doi"] == "10.1000/xyz"
    assert record["title"] == "Example paper"
    assert record["license"] == "https://creativecommons.org/licenses/by/4.0/"
    assert record["metadata"]["adapter"] == "crossref"
    assert record["metadata"]["abstract"] == "Example abstract"
    assert record["verification"]["status"] == "metadata_retrieved"
    assert record["metadata"]["http_status"] == 200


def test_openalex_adapter_maps_oa_metadata_without_leaking_key():
    client = FakeClient(
        {
            "results": [
                {
                    "id": "https://openalex.org/W1",
                    "doi": "https://doi.org/10.1000/xyz",
                    "title": "Open example",
                    "abstract_inverted_index": {"BERT": [0], "paper": [1]},
                    "primary_location": {"landing_page_url": "https://example.org/paper"},
                    "best_oa_location": {"license": "cc-by", "pdf_url": "https://example.org/paper.pdf"},
                    "open_access": {"oa_status": "gold"},
                    "authorships": [{"author": {"display_name": "Grace Hopper"}}],
                }
            ]
        }
    )
    record = OpenAlexAdapter(client, api_key="secret-key").search("open", limit=1)[0]
    assert record["doi"] == "10.1000/xyz"
    assert record["license"] == "cc-by"
    assert record["metadata"]["oa_status"] == "gold"
    assert record["metadata"]["abstract"] == "BERT paper"
    assert "secret-key" not in record["metadata"]["api_endpoint"]
    assert client.calls[0][1]["api_key"] == "secret-key"


def test_arxiv_adapter_parses_atom_and_normalises_identifier():
    xml = """<?xml version='1.0' encoding='UTF-8'?>
    <feed xmlns='http://www.w3.org/2005/Atom'>
      <entry>
        <id>http://arxiv.org/abs/1706.03762v7</id>
        <title>Attention Is All You Need</title>
        <author><name>Ashish Vaswani</name></author>
        <published>2017-06-12T00:00:00Z</published>
        <summary>Example summary</summary>
      </entry>
    </feed>
    """
    record = ArxivAdapter(FakeClient(text_payload=xml)).search("attention", limit=1)[0]
    assert record["arxiv_id"] == "1706.03762"
    assert record["title"] == "Attention Is All You Need"
    assert record["metadata"]["arxiv_version"] == "7"
    assert record["metadata"]["adapter"] == "arxiv"
    assert _normalise_arxiv_id("hep-th/9901001") == "hep-th/9901001"


def test_http_error_redacts_credentials():
    def fail(request, timeout):
        raise HTTPError(request.full_url, 429, "rate limited", {}, io.BytesIO(b"limited"))

    client = HttpClient(opener=fail)
    with pytest.raises(AdapterError) as error:
        client.get_json("https://api.openalex.org/works", {"api_key": "secret-key"})
    assert error.value.status == 429
    assert "secret-key" not in str(error.value)
    assert "api_key=%3Credacted%3E" in error.value.url


def test_redact_url_covers_mailto_path_fragment_and_userinfo():
    redacted = _redact_url(
        "https://user:password@example.org/works/mailto=secret@example.com"
        "?mailto=secret@example.com&rows=1#access_token=secret"
    )

    assert "secret" not in redacted
    assert "password" not in redacted
    assert "mailto=%3Credacted%3E" in redacted
    assert "rows=1" in redacted

    variants = _redact_url("https://example.org/works?x-api-key=secret&api_key_id=abc&rows=1")
    assert "secret" not in variants
    assert "abc" not in variants
    assert "rows=1" in variants


def test_clean_text_preserves_comparison_operators():
    value = "We show p < 0.05 differs from z > 2"

    assert _clean_text(value) == value
    assert _clean_text("x <b and z > 2") == "x <b and z > 2"
    assert _clean_text("<jats:p>Example abstract</jats:p>") == "Example abstract"
    assert _clean_text('<p class="x">Hello <a href="http://e.org">link</a></p>') == "Hello link"
