"""Command-line demo and live report runner for OmniResearch."""

import argparse
import json
from pathlib import Path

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
    args = parser.parse_args(argv)
    if args.live and args.mode != "report":
        parser.error("--live currently supports report mode only")
    spec = demo_spec(args.run_id, args.mode, args.topic)
    formats = _formats(args.formats)
    try:
        if args.live:
            result = LiveResearchRunner(
                max_sources=args.max_sources,
                candidate_limit=args.candidate_limit,
            ).run(
                spec,
                Path(args.output),
                export_formats=formats or ["md", "pdf"],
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
            context = {
                "sources": [verified_source],
                "citations": [verified_source],
                "numeric_claims": [{"value": 3, "provenance": "analysis/metrics.json"}],
                "claims": [{"text": "Example claim", "evidence_artifact": "analysis/metrics.json"}],
                "data": [1, 2, 3],
                "result_fitness": True,
            }
            if formats is not None:
                context["export_formats"] = formats
            result = ResearchPipeline(ArtifactStore(Path(args.output)), context).run(spec)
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
