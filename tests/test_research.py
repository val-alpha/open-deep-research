import json

import pytest

from omniresearch.adapters import AdapterError
from omniresearch.research import LiveResearchRunner


class FakeAdapter:
    name = "fake"

    def __init__(self, records=None, error=None, lookup_records=None):
        self.records = records or []
        self.error = error
        self.lookup_records = lookup_records

    def search(self, query, limit=3):
        if self.error:
            raise self.error
        return self.records

    def get_by_doi(self, doi):
        if self.error:
            raise self.error
        records = self.records if self.lookup_records is None else self.lookup_records
        for record in records:
            if (record.get("doi") or "").lower() == doi.lower():
                return record
        return None


def source_record(title="Example paper", doi="10.1000/example"):
    return {
        "title": title,
        "doi": doi,
        "url": f"https://doi.org/{doi}",
        "verified": False,
        "license": "cc-by",
        "metadata": {
            "adapter": "fake",
            "api_endpoint": "https://example.org/metadata",
            "retrieved_at": "2026-01-01T00:00:00Z",
            "http_status": 200,
            "authors": ["Example Author"],
        },
        "verification": {
            "status": "metadata_retrieved",
            "api_endpoint": "https://example.org/metadata",
            "retrieved_at": "2026-01-01T00:00:00Z",
            "http_status": 200,
        },
    }


def test_live_runner_produces_verified_report_and_pdf(spec_factory, tmp_path):
    runner = LiveResearchRunner(adapters=[FakeAdapter([source_record()])], max_sources=1)
    result = runner.run(
        spec_factory(run_id="live-report", mode="report", topic="Example paper"),
        tmp_path,
        export_formats=["md", "pdf"],
    )
    assert result["status"] == "done"
    run_dir = tmp_path / "live-report"
    sources = json.loads((run_dir / "literature" / "sources.json").read_text(encoding="utf-8"))
    assert sources[0]["verified"] is True
    assert sources[0]["verification"]["status"] == "verified"
    gates = json.loads((run_dir / "audit" / "gates.json").read_text(encoding="utf-8"))
    assert gates["citation"]["passed"] is True
    manuscript = (run_dir / "export" / "paper.md").read_text(encoding="utf-8")
    assert "Example paper" in manuscript
    assert "## References" in manuscript
    assert (run_dir / "export" / "paper.pdf").read_bytes().startswith(b"%PDF")


def test_retrieval_errors_are_retained_when_another_adapter_succeeds(spec_factory, tmp_path):
    failing = FakeAdapter(error=AdapterError("HTTP 429 from https://example.org/?api_key=%3Credacted%3E"))
    runner = LiveResearchRunner(adapters=[failing, FakeAdapter([source_record()])], max_sources=1)
    result = runner.run(
        spec_factory(run_id="partial", mode="report", topic="Example paper"),
        tmp_path,
        export_formats=["md"],
    )
    assert result["status"] == "done"
    errors = json.loads((tmp_path / "partial" / "literature" / "retrieval_errors.json").read_text(encoding="utf-8"))
    assert errors[0]["adapter"] == "fake"
    assert "secret" not in str(errors)


def test_no_records_is_an_explicit_error(spec_factory):
    runner = LiveResearchRunner(adapters=[FakeAdapter()], max_sources=1)
    with pytest.raises(RuntimeError, match="No metadata records"):
        runner.build_context(spec_factory(mode="report"))


def test_live_runner_ranks_topic_and_screens_artifacts(spec_factory, tmp_path):
    artifact_title = "Table 3: Hyperparameters for BERT, CNN, and OnSIDe-BERT-CNN."
    reference_title = "Kalmar, Bert"
    later_relevant_title = "A study of BERT"
    relevant_title = "BERT-ATTACK: Adversarial Attack Against BERT Using BERT"
    unrelated_title = "Quantum computing"
    artifact = source_record(title=artifact_title, doi="10.7717/peerj-cs.3239/table-3")
    artifact["metadata"]["type"] = "component"
    reference = source_record(title=reference_title, doi="10.1093/gmo/9781561592630.article.a2284797")
    reference["metadata"]["type"] = "reference-book"
    later_relevant = source_record(title=later_relevant_title, doi="10.1000/bert-study")
    later_relevant["metadata"]["summary"] = "A study of BERT methods"
    relevant = source_record(title=relevant_title, doi="10.18653/v1/2020.emnlp-main.500")
    relevant["metadata"]["summary"] = "BERT adversarial attacks"
    records = [
        artifact,
        reference,
        later_relevant,
        relevant,
        source_record(title=unrelated_title, doi="10.1000/quantum"),
    ]
    runner = LiveResearchRunner(adapters=[FakeAdapter(records)], max_sources=1)

    result = runner.run(
        spec_factory(run_id="ranked", mode="report", topic="BERT"),
        tmp_path,
        export_formats=["md"],
    )

    assert result["status"] == "done"
    run_dir = tmp_path / "ranked"
    sources = json.loads((run_dir / "literature" / "sources.json").read_text(encoding="utf-8"))
    assert [source["title"] for source in sources] == [relevant_title]
    screening = json.loads((run_dir / "literature" / "screening.json").read_text(encoding="utf-8"))
    by_title = {item["title"]: item for item in screening}
    assert by_title[artifact_title]["relevant"] is False
    assert "artifact_metadata_type" in by_title[artifact_title]["reasons"]
    assert "artifact_title" in by_title[artifact_title]["reasons"]
    assert by_title[reference_title]["relevant"] is False
    assert "non_research_metadata_type" in by_title[reference_title]["reasons"]
    assert by_title[later_relevant_title]["relevant"] is True
    assert by_title[later_relevant_title]["included"] is False
    assert "not_selected_quota" in by_title[later_relevant_title]["reasons"]
    assert by_title[relevant_title]["included"] is True
    assert by_title[unrelated_title]["reasons"] == ["low_topic_relevance"]
    assert sum(1 for item in screening if item["included"]) == 1


def test_live_runner_rejects_when_only_artifacts_match(spec_factory):
    artifact = source_record(title="Table 3: Hyperparameters for BERT")
    artifact["metadata"]["type"] = "component"
    runner = LiveResearchRunner(adapters=[FakeAdapter([artifact])], max_sources=1)

    with pytest.raises(RuntimeError, match="No relevant metadata records"):
        runner.build_context(spec_factory(mode="report", topic="BERT"))


def test_live_runner_rejects_single_token_match_without_topic_evidence(spec_factory):
    record = source_record(
        title="Taxonomia e biologia da reproducao de Stevia rebaudiana (Bert.) Bert",
        doi="10.47749/t/unicamp.1980.48636",
    )
    record["metadata"]["type"] = "dissertation"
    runner = LiveResearchRunner(adapters=[FakeAdapter([record])], max_sources=1)

    with pytest.raises(RuntimeError, match="No relevant metadata records"):
        runner.build_context(spec_factory(mode="report", topic="BERT"))


def test_unverified_lookup_is_retained_and_gate_fails(spec_factory, tmp_path):
    runner = LiveResearchRunner(
        adapters=[FakeAdapter([source_record()], lookup_records=[])],
        max_sources=1,
    )

    result = runner.run(
        spec_factory(run_id="unverified", mode="report", topic="Example paper"),
        tmp_path,
        export_formats=["md"],
    )

    assert result["status"] == "failed"
    assert result["failed_stage"] == "S11"
    run_dir = tmp_path / "unverified"
    sources = json.loads((run_dir / "literature" / "sources.json").read_text(encoding="utf-8"))
    assert sources[0]["verified"] is False
    gates = json.loads((run_dir / "audit" / "gates.json").read_text(encoding="utf-8"))
    assert gates["citation"]["passed"] is False
    intro = (run_dir / "sections" / "intro.md").read_text(encoding="utf-8")
    assert "0 verified metadata record(s)" in intro
    assert "1 metadata record(s)" in intro
    assert not (run_dir / "export" / "paper.md").exists()


def test_half_topic_match_is_not_relevant(spec_factory):
    record = source_record(title="Quantum gravity", doi="10.1000/quantum-gravity")
    runner = LiveResearchRunner(adapters=[FakeAdapter([record])], max_sources=1)

    with pytest.raises(RuntimeError, match="No relevant metadata records"):
        runner.build_context(spec_factory(mode="report", topic="quantum computing"))


def test_relevance_threshold_cannot_equal_maximum_score():
    with pytest.raises(ValueError, match="less than 2.0"):
        LiveResearchRunner(relevance_threshold=2.0)


def test_live_runner_retains_unexpected_adapter_errors(spec_factory):
    class BrokenAdapter:
        name = "broken"

        def search(self, query, limit=3):
            raise AttributeError("bad payload")

        def get_by_doi(self, doi):
            return None

    runner = LiveResearchRunner(
        adapters=[BrokenAdapter(), FakeAdapter([source_record()])],
        max_sources=1,
    )

    context = runner.build_context(spec_factory(mode="report", topic="Example paper"))

    assert context["retrieval_errors"] == [{"adapter": "broken", "error": "bad payload"}]
