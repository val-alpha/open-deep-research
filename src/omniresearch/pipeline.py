"""Canonical S0-S15 research pipeline for the OmniResearch MVP."""

import json
from pathlib import Path
from typing import Any, Callable

from .budget import BudgetTracker
from .export import export_docx, export_pdf, export_pptx, wrap_tex
from .spec import ResearchSpec
from .store import ArtifactStore
from .tools import (
    SourceRecord,
    deduplicate_sources,
    make_figure,
    make_table,
    run_analysis,
    verify_citation,
)
from .writing import naturalize_text


STAGES = [
    ("S0", "routing"),
    ("S1", "scoping"),
    ("S2", "planning"),
    ("S3", "literature_collect"),
    ("S4", "screening"),
    ("S5", "knowledge_extract"),
    ("S6", "synthesis"),
    ("S7", "data_analysis"),
    ("S8", "figures_tables"),
    ("S9", "section_writing"),
    ("S10", "assemble"),
    ("S11", "integrity_gates"),
    ("S12", "review_loop"),
    ("S13", "style_paraphrase"),
    ("S14", "export"),
    ("S15", "archive"),
]


class GateFailed(RuntimeError):
    """Raised when one or more integrity gates fail."""


class ResearchPipeline:
    def __init__(
        self,
        store: ArtifactStore,
        context: dict[str, Any] | None = None,
        max_review_rounds: int = 3,
        citation_verifier: Callable[[Any], dict[str, Any]] | None = None,
    ) -> None:
        self.store = store
        self.context = context or {}
        self.max_review_rounds = max_review_rounds
        self.citation_verifier = citation_verifier or verify_citation
        self.review_rounds = 0
        self.spec: ResearchSpec | None = None
        self.budget: BudgetTracker | None = None
        self.manuscript = ""

    def run(self, spec: ResearchSpec) -> dict[str, Any]:
        self.spec = spec
        self.store.init_run(spec.run_id)
        self.budget = BudgetTracker(spec.budget.usd_max, spec.budget.tokens_max)
        index = 0
        while index < len(STAGES):
            stage_id, _ = STAGES[index]
            if self._should_skip(stage_id):
                self.store.mark_stage(spec.run_id, stage_id, "skipped")
                index += 1
                continue
            try:
                self.budget.record(0.001, 10)
                self._execute(stage_id)
                self.store.mark_stage(spec.run_id, stage_id, "done")
            except GateFailed as exc:
                if stage_id == "S11" and self.review_rounds < self.max_review_rounds:
                    self.review_rounds += 1
                    self.context["review_comments"] = str(exc)
                    self.store.mark_stage(spec.run_id, stage_id, "failed", str(exc))
                    index = self._stage_index("S9")
                    continue
                self.store.mark_stage(spec.run_id, stage_id, "failed", str(exc))
                return self._result("failed", stage_id, str(exc))
            except Exception as exc:  # pragma: no cover - defensive boundary
                self.store.mark_stage(spec.run_id, stage_id, "failed", str(exc))
                return self._result("failed", stage_id, str(exc))
            index += 1
        return self._result("done", None, None)

    def _stage_index(self, stage_id: str) -> int:
        return next(index for index, stage in enumerate(STAGES) if stage[0] == stage_id)

    def _should_skip(self, stage_id: str) -> bool:
        if stage_id in {"S7", "S8"} and self.spec and self.spec.mode == "report":
            return not bool(self.context.get("data"))
        return False

    def _result(self, status: str, failed_stage: str | None, error: str | None) -> dict[str, Any]:
        assert self.spec is not None and self.budget is not None
        return {
            "run_id": self.spec.run_id,
            "status": status,
            "failed_stage": failed_stage,
            "error": error,
            "review_rounds": self.review_rounds,
            "manifest": self.store.read_manifest(self.spec.run_id),
            "budget": self.budget.snapshot(),
        }

    def _write(self, relative_path: str, content: str | bytes, stage: str, kind: str = "text") -> None:
        assert self.spec is not None
        self.store.write_artifact(self.spec.run_id, relative_path, content, stage, kind)

    def _execute(self, stage_id: str) -> None:
        handlers = {
            "S0": self._routing,
            "S1": self._scoping,
            "S2": self._planning,
            "S3": self._retrieval,
            "S4": self._screening,
            "S5": self._knowledge_extract,
            "S6": self._synthesis,
            "S7": self._analysis,
            "S8": self._figures_tables,
            "S9": self._section_writing,
            "S10": self._assemble,
            "S11": self._integrity_gates,
            "S12": self._review_loop,
            "S13": self._style_paraphrase,
            "S14": self._export,
            "S15": self._archive,
        }
        handlers[stage_id]()

    def _routing(self) -> None:
        assert self.spec is not None
        self.context["mode"] = self.spec.mode

    def _scoping(self) -> None:
        assert self.spec is not None
        self._write("spec/problem_tree.md", f"# Research scope\n\n{self.spec.topic}\n", "S1")

    def _planning(self) -> None:
        assert self.spec is not None
        self._write("spec/research_spec.json", self.spec.model_dump_json(indent=2), "S2", "json")

    def _retrieval(self) -> None:
        sources = deduplicate_sources(self.context.get("sources", []))
        self.context["sources"] = sources
        payload = [source.__dict__ for source in sources]
        self._write("literature/sources.json", json.dumps(payload, indent=2, default=str), "S3", "json")
        if self.context.get("retrieval_errors"):
            self._write(
                "literature/retrieval_errors.json",
                json.dumps(self.context["retrieval_errors"], indent=2, default=str),
                "S3",
                "json",
            )

    def _screening(self) -> None:
        sources = self.context.get("sources", [])
        screening = self.context.get("screening")
        if screening is None:
            screened = [{"title": source.title, "relevant": True} for source in sources]
            identification = len(sources)
            screening_count = len(sources)
            included = len(sources)
        else:
            screened = screening
            identification = self.context.get("identified_count", len(screened))
            screening_count = len(screened)
            included = sum(1 for item in screened if item.get("included", item.get("relevant", False)))
        self._write("literature/screening.json", json.dumps(screened, indent=2), "S4", "json")
        if self.spec and self.spec.mode == "journal":
            prisma_flow = {
                "identification": identification,
                "screening": screening_count,
                "included": included,
            }
            self._write("literature/prisma_flow.json", json.dumps(prisma_flow, indent=2), "S4", "json")
            checklist = "# PRISMA checklist\n\n- [x] Identification recorded\n- [x] Screening recorded\n- [x] Inclusion criteria recorded\n"
            self._write("literature/prisma_checklist.md", checklist, "S4")

    def _knowledge_extract(self) -> None:
        cards = [
            {"id": f"KC-{index}", "title": source.title, "source": source.dedup_key()}
            for index, source in enumerate(self.context.get("sources", []), 1)
        ]
        self._write("analysis/knowledge_cards.json", json.dumps(cards, indent=2), "S5", "json")

    def _synthesis(self) -> None:
        assert self.spec is not None
        content = self.context.get("synthesis") or f"# Synthesis\n\nTopic: {self.spec.topic}\n\n- Identify evidence gaps.\n- Form testable hypotheses.\n"
        self._write("analysis/synthesis.md", content, "S6")

    def _analysis(self) -> None:
        data = self.context.get("data", [])
        metrics = run_analysis(data) if data else {"count": 0}
        self.context["metrics"] = metrics
        self._write("analysis/metrics.json", json.dumps(metrics, indent=2), "S7", "json")

    def _figures_tables(self) -> None:
        data = self.context.get("data", [])
        rows = [{"index": index, "value": value} for index, value in enumerate(data, 1)]
        self._write("figures/table.md", make_table(rows), "S8")
        if data:
            run_dir = self.store.root / self.spec.run_id
            figure = make_figure(data, run_dir / "figures/figure.svg")
            self.store.register_artifact(self.spec.run_id, "figures/figure.svg", "S8", "svg")
            self.context["figure"] = figure
        else:
            self._write("figures/figure.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360"></svg>', "S8", "svg")

    def _section_writing(self) -> None:
        assert self.spec is not None
        drafts = self.context.get("section_drafts", {})
        for section in self.spec.sections:
            content = drafts.get(section.id, f"# {section.title}\n\n{self.spec.topic}\n")
            self._write(f"sections/{section.id}.md", content, "S9")

    def _assemble(self) -> None:
        assert self.spec is not None
        drafts = self.context.get("section_drafts", {})
        parts = []
        for section in self.spec.sections:
            parts.append(drafts.get(section.id, f"# {section.title}\n\n{self.spec.topic}\n"))
        if self.context.get("references_block"):
            parts.append(self.context["references_block"])
        self.manuscript = "\n\n".join(parts)
        self._write("manuscript/paper.md", self.manuscript, "S10")
        self._write("manuscript/paper.tex", wrap_tex(self.manuscript), "S10", "tex")

    def _integrity_gates(self) -> None:
        citations = self.context.get("citations", self.context.get("sources", []))
        citation_results = [self.citation_verifier(citation) for citation in citations]
        citation_failures = [result for result in citation_results if result["status"] != "verified"]
        numeric_failures = [
            claim for claim in self.context.get("numeric_claims", []) if not claim.get("provenance")
        ]
        claim_failures = [
            claim for claim in self.context.get("claims", []) if not claim.get("evidence_artifact")
        ]
        result_fitness = bool(self.context.get("result_fitness", True))
        gates = {
            "citation": {"passed": not citation_failures, "failures": citation_failures},
            "numeric": {"passed": not numeric_failures, "failures": numeric_failures},
            "claim_evidence": {"passed": not claim_failures, "failures": claim_failures},
            "result_fitness": {"passed": result_fitness, "failures": [] if result_fitness else ["result_mismatch"]},
        }
        self._write("audit/gates.json", json.dumps(gates, indent=2, default=str), "S11", "json")
        failures = []
        if citation_failures:
            failures.append("unverified citation")
        if numeric_failures:
            failures.append("number without provenance")
        if claim_failures:
            failures.append("claim without evidence")
        if not result_fitness:
            failures.append("result does not fit requested mode")
        if failures:
            raise GateFailed("; ".join(failures))

    def _review_loop(self) -> None:
        comments = self.context.get("review_comments", "No major comments")
        self._write("review/review_report.md", f"# Review report\n\n{comments}\n", "S12")

    def _style_paraphrase(self) -> None:
        self.manuscript = naturalize_text(self.manuscript)
        self.context["final_markdown"] = self.manuscript
        self._write("manuscript/paper.natural.md", self.manuscript, "S13")

    def _export(self) -> None:
        assert self.spec is not None and self.budget is not None
        final_markdown = self.context.get("final_markdown", self.manuscript)
        formats = self.context.get("export_formats")
        if formats is None:
            formats = ["md", "tex"] if self.spec.mode == "report" else ["md", "tex", "pdf", "docx", "pptx"]
        run_dir = self.store.root / self.spec.run_id
        export_dir = run_dir / "export"
        export_dir.mkdir(parents=True, exist_ok=True)
        for output_format in formats:
            if output_format == "md":
                self._write("export/paper.md", final_markdown, "S14")
            elif output_format == "tex":
                self._write("export/paper.tex", wrap_tex(final_markdown), "S14", "tex")
            elif output_format == "docx":
                target = export_dir / "paper.docx"
                export_docx(final_markdown, target)
                self.store.register_artifact(self.spec.run_id, "export/paper.docx", "S14", "docx")
            elif output_format == "pptx":
                target = export_dir / "slides.pptx"
                export_pptx([self.spec.topic, "Research summary", "Evidence and audit"], target)
                self.store.register_artifact(self.spec.run_id, "export/slides.pptx", "S14", "pptx")
            elif output_format == "pdf":
                target = export_dir / "paper.pdf"
                export_pdf(final_markdown, target)
                self.store.register_artifact(self.spec.run_id, "export/paper.pdf", "S14", "pdf")
            else:
                raise ValueError(f"unsupported export format: {output_format}")

    def _archive(self) -> None:
        assert self.spec is not None and self.budget is not None
        self._write("audit/cost_log.json", json.dumps(self.budget.snapshot(), indent=2), "S15", "json")
        summary = {"run_id": self.spec.run_id, "mode": self.spec.mode, "topic": self.spec.topic, "status": "done"}
        self._write("audit/run_summary.json", json.dumps(summary, indent=2), "S15", "json")
