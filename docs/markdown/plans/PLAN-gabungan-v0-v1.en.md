# Combined OmniResearch v0 and v1 Plan

## Status and method

- This document is the result of merging two plans, not evidence that the features have been implemented.
- v0 was taken from the v0 blueprint and the duplicate `docs/markdown/plans/PLAN.md`.
- v1 was mapped to `docs/pdf/plans/full-plan-omniresearch-all-in-one-autonomous-research-agent.pdf` because no file named `v1` exists.
- Scanning was performed by subagents `scan-v0` and `scan-v1`.
- The original files are retained. This combined document is a paraphrase and contains no U+2014 characters.
- HTTP statuses reported by the subagents only indicate availability at the time of checking, not validation of content, licenses, versions, or the correctness of contribution claims.

## 1. Objectives and principles

### 1.1 Objectives

1. Produce deep research with a cited report and an evidence trail.
2. Support literature reviews, gap identification, hypotheses, and data analysis.
3. Produce conference papers that can be compiled using a venue template.
4. Support journals and systematic reviews with a PRISMA workflow and Elsevier export.
5. Connect data, tables, figures, and manuscripts through reproducible artifacts.
6. Provide a Web UI, AI agent, and MCP that can be extended by third-party plugins.
7. Provide clean, multilingual academic paraphrasing without sacrificing accuracy.

### 1.2 Principles

- Artifact-first: each stage writes artifacts and a manifest rather than relying on chat history.
- Evidence binding: numbers, figures, and claims must have a trace to a source or data.
- Budget-first: each run has token and cost limits and a hard stop.
- Modular skills: each capability is packaged as `SKILL.md` with lazy loading.
- MCP-first: internal tools and external plugins are exposed through MCP.
- Honest reporting: stage failures are recorded as they occur, and dry runs are labeled.
- Reproducibility: scripts, data, figures, and export results can be traced back.
- Security by design: secrets, sandboxing, plugin supply chain, and privacy are treated as mandatory controls.

## 2. Scope and modes

| Mode | Primary function | Primary output |
|---|---|---|
| `report` | Deep research and cited reports | Markdown, PDF, and audit artifacts |
| `paper` | Conference paper with data, figures, and tables | TeX, PDF, figures, tables, and audit |
| `journal` | Journals and systematic reviews | PRISMA flow, elsarticle, DOCX, PPTX, and audit |

Routing can be performed from the input without an LLM call, with a manual override. The mode determines the outline, gates, template, and pipeline path.

## 3. Canonical architecture

| Component | Responsibility | Mentioned stack |
|---|---|---|
| Web UI | Chat, run progress, dashboard, graph editor, Figure Studio, audit viewer, and export | React, TypeScript, Vite, SSE, WebSocket |
| API Gateway | REST, streaming, simple authentication, and job queue | FastAPI, Uvicorn, optional Redis |
| Agent Orchestrator | Routing, planning, stage graph, gate, budget, checkpoint, and review | Python, LangGraph or PocketFlow |
| Section Agents | Literature, writer, reviewer, plotter, and exporter | Python and LLM API |
| MCP Server `omni-core` | Internal tools, skill lazy loading, and external plugins | MCP Python SDK |
| Artifact Store | Run, stage, artifact, source, claim, figure, and review | SQLite or Postgres |
| Export Engine | TeX compilation and document conversion | Tectonic, pdflatex, Pandoc, python-pptx |
| Sandbox | Isolated execution of analysis code | Docker and package deny-list |

## 4. ResearchSpec and data model

### 4.1 ResearchSpec

ResearchSpec contains:

- `run_id`, `mode`, `topic`, `language`, and `venue`.
- A list of sections with `id`, `title`, `word_target`, and `depends_on`.
- `required_sources` with the minimum number of papers and permitted databases.
- `rubric` for novelty, evidence, and clarity.
- `budget` with USD and token limits.
- `gates` for citation, numeric, claim-evidence, and result-fitness.

The example budget in v1, such as `$5.0` and `4000000` tokens, is an example target, not a measured result. These values need to be reconciled with cost estimates and the number of model calls.

### 4.2 Tables and artifacts

| Table or artifact | Minimum content |
|---|---|
| `runs` | id, mode, status, venue, budget, spent, and timestamp |
| `stages` | run_id, name, status done/failed/skipped, error, and timestamp |
| `artifacts` | run_id, path, kind, SHA-256, and creating stage |
| `sources` | run_id, DOI, arXiv ID, title, venue, year, verified, and fulltext path |
| `claims` | run_id, section, text, kind, and evidence artifact |
| `figures` | run_id, path, script path, data artifact, and caption |
| `reviews` | run_id, reviewer, severity, section, comment, and resolved |
| `run_manifest.json` | Stage status, honesty verdict, error, and artifact links |
| `cost_log.json` | Cost and tokens per stage with the calculation basis |
| `references.bib` | Canonical references and verification status |
| `metrics.json` | Analysis results and data provenance |
| `mcp_servers.yaml` | External MCP plugin configuration |

## 5. Canonical pipeline

The canonical pipeline uses stages S0 through S15. The v0 claims of 23 stages or 9 stages must be explicitly mapped before they are used as an implementation contract.

| Stage | Activity | Control or output |
|---|---|---|
| S0 | Routing | Mode and manual override |
| S1 | Scoping problem tree | Scope and research questions |
| S2 | Planning | ResearchSpec from planner, judge, and critic |
| S3 | Literature Collect | Source metadata and deduplication |
| S4 | Screening | Relevance scores and source quotas |
| S5 | Knowledge Extract | Knowledge cards with provenance |
| S6 | Synthesis | Finding clusters, gaps, and hypotheses |
| S7 | Data and Analysis | Optional for report, mandatory when data exists for paper |
| S8 | Figures and Tables | Figures and tables from traceable data |
| S9 | Section Writing | Draft per section with separate context |
| S10 | Assemble | `paper.md` or `paper.tex` |
| S11 | Integrity Gates | Citation, numeric, claim-evidence, and result-fitness |
| S12 | Review Loop | Adversarial reviewer, maximum three rounds |
| S13 | Style and Paraphrase | Academic style, similarity check, and mandatory pass `omni-natural-writing` |
| S14 | Export | Markdown, TeX, PDF, DOCX, and PPTX |
| S15 | Archive | Final manifest, cost log, and summary |

### 5.1 Mode rules

- Report may skip S7 and S8 if there is no data, but must still pass S11 through S15.
- Paper requires S7 and S8 and all gates.
- Journal adds strict PRISMA screening, a flow diagram, and a quality score.
- Gate failure must not be silently discarded. Reference stubs must be marked as unverified.
- A major review comment returns to the related section, rather than rewriting the entire document without control.

## 6. Functional specification

| ID | Feature | Brief description |
|---|---|---|
| FR-01 | Mode routing | report, paper, or journal with manual override |
| FR-02 | Planning | Multi-planner, judge, and critic form ResearchSpec |
| FR-03 | Multi-source retrieval | Configurable web and literature databases |
| FR-04 | Fulltext fetch | Download open access PDFs and save text to `literature/` |
| FR-05 | Section agents | One agent per section with separate context |
| FR-06 | Synthesis | Finding clusters, gaps, and comparative tables |
| FR-07 | Figure pipeline | Data to SVG, PDF, PNG, and reproduction script |
| FR-08 | Table pipeline | Data to booktabs, Markdown, and CSV |
| FR-09 | Paraphrase and style | Academic style, multilingual support, and similarity score |
| FR-10 | Citation verification | Verify arXiv, DOI, title match, and relevance |
| FR-11 | Integrity gates | Citation, numeric, claim-evidence, and result-fitness |
| FR-12 | Review loop | Adversarial reviewer and revision of related sections |
| FR-13 | Export | Markdown, TeX, PDF, DOCX, PPTX, and optional slides or poster |
| FR-14 | Web UI | Chat, dashboard, graph editor, Figure Studio, and audit viewer |
| FR-15 | Budget tracker | Cost log, remaining estimate, and hard stop |
| FR-16 | Plugin registry | External MCP configuration and skills from the user folder |
| FR-17 | Resume and checkpoint | Continue a run from the latest manifest |
| FR-18 | Multi-venue template | Template per venue without changing core code |

## 7. MCP tools and identifier migration

The following identifiers are the proposed contract resulting from the merge. Aliases must be documented before implementation so that old names are not lost.

| Canonical tool | Alias or v0 name | Function |
|---|---|---|
| `search_web` | `search_web_multi` | Multi-engine web search |
| `search_literature` | `search_openalex`, `search_s2`, `search_arxiv` | Literature retrieval and paper metadata |
| `fetch_fulltext` | No clear alias | Download and extraction of open access fulltext |
| `verify_citation` | `verify_doi` | Verify DOI, arXiv, or title |
| `run_analysis` | Pandas mentioned in v0 | Execute analysis and produce `metrics.json` |
| `make_figure` | No clear alias | Produce a figure and reproduction script |
| `make_table` | No clear alias | Produce booktabs, Markdown, and CSV tables |
| `compile_tex` | BibTeX mentioned in v0 | Compile TeX and structured errors |
| `export_docx` | No clear alias | DOCX export with CSL |
| `export_pptx` | No clear alias | PPTX export |
| `style_check` | `plagiarism_style_check` | Similarity score and style suggestions |
| `budget_status` | No clear alias | Remaining tokens and USD |

Decisions that still need validation:

- Whether `search_openalex`, `search_s2`, and `search_arxiv` become separate tools or aliases of `search_literature`.
- Whether pandas and BibTeX remain canonical dependencies for `run_analysis` and `compile_tex`.
- How the `result-fitness gate` is incorporated consistently into S11 and ResearchSpec.

## 8. Skills and venues

All following skills are artifacts designed by the plan, not evidence that external skills are already available.

| Skill | Origin | Function |
|---|---|---|
| `deep-research` | v0 and v1 | In-depth research and cited reports |
| `prisma-review` | v0 and v1 | Systematic review and PRISMA |
| `paper-neurips` | v0 | NeurIPS template and writing |
| `paper-ieee` | v0 | IEEE template and writing |
| `paper-conference` | v1 | General conference paper writing |
| `journal-elsarticle` | v0 and v1 | elsarticle manuscript and export |
| `figures-publication` | v0 and v1 | Publication-quality figures |
| `paraphrase-academic` | v0 and v1 | Academic paraphrasing |
| `citation-audit` | v0 and v1 | Citation audit |
| `peer-review-sim` | v0 and v1 | Peer review simulation |
| `slides-poster` | v1 | Slides and posters |
| `omni-natural-writing` | internal project | Mandatory pass for clarity, concision, and naturalness before export |

The venue matrix that needs to be resolved:

- NeurIPS can use `paper-neurips` and `paper-conference`.
- IEEE can use `paper-ieee` and `paper-conference`.
- ICML and ICLR require explicit template and skill mapping.
- Elsevier uses `journal-elsarticle` and the appropriate CSL.

## 9. Source register

### 9.1 Reference repositories from v0

The subagent report records that all following URLs responded with HTTP 200 at the time of scanning. That response does not prove licenses, versions, or the correctness of contribution claims.

| Repository | URL | Contribution claimed in the plan |
|---|---|---|
| `open_deep_research` | https://github.com/langchain-ai/open_deep_research | Summarizer, researcher, compressor, and report patterns |
| `LongCat-DeepResearch` | https://github.com/meituan-longcat/LongCat-DeepResearch | ResearchSpec, section agents, and global-to-local revision |
| `nano-scientist` | https://github.com/AI4Scientist/nano-scientist | SKILL.md, budget-first loop, and compile plus FixTeX |
| `FOREST` | https://github.com/mikamikasuki/forest | Research graph and binding data to figures and manuscript |
| `AutoResearchClaw` | https://github.com/Upcreat/AutoResearchClaw | Pipeline, citation verification, and anti-fabrication |
| `AutoPaperLab` | https://github.com/StevenWang-CY/AutoPaperLab | Integrity gates and audit trail |
| `PaperOrchestra` | https://github.com/google-research/paper-orchestra | Plotting agent and section writing orchestration |
| `PARIS` | https://github.com/ChristopheCruz/PARIS | PRISMA, quality score, Elsevier DOCX, and PPTX |
| `hoolulu/deep-research` | https://github.com/hoolulu/deep-research | Skill format, research tiers, and clickable citations |
| `spark-to-paper-skills` | https://github.com/Spark-To-Paper-Skills/spark-to-paper-skills | Deterministic gates and venue template system |

Verification notes:

- The v0 scan reports that canonical PARIS points to `lamae-lab/PARIS`; the canonical URL needs to be confirmed before use as a final reference.
- No commit SHA, tag, license, file path, or section supports each contribution claim yet.
- The v0 introduction mentions seven repositories, whereas the register contains ten. `AutoPaperLab`, `hoolulu/deep-research`, and `spark-to-paper-skills` must remain included.

### 9.2 Databases, APIs, storage, and plugins

Deep research with Exa has found official URLs and documentation for academic sources. The following summary becomes the entry point for the research agent. Endpoint patterns, authentication, rate limits, and licenses are detailed in section 16.

| Source | Official homepage | Official documentation | Role and status |
|---|---|---|---|
| OpenAlex | https://openalex.org/ | https://help.openalex.org/api/ | Metadata, citations, PDF, and TEI; the fulltext content API requires an API key |
| Semantic Scholar | https://www.semanticscholar.org/ | https://www.semanticscholar.org/product/api and https://api.semanticscholar.org/api-docs | Metadata, citations, references, and full-document |
| arXiv | https://arxiv.org/ | https://info.arxiv.org/help/api/user-manual.html | Preprints, metadata, versions, and PDF |
| CrossRef | https://www.crossref.org/ | https://www.crossref.org/documentation/retrieve-metadata/rest-api/ | DOI metadata and works; not a guarantee of fulltext |
| DataCite | https://datacite.org/ | https://support.datacite.org/docs/rest-api | DOI metadata and harvesting |
| IEEE Xplore | https://ieeexplore.ieee.org/ | https://developer.ieee.org/docs/ | Metadata and licensed fulltext with an API key |
| PubMed | https://pubmed.ncbi.nlm.nih.gov/ | https://www.ncbi.nlm.nih.gov/books/NBK25500/ | Biomedical metadata through E-utilities; addition outside the original plan |
| PubMed Central | https://pmc.ncbi.nlm.nih.gov/ | https://pmc.ncbi.nlm.nih.gov/tools/developers/ | Biomedical fulltext with per-article licenses; addition outside the original plan |
| Europe PMC | https://europepmc.org/ | https://europepmc.org/RestfulWebService | Metadata, fullTextXML, references, and citations; addition outside the original plan |
| DOAJ | https://doaj.org/ | https://doaj.org/api/docs | Journal and open access article metadata; not a fulltext repository |
| Unpaywall | https://unpaywall.org/ | https://unpaywall.org/products/api | OA status per DOI; search and old snapshots have changed |
| OpenCitations | https://opencitations.net/ | https://api.opencitations.net/index/v2 and https://opencitations.net/querying/ | Citation graph and bibliographic metadata |
| CORE | https://core.ac.uk/ | https://api.core.ac.uk/docs/v3 | Repository discovery and fulltext; access and license need confirmation |
| BASE | https://www.base-search.net/ | https://api.base-search.net/ and https://oai.base-search.net/ | Cross-repository discovery; requires API key approval or IP |
| Zotero | https://www.zotero.org/ | https://www.zotero.org/support/dev/web_api/v3/ | User library and metadata, not a public journal database |
| Notion MCP | https://developers.notion.com/guides/mcp/overview | https://developers.notion.com/guides/mcp/get-started-with-mcp | Workspace plugin, not a paper source; hosted endpoint https://mcp.notion.com/mcp |
| Google Drive | https://developers.google.com/workspace/drive/api/guides/about-sdk | https://developers.google.com/workspace/drive/api/guides/configure-mcp-server | Access to user-permitted files, not paper discovery |

Tavily, Exa, SearXNG, LLM providers, SQLite, Postgres, and Redis are not the focus of this academic deep research. Their URLs, endpoints, versions, and authentication requirements remain in the verification backlog.

### 9.3 Templates, methodologies, and other identifiers

The following URLs separate data sources from methodologies, templates, benchmarks, and plugins.

| Item | Official URL found | Category and usage limits |
|---|---|---|
| PRISMA | https://www.prisma-statement.org/ and https://www.prisma-statement.org/prisma-2020 | Systematic review methodology, not a paper source |
| PRISMA statement | https://www.prisma-statement.org/prisma-2020-statement and https://doi.org/10.1136/bmj.n71 | Official statement |
| PRISMA checklist and flow | https://www.prisma-statement.org/prisma-2020-checklist and https://www.prisma-statement.org/prisma-2020-flow-diagram | Review reporting tools |
| PRISMA explanation | https://www.prisma-statement.org/prisma-2020-explanation-elaboration and https://doi.org/10.1136/bmj.n160 | Methodology explanation |
| DeepResearchBench | https://deepresearch-bench.github.io/ | Project benchmark, not a general paper corpus |
| DeepResearchBench paper | https://arxiv.org/abs/2506.11763 | Benchmark paper |
| DeepResearchBench repository | https://github.com/Ayanami0730/deep_research_bench | Project repository |
| DeepResearchBench dataset | https://huggingface.co/datasets/muset-ai/DeepResearch-Bench-Dataset | Evaluation dataset; viewer reported to have issues |
| elsarticle | https://www.ctan.org/pkg/elsarticle and https://ctan.org/tex-archive/macros/latex/contrib/elsarticle | Elsevier LaTeX template, not a paper source |
| elsarticle README | https://tug.ctan.org/macros/latex/contrib/elsarticle/README | Package documentation |
| elsarticle repository | https://github.com/STM-Document-Engineering/elsarticle | Repository found; official status as an Elsevier repository has not been verified |
| CSL | https://citationstyles.org/ | Citation format project |
| CSL styles | https://github.com/citation-style-language/styles/ | Official CSL style repository |
| Elsevier Harvard CSL | https://github.com/citation-style-language/styles/blob/master/elsevier-harvard.csl | Bibliography style, not a paper source |
| NeurIPS | https://neurips.cc/Conferences/2026/CallForPapers and https://neurips.cc/Conferences/2026/MainTrackHandbook | Conference template and rules |
| NeurIPS style example | https://neurips.cc/Conferences/2023/PaperInformation/StyleFiles | Style file examples; the 2026 ZIP has not been verified |
| ICML | https://icml.cc/Conferences/2026/AuthorInstructions and https://icml.cc/Conferences/2025/AuthorInstructions | Official author instructions |
| ICML example | https://media.icml.cc/Conferences/ICML2026/Styles/example_paper.pdf | Official example paper |
| ICML 2025 ZIP | https://media.icml.cc/Conferences/ICML2025/Styles/icml2025.zip | URL listed in official documentation; ZIP contents have not been read |
| ICLR | https://iclr.cc/Conferences/2026/AuthorGuide | Official author guide |
| ICLR template | https://github.com/ICLR/Master-Template and https://github.com/ICLR/Master-Template/raw/master/iclr2026.zip | Template repository and archive |
| IEEE templates | https://www.ieee.org/conferences/publishing/templates and https://conferences.ieeeauthorcenter.ieee.org/write-your-paper/authoring-tools-and-templates/ | Conference proceedings templates, not IEEE Xplore |
| IEEE Overleaf gallery | https://www.overleaf.com/gallery/tagged/ieee-official | Third-party gallery linked by IEEE |

`VerifiedRegistry`, `FixTeX`, and `result-fitness gate` remain internal identifiers that need to be defined. CSL, booktabs, and TikZ still require canonical documentation and versions that have not been verified in this deep research.

### 9.4 Internal artifacts and configuration

Internal identifiers that must have a schema or example:

- `runs/<run_id>/`, `run_manifest.json`, `spec/`, `literature/`, `data/`, `analysis/`, `figures/`, `sections/`, `manuscript/`, `audit/`, `review/`, and `export/`.
- `source.json`, `data.csv`, `metrics.json`, `references.bib`, `cost_log.json`, and `mcp_servers.yaml`.
- `paper.md`, `paper.tex`, `paper.pdf`, `paper.docx`, and `slides.pptx`.
- `ResearchSpec`, `SKILL.md`, `templates/<venue>/template.json`, and `.tex` and `.cls` assets.

## 10. Security and governance

| Risk | Combined controls |
|---|---|
| Malicious LLM code | Docker without network, read-only except `runs/`, package deny-list, and timeout |
| Unauthorized web fetch | robots.txt, rate limit, and optional domain allowlist |
| Personal data | Do not send PII to an LLM provider without a flag and redaction log |
| Budget runaway | Hard stop in the orchestrator and remaining estimate per loop |
| Plugin supply chain | Package review, version pinning, and avoidance of uncontrolled execution through `npx -y` |
| Authentication and quota | Add access controls, quotas, and credential policies |
| License and dependency drift | Record source licenses, dependency versions, and the update process |
| Source availability | Record fallbacks and status when an API or repository is unavailable |

## 11. Testing strategy and acceptance criteria

| Layer | Coverage |
|---|---|
| Unit | ResearchSpec schema, deduplication, gate logic, and budget math |
| Integration | MCP tool with mock LLM and TeX compilation with broken fixtures |
| E2E golden runs | One report, one paper with synthetic data, and one mini PRISMA review |
| Audit test | Fake citations and fabricated numbers must be caught by the gate |
| Load | Five parallel runs for the queue and Artifact Store |
| Negative test | Claim without evidence, figure without data, sandbox escape, and failed export |

Acceptance criteria that must be measured before being claimed complete:

- Every claim has an evidence artifact.
- Every number has provenance to data or `metrics.json`.
- Citations are verified or have a clear stub status.
- Figures are generated from reproducible data.
- PDF, DOCX, and PPTX exports pass human preview.
- Thresholds for similarity, PRISMA quality, latency, and throughput still need to be determined.

## 12. Roadmap and estimate assumptions

The following estimates are planning targets, not commitments or measured results.

| Phase | v0 estimate | v1 estimate | Milestone |
|---|---|---|---|
| Foundation | 2 to 3 weeks | Weeks 1 to 3 | M1: Markdown and PDF report with citations verified after the gate |
| Paper mode | 2 to 3 weeks | Weeks 4 to 6 | M2: TeX and PDF paper passes gates with data-bound figures |
| Journal mode | 1 to 2 weeks | Weeks 7 to 8 | M3: mini systematic review becomes elsarticle PDF, DOCX, and slides |
| Web UI | 3 to 4 weeks | Weeks 9 to 12 | M4: full flow from the browser without CLI |
| Extensions | Continuous | Continuous | Plugins, multilingual support, benchmarks, and marketplace |

Assumptions not yet available:

- Team size, complexity, dependencies, parallelism, and buffer.
- Providers, models, token pricing, retries, and reviewer rounds for LLM costs.
- Terms and quotas for claims of free academic APIs.
- Engine, quota, and calculation for web search and VPS pricing specifications.

## 13. Combined risk register

| Risk | Canonical mitigation |
|---|---|
| Citation hallucination | Layered verification, title lookup recovery, and audit-marked `@misc` stubs |
| Fabricated numbers | Numeric gate and mapping to data artifacts |
| Brittle LaTeX compilation | Tectonic, structured repair loop, and test fixtures |
| Agent context overflow | Per-section context and tiered compression |
| Costs exceed the plan | Budget gate per loop and mandatory `cost_log` |
| Paraphrase quality | Style pass, adversarial reviewer, and similarity score |
| UI scope creep | UI after the engine works, CLI remains first-class |
| Authentication and quota | Access controls, quotas, and fallback |
| Data privacy | Redaction and prohibition of PII without a flag |
| License and dependency drift | Recording licenses and dependency versions |
| Source availability | Fallback and source status logging |
| PDF extraction fidelity | Visual verification and table and diagram tests |
| Review loop termination | Round limits and explicit stopping criteria |
| Venue template compliance | Venue matrix and canonical template reference |
| Plugin supply chain | Version pinning and package review before execution |

## 14. Open decisions and verification backlog

1. Choose one canonical stage count and map the v0 claims of 23 stages or 9 stages.
2. Explicitly label S11 in the integrity gates diagram.
3. Incorporate the `result-fitness gate` into S11 and ResearchSpec consistently.
4. Fix the phase 1 report path so M1 does not promise verified citations without passing the gate.
5. Create a venue matrix covering NeurIPS, ICML, ICLR, IEEE, and Elsevier.
6. Determine the canonical list of six databases mentioned in S3.
7. Document tool and skill migration from v0 to v1 without removing aliases.
8. Confirm the canonical PARIS URL and record the commit, tag, license, and supporting files for claims.
9. Complete endpoints and documentation for all APIs, plugins, and LLM providers.
10. Test Notion with an MCP handshake and authentication before assigning a status.
11. Reconcile the example budget with cost estimates and model call counts.
12. Perform a visual audit of the original PDF tables and diagrams.
13. Add implementation evidence, test results, run manifests, snapshots, and cost logs before claiming a phase is complete.
14. Cryptographically verify C2PA metadata if that provenance will be used as evidence.

## 15. Evidence boundaries

- The `scan-v0` and `scan-v1` reports form the basis for merging this document.
- No code, test result, CI result, or implementation was verified by this scanning.
- HTTP 200 only indicates a response at the time of checking.
- The limitations of PDF table and diagram extraction still need visual inspection.
- This combined file does not replace primary source verification for every technical claim.

## 16. Appendix: Exa deep research source register

### 16.1 Core academic APIs

#### OpenAlex

- Homepage: https://openalex.org/
- Documentation: https://help.openalex.org/api/ and https://help.openalex.org/api/authentication/
- Base API: `https://api.openalex.org`
- Search: `https://api.openalex.org/works?search={query}`
- DOI: `https://api.openalex.org/works/doi:{doi}` and `https://api.openalex.org/works?filter=doi:{doi}`
- arXiv ID: `https://api.openalex.org/works/arxiv:{arxiv_id}`
- Citations: `https://api.openalex.org/works?filter=cites:{work_id}&sort=publication_date:desc`
- References: `https://api.openalex.org/works/{id}/references`
- Fulltext PDF: `https://content.openalex.org/works/{work_id}.pdf?api_key=YOUR_KEY`
- Fulltext TEI: `https://content.openalex.org/works/{work_id}.grobid-xml?api_key=YOUR_KEY`
- Authentication and rate: basic queries can be used without a key; a free key increases the daily budget. The documentation reports 10 requests/second without a key, 30/second for a free or prepaid key, and 50/second for a member. The fulltext content API requires a key.
- License: metadata is stated as CC0. PDFs retain their original copyright, and the license must be checked through `best_oa_location.license`.

#### Semantic Scholar

- Homepage: https://www.semanticscholar.org/
- Documentation: https://www.semanticscholar.org/product/api and https://api.semanticscholar.org/api-docs
- Base Academic Graph: `https://api.semanticscholar.org/graph/v1`
- Search: `https://api.semanticscholar.org/graph/v1/paper/search?query={query}`
- Bulk search: `https://api.semanticscholar.org/graph/v1/paper/search/bulk?query={query}`
- Paper: `https://api.semanticscholar.org/graph/v1/paper/{paper_id}`
- Citations: `https://api.semanticscholar.org/graph/v1/paper/{paper_id}/citations`
- References: `https://api.semanticscholar.org/graph/v1/paper/{paper_id}/references`
- Full document: `https://api.semanticscholar.org/graph/v1/paper/{paper_id}/full-document`
- Supported IDs include Semantic Scholar SHA, `CorpusId:<id>`, `DOI:<doi>`, and `ARXIV:<id>`.
- Authentication and rate: some endpoints can be used without a key, but a key is recommended through the `x-api-key` header. The documentation reports an introductory rate of 1 RPS with a key and a shared unauthenticated limit that can be throttled.
- Fulltext: `full-document` returns text and layout blocks from PDF extraction, not the original PDF. Availability and license follow the PDF source.
- License: data may have CC BY-NC, ODC-BY, or third-party terms. Do not assume a reusable license for all content.

#### arXiv

- Homepage: https://arxiv.org/
- Documentation: https://info.arxiv.org/help/api/user-manual.html and https://info.arxiv.org/help/api/tou.html
- Query API: `http://export.arxiv.org/api/query?search_query={query}`
- Lookup ID: `http://export.arxiv.org/api/query?id_list={arxiv_ids}`
- Paging: `start` and `max_results` parameters, Atom XML response.
- PDF: a link in the Atom response such as `http://arxiv.org/pdf/<identifier>`.
- Rate and access: the legacy API is documented with a maximum of one request every three seconds and one connection at a time. The HTTPS endpoint and unauthenticated statement have not been explicitly verified.
- License: descriptive metadata is stated as CC0. E-prints remain subject to the copyright and license of each article.
- Citation graph through the arXiv API: `not verified`.

#### CrossRef

- Homepage: https://www.crossref.org/
- Documentation: https://www.crossref.org/documentation/retrieve-metadata/rest-api/ and https://api.crossref.org/swagger-ui/index.html
- Base API: `https://api.crossref.org/`
- Search: `https://api.crossref.org/works?query.bibliographic={query}`
- DOI: `https://api.crossref.org/works/{doi}`
- Registration agency: `https://api.crossref.org/works/{doi}/agency`
- Journal works: `https://api.crossref.org/journals/{issn}/works`
- Authentication and rate: public access without signup; the polite pool uses `mailto` or an `agent` header; Metadata Plus uses an API key. The documentation reports different limits for public, polite, and Metadata Plus.
- Fulltext and citation graph: `not verified`. Crossref provides metadata and deposited fulltext links, not a guarantee of fulltext download.
- License: bibliographic metadata and references are considered facts; Crossref-generated data is stated as CC0. Abstracts remain copyrighted by the publisher or author.

#### DataCite

- Homepage: https://datacite.org/
- Documentation: https://support.datacite.org/docs/rest-api and https://support.datacite.org/docs/rate-limit
- Production base: `https://api.datacite.org`
- Single DOI: `https://api.datacite.org/dois/{id}`
- List and search: `https://api.datacite.org/dois` and `https://api.datacite.org/dois?query={query}`
- Authentication and rate: public read is only for Findable DOIs; create, update, and the authenticated tier require an API key. The documentation reports 3000 requests/5 minutes for authenticated, 1000 for identified, and 500 for unidentified.
- Fulltext and citation graph: `not verified`.
- License: metadata harvesting is stated as CC0 according to the official documentation.

#### IEEE Xplore

- Homepage: https://ieeexplore.ieee.org/
- Developer portal: https://developer.ieee.org/
- Documentation: https://developer.ieee.org/docs/ and https://developer.ieee.org/getting_started
- Host API: `https://ieeexploreapi.ieee.org`
- Metadata search: `https://ieeexploreapi.ieee.org/api/v1/search/articles?parameter&apikey=`
- DOI metadata: `https://ieeexploreapi.ieee.org/api/v1/articles/doi/{DOI_Values}`
- Fulltext: `https://ieeexploreapi.ieee.org/api/v1/search/document/{id}/fulltext`
- Authentication: account registration and an API key are required for every query. The public rate limit has not been verified and is displayed at registration.
- License and access: Terms of Use restrict use, bulk presentation, content storage, robots, and harvesting. Fulltext may be open access or chargeable according to the subscription.
- Note: the official fulltext example uses HTTP, so the HTTPS scheme for that endpoint has not been verified.

### 16.2 Additional open access and fulltext sources

#### PubMed and NCBI E-utilities

- Homepage: https://pubmed.ncbi.nlm.nih.gov/
- Documentation: https://www.ncbi.nlm.nih.gov/books/NBK25500/ and https://www.ncbi.nlm.nih.gov/books/NBK25501/
- Base E-utilities: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/`
- Search PMID: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term={query}`
- Metadata summary: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={uid_list}`
- Record XML: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={uid}&retmode=xml`
- Citation matching: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/ecitmatch.cgi`
- Authentication and rate: without an API key, the maximum is 3 requests/second; with an NCBI API key, the default is 10 requests/second.
- License: abstracts and author or publisher material may remain copyrighted even though US government information is generally in the public domain.

#### PubMed Central

- Homepage: https://pmc.ncbi.nlm.nih.gov/
- Developer documentation: https://pmc.ncbi.nlm.nih.gov/tools/developers/
- OAI-PMH: `https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/`
- OAI GetRecord: `https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/?verb=GetRecord&identifier={oai_id}&metadataPrefix={prefix}`
- Documented metadata prefixes: `oai_dc`, `pmc_fm`, and `pmc` for fulltext XML if permission allows.
- BioC fulltext: `https://www.ncbi.nlm.nih.gov/research/bionlp/RESTful/pmcoa.cgi/BioC_xml/{ID}/unicode`
- ID Converter: `https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/?ids={ids}&format=json`
- Authentication and rate: OAI-PMH has a maximum of 3 requests/second and must not be concurrent. ID Converter requests `tool` and `email` parameters.
- License: varies per article. The PMC Open Access Subset is looser for reuse, but many articles remain copyrighted even though they are free to read.

#### Europe PMC

- Homepage: https://europepmc.org/
- REST documentation: https://europepmc.org/RestfulWebService
- Base REST: `https://www.ebi.ac.uk/europepmc/webservices/rest`
- Search: `https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={query}&format=json&resultType=core`
- References: `https://www.ebi.ac.uk/europepmc/webservices/rest/{source}/{id}/references`
- Citations: `https://www.ebi.ac.uk/europepmc/webservices/rest/{source}/{id}/citations`
- Full text XML: `https://www.ebi.ac.uk/europepmc/webservices/rest/{id}/fullTextXML`
- Searchable fields: `https://www.ebi.ac.uk/europepmc/webservices/rest/fields`
- Authentication and rate: some public endpoints were successfully tested without a key, but the numeric rate limit has not been verified.
- License: the open access subset uses Creative Commons or similar licenses; the majority of fulltext remains copyrighted. Bulk retrieval must use the official service.

#### DOAJ

- Homepage: https://doaj.org/
- API documentation: https://doaj.org/api/docs and https://doaj.org/api/v4/docs
- Base API: `https://doaj.org/api/`
- Search journals: `https://doaj.org/api/v4/search/journals/{query}`
- Search articles: `https://doaj.org/api/v4/search/articles/{query}`
- OAI-PMH: `https://doaj.org/oai.article?verb=ListRecords&metadataPrefix=oai_dc`
- Authentication and rate: public search succeeded without a key; the official rate is 2 requests/second with a limited burst.
- License: journal and article metadata is stated as a CC0 waiver. Fulltext remains subject to the publisher or repository license.

#### Unpaywall

- Homepage: https://unpaywall.org/
- API documentation: https://unpaywall.org/products/api and https://unpaywall.org/api/v2
- DOI lookup: `https://api.unpaywall.org/v2/{doi}?email={email}`
- Important response fields: `is_oa`, `oa_status`, `best_oa_location`, `oa_locations`, `url_for_landing_page`, `url_for_pdf`, and `license`.
- Changes: `GET /v2/search` was discontinued on 18 September 2026 and the semi-annual snapshot is no longer created. Use OpenAlex for search and snapshots.
- Authentication and rate: the `email` parameter, not an API key; the documentation reports 100000 calls/day.
- License: Terms of Service restrict reproduction and redistribution. The license of each OA copy must be read from `oa_locations[].license`.

#### OpenCitations

- Homepage: https://opencitations.net/
- Index API: `https://api.opencitations.net/index/v2`
- Meta API: `https://api.opencitations.net/meta/v1`
- References: `https://api.opencitations.net/index/v2/references/{id}`
- Citations: `https://api.opencitations.net/index/v2/citations/{id}`
- Citation count: `https://api.opencitations.net/index/v2/citation-count/{id}`
- Metadata: `https://api.opencitations.net/meta/v1/metadata/{ids}`
- SPARQL: `https://sparql.opencitations.net/index` and `https://sparql.opencitations.net/meta`
- Authentication and rate: optional access token; official rate is 180 requests/minute per IP.
- License: the OpenCitations dataset is stated as CC0; website text and documentation use CC BY 4.0.

#### CORE

- Homepage: https://core.ac.uk/
- API documentation: https://api.core.ac.uk/docs/v3
- Search works v3: `https://api.core.ac.uk/v3/search/works/?q={query}&limit={n}`
- Output: `https://api.core.ac.uk/v3/outputs/{id}`
- Access status: the endpoint was successfully called without a key in the subagent test, but the response contains `fullText: Not available for public API users.` One `downloadUrl` test produced HTTP 403.
- Authentication and rate: v2 and v3 documentation differ regarding API keys and quotas. Confirm directly before production implementation.
- License and fulltext: the original rightsholder still applies. Do not assume public metadata is public fulltext.

#### BASE

- Homepage: https://www.base-search.net/
- HTTP API: https://api.base-search.net/
- OAI-PMH: `http://oai.base-search.net/oai`
- OAI example: `http://oai.base-search.net/oai?verb=ListRecords&metadataPrefix=oai_dc`
- Relevant metadata fields: `oa`, `rightsnorm`, `link`, `doi`, `creator_id`, `collection`, `typenorm`, and `year`.
- Access status: the HTTP interface requires an API key through a form; OAI is restricted by IP. The `Identify` test produced HTTP 403 because the IP is not registered.
- Rate and license: the numeric rate limit and single dataset license have not been verified. BASE is only a viable option after access approval.

### 16.3 Plugins and user integrations

- Zotero: Web API v3 documentation at https://www.zotero.org/support/dev/web_api/v3/. Public libraries can be read without authentication; non-public libraries require an API key or OAuth. Full-Text Content and File Uploads are visible in the API index, but specific subpage URLs have not been verified.
- Notion MCP: hosted endpoint https://mcp.notion.com/mcp and documentation https://developers.notion.com/guides/mcp/overview. It uses OAuth 2.0 with PKCE; unauthenticated requests receive 401. Notion is not a paper source.
- Google Drive MCP: endpoints https://drivemcp.googleapis.com/mcp/v1 and https://drivemcp.googleapis.com/mcp/v1self. It requires a Google Cloud project and OAuth 2.0. Drive only accesses user-permitted files and is not paper discovery.

### 16.4 Integration rules for the research agent

1. Use OpenAlex and Semantic Scholar for metadata and the citation graph.
2. Use arXiv for preprints, versions, and PDFs.
3. Use CrossRef and DataCite for DOI metadata and registration agency.
4. Use IEEE Xplore only with an API key, subscription, and appropriate Terms of Use.
5. Use Europe PMC and PMC for metadata and biomedical fulltext whose license permits it.
6. Use DOAJ for journal and open access article metadata.
7. Use Unpaywall only for DOI-level OA status and OA locations, not search.
8. Use OpenCitations for the citation graph and bibliographic metadata.
9. Treat CORE and BASE as repository discovery options with access approval and license review first.
10. Save per article: `source_url`, `api_endpoint`, `retrieval_method`, `retrieval_date`, `license`, `oa_status`, `http_status`, `auth_required`, `rate_limit`, and `verification_status`.
11. Deduplicate by DOI, arXiv ID, PMID, PMCID, OpenAlex ID, and Semantic Scholar ID.
12. Do not equate free to read with an open license. Do not bulk crawl main websites, and comply with rate limits and Terms of Use.
13. Distinguish the statuses `documentation_verified`, `live_tested`, and `not_verified` for each connector.

## 17. Mandatory internal writing pipeline

Every draft manuscript, section, review comment, and export text must pass the project skill `omni-natural-writing` before integrity gates and export.

1. Create a draft with complete facts, numbers, and citations.
2. Run `omni-natural-writing` for clarity, concision, and naturalness.
3. Reverify facts, numbers, citations, and evidence.
4. Proceed to integrity gates, review, and export.

Concept references are available at `docs/markdown/references/natural-writing-references.md`. The references only provide inspiration and are not copied into the internal skill.

The `omni-natural-writing` skill is a planned internal project artifact, not a public skill that is installed.
