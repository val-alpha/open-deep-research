# Roadmap F11: Typography, PDF Layout, and Research Depth TODO

This document tracks every finding from the visual audit of `output/test-f10-auto-paper/export/paper.pdf` and `output/test-f10-auto-journal/export/paper.pdf` (commit `c46400f`, December 26, 2026) as a concrete TODO checklist so nothing is missed.

## Completed (Done in F11)
- [x] **F11.1 Shrink-only table scaling:** Replace unconditional `\resizebox{\columnwidth}{!}` in `src/omniresearch/templates.py` with `\sbox0{...}\ifdim\wd0>...` so compact tables (such as `Table 3`) are never upscaled while wide tables still fit inside page margins.
- [x] **F11.2 Deduplicate `Abstract` in journal mode:** Add `skip_abstract=True` to `_markdown_parts()` when invoked by `render_journal_tex()` so `Abstract` appears only once in the journal frontmatter.
- [x] **F11.3 Subheading hierarchy and unsplit `Declarations`:** Promote `###` to `\subsection` when no `##` exists under the active `\section` (`3.1` instead of `3.0.1`), and add `\usepackage{placeins}` + `\FloatBarrier` before `\section{Declarations}` and before `References` so floats do not split declaration items across pages.
- [x] **F11.4 Long path line-breaking and clean BibTeX notes:** Enable `\sloppy` in LaTeX preambles so long paths such as `spec/research_spec.json` do not overflow the right margin, and omit internal `Verified: True; License: not recorded` strings from the BibTeX `note` field (`src/omniresearch/references.py`).

## Next Up (Planned / Pending)
- [x] **F11.5 Filter trivial correlations and duplicate plots:** Avoid plotting `Figure 1` identically to `figure_trend`, and guard against derivative trivial correlations (e.g., `bytes vs kb`, `r = 1.0`) appearing as primary tables/figures.
- [x] **F11.6 Academic depth and citations:**
  - [x] Collect at least 5-10 verified external sources (done: 9 total sources in `output/test-f10-auto-journal/`, comprising 1 GitHub repository + 8 arXiv papers verified live via `export.arxiv.org`).
  - [x] Re-run `output/test-f10-auto-journal/` live so all 6/6 sections are drafted by an LLM (done: `abstract` via `claude-opus-5-5`, 5 sections via `claude-haiku-5-5`, `PDF 96,758 bytes`, `DOCX 14,386 bytes`, 9 verified sources).
  - [x] Wire the fulltext eligibility evaluator (`src/omniresearch/eval.py`) into the journal PRISMA pipeline (`_screening()`).
  - [x] Add `Declarations` and ORCID parity to journal DOCX exports (`export_journal_docx`).
  - [x] Add opt-in presets and `kpsewhich` detection for native publisher LaTeX classes (`IEEEtran.cls`, `acmart.cls`, `sn-jnl.cls`).
