import copy
import hashlib
import json

import pytest

from omniresearch.paraphrase import (
    MistralParaphraseProvider,
    ParaphraseError,
    ParaphraseResult,
    validate_paraphrase,
)
from omniresearch.store import ArtifactStore
from omniresearch.writing import naturalize_text


SOURCE = "# Introduction\n\nValue 3 DOI 10.0000/example https://example.org/source\n"
PARAPHRASED_ID = "# Introduction\n\nNilai 3 DOI 10.0000/example https://example.org/source\n"
PRICES = {"prompt_price_usd_per_million": 1.0, "completion_price_usd_per_million": 2.0}


class FakeHttpClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def post_json(self, url, payload, headers=None):
        self.calls.append({"url": url, "payload": payload, "headers": headers})
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


def mistral_response(text, detected="en", usage=None):
    return {
        "choices": [{"message": {"content": json.dumps({"source_language": detected, "text": text})}}],
        "usage": usage or {"prompt_tokens": 10, "completion_tokens": 5},
    }


def test_mistral_adapter_paraphrases_with_provenance():
    client = FakeHttpClient(
        mistral_response(
            PARAPHRASED_ID,
            usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        )
    )
    provider = MistralParaphraseProvider(
        api_key="test-key",
        model="test-model",
        http_client=client,
        **PRICES,
    )

    result = provider.paraphrase(SOURCE, source_language="en", target_language="id")

    assert result.status == "paraphrased"
    assert result.provider == "mistral"
    assert result.model == "test-model"
    assert result.detected_language == "en"
    assert result.target_language == "id"
    assert result.usage["total_tokens"] == 15
    assert result.total_tokens == 15
    assert result.cost_usd == pytest.approx(0.00002)
    assert "Nilai 3" in result.text
    call = client.calls[0]
    assert call["url"] == MistralParaphraseProvider.ENDPOINT
    assert call["headers"]["Authorization"] == "Bearer test-key"
    assert call["payload"]["response_format"] == {"type": "json_object"}
    assert call["payload"]["model"] == "test-model"


def test_mistral_adapter_requires_api_key(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    provider = MistralParaphraseProvider(http_client=FakeHttpClient(mistral_response(PARAPHRASED_ID)))
    with pytest.raises(ParaphraseError, match="MISTRAL_API_KEY"):
        provider.paraphrase(SOURCE, source_language="en", target_language="en")


def test_mistral_adapter_rejects_changed_numeric_values():
    changed = PARAPHRASED_ID.replace("Nilai 3", "Nilai 4")
    provider = MistralParaphraseProvider(
        api_key="test-key",
        http_client=FakeHttpClient(mistral_response(changed)),
        **PRICES,
    )
    with pytest.raises(ParaphraseError, match="numeric values changed"):
        provider.paraphrase(SOURCE, source_language="en", target_language="id")


def test_mistral_error_includes_usage_cost():
    response = mistral_response(
        PARAPHRASED_ID.replace("Nilai 3", "Nilai 4"),
        usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    )
    provider = MistralParaphraseProvider(
        api_key="test-key",
        http_client=FakeHttpClient(response),
        **PRICES,
    )
    with pytest.raises(ParaphraseError) as exc_info:
        provider.paraphrase(SOURCE, source_language="en", target_language="id")
    assert exc_info.value.cost_usd == pytest.approx(0.00002)
    assert exc_info.value.total_tokens == 15


def test_mistral_adapter_rejects_invalid_json():
    response = {"choices": [{"message": {"content": "not-json"}}]}
    provider = MistralParaphraseProvider(
        api_key="test-key",
        http_client=FakeHttpClient(response),
        **PRICES,
    )
    with pytest.raises(ParaphraseError, match="invalid paraphrase JSON"):
        provider.paraphrase(SOURCE, source_language="en", target_language="en")


def test_validate_paraphrase_rejects_structure_change():
    with pytest.raises(ParaphraseError, match="Markdown headings changed"):
        validate_paraphrase(SOURCE, SOURCE.replace("# ", "", 1))


def test_validate_paraphrase_rejects_added_protected_tokens():
    with pytest.raises(ParaphraseError, match="URLs changed"):
        validate_paraphrase(SOURCE, SOURCE + "https://evil.example/x\n")
    with pytest.raises(ParaphraseError, match="numeric values changed"):
        validate_paraphrase(SOURCE, SOURCE + "Additional 99 participants.\n")
    with pytest.raises(ParaphraseError, match="DOIs changed"):
        validate_paraphrase(SOURCE, SOURCE + "10.9999/fake.doi/x\n")


def test_validate_paraphrase_protects_code_tables_and_heading_levels():
    source = "# Intro\n\n```python\nimport os\n```\n\n| alpha | good |\n"
    with pytest.raises(ParaphraseError, match="code fences changed"):
        validate_paraphrase(source, source.replace("import os", "import sys"))
    with pytest.raises(ParaphraseError, match="Markdown tables changed"):
        validate_paraphrase(source, source.replace("| alpha | good |", "| alpha |"))
    with pytest.raises(ParaphraseError, match="Markdown headings changed"):
        validate_paraphrase(source, source.replace("# Intro", "### Intro"))


def test_validate_paraphrase_protects_indented_code_fences():
    source = "  ```python\nimport os\n  ```\n"
    with pytest.raises(ParaphraseError, match="code fences changed"):
        validate_paraphrase(source, source.replace("import os", "import sys"))
    em_dash_source = "  ```python\nreturn '\\u2014'\n  ```\n"
    validate_paraphrase(em_dash_source, em_dash_source)


def test_validate_paraphrase_protects_tilde_code_fences():
    source = "  ~~~python\nimport os\n  ~~~\n"
    with pytest.raises(ParaphraseError, match="code fences changed"):
        validate_paraphrase(source, source.replace("import os", "import sys"))
    em_dash_source = "  ~~~python\nreturn '\\u2014'\n  ~~~\n"
    validate_paraphrase(em_dash_source, em_dash_source)


def test_validate_paraphrase_rejects_fence_type_change():
    source = "```python\nvalue = 1\n```\n"
    output = "~~~python\nvalue = 1\n~~~\n"
    with pytest.raises(ParaphraseError, match="code fences changed"):
        validate_paraphrase(source, output)


def test_validate_paraphrase_allows_locale_decimals_and_doi_case():
    source = "Value 0.05 and 5% DOI 10.0000/ABC\n"
    output = "Nilai 0,05 dan 5 % DOI 10.0000/abc\n"
    validate_paraphrase(source, output)


def test_naturalize_preserves_code_blocks_and_nested_lists():
    source = "# Intro\n\n- parent\n  - child\n\n```python\n    return 1\nx  =  1  \n```\n"
    normalized = naturalize_text(source)
    assert "  - child" in normalized
    assert "    return 1" in normalized
    assert "x  =  1  " in normalized
    validate_paraphrase(source, normalized)


def test_naturalize_preserves_code_blank_lines_and_em_dash():
    source = "```python\ndef a():\n    pass\n\n\n\ndef b():\n    return '\\u2014'\n```\n"
    normalized = naturalize_text(source)
    assert "pass\n\n\n\ndef b" in normalized
    assert "return '\\u2014'" in normalized
    validate_paraphrase(source, normalized)


def test_naturalize_preserves_tilde_code_blocks():
    source = "~~~python\ndef a():\n    pass\n\n\n\ndef b():\n    return '\\u2014'\n~~~\n"
    normalized = naturalize_text(source)
    assert "    pass\n\n\n\ndef b" in normalized
    assert "return '\\u2014'" in normalized
    validate_paraphrase(source, normalized)


def test_naturalize_keeps_short_closing_fence_inside_code():
    source = "````python\n```\nreturn '\\u2014'\n````\n"
    normalized = naturalize_text(source)
    assert "return '\\u2014'" in normalized
    validate_paraphrase(source, normalized)


@pytest.mark.parametrize(
    ("source", "output"),
    [("Temp -5 C\n", "Temp 5 C\n"), ("p < -0.05\n", "p < 0.05\n")],
)
def test_validate_paraphrase_rejects_sign_changes(source, output):
    with pytest.raises(ParaphraseError, match="numeric values changed"):
        validate_paraphrase(source, output)


def test_mistral_adapter_rejects_em_dash_before_normalization():
    response = mistral_response(PARAPHRASED_ID.replace("Nilai 3", "Nilai 3 \u2014"))
    provider = MistralParaphraseProvider(
        api_key="test-key",
        http_client=FakeHttpClient(response),
        **PRICES,
    )
    with pytest.raises(ParaphraseError, match="em dash"):
        provider.paraphrase(SOURCE, source_language="en", target_language="id")


class RecordingProvider:
    def __init__(self):
        self.calls = []

    def paraphrase(self, text, *, source_language, target_language):
        self.calls.append({"source_language": source_language, "target_language": target_language})
        return ParaphraseResult(
            text=naturalize_text(text),
            provider="recording-test-provider",
            model="test-model",
            source_language=source_language,
            target_language=target_language,
            detected_language=source_language,
            status="paraphrased",
            usage={"total_tokens": 1},
            cost_usd=0.001,
            total_tokens=1,
        )


class FailingProvider:
    def paraphrase(self, text, *, source_language, target_language):
        raise ParaphraseError("provider failed after response", cost_usd=0.002, total_tokens=20)


class BrokenProvider:
    def paraphrase(self, text, *, source_language, target_language):
        return ParaphraseResult(
            text=text.replace("# ", "", 1),
            provider="broken-test-provider",
            model="test-model",
            source_language=source_language,
            target_language=target_language,
            cost_usd=0.001,
            total_tokens=1,
        )


def test_pipeline_writes_paraphrase_provenance(spec_factory, valid_context, tmp_path, pipeline_factory):
    provider = RecordingProvider()
    result = pipeline_factory(
        ArtifactStore(tmp_path),
        copy.deepcopy(valid_context),
        paraphrase_provider=provider,
    ).run(spec_factory(run_id="custom-paraphrase", source_language="en", language="id"))

    assert result["status"] == "done"
    assert provider.calls == [{"source_language": "en", "target_language": "id"}]
    provenance = json.loads(
        (tmp_path / "custom-paraphrase" / "manuscript" / "paraphrase.json").read_text(encoding="utf-8")
    )
    assert provenance["provider"] == "recording-test-provider"
    assert provenance["status"] == "paraphrased"
    assert provenance["source_language"] == "en"
    assert provenance["target_language"] == "id"
    assert len(provenance["input_sha256"]) == 64
    natural_path = tmp_path / "custom-paraphrase" / "manuscript" / "paper.natural.md"
    assert provenance["output_sha256"] == hashlib.sha256(natural_path.read_bytes()).hexdigest()
    cost_log = json.loads((tmp_path / "custom-paraphrase" / "audit" / "cost_log.json").read_text(encoding="utf-8"))
    s13_entry = next(entry for entry in cost_log["entries"] if entry["stage"] == "S13")
    assert s13_entry["operation"] == "paraphrase"
    assert s13_entry["cost_basis"] == "provider_usage"
    assert s13_entry["tokens"] == 1
    assert s13_entry["cost_usd"] == pytest.approx(0.001)


def test_pipeline_default_provider_is_explicitly_normalized(spec_factory, valid_context, tmp_path, pipeline_factory):
    result = pipeline_factory(ArtifactStore(tmp_path), copy.deepcopy(valid_context)).run(
        spec_factory(run_id="deterministic-paraphrase")
    )
    assert result["status"] == "done"
    provenance = json.loads(
        (tmp_path / "deterministic-paraphrase" / "manuscript" / "paraphrase.json").read_text(encoding="utf-8")
    )
    assert provenance["provider"] == "deterministic_normalization"
    assert provenance["status"] == "normalized_only"


def test_pipeline_rejects_integrity_changing_provider(spec_factory, valid_context, tmp_path, pipeline_factory):
    result = pipeline_factory(
        ArtifactStore(tmp_path),
        copy.deepcopy(valid_context),
        paraphrase_provider=BrokenProvider(),
    ).run(spec_factory(run_id="broken-paraphrase"))
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S13"


def test_pipeline_records_provider_error_cost(spec_factory, valid_context, tmp_path, pipeline_factory):
    result = pipeline_factory(
        ArtifactStore(tmp_path),
        copy.deepcopy(valid_context),
        paraphrase_provider=FailingProvider(),
    ).run(spec_factory(run_id="failed-provider-cost"))
    assert result["status"] == "failed"
    assert result["failed_stage"] == "S13"
    cost_log = json.loads(
        (tmp_path / "failed-provider-cost" / "audit" / "cost_log.json").read_text(encoding="utf-8")
    )
    entry = next(item for item in cost_log["entries"] if item["stage"] == "S13")
    assert entry["operation"] == "paraphrase"
    assert entry["cost_basis"] == "provider_usage"
    assert entry["tokens"] == 20
    assert entry["cost_usd"] == pytest.approx(0.002)


def test_cli_mistral_config_fails_fast(tmp_path, capsys, monkeypatch):
    from omniresearch.cli import main

    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    with pytest.raises(SystemExit) as exc_info:
        main(
            [
                "--mode",
                "report",
                "--run-id",
                "missing-config",
                "--output",
                str(tmp_path),
                "--paraphrase-provider",
                "mistral",
            ]
        )
    assert exc_info.value.code == 2
    assert "MISTRAL_API_KEY" in capsys.readouterr().err


def test_cli_invalid_price_fails_fast(tmp_path, capsys, monkeypatch):
    from omniresearch.cli import main

    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    monkeypatch.setenv("OMNIRESEARCH_MISTRAL_PROMPT_PRICE_USD_PER_MILLION", "not-a-number")
    with pytest.raises(SystemExit) as exc_info:
        main(
            [
                "--mode",
                "report",
                "--run-id",
                "invalid-price",
                "--output",
                str(tmp_path),
                "--paraphrase-provider",
                "mistral",
            ]
        )
    assert exc_info.value.code == 2
    assert "price is invalid" in capsys.readouterr().err
