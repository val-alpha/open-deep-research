# Blueprint: All-in-One Autonomous Research Agent

Sistem terpadu yang menggabungkan pola terbaik dari repo referensi: `open_deep_research`, `LongCat-DeepResearch`, `nano-scientist`, `FOREST`, `AutoResearchClaw`, `PaperOrchestra`, dan `PARIS`.

## 1. Visi

Satu platform berbasis web yang dikendalikan AI agent, dengan **MCP sebagai lapisan tool/skill/plugin**, mampu:

1. **Deep research**: multi-hop web research, laporan bersitasi.
2. **Riset penelitian**: literature review, sintesis gap, hipotesis, (opsional) eksperimen komputasi.
3. **Paper conference**: LaTeX siap submit (NeurIPS/ICML/ICLR/IEEE).
4. **Jurnal/sistematik**: struktur PRISMA, export elsarticle/Elsevier DOCX.
5. **Pipeline data profesional**: data → tabel → gambar (matplotlib/TikZ/SVG) → tertanam ke manuscript, semua klaim terikat ke artefak.
6. **Export multi-format**: Markdown + LaTeX/PDF + DOCX + PPTX, bahasa parafrais rapi.

## 2. Arsitektur Tingkat Tinggi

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

### Komponen

| Komponen | Peran | Teknologi |
|---|---|---|
| Web Interface | Chat + progres run + editor research graph (seperti FOREST) + Figure Studio | React/Vite, SSE/WebSocket |
| Agent Orchestrator | Pipeline utama: plan → riset per-section → assemble → revise → review loop | Python, LangGraph (atau pola PocketFlow ringan ala nano-scientist) |
| MCP Server | Semua kemampuan diekspos sebagai MCP tools + skill `SKILL.md` yang lazy-load | MCP (Python SDK) |
| Artifact Store | Setiap stage menulis artefak + manifest; klaim terikat ke artefak sumber | SQLite/Postgres + file `runs/<run_id>/` |
| Export Engine | LaTeX (tectonic/pdflatex) → PDF; pandoc → DOCX (CSL jurnal); python-pptx → PPTX | Tectonic, Pandoc, python-pptx |

## 3. Pipeline Utama (dipadukan dari semua repo)

```mermaid
flowchart TD
  A["Input\n(topik / brief / data)"] --> B["Scoping & Routing\n(laporan vs paper vs jurnal)"]
  B --> C["Planning\n(planner + judge + critic -> ResearchSpec)"]
  C --> D["Retrieval\n(web + OpenAlex + Semantic Scholar + arXiv + CrossRef)"]
  D --> E["Section Agents\n(riset & tulis per-bagian, konteks terpisah)"]
  E --> F["Synthesis & Paraphrase\n(tables, figures, anti-plagiarism)"]
  F --> G["Integrity Gates\n(citation, numeric, claim-evidence)"]
  G --> H["Review Loop\n(peer-review agents -> revisi)"]
  H --> I["Export\n(md, tex, pdf, docx, pptx)"]
  G -- gagal --> E
  H -- major comment --> E
```

### Detail per stage

1. **Scoping & Routing**: klasifikasikan permintaan ke 3 mode (seperti `Initializer` nano-scientist, zero LLM call): `report` (deep research), `paper` (conference), `journal` (sistematik/PRISMA). Mode menentukan outline, gates, dan template export.
2. **Planning**: multi-planner + judge + critic menghasilkan *ResearchSpec* yang dapat dieksekusi (pola LongCat). Spec = daftar section, sumber wajib, rubrik mutu, budget.
3. **Retrieval**: MCP tools `search_web`, `search_openalex`, `search_s2`, `search_arxiv`, `fetch_fulltext`, `verify_doi`. 3-level dedup (DOI → arXiv ID → judul, pola PARIS).
4. **Section Agents**: satu agent per section dengan konteks sendiri (hindari context crowding); hasil ditulis ke artefak, bukan chat history.
5. **Synthesis & Paraphrase**: tabulasi data → tabel booktabs; plotting agent menghasilkan figure dari data nyata (matplotlib → SVG/PDF, atau TikZ); paraphrase pass untuk gaya rapi + deteksi kemiripan.
6. **Integrity Gates** (pola AutoPaperLab/AutoResearchClaw):
   - *Citation gate*: setiap `\cite{}` ada di `references.bib` terverifikasi CrossRef/arXiv; sitasi gagal → pulihkan via title lookup, bukan dibuang diam-diam.
   - *Numeric gate*: setiap angka di Results dipetakan ke record hasil/data.
   - *Claim-evidence gate*: klaim diklasifikasikan (supported / assumption / speculation).
7. **Review Loop**: reviewer agent adversarial (multi-perspektif), major comments → kembali ke section agent, loop sampai dry atau budget habis.
8. **Export**: Markdown → LaTeX (template konfigurabel) → PDF; pandoc+CSL → DOCX; slide ringkasan → PPTX.

## 4. Struktur Output per Run

```text
runs/<run_id>/
├── run_manifest.json        # status stage + honesty verdict
├── spec/                    # ResearchSpec (outline, rubrik)
├── literature/              # sumber, verifikasi, references.bib
├── data/                    # CSV/JSON yang dikumpulkan/disuplai
├── analysis/                # notebook/script + metrics.json
├── figures/                 # fig*.svg/pdf/png + script reproduksi
├── sections/                # draf per-section (md)
├── manuscript/              # paper.md, paper.tex, paper.pdf
├── audit/                   # claim-evidence, numeric, citation audit
├── review/                  # review report + revisi
└── export/                  # paper.docx, slides.pptx
```

## 5. Lapisan MCP (tool & skill & plugin)

### Tools (MCP server, Python)

| Tool | Fungsi |
|---|---|
| `search_web` / `search_web_multi` | pencarian web multi-engine (Tavily/Exa/SearXNG) |
| `search_literature` | OpenAlex, Semantic Scholar, arXiv, CrossRef, IEEE |
| `fetch_fulltext` | unduh PDF open-access + ekstraksi teks |
| `verify_citation` | verifikasi DOI/arXiv/title |
| `run_analysis` | eksekusi Python sandbox (pandas) → metrics.json |
| `make_figure` | matplotlib/plotly → SVG+PDF+PNG, simpan script |
| `make_table` | data → tabel booktabs/Markdown |
| `compile_tex` | tectonic/pdflatex + bibtex, kembalikan error terstruktur |
| `export_docx` / `export_pptx` | pandoc + python-pptx |
| `plagiarism_style_check` | paraphrase pass + skor kemiripan |

### Skills (SKILL.md, lazy-load, pola nano-scientist)

`deep-research`, `prisma-review`, `paper-neurips`, `paper-ieee`, `journal-elsarticle`, `figures-publication`, `paraphrase-academic`, `citation-audit`, `peer-review-sim`.

Plugin eksternal: siapa pun bisa menambah MCP server baru (mis. connector Notion/Zotero) tanpa mengubah core, cukup lewat config `mcp_servers.yaml`.

## 6. Peta Sumber Repo → Modul

| Repo | Kontribusi ke modul |
|---|---|
| [open_deep_research](https://github.com/langchain-ai/open_deep_research) | pola summarizer→researcher→compressor→report, konfigurasi model/search |
| [LongCat-DeepResearch](https://github.com/meituan-longcat/LongCat-DeepResearch) | ResearchSpec, section agents, global-to-local revision |
| [nano-scientist](https://github.com/AI4Scientist/nano-scientist) | skill SKILL.md, budget-first loop, compile+FixTeX loop |
| [FOREST](https://github.com/mikamikasuki/forest) | research graph editable, binding data→figure→manuscript |
| [AutoResearchClaw](https://github.com/Upcreat/AutoResearchClaw) | 23-stage pipeline, 4-layer citation verification, anti-fabrication |
| [AutoPaperLab](https://github.com/StevenWang-CY/AutoPaperLab) | integrity gates (citation/numeric/claim), audit trail |
| [PaperOrchestra](https://github.com/google-research/paper-orchestra) | plotting agent, outline→section writing orchestration |
| [PARIS](https://github.com/ChristopheCruz/PARIS) | PRISMA, quality score, export DOCX Elsevier + PPTX |
| [hoolulu/deep-research](https://github.com/hoolulu/deep-research) | format skill, tier quick/standard/deep, sitasi klik-able |
| [spark-to-paper-skills](https://github.com/Spark-To-Paper-Skills/spark-to-paper-skills) | deterministic gates, template-agnostic venue system |

## 7. Roadmap Implementasi

| Fase | Hasil | Estimasi usaha |
|---|---|---|
| F1: Core MCP + Orchestrator | MCP server dasar (search, fetch, compile), pipeline `report` end-to-end, output md+pdf | fondasi, ±2-3 minggu |
| F2: Paper mode | template LaTeX konferensi, figures/tables dari data, integrity gates, review loop | ±2-3 minggu |
| F3: Jurnal mode | PRISMA workflow, quality scoring, export DOCX+PPTX | ±1-2 minggu |
| F4: Web UI | chat + run dashboard + Figure Studio + graph editor | ±3-4 minggu |
| F5: Ekstensi | plugin marketplace MCP, multi-bahasa parafrais, budget/cost tracker | berkelanjutan |

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Halusinasi sitasi | 4-layer verification + never-silent-drop (stub `@misc` + tanda audit) |
| Angka karangan | numeric gate: angka wajib dipetakan ke artefak |
| Biaya LLM membengkak | budget-first loop ala nano-scientist + cost_log.json per step |
| Kode eksperimen berbahaya | sandbox terisolasi (Docker), deny-list paket |
| Kompilasi LaTeX gagal | loop compile+fix terstruktur (max retry) + fallback Tectonic |
| Gaya/parafrais kurang natural | paraphrase pass + adversarial style reviewer |