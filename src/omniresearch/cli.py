"""Command-line demo and live report runner for OmniResearch."""

import argparse
import json
import math
from pathlib import Path

from .dataset import load_dataset
from .export import export_pdf_base64
from .paraphrase import DeterministicParaphraseProvider, MistralParaphraseProvider, ParaphraseError
from .pipeline import ResearchPipeline
from .research import LiveResearchRunner
from .spec import BudgetSpec, ResearchSpec, SectionSpec
from .store import ArtifactStore


def demo_spec(
    run_id: str,
    mode: str,
    topic: str,
    quality_threshold: float = 0.6,
    language: str = "en",
    source_language: str = "auto",
) -> ResearchSpec:
    return ResearchSpec(
        run_id=run_id,
        mode=mode,
        topic=topic,
        source_language=source_language,
        language=language,
        venue="none",
        quality_threshold=quality_threshold,
        sections=[
            SectionSpec(id="intro", title="Introduction", word_target=300),
            SectionSpec(id="method", title="Method", word_target=500, depends_on=["intro"]),
        ],
        budget=BudgetSpec(),
    )


def _formats(value: str | None) -> list[str] | None:
    if value is None:
        return None
    formats = [item.strip() for item in value.split(",") if item.strip()]
    return formats or None


def _numbers(value: str | None) -> list[float] | None:
    if value is None:
        return None
    try:
        values = [float(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise ValueError("data must be comma-separated numbers") from exc
    if not all(math.isfinite(item) for item in values):
        raise ValueError("data must contain only finite numbers")
    return values


def _demo_pdf_compiler(source: str, **kwargs) -> dict:
    markdown = kwargs.get("markdown", source)
    return {"status": "success", "pdf_base64": export_pdf_base64(markdown)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run an OmniResearch report or MVP demo")
    parser.add_argument("--mode", choices=["report", "paper", "journal"], default="report")
    parser.add_argument("--topic", default="Evidence-based research workflows")
    parser.add_argument("--run-id", default="demo-report")
    parser.add_argument("--output", default="runs/demo")
    parser.add_argument("--formats", default=None, help="Comma-separated export formats")
    parser.add_argument("--live", action="store_true", help="Use live metadata adapters for a report")
    parser.add_argument("--max-sources", type=int, default=2)
    parser.add_argument("--candidate-limit", type=int, default=10, help="Records requested per adapter before screening")
    parser.add_argument("--data", default=None, help="Comma-separated numeric values for paper mode")
    parser.add_argument("--data-file", default=None, help="Path to a CSV or JSON dataset file")
    parser.add_argument("--quality-threshold", type=float, default=0.6, help="Journal quality gate threshold")
    parser.add_argument("--relevance-threshold", type=float, default=0.5, help="Live relevance screening threshold")
    parser.add_argument("--language", choices=["en", "id"], default="en")
    parser.add_argument("--source-language", choices=["auto", "en", "id"], default="auto")
    parser.add_argument("--paraphrase-provider", choices=["deterministic", "mistral"], default="deterministic")
    parser.add_argument("--mistral-model", default=None)
    args = parser.parse_args(argv)
    if args.data and args.data_file:
        parser.error("use either --data or --data-file, not both")
    if args.live and args.mode == "paper" and not (args.data or args.data_file):
        parser.error("--live paper requires --data or --data-file")
    if not 0 <= args.quality_threshold <= 1:
        parser.error("--quality-threshold must be between 0 and 1")
    if not 0 < args.relevance_threshold < 2:
        parser.error("--relevance-threshold must be greater than 0 and less than 2")
    spec = demo_spec(
        args.run_id,
        args.mode,
        args.topic,
        args.quality_threshold,
        language=args.language,
        source_language=args.source_language,
    )
    if args.paraphrase_provider == "mistral":
        try:
            paraphrase_provider = MistralParaphraseProvider(model=args.mistral_model)
            paraphrase_provider.validate_config()
        except ParaphraseError as exc:
            parser.error(str(exc))
    else:
        paraphrase_provider = DeterministicParaphraseProvider()
    formats = _formats(args.formats)
    try:
        dataset = load_dataset(args.data_file) if args.data_file else None
        data = dataset["numeric_values"] if dataset is not None else _numbers(args.data)
        if args.live:
            if formats is None:
                if args.mode == "paper":
                    formats = ["md", "tex", "pdf"]
                elif args.mode == "journal":
                    formats = ["md", "tex", "pdf", "docx", "pptx"]
                else:
                    formats = ["md", "pdf"]
            result = LiveResearchRunner(
                max_sources=args.max_sources,
                candidate_limit=args.candidate_limit,
                relevance_threshold=args.relevance_threshold,
                data=data,
                paraphrase_provider=paraphrase_provider,
            ).run(
                spec,
                Path(args.output),
                export_formats=formats,
            )
        else:
            verified_source = {
                "title": "Example verified source",
                "doi": "10.0000/example",
                "verified": True,
                "url": "https://example.org/source",
                "verification": {
                    "status": "verified",
                    "api_endpoint": "https://example.org/verify",
                    "retrieved_at": "2026-01-01T00:00:00Z",
                    "method": "demo_fixture",
                },
            }
            demo_data = data if data is not None else [1, 2, 3]
            context = {
                "sources": [verified_source],
                "citations": [verified_source],
                "numeric_claims": [{"value": demo_data[-1] if demo_data else 0, "provenance": "analysis/metrics.json"}],
                "claims": [{"text": "Example claim", "evidence_artifact": "analysis/metrics.json"}],
                "data": demo_data,
                "result_fitness": True,
            }
            if dataset is not None:
                context["dataset"] = dataset
            if formats is not None:
                context["export_formats"] = formats
            result = ResearchPipeline(
                ArtifactStore(Path(args.output)),
                context,
                pdf_compiler=_demo_pdf_compiler,
                paraphrase_provider=paraphrase_provider,
            ).run(spec)
    except Exception as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, indent=2))
        return 1
    print(
        json.dumps(
            {
                "run_id": result["run_id"],
                "status": result["status"],
                "failed_stage": result["failed_stage"],
                "output": str(Path(args.output).resolve()),
            },
            indent=2,
        )
    )
    return 0 if result["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
