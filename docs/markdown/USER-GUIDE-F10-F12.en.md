# End-to-End User Guide (F10-F12)

This guide covers how to run **Deep Research**, **Auto Paper**, and **Auto Journal** in `val-alpha/open-deep-research` with **F10-F12** publication standards through **CLI**, **Python**, **MCP**, and **Web (`omni-web`)**.

## 1. Installation and Prerequisites

- Python 3.10 or newer.
- `tectonic` (or `pdflatex`/`xelatex`/`lualatex`) for compiling LaTeX to PDF.

```bash
python -m pip install -e ".[dev]"
python -m pytest tests/test_f10_standards.py tests/test_f12_workflows.py
```

## 2. API Key and LLM Gateway Configuration

`LlmSectionWriter` works with any OpenAI-compatible `/v1/chat/completions` endpoint, including local gateways and hosted providers:

- `MISTRAL_API_KEY` or `OMNIRESEARCH_WRITER_API_KEY`: API key for the LLM section writer (never commit secrets to Git).
- `OMNIRESEARCH_WRITER_ENDPOINT`: `/v1/chat/completions` endpoint URL.
- `OMNIRESEARCH_WRITER_MODEL`: model name (for example `claude-opus-5-5` or `claude-haiku-5-5`).
- `EXA_API_KEY`: optional, used by the `search_web` tool.

When credentials are absent or the provider fails (`HTTP 503`/timeout), the pipeline falls back to deterministic templates and records sanitized error details in `audit/writer_status.json`.

## 3. Using the Python Workflow API (`workflows.py`)

```python
from omniresearch.workflows import generate_journal

result = generate_journal(
    topic="val-alpha/ontology-mcp: Business Ontology MCP Server over SQL Databases",
    run_id="demo-journal",
    runs_dir="output",
    venue="springer",
    use_native_class=False,
    reporting_guideline="strobe",
    authors=[
        {
            "name": "Val Alpha",
            "affiliation": "Val Labs",
            "orcid": "0000-0000-0000-0001",
            "corresponding": True,
        }
    ],
    keywords=["ontology", "MCP", "text-to-SQL"],
    declarations={
        "funding": "Self-funded by Val Labs.",
        "conflicts_of_interest": "None declared.",
        "data_availability": "Included in export/supplementary/.",
        "code_availability": "https://github.com/val-alpha/ontology-mcp",
    },
    data_file="data.csv",
    min_papers=5,
    live=True,
    max_sources=9,
    formats=["md", "tex", "pdf", "docx", "pptx"],
)
print(result["status"], result["missing_labels"], result["writer_status"])
```

## 4. Using the CLI

```bash
PYTHONPATH=src python -m omniresearch.cli --live --mode paper --topic "Ontology MCP" --run-id demo-paper --output output --data-file data.csv --formats md,tex,pdf,docx,pptx
PYTHONPATH=src python -m omniresearch.cli --live --mode journal --topic "Ontology MCP" --run-id demo-journal --output output --quality-threshold 0.6 --formats md,tex,pdf,docx,pptx
```

## 5. Using MCP (`omni-core`)

Start the stdio server:

```bash
PYTHONPATH=src python -m omniresearch.mcp_server
```

`run_research`, `generate_paper`, and `generate_journal` accept all F10-F12 parameters (`venue`, `use_native_class`, `reporting_guideline`, `authors`, `keywords`, `declarations`, `min_papers`, `fulltext_records`, `live`, `max_sources`, `writer_model`, `writer_endpoint`). `live` defaults to `false` to preserve deterministic offline testing.

## 6. Using Web (`omni-web`)

```bash
PYTHONPATH=src python -m omniresearch.web_server --runs-dir output --port 8765
```

- `POST /api/runs`: accepts JSON containing `mode`, `topic`, all F10-F12 parameters, and `live`.
- `GET /api/runs/<run_id>/status`: returns `S0-S15` stage status, gate summary, quality score, cost ledger, and `writer_status` when present.

## 7. Venue Presets, Guidelines, and Output Layout

- **`venue` presets:**
  - `paper`: `default`, `ieee`, `acm` (optional `use_native_class=true` for `IEEEtran.cls` / `acmart.cls` when installed).
  - `journal`: `elsarticle`, `springer`, `generic` (optional `use_native_class=true` for `sn-jnl.cls`).
- **Journal reporting guidelines (`reporting_guideline`):** `auto`, `prisma`, `strobe`, `consort`, or `none`.
- **Fulltext eligibility:** pass `fulltext_records` (or a `fulltext` field on `sources`) so `S4` writes `literature/fulltext_eligibility.json` and updates `literature/prisma_flow.json`.
- **Key outputs:**
  - `export/paper.pdf`, `export/paper.tex`, `export/paper.docx`, `export/slides.pptx`, `export/references.bib`.
  - `export/supplementary/`: `dataset_snapshot.json`, `metrics.json`, figure reproduction scripts, CSV tables, and `README_REPRODUCE.md`.
  - `audit/writer_status.json`, `audit/gates.json`, `audit/cost_log.json`, and `run_manifest.json` (SHA-256).
## 8. F13 Publication Standards and Writing Skill Injection

Starting in F13, paper and journal pipelines enforce the following publication and writing checks automatically:

- **Abstract and `Keywords` order:** `render_journal_tex()` renders the actual `sections/abstract.md` content inside `\begin{abstract}`, `render_conference_tex()` uses `\begin{abstract}` with `Keywords` placed after it, and `sanitize_abstract_text()` removes `\cite{...}` markers and caps abstracts at 250 words.
- **Metadata and PDF packages:** author ORCIDs render as clickable `\href{https://orcid.org/...}{...}` links; both renderers include `\usepackage[hidelinks]{hyperref}` (and `\usepackage{natbib}` in journal mode).
- **Supporting sections and length budget:** `default_academic_sections()` sets `abstract` and `conclusion` targets to 220 words and supports optional `include_threats_to_validity=True`. `DeclarationsSpec` supports optional `author_contributions` (CRediT) and `acknowledgements`, and both renderers accept optional `appendix` (`\appendix`).
- **Bibliography and PRISMA:** `sources_to_bib()` emits `journal`/`booktitle`/`volume`/`number`/`pages`/`publisher` and chooses `@article`/`@inproceedings` entry types. `rank_sources_peer_reviewed_first()` prioritizes DOI-backed peer-reviewed sources over preprints (`RECOMMENDED_MIN_PAPERS`: `report: 5`, `paper: 20`, `journal: 30`). PRISMA checklists stay separated from STROBE/CONSORT based on `reporting_guideline`, and journal TeX displays actual `duplicates_removed`, `records_excluded`, and `fulltext_eligibility` counts.
- **Inferential statistics and native classes:** `analyze_dataset()` automatically computes `welch_t_test()` (Welch's t-test, 95% CI, Cohen's d, and p-value via `scipy_t` or `normal_approx`) when `primary_group_col` has 2 groups. `use_native_class=True` forwards end-to-end to `IEEEtran`, `acmart`, `sn-jnl`, and `elsarticle` (requires the corresponding `.cls` files in the local TeX installation).
- **Automatic writing skill injection:** `LlmSectionWriter.system_prompt()` enables `use_writing_skill=True` by default and loads style rules from `.agents/skills/omni-natural-writing/SKILL.md` (`language="id"`) or `.agents/skills/omni-natural-writing-en/SKILL.md` (`language="en"`).
