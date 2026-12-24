"""Command-line demo and live report runner for OmniResearch."""

import argparse
import json
import math
from pathlib import Path

from .export import export_pdf_base64
from .pipeline import ResearchPipeline
from .research import LiveResearchRunner
from .spec import BudgetSpec, ResearchSpec, SectionSpec
from .store import ArtifactStore


def demo_spec(run_id: str, mode: str, topic: str) -> ResearchSpec:
    return ResearchSpec(
        run_id=run_id,
        mode=mode,
        topic=topic,
        language="en",
        venue="none",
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
    args = parser.parse_args(argv)
    if args.live and args.mode == "paper" and not args.data:
        parser.error("--live paper requires --data")
    spec = demo_spec(args.run_id, args.mode, args.topic)
    formats = _formats(args.formats)
    try:
        data = _numbers(args.data)
        if args.live:
            result = LiveResearchRunner(
                max_sources=args.max_sources,
                candidate_limit=args.candidate_limit,
                data=data,
            ).run(
                spec,
                Path(args.output),
                export_formats=formats or (["md", "tex", "pdf"] if args.mode == "paper" else ["md", "pdf"]),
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
            if formats is not None:
                context["export_formats"] = formats
            result = ResearchPipeline(
                ArtifactStore(Path(args.output)),
                context,
                pdf_compiler=_demo_pdf_compiler,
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
