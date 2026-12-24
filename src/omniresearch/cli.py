"""Command-line demo for the OmniResearch MVP."""

import argparse
import json
from pathlib import Path

from .pipeline import ResearchPipeline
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run an OmniResearch MVP demo")
    parser.add_argument("--mode", choices=["report", "paper", "journal"], default="report")
    parser.add_argument("--topic", default="Evidence-based research workflows")
    parser.add_argument("--run-id", default="demo-report")
    parser.add_argument("--output", default="runs/demo")
    parser.add_argument("--formats", default=None, help="Comma-separated export formats")
    args = parser.parse_args(argv)
    spec = demo_spec(args.run_id, args.mode, args.topic)
    verified_source = {
        "title": "Example verified source",
        "doi": "10.0000/example",
        "verified": True,
        "url": "https://example.org/source",
    }
    context = {
        "sources": [verified_source],
        "citations": [verified_source],
        "numeric_claims": [{"value": 3, "provenance": "analysis/metrics.json"}],
        "claims": [{"text": "Example claim", "evidence_artifact": "analysis/metrics.json"}],
        "data": [1, 2, 3],
        "result_fitness": True,
    }
    if args.formats:
        context["export_formats"] = [item.strip() for item in args.formats.split(",") if item.strip()]
    result = ResearchPipeline(ArtifactStore(Path(args.output)), context).run(spec)
    print(json.dumps({
        "run_id": result["run_id"],
        "status": result["status"],
        "failed_stage": result["failed_stage"],
        "output": str(Path(args.output).resolve()),
    }, indent=2))
    return 0 if result["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
