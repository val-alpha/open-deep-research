"""Canonical S0-S15 research pipeline for the OmniResearch MVP."""

import base64
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Callable

from .analysis import analyze_dataset
from .budget import BudgetExceeded, BudgetTracker
from .figures import make_dataset_figures
from .compiler import compile_tex_document
from .dataset import snapshot_payload
from .eval import evaluate_fulltext_eligibility
from .export import export_docx, export_journal_docx, export_pdf, export_pptx, wrap_tex
from .paraphrase import DeterministicParaphraseProvider, ParaphraseError, ParaphraseProvider, validate_paraphrase
from .journal import (
    build_prisma_checklist,
    build_prisma_flow,
    build_reporting_checklist,
    make_prisma_flow_figure,
    reporting_checklist_markdown,
    journal_slide_content,
    normalize_screening_decisions,
    prisma_checklist_markdown,
    score_journal_quality,
)
from .references import source_keys, sources_to_bib
from .spec import ResearchSpec
from .templates import render_conference_tex, render_journal_tex
from .store import ArtifactStore
from .tools import (
    SourceRecord,
    deduplicate_sources,
    make_figure,
    make_table,
    run_analysis,
    verify_citation,
)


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
        pdf_compiler: Callable[..., dict[str, Any]] | None = None,
        paraphrase_provider: ParaphraseProvider | None = None,
    ) -> None:
        self.store = store
        self.context = context or {}
        self.max_review_rounds = max_review_rounds
        self.citation_verifier = citation_verifier or verify_citation
        self.pdf_compiler = pdf_compiler or compile_tex_document
        self.paraphrase_provider = paraphrase_provider or DeterministicParaphraseProvider()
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
                if stage_id != "S13":
                    self.budget.record(
                        0.001,
                        10,
                        stage=stage_id,
                        operation="pipeline_stage",
                        cost_basis="demo_fixed_charge",
                    )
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
            return not bool(self.context.get("data") or self.context.get("dataset"))
        return False

    def _result(self, status: str, failed_stage: str | None, error: str | None) -> dict[str, Any]:
        assert self.spec is not None and self.budget is not None
        try:
            self._write_cost_log(failed_stage or "S15")
        except Exception as exc:
            log_error = f"cost log write failed: {exc}"
            status = "failed"
            failed_stage = failed_stage or "S15"
            error = f"{error}; {log_error}" if error else log_error
        try:
            manifest = self.store.read_manifest(self.spec.run_id)
        except Exception as exc:
            status = "failed"
            failed_stage = failed_stage or "S15"
            manifest_error = f"manifest read failed: {exc}"
            error = f"{error}; {manifest_error}" if error else manifest_error
            manifest = {}
        return {
            "run_id": self.spec.run_id,
            "status": status,
            "failed_stage": failed_stage,
            "error": error,
            "review_rounds": self.review_rounds,
            "manifest": manifest,
            "budget": self.budget.snapshot(),
        }

    def _write_cost_log(self, stage: str) -> None:
        assert self.spec is not None and self.budget is not None
        self._write("audit/cost_log.json", json.dumps(self.budget.snapshot(), indent=2), stage, "json")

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
        if self.context.get("scope"):
            self._write("spec/scope.json", json.dumps(self.context["scope"], indent=2), "S1", "json")

    def _planning(self) -> None:
        assert self.spec is not None
        self._write("spec/research_spec.json", self.spec.model_dump_json(indent=2), "S2", "json")

    def _retrieval(self) -> None:
        raw_sources = list(self.context.get("sources", []))
        if not self.context.get("fulltext_records"):
            extracted_ft = []
            for item in raw_sources:
                if isinstance(item, dict):
                    ft = (item.get("fulltext") or (item.get("metadata") or {}).get("fulltext") or "").strip()
                    if ft:
                        extracted_ft.append({
                            "id": item.get("doi") or item.get("arxiv_id") or item.get("url") or item.get("title") or "record",
                            "title": item.get("title", ""),
                            "doi": item.get("doi", ""),
                            "fulltext": ft,
                        })
            if extracted_ft:
                self.context["fulltext_records"] = extracted_ft
        sources = deduplicate_sources(raw_sources)
        self.context["sources"] = sources
        payload = [source.__dict__ for source in sources]
        self._write("literature/sources.json", json.dumps(payload, indent=2, default=str), "S3", "json")
        if self.context.get("iteration_history"):
            self._write(
                "literature/iterations.json",
                json.dumps(self.context["iteration_history"], indent=2, default=str),
                "S3",
                "json",
            )
        if self.context.get("retrieval_errors"):
            self._write(
                "literature/retrieval_errors.json",
                json.dumps(self.context["retrieval_errors"], indent=2, default=str),
                "S3",
                "json",
            )

    def _screening(self) -> None:
        assert self.spec is not None
        sources = self.context.get("sources", [])
        screened = normalize_screening_decisions(sources, self.context.get("screening"))
        self.context["screening"] = screened
        identification = self.context.get("identified_count", len(screened))
        self._write("literature/screening.json", json.dumps(screened, indent=2), "S4", "json")
        if self.spec.mode == "journal":
            ft_records = list(self.context.get("fulltext_records") or [])
            if not ft_records:
                ft_records = [
                    {
                        "id": s.dedup_key(),
                        "title": s.title,
                        "doi": s.doi,
                        "fulltext": (getattr(s, "fulltext", None) or (getattr(s, "metadata", None) or {}).get("fulltext") or ""),
                    }
                    for s in sources
                    if (getattr(s, "fulltext", None) or (getattr(s, "metadata", None) or {}).get("fulltext") or "").strip()
                ]
            fulltext_eval = (
                evaluate_fulltext_eligibility(ft_records, min_words=50) if ft_records else None
            )
            if fulltext_eval is not None:
                self.context["fulltext_eligibility"] = fulltext_eval
                self._write(
                    "literature/fulltext_eligibility.json",
                    json.dumps(fulltext_eval, indent=2),
                    "S4",
                    "json",
                )
            prisma_flow = build_prisma_flow(
                screened,
                identification,
                deduplication_complete=self.context.get("deduplication_complete", True),
                fulltext_evaluation=fulltext_eval,
            )
            self.context["prisma_flow"] = prisma_flow
            self._write("literature/prisma_flow.json", json.dumps(prisma_flow, indent=2), "S4", "json")
            guideline = getattr(self.spec, "reporting_guideline", "auto")
            if guideline in {"auto", "prisma"}:
                checklist = build_prisma_checklist(prisma_flow)
                self.context["prisma_checklist"] = checklist
                self._write("literature/prisma_checklist.json", json.dumps(checklist, indent=2), "S4", "json")
                self._write("literature/prisma_checklist.md", prisma_checklist_markdown(checklist), "S4")
            elif guideline in {"strobe", "consort"}:
                extra_checklist = build_reporting_checklist(guideline, prisma_flow)
                self._write(f"literature/{guideline}_checklist.json", json.dumps(extra_checklist, indent=2), "S4", "json")
                self._write(f"literature/{guideline}_checklist.md", reporting_checklist_markdown(extra_checklist), "S4")
            run_dir = self.store.root / self.spec.run_id
            prisma_fig = make_prisma_flow_figure(prisma_flow, run_dir / "figures")
            self.context["prisma_figure"] = prisma_fig
            self._write("figures/prisma_flow.json", json.dumps(prisma_fig, indent=2), "S4", "json")
            self.store.register_artifact(self.spec.run_id, prisma_fig["path"], "S4", "svg")
            if prisma_fig.get("pdf") and (run_dir / prisma_fig["pdf"]).is_file():
                self.store.register_artifact(self.spec.run_id, prisma_fig["pdf"], "S4", "pdf")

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
        metrics = analyze_dataset(self.context["dataset"]) if self.context.get("dataset") is not None else (run_analysis(data) if data else {"count": 0})
        self.context["metrics"] = metrics
        self._write("analysis/metrics.json", json.dumps(metrics, indent=2), "S7", "json")

    def _figures_tables(self) -> None:
        assert self.spec is not None
        data = self.context.get("data", [])
        dataset = self.context.get("dataset")
        rows = dataset["rows"] if dataset is not None else [{"index": index, "value": value} for index, value in enumerate(data, 1)]
        self.context["table_rows"] = rows
        self._write("data/values.json", json.dumps({"values": data}, indent=2), "S8", "json")
        if dataset is not None:
            self._write("data/dataset_snapshot.json", json.dumps(snapshot_payload(dataset), indent=2), "S8", "json")
            raw_bytes = dataset.get("raw_bytes")
            if raw_bytes:
                ext = dataset.get("format", "csv")
                self._write(f"data/input.{ext}", raw_bytes, "S8", ext)
        self._write("figures/table.md", make_table(rows), "S8")
        self._write("figures/table.tex", make_table(rows, "booktabs"), "S8", "tex")
        self._write("figures/table.csv", make_table(rows, "csv"), "S8", "csv")
        table = {
            "path": "figures/table.tex",
            "data_artifact": "data/values.json",
            "caption": f"Data table for {self.spec.topic}",
        }
        self._write("figures/table.json", json.dumps(table, indent=2), "S8", "json")
        self.context["table"] = table
        if dataset is not None:
            metrics = self.context.get("metrics", {})
            tables_index: list[dict[str, str]] = [table]
            for name, rows_key, caption in (
                ("table_summary", "summary_rows", f"Descriptive statistics for {self.spec.topic}"),
                ("table_correlations", "correlation_rows", f"Numeric correlations for {self.spec.topic}"),
                ("table_groups", "group_rows", f"Group summaries for {self.spec.topic}"),
            ):
                table_rows = metrics.get(rows_key) or []
                if not table_rows:
                    continue
                self._write(f"figures/{name}.md", make_table(table_rows), "S8")
                self._write(f"figures/{name}.tex", make_table(table_rows, "booktabs"), "S8", "tex")
                self._write(f"figures/{name}.csv", make_table(table_rows, "csv"), "S8", "csv")
                meta = {
                    "id": name,
                    "path": f"figures/{name}.tex",
                    "data_artifact": "analysis/metrics.json",
                    "caption": caption,
                }
                self._write(f"figures/{name}.json", json.dumps(meta, indent=2), "S8", "json")
                tables_index.append(meta)
            self._write("figures/tables_index.json", json.dumps(tables_index, indent=2), "S8", "json")
            self.context["tables"] = tables_index
            run_dir = self.store.root / self.spec.run_id
            multi_figs = make_dataset_figures(
                dataset,
                metrics,
                run_dir / "figures",
                topic=self.spec.topic,
            )
            self.context["figures"] = multi_figs
            if multi_figs:
                self.store.register_artifact(self.spec.run_id, "figures/figures_index.json", "S8", "json")
                self.store.register_artifact(self.spec.run_id, "figures/reproduce_figures.py", "S8", "py")
                for item in multi_figs:
                    self.store.register_artifact(self.spec.run_id, f"figures/{item['id']}.json", "S8", "json")
                    for key, kind in (("path", "svg"), ("pdf", "pdf"), ("png", "png")):
                        rel = item.get(key)
                        if rel and (run_dir / rel).is_file():
                            self.store.register_artifact(self.spec.run_id, rel, "S8", kind)
        if data:
            run_dir = self.store.root / self.spec.run_id
            make_figure(
                data,
                run_dir / "figures/figure.svg",
                require_full=self.spec.mode == "paper",
            )
            figure = {
                "run_id": self.spec.run_id,
                "path": "figures/figure.svg",
                "script_path": "figures/reproduce_figure.py",
                "data_artifact": "data/values.json",
                "caption": f"Figure for {self.spec.topic}",
            }
            for key, relative in (("pdf", "figures/figure.pdf"), ("png", "figures/figure.png")):
                if (run_dir / relative).is_file():
                    figure[key] = relative
            self._write("figures/figure.json", json.dumps(figure, indent=2), "S8", "json")
            for relative, kind in [
                ("figures/figure.svg", "svg"),
                ("figures/figure.pdf", "pdf"),
                ("figures/figure.png", "png"),
                ("figures/reproduce_figure.py", "py"),
            ]:
                if (run_dir / relative).is_file():
                    self.store.register_artifact(self.spec.run_id, relative, "S8", kind)
            self.context["figure"] = figure
        else:
            self._write("figures/figure.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360"></svg>', "S8", "svg")
            self.context["figure"] = None

    @staticmethod
    def _strip_review_notes(content: str) -> str:
        return "".join(
            line
            for line in content.splitlines(keepends=True)
            if not line.lstrip().startswith("> Review note:")
        )

    def _review_section_ids(self, comments: str) -> list[str]:
        assert self.spec is not None
        lowered = comments.lower()
        preferred = "method" if any(word in lowered for word in ("number", "numeric", "result")) else "intro"
        section_ids = {section.id for section in self.spec.sections}
        if preferred in section_ids:
            return [preferred]
        return [self.spec.sections[0].id]

    def _section_writing(self) -> None:
        assert self.spec is not None
        drafts = self.context.get("section_drafts", {})
        comments = self.context.get("review_comments", "")
        for section_id in drafts:
            drafts[section_id] = self._strip_review_notes(drafts[section_id])
        if comments:
            reviews = self.context.setdefault("reviews", [])
            for section_id in self._review_section_ids(comments):
                section = next(item for item in self.spec.sections if item.id == section_id)
                content = drafts.get(section.id, f"# {section.title}\n\n{self.spec.topic}\n")
                if comments not in content:
                    drafts[section.id] = content + f"\n\n> Review note: {comments}\n"
                if not any(
                    item.get("section") == section_id and item.get("comment") == comments
                    for item in reviews
                ):
                    reviews.append({
                        "run_id": self.spec.run_id,
                        "reviewer": "deterministic-reviewer",
                        "severity": "major",
                        "section": section_id,
                        "comment": comments,
                        "resolved": False,
                    })
            self.context["section_drafts"] = drafts
            self._write("review/reviews.json", json.dumps(reviews, indent=2), "S9", "json")
        writer_status = self.context.get("writer_status")
        if writer_status is not None:
            self._write("audit/writer_status.json", json.dumps(writer_status, indent=2), "S9", "json")
        for section in self.spec.sections:
            content = drafts.get(section.id, f"# {section.title}\n\n{self.spec.topic}\n")
            self._write(f"sections/{section.id}.md", content, "S9")

    def _extra_visual_context(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        extra_figures: list[dict[str, Any]] = []
        for item in self.context.get("figures") or []:
            fig_id = str(item.get("id") or "extra")
            entry = dict(item)
            entry["label"] = f"fig:{fig_id}"
            extra_figures.append(entry)
        metrics = self.context.get("metrics") or {}
        rows_map = {
            "table_summary": "summary_rows",
            "table_correlations": "correlation_rows",
            "table_groups": "group_rows",
        }
        extra_tables: list[dict[str, Any]] = []
        for item in self.context.get("tables") or []:
            tab_id = item.get("id")
            if not tab_id or tab_id not in rows_map:
                continue
            rows = metrics.get(rows_map[tab_id]) or []
            if not rows:
                continue
            entry = dict(item)
            entry["label"] = f"tab:{tab_id}"
            entry["rows"] = rows
            extra_tables.append(entry)
        return extra_figures, extra_tables

    def _source_cite_map(self) -> dict[str, str]:
        from .tools import coerce_source

        sources = self.context.get("sources", [])
        keys = source_keys(sources)
        mapping: dict[str, str] = {}
        for source, bib_key in zip(sources, keys):
            rec = coerce_source(source)
            dedup = (rec.dedup_key() or "").strip().lower()
            if dedup:
                mapping[dedup] = bib_key
            title = (rec.title or "").strip().lower()
            if title:
                mapping[title] = bib_key
            if rec.doi:
                mapping[f"doi:{rec.doi.strip().lower()}"] = bib_key
            if rec.arxiv_id:
                mapping[f"arxiv:{rec.arxiv_id.strip().lower()}"] = bib_key
        return mapping

    def _paper_tex(self, markdown: str) -> str:
        assert self.spec is not None
        decl = self.spec.declarations.model_dump()
        has_decl = any(str(v).strip() for v in decl.values())
        extra_figures, extra_tables = self._extra_visual_context()
        return render_conference_tex(
            markdown,
            title=self.spec.topic,
            venue=self.spec.venue,
            authors=[a.model_dump() for a in self.spec.authors],
            keywords=self.spec.keywords or None,
            declarations=decl if has_decl else None,
            figure=self.context.get("figure"),
            extra_figures=extra_figures,
            extra_tables=extra_tables,
            table=self.context.get("table"),
            table_rows=self.context.get("table_rows", []),
            references=bool(self.context.get("sources")),
            reference_keys=source_keys(self.context.get("sources", [])),
            cite_map=self._source_cite_map(),
            appendix=str(self.context.get("appendix") or ""),
            use_native_class=bool(self.context.get("use_native_class", False)),
        )

    def _journal_tex(self, markdown: str) -> str:
        assert self.spec is not None
        draft_abstract = (self.context.get("section_drafts") or {}).get("abstract", "")
        abstract = (
            self.context.get("abstract")
            or draft_abstract
            or (
                f"Metadata-based systematic review of {self.spec.topic}. "
                "Fulltext eligibility assessment was not performed."
            )
        )
        extra_figures, extra_tables = self._extra_visual_context()
        return render_journal_tex(
            markdown,
            title=self.spec.topic,
            venue=self.spec.venue,
            abstract=abstract,
            prisma_figure=self.context.get("prisma_figure"),
            keywords=self.spec.keywords or ["systematic review", "PRISMA", self.spec.topic],
            authors=[a.model_dump() for a in self.spec.authors],
            declarations=self.spec.declarations.model_dump(),
            figure=self.context.get("figure"),
            extra_figures=extra_figures,
            extra_tables=extra_tables,
            table=self.context.get("table"),
            table_rows=self.context.get("table_rows", []),
            references=bool(self.context.get("sources")),
            quality=self.context.get("journal_quality"),
            prisma=self.context.get("prisma_flow"),
            reference_keys=source_keys(self.context.get("sources", [])),
            cite_map=self._source_cite_map(),
            appendix=str(self.context.get("appendix") or ""),
            use_native_class=bool(self.context.get("use_native_class", False)),
        )

    def _assemble(self, stage: str = "S10") -> None:
        assert self.spec is not None
        drafts = self.context.get("section_drafts", {})
        parts = []
        for section in self.spec.sections:
            parts.append(drafts.get(section.id, f"# {section.title}\n\n{self.spec.topic}\n"))
        if self.context.get("references_block"):
            parts.append(self.context["references_block"])
        self.manuscript = "\n\n".join(parts)
        self._write("manuscript/paper.md", self.manuscript, stage)
        if self.spec.mode in {"paper", "journal"}:
            sources = self.context.get("sources", [])
            self._write("manuscript/references.bib", sources_to_bib(sources), stage)
            if self.spec.mode == "paper":
                self.context["final_tex"] = self._paper_tex(self.manuscript)
            else:
                self.context["final_tex"] = self._journal_tex(self.manuscript)
            self._write("manuscript/paper.tex", self.context["final_tex"], stage, "tex")
        else:
            self._write("manuscript/paper.tex", wrap_tex(self.manuscript), stage, "tex")

    def _integrity_gates(self) -> None:
        assert self.spec is not None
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
        if self.spec.mode == "paper":
            result_fitness = result_fitness and all([
                self.context.get("data"),
                self.context.get("figure"),
                self.context.get("table"),
                self.context.get("sources"),
            ])
        gates = {
            "citation": {"passed": not citation_failures, "failures": citation_failures},
            "numeric": {"passed": not numeric_failures, "failures": numeric_failures},
            "claim_evidence": {"passed": not claim_failures, "failures": claim_failures},
            "result_fitness": {"passed": result_fitness, "failures": [] if result_fitness else ["result_mismatch"]},
        }
        failures = []
        if citation_failures:
            failures.append("unverified citation")
        if numeric_failures:
            failures.append("number without provenance")
        if claim_failures:
            failures.append("claim without evidence")
        if not result_fitness:
            failures.append("result does not fit requested mode")
        if self.spec.mode == "journal":
            quality = score_journal_quality(
                citations,
                citation_results,
                self.context.get("screening", []),
                threshold=self.spec.quality_threshold,
            )
            self.context["journal_quality"] = quality
            flow = self.context.get("prisma_flow") or build_prisma_flow(
                self.context.get("screening", []),
                self.context.get("identified_count"),
                deduplication_complete=self.context.get("deduplication_complete", True),
            )
            self.context["prisma_flow"] = flow
            min_included = max(1, int((self.spec.required_sources or {}).get("min_papers", 1)))
            prisma_failures = list(flow.get("issues", []))
            if flow.get("included", 0) < min_included:
                prisma_failures.append("insufficient_included_records")
            quality_failures = list(quality.get("issues", []))
            gates["prisma"] = {"passed": not prisma_failures, "failures": prisma_failures}
            gates["quality"] = {"passed": quality["passed"], "failures": quality_failures}
            self._write("literature/quality.json", json.dumps(quality, indent=2), "S11", "json")
            checklist = build_prisma_checklist(flow, quality)
            self.context["prisma_checklist"] = checklist
            self._write("literature/prisma_checklist.json", json.dumps(checklist, indent=2), "S11", "json")
            self._write("literature/prisma_checklist.md", prisma_checklist_markdown(checklist), "S11")
            if prisma_failures:
                failures.append("PRISMA workflow incomplete")
            if not quality["passed"]:
                failures.append("journal quality gate failed")
        self._write("audit/gates.json", json.dumps(gates, indent=2, default=str), "S11", "json")
        if failures:
            raise GateFailed("; ".join(failures))
        self.context["review_comments"] = ""

    def _review_loop(self) -> None:
        assert self.spec is not None
        comments = self.context.get("review_comments", "")
        reviews = self.context.get("reviews", [])
        if not comments and reviews:
            for item in reviews:
                item["resolved"] = True
            drafts = self.context.get("section_drafts", {})
            for section_id in drafts:
                drafts[section_id] = self._strip_review_notes(drafts[section_id])
            self.context["section_drafts"] = drafts
            for section in self.spec.sections:
                content = drafts.get(section.id, f"# {section.title}\n\n{self.spec.topic}\n")
                self._write(f"sections/{section.id}.md", content, "S12")
            self._assemble(stage="S12")
        self._write("review/reviews.json", json.dumps(reviews, indent=2), "S12", "json")
        report = comments or "No major comments"
        self._write("review/review_report.md", f"# Review report\n\n{report}\n", "S12")

    def _style_paraphrase(self) -> None:
        assert self.spec is not None and self.budget is not None
        source_text = self.manuscript
        try:
            result = self.paraphrase_provider.paraphrase(
                source_text,
                source_language=self.spec.source_language,
                target_language=self.spec.language,
            )
        except ParaphraseError as exc:
            if exc.cost_usd is not None and exc.total_tokens is not None:
                try:
                    self.budget.record(
                        exc.cost_usd,
                        exc.total_tokens,
                        stage="S13",
                        operation="paraphrase",
                        cost_basis="provider_usage",
                        allow_exceeded=True,
                    )
                except BudgetExceeded:
                    pass
            raise
        if result.status == "normalized_only":
            self.budget.record(
                0.001,
                10,
                stage="S13",
                operation="pipeline_stage",
                cost_basis="demo_fixed_charge",
            )
        elif result.status == "paraphrased":
            if result.total_tokens <= 0 or result.cost_usd < 0:
                raise ParaphraseError("provider usage and cost are required")
            self.budget.record(
                result.cost_usd,
                result.total_tokens,
                stage="S13",
                operation="paraphrase",
                cost_basis="provider_usage",
                allow_exceeded=True,
            )
        else:
            raise ParaphraseError("invalid paraphrase provider status")
        validate_paraphrase(source_text, result.text)
        self.manuscript = result.text
        self.context["final_markdown"] = self.manuscript
        self._write("manuscript/paper.natural.md", self.manuscript, "S13")
        provenance = {
            "provider": result.provider,
            "model": result.model,
            "source_language": result.source_language,
            "target_language": result.target_language,
            "detected_language": result.detected_language,
            "status": result.status,
            "input_sha256": hashlib.sha256(source_text.encode("utf-8")).hexdigest(),
            "output_sha256": hashlib.sha256(self.manuscript.encode("utf-8")).hexdigest(),
            "usage": result.usage,
            "cost_usd": result.cost_usd,
            "total_tokens": result.total_tokens,
        }
        self._write("manuscript/paraphrase.json", json.dumps(provenance, indent=2), "S13", "json")
        if self.spec.mode in {"paper", "journal"}:
            if self.spec.mode == "paper":
                self.context["final_tex"] = self._paper_tex(self.manuscript)
            else:
                self.context["final_tex"] = self._journal_tex(self.manuscript)
            self._write("manuscript/paper.tex", self.context["final_tex"], "S13", "tex")

    def _export(self) -> None:
        assert self.spec is not None and self.budget is not None
        final_markdown = self.context.get("final_markdown", self.manuscript)
        final_tex = self.context.get("final_tex") if self.spec.mode in {"paper", "journal"} else None
        if final_tex is None:
            final_tex = wrap_tex(final_markdown)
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
                self._write("export/paper.tex", final_tex, "S14", "tex")
                if self.spec.mode in {"paper", "journal"}:
                    figures_src = run_dir / "figures"
                    if figures_src.is_dir():
                        export_figures = export_dir / "figures"
                        export_figures.mkdir(parents=True, exist_ok=True)
                        for pdf_asset in sorted(figures_src.glob("*.pdf")):
                            shutil.copy2(pdf_asset, export_figures / pdf_asset.name)
                            self.store.register_artifact(self.spec.run_id, f"export/figures/{pdf_asset.name}", "S14", "pdf")
                    bib_src = run_dir / "manuscript/references.bib"
                    if bib_src.is_file():
                        shutil.copy2(bib_src, export_dir / "references.bib")
                        self.store.register_artifact(self.spec.run_id, "export/references.bib", "S14", "bib")
            elif output_format == "docx":
                target = export_dir / "paper.docx"
                if self.spec.mode == "journal":
                    export_journal_docx(
                        final_markdown,
                        target,
                        title=self.spec.topic,
                        authors=[a.model_dump() for a in self.spec.authors],
                        keywords=self.spec.keywords or None,
                        declarations=self.spec.declarations.model_dump(),
                        quality=self.context.get("journal_quality"),
                        prisma=self.context.get("prisma_flow"),
                    )
                else:
                    export_docx(final_markdown, target)
                self.store.register_artifact(self.spec.run_id, "export/paper.docx", "S14", "docx")
            elif output_format == "pptx":
                target = export_dir / "slides.pptx"
                if self.spec.mode == "journal":
                    slides = journal_slide_content(
                        self.spec.topic,
                        self.context.get("journal_quality"),
                        self.context.get("prisma_flow"),
                    )
                else:
                    slides = [self.spec.topic, "Research summary", "Evidence and audit"]
                export_pptx(slides, target)
                self.store.register_artifact(self.spec.run_id, "export/slides.pptx", "S14", "pptx")
            elif output_format == "pdf":
                target = export_dir / "paper.pdf"
                if self.spec.mode in {"paper", "journal"}:
                    assets = {}
                    figures_dir = run_dir / "figures"
                    if figures_dir.is_dir():
                        for pdf_asset in sorted(figures_dir.glob("*.pdf")):
                            assets[f"figures/{pdf_asset.name}"] = pdf_asset
                    bibliography = run_dir / "manuscript/references.bib"
                    if bibliography.is_file():
                        assets["references.bib"] = bibliography
                    result = self.pdf_compiler(final_tex, assets=assets, markdown=final_markdown)
                    if result.get("status") != "success":
                        raise ValueError(f"TeX compilation failed: {result.get('errors')}")
                    target.write_bytes(base64.b64decode(result["pdf_base64"]))
                else:
                    export_pdf(final_markdown, target)
                self.store.register_artifact(self.spec.run_id, "export/paper.pdf", "S14", "pdf")
            else:
                raise ValueError(f"unsupported export format: {output_format}")
        if self.spec.mode in {"paper", "journal"}:
            self._package_supplementary(run_dir, export_dir)

    def _package_supplementary(self, run_dir: Path, export_dir: Path) -> None:
        assert self.spec is not None
        supp_dir = export_dir / "supplementary"
        supp_dir.mkdir(parents=True, exist_ok=True)
        included: list[str] = []
        candidates = [
            (run_dir / "data/dataset_snapshot.json", "dataset_snapshot.json", "json"),
            (run_dir / "analysis/metrics.json", "metrics.json", "json"),
            (run_dir / "figures/reproduce_figures.py", "reproduce_figures.py", "py"),
            (run_dir / "figures/reproduce_figure.py", "reproduce_figure.py", "py"),
        ]
        for src, name, kind in candidates:
            if src.is_file():
                shutil.copy2(src, supp_dir / name)
                self.store.register_artifact(self.spec.run_id, f"export/supplementary/{name}", "S14", kind)
                included.append(name)
        figures_dir = run_dir / "figures"
        if figures_dir.is_dir():
            for csv_file in sorted(figures_dir.glob("*.csv")):
                shutil.copy2(csv_file, supp_dir / csv_file.name)
                self.store.register_artifact(self.spec.run_id, f"export/supplementary/{csv_file.name}", "S14", "csv")
                included.append(csv_file.name)
        lines = [
            f"# Supplementary Material: {self.spec.topic}",
            "",
            f"Run ID: `{self.spec.run_id}`",
            f"Mode: `{self.spec.mode}`",
            "",
            "## Included Files",
            "",
        ]
        for name in included:
            lines.append(f"- `{name}`")
        lines.extend([
            "",
            "## Reproduction Notes",
            "",
            "1. Inspect `dataset_snapshot.json` and `metrics.json` to verify source data checksums and computed metrics.",
            "2. Run the included Python figure reproduction script (`reproduce_figures.py` or `reproduce_figure.py`) with matplotlib installed.",
            "3. Compare regenerated figures and CSV tables against `manuscript/paper.tex`.",
            "",
        ])
        readme_text = "\n".join(lines)
        self._write("export/supplementary/README_REPRODUCE.md", readme_text, "S14")

    def _archive(self) -> None:
        assert self.spec is not None
        summary = {"run_id": self.spec.run_id, "mode": self.spec.mode, "topic": self.spec.topic, "status": "done"}
        self._write("audit/run_summary.json", json.dumps(summary, indent=2), "S15", "json")
