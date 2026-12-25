# Roadmap F6-F9: Autonomous Academic Research, Data-to-Paper, and Multi-Surface

This document continues the OmniResearch (`val-alpha/open-deep-research`) implementation roadmap after the F1-F5 foundation (baseline `HEAD a41e6ba`, December 25, 2026). All phases below follow the core repository principles: deterministic-first, auditable (SHA-256 manifest and cost ledger), citation-safe, and accessible through CLI, Web UI, and MCP agents.

## Baseline Position (F1-F5)

| Phase | Summary Status | Key Notes |
| --- | --- | --- |
| F1-F3 | Complete (MVP) | Canonical S0-S15 pipeline, `search_web`/`fetch_fulltext`/`compile_tex`, SHA-256 manifest, `report`/`paper`/`journal` modes, metadata-only PRISMA, MD/TeX/PDF/DOCX/PPTX exports. |
| F4 (F4a-F4i) | Complete (offline viewer) | `omni-web` backend, Figure Studio (SVG/PNG/JSON and CSV/JSON/MD tables), run detail (gates/quality/cost), graph editor with gate nodes, run selector. |
| F5 (F5.1-F5.21) | Complete (operational base) | Per-stage budget ledger, thread-safe MCP plugin registry, `RemotePluginCatalog` and `RemoteMcpClient` (DNS pinning, egress proxy), `omni-install`/`omni-uninstall`/`omni-doctor`/`omni-registry` CLI, opt-in live harness `OMNI_LIVE=1`, and `LlmSectionWriter` with citation guard and deterministic fallback. |
| F6 (F6.1-F6.4) | Complete (verified locally) | Structured `--data-file` (CSV/JSON) input with hashed snapshots, `analyze_dataset()`, multi-figure (`make_dataset_figures()`), multi-table `booktabs`, and `export/` asset bundling for `tectonic`. |
| F7 (F7.1-F7.5) | Complete (verified locally) | Full-section writer (6 academic sections + per-section fallback + bilingual prompt), `ModelRouter`, bilingual paraphrase validation tests, optional PRISMA fulltext eligibility & golden eval harness, `pytest>=7,<9` pin. |
| F8 (F8.1-F8.4) | Complete (verified locally) | `build_research_scope()`, `evaluate_evidence_gaps()`, `run_iterative_research()` (bounded iterations/sources/budget + deduplication), and `literature/iterations.json` audit trail. |
| F9 (F9.1-F9.4) | Complete (verified locally; F9.5 `not verified`) | Shared `workflows.py` layer, 5 high-level MCP tools, `POST /api/runs` and `GET /api/runs/<id>/status` endpoints in `omni-web`. Live HTTP MCP verification (`OMNI_LIVE=1`, F9.5) remains `not verified`. |

Remaining gaps to reach the full product goal:
- Agent research is still linear (single pass) with no evidence-gap iteration loop.
- Data analysis (`run_analysis`) and visualization (`make_figure`) currently cover only simple numeric lists (`--data "1,2,3,4"`) and a single line plot.
- `export/paper.tex` still needs clean relative paths for `figures/` and `references.bib` so `tectonic` builds cleanly in 1-2 passes.
- `omni-web` is currently a read-only viewer, and the MCP server does not yet expose high-level end-to-end tools for external agents.

## F6: Data-to-Paper & Auto-Visual Engine

**Goal:** Enable `paper` and `journal` modes to ingest real datasets (not just inline CLI number lists) and produce statistical analyses, multiple tables, and multiple publication-ready figures linked into the manuscript automatically.

### F6 Deliverables
- **F6.1 Structured dataset input:** Add `--data-file` support for CSV and JSON (optional Excel/.xlsx) with schema validation, column type inference (numeric/categorical/datetime), and hashed snapshot storage under `data/`.
- **F6.2 Scientific statistical analysis:** Extend `run_analysis()` to output full descriptive statistics (mean, median, std, IQR, min/max), numeric correlations, group-by summaries, and basic tests recorded in `analysis/metrics.json`.
- **F6.3 Multi-figure & reproducible scripts:** Extend `make_figure()` to generate plot types matched to data shape (line/trend, comparison bar, distribution histogram, correlation scatter) with caption/label metadata in `figures/figure_*.json` and `reproduce_figure.py` (keeping `_FIGURE_LOCK` thread safety).
- **F6.4 Multi-table `booktabs` & `export/` bundling:** Emit multiple analysis tables in Markdown, CSV, JSON, and LaTeX `booktabs`, and ensure `export/` bundles valid relative `figures/` and `references.bib` paths so `tectonic` compiles `paper.tex` cleanly without redundant `.bbl` reruns.

### F6 Exit Criteria
- Running `--mode paper --data-file sample.csv --formats md,tex,pdf,docx,pptx` completes end to end with at least 2 distinct figures and 2 `booktabs` tables referenced in the text.
- `tectonic` compiles `export/paper.tex` directly from inside `export/` with exit code 0 and no missing asset path errors.
- All new deterministic tests and `tests/test_load.py` pass with zero `matplotlib` glyph warnings.

## F7: Academic Writing, Model Routing & Verification

**Goal:** Stabilize academic-grade prose across every manuscript section (not just the introduction) while keeping token spend controlled and preventing fabricated references.

### F7 Deliverables
- **F7.1 Full-section `LlmSectionWriter`:** Enable citation-guarded LLM drafting for all main sections (Abstract, Introduction, Methodology, Results, Discussion, Conclusion) with per-section deterministic fallback on gateway failure.
- **F7.2 Role-based model routing:** Separate model configuration between fast/low-cost stages (summarization, metadata extraction, context compression) and high-quality writing/review stages. Log each call and token count in `audit/cost_log.json`.
- **F7.3 Live paraphrase & bilingual consistency verification:** Run opt-in live verification on the paraphrase provider while enforcing validators for numbers, DOIs, arXiv IDs, URLs, heading levels, tables, and code fences for `--language id` and `--language en`.
- **F7.4 Journal standard upgrades & quality eval:** Add an optional staged fulltext eligibility step for PRISMA (beyond metadata-only), and build a small golden evaluation set (5-10 topics) to track citation accuracy, claim coverage, and readability over time.
- **F7.5 Reproducible test environment:** Keep `pytest>=7,<9` pinned in `pyproject.toml` (or verify Python 3.11+ with pytest 9.x) so local installs stay green across operating systems.

### F7 Exit Criteria
- At least one live `paper` run and one live `journal` run draft the majority of sections via LLM with zero unverified citations passing the integrity gate.
- `audit/cost_log.json` records model, token usage, and actual cost per model role accurately.
- A lightweight local evaluation script reports quality score and verified citation ratio across the golden set.

## F8: Bounded Iterative Deep Research Loop

**Goal:** Evolve the research pipeline from a single linear pass into a bounded, auditable iterative agent research loop.

### F8 Deliverables
- **F8.1 Optional scoping & clarification:** Add a scoping step before S0 to decompose broad topics into concrete sub-questions and screening criteria (with an auto-accept flag for non-interactive CLI runs).
- **F8.2 Evidence-gap evaluator:** After initial synthesis, run deterministic and optional LLM checks to flag unsupported claims or unanswered sub-questions.
- **F8.3 Bounded follow-up search loop:** Allow 1-2 targeted follow-up search and `fetch_fulltext` rounds strictly to close evidence gaps, bounded by `max_iterations`, `max_sources`, and `budget_limit` in `cost_log.json`.
- **F8.4 Iteration audit trail:** Persist each round's history (new queries, new candidates, accepted/rejected sources, coverage delta) to `literature/iterations.json` for inspection in the `omni-web` Graph editor.

### F8 Exit Criteria
- Offline simulations prove the loop terminates promptly once evidence is sufficient or when iteration/budget caps are reached.
- `literature/iterations.json` records every follow-up query decision and ensures duplicate sources are not double-counted.

## F9: Unified Multi-Surface Access (Web, CLI, MCP)

**Goal:** Unify deep research, auto paper, and auto journal workflows so they can be triggered, monitored, and retrieved identically from CLI, browser, or external MCP agents.

### F9 Deliverables
- **F9.1 High-level MCP server tools:** Expose end-to-end tools in `omniresearch.mcp_server` such as `run_research`, `generate_paper`, `generate_journal`, `get_run_status`, and `get_run_artifact` so external MCP agents do not have to orchestrate dozens of low-level calls.
- **F9.2 Run launcher & dataset upload in `omni-web`:** Add backend endpoints and UI panels in `web/` to launch new runs (choose `report`/`paper`/`journal`, topic, language, CSV/JSON upload, export formats) with strict path safety and file size limits.
- **F9.3 Live S0-S15 progress monitoring:** Display active stage status, concise gate summaries, cumulative cost, and artifact download links (PDF/DOCX/PPTX/TeX/MD/SVG/CSV) inside `omni-web` via lightweight polling.
- **F9.4 CLI, Web, and MCP config parity:** Drive all core options (`--mode`, `--data-file`, `--language`, `--paraphrase-provider`, `--max-iterations`, `--formats`) from the same `ResearchSpec` schema across CLI, Web, and MCP.
- **F9.5 Close live MCP verification:** Execute the `OMNI_LIVE=1` harness for HTTP MCP transport, egress proxy, and `omni-doctor --catalog-url` against a real test endpoint, documenting results under `docs/markdown/verification/`.

### F9 Exit Criteria
- One complete browser workflow (upload CSV -> run `paper`/`journal` -> monitor S0-S15 -> download PDF/DOCX/PPTX) passes end to end in `omni-web`.
- An external MCP agent can launch a run, poll status, and retrieve artifact metadata via the high-level tools without schema errors.
- Live HTTP MCP and remote catalog verification results are recorded with evidence.

## Execution Order

1. **F6 first** (unlocks real data-to-paper/journal value and cleans up `tectonic` builds).
2. **F7 next** (stabilizes writing quality, paraphrasing, citations, and cost efficiency).
3. **F8 after F7** (adds bounded iterative research intelligence without risking determinism or runaway cost).
4. **F9 last** (unifies the completed capabilities across Web, CLI, and MCP agents).

## Operational Notes & Repo Rules

- Keep `pytest>=7,<9` on Python 3.10 until compatibility with `pytest 9.x` is verified.
- Keep bilingual documentation (`*.md` and `*.en.md`) synchronized and avoid em dash U+2014.
- Never copy live credentials into notes, source code, or verification logs.
- Commit messages must not contain the words `vibe` or `mistral` or any attribution trailers.
