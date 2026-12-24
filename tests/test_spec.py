import pytest
from pydantic import ValidationError

from omniresearch.spec import ResearchSpec, SectionSpec


def test_valid_spec_has_required_gates(spec_factory):
    spec = spec_factory()
    assert spec.mode == "report"
    assert {"citation", "numeric", "claim_evidence", "result_fitness"}.issubset(spec.gates)


def test_duplicate_section_ids_are_rejected(spec_factory):
    with pytest.raises(ValidationError):
        spec_factory(sections=[SectionSpec(id="intro", title="One"), SectionSpec(id="intro", title="Two")])


def test_unknown_dependency_is_rejected(spec_factory):
    with pytest.raises(ValidationError):
        spec_factory(sections=[SectionSpec(id="intro", title="One", depends_on=["missing"])])


def test_missing_gate_is_rejected(spec_factory):
    with pytest.raises(ValidationError):
        spec_factory(gates=["citation"])


def test_blank_topic_is_rejected(spec_factory):
    with pytest.raises(ValidationError):
        spec_factory(topic="   ")


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_non_finite_budget_limit_is_rejected(spec_factory, value):
    with pytest.raises(ValidationError):
        spec_factory(budget={"usd_max": value})


@pytest.mark.parametrize("value", ["fr", ""])
def test_invalid_source_language_is_rejected(spec_factory, value):
    with pytest.raises(ValidationError):
        spec_factory(source_language=value)
