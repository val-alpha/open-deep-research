from omniresearch.adapters import AdapterError
from omniresearch.citations import verify_citation
from omniresearch.tools import SourceRecord


class FakeAdapter:
    name = "fake"

    def __init__(self, doi_record=None, arxiv_record=None, search_records=None, error=None):
        self.doi_record = doi_record
        self.arxiv_record = arxiv_record
        self.search_records = search_records or []
        self.error = error

    def get_by_doi(self, doi):
        if self.error:
            raise self.error
        return self.doi_record

    def get_by_arxiv(self, arxiv_id):
        if self.error:
            raise self.error
        return self.arxiv_record

    def search(self, query, limit=3):
        if self.error:
            raise self.error
        return self.search_records


def metadata_record(**overrides):
    record = {
        "title": "Example paper",
        "doi": "10.1000/example",
        "verified": False,
        "metadata": {
            "adapter": "fake",
            "api_endpoint": "https://example.org/metadata",
            "retrieved_at": "2026-01-01T00:00:00Z",
            "http_status": 200,
        },
        "verification": {
            "status": "metadata_retrieved",
            "api_endpoint": "https://example.org/metadata",
            "retrieved_at": "2026-01-01T00:00:00Z",
            "http_status": 200,
        },
    }
    record.update(overrides)
    return record


def test_doi_verification_uses_identifier_and_preserves_evidence():
    record = metadata_record(title="Different display title", doi="10.1000/EXAMPLE")
    result = verify_citation(
        SourceRecord(title="Example", doi="10.1000/example"),
        adapters=[FakeAdapter(doi_record=record)],
    )
    assert result["status"] == "verified"
    assert result["source"]["verified"] is True
    assert result["verification"]["api_endpoint"] == "https://example.org/metadata"


def test_arxiv_verification_normalises_version():
    record = metadata_record(doi=None, arxiv_id="1706.03762", title="Attention Is All You Need")
    result = verify_citation(
        SourceRecord(title="Attention", arxiv_id="1706.03762v7"),
        adapters=[FakeAdapter(arxiv_record=record)],
    )
    assert result["status"] == "verified"
    assert result["source"]["arxiv_id"] == "1706.03762"


def test_title_lookup_and_not_found_are_explicit():
    record = metadata_record(doi=None, title="Attention Is All You Need")
    verified = verify_citation(
        SourceRecord(title="Attention Is All You Need"),
        adapters=[FakeAdapter(search_records=[record])],
    )
    assert verified["status"] == "verified"
    missing = verify_citation(SourceRecord(title="Unknown"), adapters=[FakeAdapter()])
    assert missing["status"] == "not_found"


def test_adapter_failure_is_reported_without_credentials():
    error = AdapterError("HTTP 429 from https://example.org/?api_key=%3Credacted%3E", status=429)
    result = verify_citation(
        SourceRecord(title="Example", doi="10.1000/example"),
        adapters=[FakeAdapter(error=error)],
    )
    assert result["status"] == "error"
    assert result["errors"][0]["adapter"] == "fake"
    assert "secret" not in str(result["errors"])


def test_search_provenance_alone_is_not_verification():
    result = verify_citation(metadata_record(), adapters=[])

    assert result["status"] == "not_found"
    assert result["source"]["verified"] is False


def test_matching_record_without_provenance_is_not_verified():
    record = metadata_record()
    record["metadata"] = {}
    record["verification"] = {}

    result = verify_citation(
        SourceRecord(title="Example", doi="10.1000/example"),
        adapters=[FakeAdapter(doi_record=record)],
    )

    assert result["status"] == "error"
    assert "provenance" in result["errors"][0]["error"]


def test_placeholder_verified_evidence_is_rejected():
    source = SourceRecord(
        title="Example",
        verification={
            "status": "verified",
            "api_endpoint": "metadata_lookup",
            "retrieved_at": "unknown",
        },
    )

    assert verify_citation(source, adapters=[])["status"] == "not_found"
