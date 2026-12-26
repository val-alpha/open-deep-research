# Roadmap F13: Global Publication Standards Hardening for Auto Paper and Auto Journal

This document plans phase **F13** based on a direct audit of the generated artifacts in `output/test-f10-auto-paper` and `output/test-f10-auto-journal` and the current renderer/writer code. The main goal is to close gaps in typography, abstract compliance, BibTeX completeness, PRISMA depth, and empirical evaluation readiness so outputs align closely with reputable international conference and journal standards (IEEE, ACM, Springer, Elsevier, APA).

## Initial Audit Findings
- **Journal abstract overwritten by placeholder:** in `output/test-f10-auto-journal/manuscript/paper.tex`, `\begin{abstract}` still contains a 2-sentence generic placeholder even though `sections/abstract.md` already contains a 284-word LLM-written abstract.
- **Paper abstract violates global formatting conventions:** in `output/test-f10-auto-paper/manuscript/paper.tex`, the abstract uses `\section*{Abstract}` instead of `\begin{abstract}`, `Keywords` is placed before the Abstract, length is 302 words, and `\cite{...}` appears inside the abstract.
- **Incomplete metadata and PDF packages:** author `ORCID` is not rendered in either `paper.tex`, and the journal TeX omits `\usepackage{natbib}` and `\usepackage{hyperref}`.
- **Section balance and supporting sections:** `Conclusion` reaches 735-760 words (well above the typical 150-350 word range). `Acknowledgements`, `Threats to Validity`, and `Appendix` are not generated automatically; `CRediT` is not yet included in `paper` mode.
- **Native publisher classes:** both F10 outputs still use `\documentclass{article}` instead of native publisher classes (`IEEEtran`, `acmart`, `sn-jnl`, `elsarticle`).
- **Reference count and BibTeX quality:** both outputs contain only 9 sources (8 arXiv preprints and 1 GitHub repository), with 0/9 BibTeX entries carrying `doi`, `journal`, `booktitle`, `volume`, `number`, or `pages`.
- **PRISMA depth and guideline separation:** `test-f10-auto-journal` records `duplicates_removed: 0`, `records_excluded: 0`, `fulltext_status: "not_performed"`, `fulltext_retrieved: 0`, and still emits `strobe_checklist.json/.md` despite being a literature review.

## F13 TODO Checklist
- [x] **F13.1 Abstract fixes, Keywords order, ORCID, and core PDF packages:**
  - Ensure `render_journal_tex()` renders the actual content of `sections/abstract.md` inside `\begin{abstract}...\end{abstract}` rather than a static placeholder.
  - Ensure `render_conference_tex()` uses standard `\begin{abstract}...\end{abstract}` and places `Keywords` after the Abstract.
  - Add a writer/renderer guard capping abstracts at 150-250 words and rejecting `\cite{...}` or bracketed citations inside the abstract.
  - Render author `ORCID` in the `\author{...}` block or metadata footnotes for both `paper` and `journal` modes.
  - Include `\usepackage{hyperref}` in both renderers (and `\usepackage{natbib}` in journal mode) so citations, DOIs, URLs, and `\ref{...}` links are clickable in PDF outputs.
- [x] **F13.2 Section balance and supporting academic sections:**
  - Tighten `word_target` for `conclusion` to 180-300 words in `default_academic_sections()` for both `paper` and `journal` modes.
  - Add optional support for `Acknowledgements`, `Threats to Validity` (CS/SE convention), and `Appendix`.
  - Enable `CRediT` (Author Contributions) consistently in `paper` mode in addition to `journal` mode.
- [x] **F13.3 Literature enrichment and BibTeX completeness:**
  - Raise recommended default `min_papers` (20-30 for original papers and 30-50 for systematic reviews) while preserving fast overrides for offline/smoke tests.
  - Prioritize peer-reviewed DOI-backed articles (Crossref/OpenAlex) ahead of unrefereed preprints.
  - Enrich `references.bib` generation to extract and emit `doi`, `journal`/`booktitle`, `volume`, `number`, `pages`, and proper entry types (`@article`, `@inproceedings`, instead of defaulting everything to `@misc`).
- [x] **F13.4 Automated PRISMA 2020, full-text eligibility, and checklist separation:**
  - Wire open-access full-text extraction (arXiv/Unpaywall) to populate `fulltext_records` automatically with auditable exclusion reasons.
  - Emit `strobe_checklist.*` and `consort_checklist.*` only when explicitly selected by `reporting_guideline` (avoid attaching STROBE to pure PRISMA reviews).
  - Report deduplication and title/abstract/full-text exclusion counts transparently in the PRISMA flow diagram and summary.
- [ ] **F13.5 Native publisher class validation and inferential statistics module:**
  - Validate end-to-end PDF compilation with `use_native_class=True` (`IEEEtran`, `acmart`, `sn-jnl`, `elsarticle`), with safe fallback and status notes in `audit/run_summary.json` when a class is unavailable in the TeX environment.
  - Add optional inferential statistical tables/analysis (hypothesis test, p-value, confidence interval, effect size) when datasets include grouping columns or baseline comparisons.
- [ ] **F13.6 Verification, re-audit, and regression tests:**
  - Add unit tests covering F13.1-F13.4 guards (citation-free abstract, Keywords order, ORCID, `hyperref`, Conclusion length budget, BibTeX metadata, PRISMA vs STROBE checklist separation).
  - Re-run the automated audit on fresh live `paper` and `journal` outputs and confirm `MISSING_LABELS: []`, all gates passing, and every checklist item verified.
