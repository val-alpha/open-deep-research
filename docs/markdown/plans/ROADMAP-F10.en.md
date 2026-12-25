# Roadmap F10: Publication-Grade Academic Standards (Paper & Journal)

This document continues the OmniResearch (`val-alpha/open-deep-research`) roadmap after F1-F9 (baseline `308911b`, December 25, 2026) to align `paper` and `journal` modes with real conference and peer-reviewed journal submission standards (full IMRaD, mandatory declarations, cross-referenced visuals, and supplementary bundles).

## F10.1: Author Metadata & Mandatory Declarations Block [Done]
- Extend `ResearchSpec` (`src/omniresearch/spec.py`) with `authors` (name, affiliation, ORCID, corresponding author flag), `keywords`, and `declarations` (`funding`, `conflicts_of_interest`, `ethics_approval`, `consent`, `data_availability`, `code_availability`).
- Render author, affiliation, and keyword metadata in `render_conference_tex()` and `render_journal_tex()`.
- Always render a **`Declarations`** section in `journal` mode (LaTeX), defaulting blank entries to `Not applicable.`. (Note: DOCX parity remains planned.)

## F10.2: Data-Grounded Prose & Related Work [Done]
- Inject `analysis/metrics.json` summaries and `fig:*`/`tab:*` label lists into `LlmSectionWriter` context for `results` and `discussion`.
- Extend section structures with `related_work` for `paper` via `default_academic_sections(mode="paper")`, plus **`## Reproducibility`** (`method`) and **`## Limitations`** (`discussion`) subsections in deterministic templates.
- Persist structured non-secret error reasons (sanitized tokens) in `audit/writer_status.json` and enforce a numeric guard matching LLM-cited values against `metrics.json` and approved source metadata.

## F10.3: Multi-Venue Templates & Reporting Guidelines [Done]
- Add LaTeX venue presets (`default`, `none`, `ieee`, `acm` for `paper`; `elsarticle`, `springer`, `generic` for `journal`).
- Emit a visual PRISMA flow diagram (`figures/prisma_flow.svg/.pdf`) embedded into journal LaTeX, plus optional `STROBE` and `CONSORT` checklists (`literature/{strobe,consort}_checklist.{json,md}`).

## F10.4: Real Cross-References & Supplementary Bundle [Done]
- Embed generated figures (`fig:*`) and `booktabs` tables (`tab:main`, `tab:table_summary`, `tab:table_correlations`, `tab:table_groups`) with `\label{...}` and a `\ref{tab:...}` / `\ref{fig:...}` summary inside the manuscript.
- Bundle `export/supplementary/` with `dataset_snapshot.json`, `metrics.json`, figure reproduction scripts (`reproduce_figures.py` / `reproduce_figure.py`), full CSV tables (`figures/*.csv`), and `README_REPRODUCE.md`.

## Verification Status
- `compileall -q src`: passed with zero errors.
- Test suites for F10.1-F10.4, F6, F7, F9, `test_llm_writer.py`, `test_journal.py`, `test_pipeline.py`, `test_e2e.py`, and `test_spec.py`: all passing (latest F10.4 sweep: `41 passed in 34.13s`).
- Live gateway verification for the 4-of-6 LLM-drafted sections criterion (citing `metrics.json`): `not verified` (pending local LLM gateway stability).

## F10 Exit Criteria
- Journal runs always render complete `Declarations` and structured author metadata in TeX/PDF.
- At least 4 of 6 sections are drafted live by the LLM (citing real metrics from `metrics.json`) when the gateway is healthy.
- Every generated figure and table is referenced in prose, and `export/supplementary/` is ready for submission archive.
