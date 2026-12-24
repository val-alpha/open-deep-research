# Blueprint: All-in-One Autonomous Research Agent

An integrated system that combines the best patterns from the reference repositories: `open_deep_research`, `LongCat-DeepResearch`, `nano-scientist`, `FOREST`, `AutoResearchClaw`, `PaperOrchestra`, and `PARIS`.

## 1. Vision

A single web-based platform controlled by AI agents, with **MCP as the tool/skill/plugin layer**, capable of:

1. **Deep research**: multi-hop web research and cited reports.
2. **Research**: literature review, gap synthesis, hypotheses, and, optionally, computational experiments.
3. **Conference papers**: submission-ready LaTeX for NeurIPS, ICML, ICLR, and IEEE.
4. **Journals and systematic reviews**: PRISMA structure and elsarticle/Elsevier DOCX export.
5. **Professional data pipeline**: data → tables → figures (matplotlib/TikZ/SVG) → embedded in the manuscript, with every claim bound to an artifact.
6. **Multi-format export**: Markdown + LaTeX/PDF + DOCX + PPTX, with polished paraphrased prose.

## 2. High-Level Architecture

```mermaid
flowchart TD
  UI["Web Interface\n(chat, graph editor, review)"]
  CORE["Agent Orchestrator\n(plan, section agents, gates)"]
  MCP["MCP Server\n(tools + skills + plugins)"]
  STORE["Artifact Store\n(runs, data, figures, bib)"]
  EXPORT["Export Engine\n(LaTeX, PDF, DOCX, PPTX)"]

  UI --> CORE
  CORE --> MCP
  CORE --> STORE
  CORE --> EXPORT
  MCP --> STORE
```

### Components

| Component | Role | Technology |
|---|---|---|
| Web Interface | Chat + run progress + research graph editor (like FOREST) + Figure Studio | React/Vite, SSE/WebSocket |
| Agent Orchestrator | Main pipeline: plan → research per section → assemble → revise → review loop | Python, LangGraph (or a lightweight PocketFlow-style pattern like nano-scientist) |
| MCP Server | All capabilities exposed as MCP tools + lazy-loaded `SKILL.md` skills | MCP (Python SDK) |
| Artifact Store | Each stage writes artifacts + a manifest; claims are bound to source artifacts | SQLite/Postgres + `runs/<run_id>/` files |
| Export Engine | LaTeX (tectonic/pdflatex) → PDF; pandoc → DOCX (journal CSL); python-pptx → PPTX | Tectonic, Pandoc, python-pptx |

## 3. Main Pipeline (integrated from all repositories)

```mermaid
flowchart TD
  A["Input\n(topic / brief / data)"] --> B["Scoping & Routing\n(report vs paper vs journal)"]
  B --> C["Planning\n(planner + judge + critic -> ResearchSpec)"]
  C --> D["Retrieval\n(web + OpenAlex + Semantic Scholar + arXiv + CrossRef)"]
  D --> E["Section Agents\n(research and write per section, separate contexts)"]
  E --> F["Synthesis & Paraphrase\n(tables, figures, anti-plagiarism)"]
  F --> G["Integrity Gates\n(citation, numeric, claim-evidence)"]
  G --> H["Review Loop\n(peer-review agents -> revision)"]
  H --> I["Export\n(md, tex, pdf, docx, pptx)"]
  G -- failed --> E
  H -- major comment --> E
```

### Details by stage

1. **Scoping & Routing**: classify the request into 3 modes (like nano-scientist's `Initializer`, with zero LLM calls): `report` (deep research), `paper` (conference), and `journal` (systematic/PRISMA). The mode determines the outline, gates, and export template.
2. **Planning**: multi-planner + judge + critic produce an executable *ResearchSpec* (LongCat pattern). The spec consists of a list of sections, required sources, a quality rubric, and a budget.
3. **Retrieval**: MCP tools `search_web`, `search_openalex`, `search_s2`, `search_arxiv`, `fetch_fulltext`, and `verify_doi`. Three-level deduplication (DOI → arXiv ID → title, PARIS pattern).
4. **Section Agents**: one agent per section with its own context (to avoid context crowding); results are written to artifacts, not chat history.
5. **Synthesis & Paraphrase**: tabulate data → booktabs tables; a plotting agent generates figures from real data (matplotlib → SVG/PDF, or TikZ); a paraphrase pass improves style and detects similarity.
6. **Integrity Gates** (AutoPaperLab/AutoResearchClaw pattern):
   - *Citation gate*: every `\cite{}` appears in `references.bib`, verified against CrossRef/arXiv; failed citations → recover them through title lookup, never silently drop them.
   - *Numeric gate*: every number in Results is mapped to a result/data record.
   - *Claim-evidence gate*: claims are classified as supported / assumption / speculation.
7. **Review Loop**: an adversarial reviewer agent with multiple perspectives; major comments → return to the section agent, looping until no further major issues remain or the budget is exhausted.
8. **Export**: Markdown → LaTeX (configurable template) → PDF; pandoc+CSL → DOCX; summary slides → PPTX.

## 4. Output Structure per Run

```text
runs/<run_id>/
├── run_manifest.json        # stage status + honesty verdict
├── spec/                    # ResearchSpec (outline, rubric)
├── literature/              # sources, verification, references.bib
├── data/                    # collected/supplied CSV/JSON
├── analysis/                # notebook/script + metrics.json
├── figures/                 # fig*.svg/pdf/png + reproduction script
├── sections/                # per-section drafts (md)
├── manuscript/              # paper.md, paper.tex, paper.pdf
├── audit/                   # claim-evidence, numeric, citation audit
├── review/                  # review report + revisions
└── export/                  # paper.docx, slides.pptx
```

## 5. MCP Layer (tool & skill & plugin)

### Tools (MCP server, Python)

| Tool | Function |
|---|---|
| `search_web` / `search_web_multi` | multi-engine web search (Tavily/Exa/SearXNG) |
| `search_literature` | OpenAlex, Semantic Scholar, arXiv, CrossRef, IEEE |
| `fetch_fulltext` | download open-access PDFs + text extraction |
| `verify_citation` | verify DOI/arXiv/title |
| `run_analysis` | execute sandboxed Python (pandas) → metrics.json |
| `make_figure` | matplotlib/plotly → SVG+PDF+PNG, save the script |
| `make_table` | data → booktabs/Markdown tables |
| `compile_tex` | tectonic/pdflatex + bibtex, return structured errors |
| `export_docx` / `export_pptx` | pandoc + python-pptx |
| `plagiarism_style_check` | paraphrase pass + similarity score |

### Skills (`SKILL.md`, lazy-loaded, nano-scientist pattern)

`deep-research`, `prisma-review`, `paper-neurips`, `paper-ieee`, `journal-elsarticle`, `figures-publication`, `paraphrase-academic`, `citation-audit`, `peer-review-sim`.

External plugins: anyone can add a new MCP server (for example, a Notion/Zotero connector) without changing the core, through the `mcp_servers.yaml` configuration.

## 6. Repository Source → Module Map

| Repository | Contribution to the module |
|---|---|
| [open_deep_research](https://github.com/langchain-ai/open_deep_research) | summarizer→researcher→compressor→report pattern, model/search configuration |
| [LongCat-DeepResearch](https://github.com/meituan-longcat/LongCat-DeepResearch) | ResearchSpec, section agents, global-to-local revision |
| [nano-scientist](https://github.com/AI4Scientist/nano-scientist) | `SKILL.md` skills, budget-first loop, compile+FixTeX loop |
| [FOREST](https://github.com/mikamikasuki/forest) | editable research graph, data→figure→manuscript binding |
| [AutoResearchClaw](https://github.com/Upcreat/AutoResearchClaw) | 23-stage pipeline, 4-layer citation verification, anti-fabrication |
| [AutoPaperLab](https://github.com/StevenWang-CY/AutoPaperLab) | integrity gates (citation/numeric/claim), audit trail |
| [PaperOrchestra](https://github.com/google-research/paper-orchestra) | plotting agent, outline→section writing orchestration |
| [PARIS](https://github.com/ChristopheCruz/PARIS) | PRISMA, quality score, Elsevier DOCX + PPTX export |
| [hoolulu/deep-research](https://github.com/hoolulu/deep-research) | format skill, quick/standard/deep tiers, clickable citations |
| [spark-to-paper-skills](https://github.com/Spark-To-Paper-Skills/spark-to-paper-skills) | deterministic gates, template-agnostic venue system |

## 7. Implementation Roadmap

| Phase | Deliverable | Estimated effort |
|---|---|---|
| F1: Core MCP + Orchestrator | basic MCP server (search, fetch, compile), end-to-end `report` pipeline, md+pdf output | foundation, approximately 2-3 weeks |
| F2: Paper mode | conference LaTeX templates, figures/tables from data, integrity gates, review loop | approximately 2-3 weeks |
| F3: Journal mode | PRISMA workflow, quality scoring, DOCX+PPTX export | approximately 1-2 weeks |
| F4: Web UI | chat + run dashboard + Figure Studio + graph editor | approximately 3-4 weeks |
| F5: Extensions | MCP plugin marketplace, multilingual paraphrasing, budget/cost tracker | ongoing |

## 8. Risks & Mitigation

| Risk | Mitigation |
|---|---|
| Hallucinated citations | 4-layer verification + never-silent-drop (stub `@misc` + audit flag) |
| Fabricated numbers | numeric gate: numbers must be mapped to artifacts |
| LLM costs spiral | budget-first loop like nano-scientist + `cost_log.json` per step |
| Malicious experiment code | isolated sandbox (Docker), package deny-list |
| LaTeX compilation failure | structured compile+fix loop (maximum retries) + Tectonic fallback |
| Unnatural style/paraphrasing | paraphrase pass + adversarial style reviewer |
