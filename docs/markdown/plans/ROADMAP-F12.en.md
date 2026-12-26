# Roadmap F12: Live MCP & Web Parity for F10/F11 and End-to-End User Guide

This document plans phase **F12** to bring the full live F10/F11 publication workflow (currently available only through Python/CLI) to **MCP**, **Web (`omni-web`)**, and a single unified bilingual user guide.

## Background and Current Gaps
- **Documentation:** feature summaries are spread across `README.md`, `docs/markdown/implementation.md`, `ROADMAP-F10.md`, and `ROADMAP-F11.md`, with no single end-to-end user guide covering the complete F10/F11 workflow.
- **MCP (`src/omniresearch/mcp_server/server.py`):** 5 high-level tools (`run_research`, `generate_paper`, `generate_journal`, `get_run_status`, `get_run_artifact`) are registered, but still call offline/demo `launch_run()` in `src/omniresearch/workflows.py` (1 fixture source `10.0000/example`, `_demo_pdf_compiler`, no live `LlmSectionWriter`, and no F10 parameters in tool input schemas).
- **Web (`omni-web`):** `POST /api/runs` and `GET /api/runs/<run_id>/status` sit on top of the same `workflows.py` layer and therefore share the exact same offline/demo limits.

## F12 TODO Checklist
- [ ] **F12.1 F10/F11 parameter parity in `workflows.py`:**
  - Add optional `venue`, `use_native_class`, `authors` (`AuthorSpec`), `keywords`, `declarations` (`DeclarationsSpec`), `reporting_guideline` (`auto`/`prisma`/`strobe`/`consort`), `min_papers`, and `fulltext_records` parameters to `build_run_spec()` and `launch_run()`.
  - Validate inputs strictly while keeping offline/demo defaults backward-compatible.
- [ ] **F12.2 Live retrieval, LLM writer, and `tectonic` integration in `workflows.py`:**
  - Add an explicit `live: bool = False` flag (plus optional `writer_model` and `writer_endpoint`) wiring live Crossref/OpenAlex/arXiv adapters, `LlmSectionWriter` + `GroundedSectionWriter`, and `compile_tex_document(..., engine="tectonic")` when available.
  - Preserve sanitized non-secret logging in `audit/writer_status.json` and deterministic fallback on provider errors or timeouts.
  - Check `MISSING_LABELS` (`\ref{...}` vs `\label{...}`) automatically before reporting PDF export success.
- [ ] **F12.3 MCP tool schema updates (`src/omniresearch/mcp_server/server.py`):**
  - Extend `TOOL_INPUT_SCHEMAS` for `run_research`, `generate_paper`, and `generate_journal` with F10/F11 parameters and `live` mode.
  - Add MCP JSON-RPC contract tests (offline and mocked live) verifying parameter validation and secret redaction.
- [ ] **F12.4 Web API and UI updates (`omni-web`):**
  - Pass F10/F11 parameters and the `live` toggle from `POST /api/runs` through to `workflows.py`.
  - Surface per-section writer status (`audit/writer_status.json`), journal quality score, PRISMA diagram, and `export/supplementary/` download links on the run status page.
- [ ] **F12.5 Unified bilingual end-to-end user guide:**
  - Create `docs/markdown/USER-GUIDE-F10-F12.md` and `docs/markdown/USER-GUIDE-F10-F12.en.md` covering setup, API key/gateway configuration, CLI/MCP/Web usage examples, `authors`/`keywords`/`declarations`, `venue` and `use_native_class`, `reporting_guideline`, `fulltext_eligibility`, and `export/supplementary/`.
- [ ] **F12.6 Verification and acceptance:**
  - Run one live MCP `generate_paper` and `generate_journal` call plus one Web `POST /api/runs` call (requires active environment/gateway).
  - Verify all unit/integration tests pass and `MISSING_LABELS: []` holds for PDFs produced via MCP and Web.
