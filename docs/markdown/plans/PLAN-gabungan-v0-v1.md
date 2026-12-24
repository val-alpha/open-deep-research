# Plan Gabungan OmniResearch v0 dan v1

## Status dan metode

- Dokumen ini adalah hasil penggabungan dua plan, bukan bukti bahwa fitur sudah diimplementasikan.
- v0 diambil dari blueprint v0 beserta duplikat `docs/markdown/plans/PLAN.md`.
- v1 dipetakan ke `docs/pdf/plans/full-plan-omniresearch-all-in-one-autonomous-research-agent.pdf` karena tidak ada file bernama `v1`.
- Scanning dilakukan oleh sub agent `scan-v0` dan `scan-v1`.
- File asal tetap dipertahankan. Dokumen gabungan ini ditulis dengan parafrase dan tanpa karakter U+2014.
- Status HTTP yang dilaporkan sub agent hanya menunjukkan ketersediaan pada waktu pemeriksaan, bukan validasi isi, lisensi, versi, atau kebenaran klaim kontribusi.

## 1. Tujuan dan prinsip

### 1.1 Tujuan

1. Menghasilkan deep research dengan laporan bersitasi dan jejak bukti.
2. Mendukung literature review, identifikasi gap, hipotesis, dan analisis data.
3. Menghasilkan paper konferensi yang dapat dikompilasi pada template venue.
4. Mendukung jurnal dan systematic review dengan alur PRISMA serta export Elsevier.
5. Menghubungkan data, tabel, figure, dan manuscript melalui artefak yang dapat direproduksi.
6. Menyediakan Web UI, AI agent, dan MCP yang dapat diperluas oleh plugin pihak ketiga.
7. Memberikan parafrase akademik yang rapi dan multi-bahasa tanpa mengorbankan akurasi.

### 1.2 Prinsip

- Artifact-first: setiap tahap menulis artefak dan manifest, bukan mengandalkan chat history.
- Evidence binding: angka, figure, dan klaim wajib memiliki jejak ke sumber atau data.
- Budget-first: setiap run memiliki batas token dan biaya serta hard stop.
- Skill modular: setiap kemampuan dikemas sebagai `SKILL.md` dengan lazy loading.
- MCP-first: tool internal dan plugin eksternal diekspos melalui MCP.
- Honest reporting: kegagalan tahap dicatat apa adanya dan dry run diberi label.
- Reproducibility: script, data, figure, dan hasil export dapat ditelusuri kembali.
- Security by design: secrets, sandbox, plugin supply chain, dan privasi diperlakukan sebagai kontrol wajib.

## 2. Ruang lingkup dan mode

| Mode | Fungsi utama | Keluaran utama |
|---|---|---|
| `report` | Deep research dan laporan bersitasi | Markdown, PDF, dan artefak audit |
| `paper` | Paper konferensi dengan data, figure, dan tabel | TeX, PDF, figure, tabel, dan audit |
| `journal` | Jurnal dan systematic review | PRISMA flow, elsarticle, DOCX, PPTX, dan audit |

Routing dapat dilakukan tanpa panggilan LLM dari input, dengan override manual. Mode menentukan outline, gate, template, dan jalur pipeline.

## 3. Arsitektur kanonik

| Komponen | Tanggung jawab | Stack yang disebut |
|---|---|---|
| Web UI | Chat, progress run, dashboard, graph editor, Figure Studio, audit viewer, dan export | React, TypeScript, Vite, SSE, WebSocket |
| API Gateway | REST, streaming, autentikasi sederhana, dan job queue | FastAPI, Uvicorn, Redis opsional |
| Agent Orchestrator | Routing, planning, stage graph, gate, budget, checkpoint, dan review | Python, LangGraph atau PocketFlow |
| Section Agents | Literature, writer, reviewer, plotter, dan exporter | Python dan LLM API |
| MCP Server `omni-core` | Tool internal, skill lazy loading, dan plugin eksternal | MCP Python SDK |
| Artifact Store | Run, stage, artifact, source, claim, figure, dan review | SQLite atau Postgres |
| Export Engine | Kompilasi TeX dan konversi dokumen | Tectonic, pdflatex, Pandoc, python-pptx |
| Sandbox | Eksekusi kode analisis yang terisolasi | Docker dan deny-list paket |

## 4. ResearchSpec dan data model

### 4.1 ResearchSpec

ResearchSpec memuat:

- `run_id`, `mode`, `topic`, `language`, dan `venue`.
- Daftar section dengan `id`, `title`, `word_target`, dan `depends_on`.
- `required_sources` dengan jumlah minimum paper dan database yang diizinkan.
- `rubric` untuk novelty, evidence, dan clarity.
- `budget` dengan batas USD dan token.
- `gates` untuk citation, numeric, claim-evidence, dan result-fitness.

Contoh budget dalam v1 seperti `$5.0` dan `4000000` token adalah target contoh, bukan hasil pengukuran. Nilai tersebut perlu direkonsiliasi dengan estimasi biaya dan jumlah panggilan model.

### 4.2 Tabel dan artefak

| Tabel atau artefak | Isi minimum |
|---|---|
| `runs` | id, mode, status, venue, budget, spent, dan timestamp |
| `stages` | run_id, nama, status done/failed/skipped, error, dan timestamp |
| `artifacts` | run_id, path, kind, SHA-256, dan stage pembuat |
| `sources` | run_id, DOI, arXiv ID, title, venue, year, verified, dan fulltext path |
| `claims` | run_id, section, text, kind, dan evidence artifact |
| `figures` | run_id, path, script path, data artifact, dan caption |
| `reviews` | run_id, reviewer, severity, section, comment, dan resolved |
| `run_manifest.json` | Status tahap, honesty verdict, error, dan tautan artefak |
| `cost_log.json` | Biaya dan token per tahap beserta dasar perhitungan |
| `references.bib` | Referensi kanonik dan status verifikasi |
| `metrics.json` | Hasil analisis dan provenance data |
| `mcp_servers.yaml` | Konfigurasi plugin MCP eksternal |

## 5. Pipeline kanonik

Pipeline kanonik menggunakan stage S0 sampai S15. Klaim v0 tentang 23 stage atau 9 stage harus dipetakan secara eksplisit sebelum dipakai sebagai kontrak implementasi.

| Stage | Aktivitas | Kontrol atau keluaran |
|---|---|---|
| S0 | Routing | Mode dan override manual |
| S1 | Scoping problem tree | Ruang lingkup dan pertanyaan riset |
| S2 | Planning | ResearchSpec dari planner, judge, dan critic |
| S3 | Literature Collect | Metadata sumber dan deduplikasi |
| S4 | Screening | Skor relevansi dan kuota sumber |
| S5 | Knowledge Extract | Knowledge cards dengan provenance |
| S6 | Synthesis | Klaster temuan, gap, dan hipotesis |
| S7 | Data and Analysis | Opsional untuk report, wajib bila ada data untuk paper |
| S8 | Figures and Tables | Figure dan tabel dari data yang dapat ditelusuri |
| S9 | Section Writing | Draf per section dengan konteks terpisah |
| S10 | Assemble | `paper.md` atau `paper.tex` |
| S11 | Integrity Gates | Citation, numeric, claim-evidence, dan result-fitness |
| S12 | Review Loop | Reviewer adversarial, maksimum tiga putaran |
| S13 | Style and Paraphrase | Gaya akademik, pemeriksaan kemiripan, dan pass wajib `omni-natural-writing` |
| S14 | Export | Markdown, TeX, PDF, DOCX, dan PPTX |
| S15 | Archive | Manifest akhir, cost log, dan summary |

### 5.1 Aturan mode

- Report dapat melewati S7 dan S8 jika tidak ada data, tetapi tetap wajib melalui S11 sampai S15.
- Paper mewajibkan S7 dan S8 serta seluruh gate.
- Journal menambahkan screening PRISMA yang ketat, flow diagram, dan quality score.
- Kegagalan gate tidak boleh dibuang diam-diam. Stub referensi harus ditandai sebagai belum terverifikasi.
- Major review comment kembali ke section terkait, bukan menulis ulang seluruh dokumen tanpa kendali.

## 6. Spesifikasi fungsional

| ID | Fitur | Deskripsi ringkas |
|---|---|---|
| FR-01 | Routing mode | report, paper, atau journal dengan override manual |
| FR-02 | Planning | Multi-planner, judge, dan critic membentuk ResearchSpec |
| FR-03 | Retrieval multi-sumber | Web dan database literatur yang dapat dikonfigurasi |
| FR-04 | Fulltext fetch | Unduh PDF open access dan simpan teks ke `literature/` |
| FR-05 | Section agents | Satu agent per section dengan konteks terpisah |
| FR-06 | Synthesis | Klaster temuan, gap, dan tabel komparatif |
| FR-07 | Figure pipeline | Data menjadi SVG, PDF, PNG, dan script reproduksi |
| FR-08 | Table pipeline | Data menjadi booktabs, Markdown, dan CSV |
| FR-09 | Paraphrase and style | Gaya akademik, multi-bahasa, dan skor kemiripan |
| FR-10 | Citation verification | Verifikasi arXiv, DOI, title match, dan relevansi |
| FR-11 | Integrity gates | Citation, numeric, claim-evidence, dan result-fitness |
| FR-12 | Review loop | Reviewer adversarial dan revisi section terkait |
| FR-13 | Export | Markdown, TeX, PDF, DOCX, PPTX, dan opsional slide atau poster |
| FR-14 | Web UI | Chat, dashboard, graph editor, Figure Studio, dan audit viewer |
| FR-15 | Budget tracker | Cost log, estimasi sisa, dan hard stop |
| FR-16 | Plugin registry | Konfigurasi MCP eksternal dan skill dari folder user |
| FR-17 | Resume and checkpoint | Lanjutan run dari manifest terakhir |
| FR-18 | Multi-venue template | Template per venue tanpa mengubah kode inti |

## 7. MCP tool dan migrasi identifier

Identifier berikut adalah usulan kontrak hasil merge. Alias harus didokumentasikan sebelum implementasi agar nama lama tidak hilang.

| Tool kanonik | Alias atau nama v0 | Fungsi |
|---|---|---|
| `search_web` | `search_web_multi` | Pencarian web multi-engine |
| `search_literature` | `search_openalex`, `search_s2`, `search_arxiv` | Retrieval literatur dan metadata paper |
| `fetch_fulltext` | Tidak ada alias yang jelas | Unduh dan ekstraksi fulltext open access |
| `verify_citation` | `verify_doi` | Verifikasi DOI, arXiv, atau title |
| `run_analysis` | Pandas disebut di v0 | Eksekusi analisis dan produksi `metrics.json` |
| `make_figure` | Tidak ada alias yang jelas | Produksi figure dan script reproduksi |
| `make_table` | Tidak ada alias yang jelas | Produksi tabel booktabs, Markdown, dan CSV |
| `compile_tex` | BibTeX disebut di v0 | Kompilasi TeX dan error terstruktur |
| `export_docx` | Tidak ada alias yang jelas | Export DOCX dengan CSL |
| `export_pptx` | Tidak ada alias yang jelas | Export PPTX |
| `style_check` | `plagiarism_style_check` | Skor kemiripan dan saran gaya |
| `budget_status` | Tidak ada alias yang jelas | Sisa token dan USD |

Keputusan yang masih perlu divalidasi:

- Apakah `search_openalex`, `search_s2`, dan `search_arxiv` menjadi tool terpisah atau alias dari `search_literature`.
- Apakah pandas dan BibTeX tetap menjadi dependensi kanonik untuk `run_analysis` dan `compile_tex`.
- Bagaimana `result-fitness gate` dimasukkan ke S11 dan ResearchSpec secara konsisten.

## 8. Skill dan venue

Semua skill berikut adalah artefak yang dirancang oleh plan, bukan bukti bahwa skill eksternal sudah tersedia.

| Skill | Asal | Fungsi |
|---|---|---|
| `deep-research` | v0 dan v1 | Riset mendalam dan laporan bersitasi |
| `prisma-review` | v0 dan v1 | Systematic review dan PRISMA |
| `paper-neurips` | v0 | Template dan penulisan NeurIPS |
| `paper-ieee` | v0 | Template dan penulisan IEEE |
| `paper-conference` | v1 | Penulisan paper konferensi secara umum |
| `journal-elsarticle` | v0 dan v1 | Manuscript dan export elsarticle |
| `figures-publication` | v0 dan v1 | Figure berkualitas publikasi |
| `paraphrase-academic` | v0 dan v1 | Parafrase akademik |
| `citation-audit` | v0 dan v1 | Audit sitasi |
| `peer-review-sim` | v0 dan v1 | Simulasi peer review |
| `slides-poster` | v1 | Slide dan poster |
| `omni-natural-writing` | internal project | Pass wajib untuk kejelasan, keringkasan, dan naturalness sebelum export |

Matriks venue yang perlu diselesaikan:

- NeurIPS dapat memakai `paper-neurips` dan `paper-conference`.
- IEEE dapat memakai `paper-ieee` dan `paper-conference`.
- ICML dan ICLR memerlukan mapping template dan skill yang eksplisit.
- Elsevier menggunakan `journal-elsarticle` dan CSL yang sesuai.

## 9. Source register

### 9.1 Repositori referensi dari v0

Laporan sub agent mencatat seluruh URL berikut merespons HTTP 200 pada waktu scanning. Respons tersebut tidak membuktikan lisensi, versi, atau kebenaran klaim kontribusi.

| Repositori | URL | Kontribusi yang diklaim dalam plan |
|---|---|---|
| `open_deep_research` | https://github.com/langchain-ai/open_deep_research | Pola summarizer, researcher, compressor, dan report |
| `LongCat-DeepResearch` | https://github.com/meituan-longcat/LongCat-DeepResearch | ResearchSpec, section agents, dan global-to-local revision |
| `nano-scientist` | https://github.com/AI4Scientist/nano-scientist | SKILL.md, budget-first loop, dan compile plus FixTeX |
| `FOREST` | https://github.com/mikamikasuki/forest | Research graph dan binding data ke figure serta manuscript |
| `AutoResearchClaw` | https://github.com/Upcreat/AutoResearchClaw | Pipeline, citation verification, dan anti-fabrication |
| `AutoPaperLab` | https://github.com/StevenWang-CY/AutoPaperLab | Integrity gates dan audit trail |
| `PaperOrchestra` | https://github.com/google-research/paper-orchestra | Plotting agent dan orchestration penulisan section |
| `PARIS` | https://github.com/ChristopheCruz/PARIS | PRISMA, quality score, DOCX Elsevier, dan PPTX |
| `hoolulu/deep-research` | https://github.com/hoolulu/deep-research | Format skill, tier riset, dan sitasi klik-able |
| `spark-to-paper-skills` | https://github.com/Spark-To-Paper-Skills/spark-to-paper-skills | Deterministic gates dan sistem template venue |

Catatan verifikasi:

- Scan v0 melaporkan canonical PARIS mengarah ke `lamae-lab/PARIS`; URL kanonik perlu dikonfirmasi sebelum digunakan sebagai referensi final.
- Belum ada commit SHA, tag, license, file path, atau section yang mendukung setiap klaim kontribusi.
- Intro v0 menyebut tujuh repo, sedangkan register memuat sepuluh. `AutoPaperLab`, `hoolulu/deep-research`, dan `spark-to-paper-skills` harus tetap dimasukkan.

### 9.2 Database, API, penyimpanan, dan plugin

Deep research dengan Exa telah menemukan URL resmi dan dokumentasi untuk sumber akademik. Ringkasan berikut menjadi titik masuk agent riset. Pola endpoint, autentikasi, rate limit, dan license dirinci pada bagian 16.

| Sumber | Homepage resmi | Dokumentasi resmi | Peran dan status |
|---|---|---|---|
| OpenAlex | https://openalex.org/ | https://help.openalex.org/api/ | Metadata, citations, PDF, dan TEI; fulltext content API memerlukan API key |
| Semantic Scholar | https://www.semanticscholar.org/ | https://www.semanticscholar.org/product/api dan https://api.semanticscholar.org/api-docs | Metadata, citations, references, dan full-document |
| arXiv | https://arxiv.org/ | https://info.arxiv.org/help/api/user-manual.html | Preprint, metadata, versi, dan PDF |
| CrossRef | https://www.crossref.org/ | https://www.crossref.org/documentation/retrieve-metadata/rest-api/ | Metadata DOI dan works; bukan jaminan fulltext |
| DataCite | https://datacite.org/ | https://support.datacite.org/docs/rest-api | Metadata DOI dan harvesting |
| IEEE Xplore | https://ieeexplore.ieee.org/ | https://developer.ieee.org/docs/ | Metadata dan fulltext berizin dengan API key |
| PubMed | https://pubmed.ncbi.nlm.nih.gov/ | https://www.ncbi.nlm.nih.gov/books/NBK25500/ | Metadata biomedis melalui E-utilities; tambahan di luar plan asli |
| PubMed Central | https://pmc.ncbi.nlm.nih.gov/ | https://pmc.ncbi.nlm.nih.gov/tools/developers/ | Fulltext biomedis dengan lisensi per artikel; tambahan di luar plan asli |
| Europe PMC | https://europepmc.org/ | https://europepmc.org/RestfulWebService | Metadata, fullTextXML, references, dan citations; tambahan di luar plan asli |
| DOAJ | https://doaj.org/ | https://doaj.org/api/docs | Metadata jurnal dan artikel open access; bukan repository fulltext |
| Unpaywall | https://unpaywall.org/ | https://unpaywall.org/products/api | Status OA per DOI; search dan snapshot lama telah berubah |
| OpenCitations | https://opencitations.net/ | https://api.opencitations.net/index/v2 dan https://opencitations.net/querying/ | Citation graph dan metadata bibliografis |
| CORE | https://core.ac.uk/ | https://api.core.ac.uk/docs/v3 | Discovery repository dan fulltext; akses serta lisensi perlu konfirmasi |
| BASE | https://www.base-search.net/ | https://api.base-search.net/ dan https://oai.base-search.net/ | Discovery lintas repository; membutuhkan approval API key atau IP |
| Zotero | https://www.zotero.org/ | https://www.zotero.org/support/dev/web_api/v3/ | Library dan metadata pengguna, bukan database jurnal publik |
| Notion MCP | https://developers.notion.com/guides/mcp/overview | https://developers.notion.com/guides/mcp/get-started-with-mcp | Plugin workspace, bukan sumber paper; hosted endpoint https://mcp.notion.com/mcp |
| Google Drive | https://developers.google.com/workspace/drive/api/guides/about-sdk | https://developers.google.com/workspace/drive/api/guides/configure-mcp-server | Akses file yang diizinkan pengguna, bukan discovery paper |

Tavily, Exa, SearXNG, LLM provider, SQLite, Postgres, dan Redis tidak menjadi fokus deep research akademik ini. URL, endpoint, versi, dan kebutuhan autentikasi mereka tetap berada di backlog verifikasi.

### 9.3 Template, metodologi, dan identifier lain

URL berikut memisahkan sumber data dari metodologi, template, benchmark, dan plugin.

| Item | URL resmi yang ditemukan | Kategori dan batas penggunaan |
|---|---|---|
| PRISMA | https://www.prisma-statement.org/ dan https://www.prisma-statement.org/prisma-2020 | Metodologi systematic review, bukan sumber paper |
| PRISMA statement | https://www.prisma-statement.org/prisma-2020-statement dan https://doi.org/10.1136/bmj.n71 | Statement resmi |
| PRISMA checklist dan flow | https://www.prisma-statement.org/prisma-2020-checklist dan https://www.prisma-statement.org/prisma-2020-flow-diagram | Alat pelaporan review |
| PRISMA explanation | https://www.prisma-statement.org/prisma-2020-explanation-elaboration dan https://doi.org/10.1136/bmj.n160 | Penjelasan metodologi |
| DeepResearchBench | https://deepresearch-bench.github.io/ | Project benchmark, bukan corpus paper umum |
| DeepResearchBench paper | https://arxiv.org/abs/2506.11763 | Paper benchmark |
| DeepResearchBench repository | https://github.com/Ayanami0730/deep_research_bench | Repository proyek |
| DeepResearchBench dataset | https://huggingface.co/datasets/muset-ai/DeepResearch-Bench-Dataset | Dataset evaluasi; viewer dilaporkan bermasalah |
| elsarticle | https://www.ctan.org/pkg/elsarticle dan https://ctan.org/tex-archive/macros/latex/contrib/elsarticle | Template LaTeX Elsevier, bukan sumber paper |
| elsarticle README | https://tug.ctan.org/macros/latex/contrib/elsarticle/README | Dokumentasi package |
| elsarticle repository | https://github.com/STM-Document-Engineering/elsarticle | Repository ditemukan; status resmi sebagai repositori Elsevier belum diverifikasi |
| CSL | https://citationstyles.org/ | Proyek format sitasi |
| CSL styles | https://github.com/citation-style-language/styles/ | Repository style resmi CSL |
| Elsevier Harvard CSL | https://github.com/citation-style-language/styles/blob/master/elsevier-harvard.csl | Style bibliography, bukan sumber paper |
| NeurIPS | https://neurips.cc/Conferences/2026/CallForPapers dan https://neurips.cc/Conferences/2026/MainTrackHandbook | Template dan aturan konferensi |
| NeurIPS style example | https://neurips.cc/Conferences/2023/PaperInformation/StyleFiles | Contoh style files; ZIP 2026 belum diverifikasi |
| ICML | https://icml.cc/Conferences/2026/AuthorInstructions dan https://icml.cc/Conferences/2025/AuthorInstructions | Author instructions resmi |
| ICML example | https://media.icml.cc/Conferences/ICML2026/Styles/example_paper.pdf | Example paper resmi |
| ICML 2025 ZIP | https://media.icml.cc/Conferences/ICML2025/Styles/icml2025.zip | URL tercantum pada dokumentasi resmi; isi ZIP belum dibaca |
| ICLR | https://iclr.cc/Conferences/2026/AuthorGuide | Author guide resmi |
| ICLR template | https://github.com/ICLR/Master-Template dan https://github.com/ICLR/Master-Template/raw/master/iclr2026.zip | Repository dan archive template |
| IEEE templates | https://www.ieee.org/conferences/publishing/templates dan https://conferences.ieeeauthorcenter.ieee.org/write-your-paper/authoring-tools-and-templates/ | Template conference proceedings, bukan IEEE Xplore |
| IEEE Overleaf gallery | https://www.overleaf.com/gallery/tagged/ieee-official | Gallery pihak ketiga yang ditautkan IEEE |

`VerifiedRegistry`, `FixTeX`, dan `result-fitness gate` tetap merupakan identifier internal yang perlu didefinisikan. CSL, booktabs, dan TikZ tetap memerlukan canonical documentation dan versi yang belum diverifikasi dalam deep research ini.

### 9.4 Artefak dan konfigurasi internal

Identifier internal yang harus memiliki schema atau contoh:

- `runs/<run_id>/`, `run_manifest.json`, `spec/`, `literature/`, `data/`, `analysis/`, `figures/`, `sections/`, `manuscript/`, `audit/`, `review/`, dan `export/`.
- `source.json`, `data.csv`, `metrics.json`, `references.bib`, `cost_log.json`, dan `mcp_servers.yaml`.
- `paper.md`, `paper.tex`, `paper.pdf`, `paper.docx`, dan `slides.pptx`.
- `ResearchSpec`, `SKILL.md`, `templates/<venue>/template.json`, serta aset `.tex` dan `.cls`.

## 10. Keamanan dan governance

| Risiko | Kontrol yang digabungkan |
|---|---|
| Kode LLM berbahaya | Docker tanpa jaringan, read-only kecuali `runs/`, deny-list paket, dan timeout |
| Web fetch tidak sah | robots.txt, rate limit, dan allowlist domain opsional |
| Data pribadi | Tidak mengirim PII ke LLM provider tanpa flag dan log redaction |
| Budget runaway | Hard stop di orchestrator dan estimasi sisa per loop |
| Plugin supply chain | Review package, pin versi, dan hindari eksekusi tidak terkendali melalui `npx -y` |
| Autentikasi dan quota | Tambahkan kontrol akses, quota, dan kebijakan kredensial |
| License dan dependency drift | Catat license sumber, versi dependensi, dan proses pembaruan |
| Ketersediaan sumber | Catat fallback dan status ketika API atau repository tidak tersedia |

## 11. Strategi pengujian dan acceptance criteria

| Lapisan | Cakupan |
|---|---|
| Unit | ResearchSpec schema, deduplikasi, gate logic, dan budget math |
| Integrasi | MCP tool dengan mock LLM dan compile TeX dengan fixture rusak |
| E2E golden runs | Satu report, satu paper dengan data sintetis, dan satu mini PRISMA review |
| Audit test | Sitasi palsu dan angka karangan harus tertangkap gate |
| Load | Lima run paralel untuk queue dan Artifact Store |
| Negative test | Claim tanpa evidence, figure tanpa data, sandbox escape, dan export gagal |

Acceptance criteria yang harus diukur sebelum diklaim selesai:

- Setiap klaim memiliki artefak bukti.
- Setiap angka memiliki provenance ke data atau `metrics.json`.
- Sitasi terverifikasi atau diberi status stub yang jelas.
- Figure dihasilkan dari data yang dapat direproduksi.
- Export PDF, DOCX, dan PPTX lolos pratinjau manusia.
- Threshold untuk similarity, PRISMA quality, latency, dan throughput masih perlu ditentukan.

## 12. Roadmap dan asumsi estimasi

Estimasi berikut adalah target perencanaan, bukan komitmen atau hasil pengukuran.

| Fase | Estimasi v0 | Estimasi v1 | Milestone |
|---|---|---|---|
| Fondasi | 2 sampai 3 minggu | Minggu 1 sampai 3 | M1: laporan Markdown dan PDF dengan sitasi terverifikasi setelah gate |
| Paper mode | 2 sampai 3 minggu | Minggu 4 sampai 6 | M2: paper TeX dan PDF lolos gate dengan figure terikat data |
| Jurnal mode | 1 sampai 2 minggu | Minggu 7 sampai 8 | M3: mini systematic review menjadi elsarticle PDF, DOCX, dan slides |
| Web UI | 3 sampai 4 minggu | Minggu 9 sampai 12 | M4: alur penuh dari browser tanpa CLI |
| Ekstensi | Berkelanjutan | Berkelanjutan | Plugin, multi-bahasa, benchmark, dan marketplace |

Asumsi yang belum tersedia:

- Ukuran tim, kompleksitas, dependensi, paralelisme, dan buffer.
- Provider, model, harga token, retry, dan jumlah putaran reviewer untuk biaya LLM.
- Syarat dan quota untuk klaim API akademik gratis.
- Engine, kuota, dan perhitungan untuk search web serta spesifikasi harga VPS.

## 13. Risk register gabungan

| Risiko | Mitigasi kanonik |
|---|---|
| Halusinasi sitasi | Verifikasi berlapis, recovery title lookup, dan stub `@misc` bertanda audit |
| Angka karangan | Numeric gate dan pemetaan ke artefak data |
| Kompilasi LaTeX rapuh | Tectonic, loop perbaikan terstruktur, dan fixture test |
| Konteks agent meluap | Konteks per section dan kompresi bertingkat |
| Biaya melebihi rencana | Budget gate per loop dan `cost_log` wajib |
| Kualitas parafrase | Style pass, adversarial reviewer, dan skor kemiripan |
| Scope creep UI | UI setelah engine berfungsi, CLI tetap first-class |
| Autentikasi dan quota | Kontrol akses, quota, dan fallback |
| Privasi data | Redaction dan larangan PII tanpa flag |
| License dan dependency drift | Pencatatan license dan versi dependensi |
| Ketersediaan sumber | Fallback dan pencatatan status sumber |
| Fidelity ekstraksi PDF | Verifikasi visual dan uji tabel serta diagram |
| Terminasi review loop | Batas putaran dan kriteria berhenti yang eksplisit |
| Kepatuhan template venue | Matriks venue dan canonical template reference |
| Plugin supply chain | Pin versi dan review package sebelum eksekusi |

## 14. Keputusan terbuka dan backlog verifikasi

1. Pilih satu jumlah stage kanonik dan petakan klaim 23 stage atau 9 stage dari v0.
2. Beri label S11 secara eksplisit pada diagram integrity gates.
3. Masukkan `result-fitness gate` ke S11 dan ResearchSpec secara konsisten.
4. Perbaiki jalur report fase 1 agar M1 tidak menjanjikan sitasi terverifikasi tanpa melewati gate.
5. Buat matriks venue yang mencakup NeurIPS, ICML, ICLR, IEEE, dan Elsevier.
6. Tentukan daftar kanonik enam database yang disebut pada S3.
7. Dokumentasikan migrasi tool dan skill dari v0 ke v1 tanpa menghapus alias.
8. Konfirmasi URL kanonik PARIS dan catat commit, tag, license, serta file pendukung klaim.
9. Lengkapi endpoint dan dokumentasi untuk semua API, plugin, dan LLM provider.
10. Uji Notion dengan handshake MCP dan autentikasi sebelum menetapkan status.
11. Rekonsiliasi contoh budget dengan estimasi biaya dan jumlah panggilan model.
12. Lakukan audit visual terhadap tabel dan diagram PDF asli.
13. Tambahkan bukti implementasi, test result, manifest run, snapshot, dan cost log sebelum mengklaim fase selesai.
14. Verifikasi metadata C2PA secara kriptografis jika provenance tersebut akan dipakai sebagai bukti.

## 15. Batas bukti

- Laporan `scan-v0` dan `scan-v1` menjadi dasar penggabungan dokumen ini.
- Tidak ada code, test result, CI result, atau implementasi yang diverifikasi oleh scanning ini.
- HTTP 200 hanya menunjukkan respons pada waktu pemeriksaan.
- Keterbatasan ekstraksi tabel dan diagram PDF tetap harus diperiksa secara visual.
- File gabungan ini tidak menggantikan verifikasi sumber primer untuk setiap klaim teknis.

## 16. Appendix source register deep research Exa

### 16.1 API akademik inti

#### OpenAlex

- Homepage: https://openalex.org/
- Dokumentasi: https://help.openalex.org/api/ dan https://help.openalex.org/api/authentication/
- Base API: `https://api.openalex.org`
- Search: `https://api.openalex.org/works?search={query}`
- DOI: `https://api.openalex.org/works/doi:{doi}` dan `https://api.openalex.org/works?filter=doi:{doi}`
- arXiv ID: `https://api.openalex.org/works/arxiv:{arxiv_id}`
- Citations: `https://api.openalex.org/works?filter=cites:{work_id}&sort=publication_date:desc`
- References: `https://api.openalex.org/works/{id}/references`
- Fulltext PDF: `https://content.openalex.org/works/{work_id}.pdf?api_key=YOUR_KEY`
- Fulltext TEI: `https://content.openalex.org/works/{work_id}.grobid-xml?api_key=YOUR_KEY`
- Autentikasi dan rate: query dasar dapat tanpa key; free key meningkatkan daily budget. Dokumentasi melaporkan 10 request/detik tanpa key, 30/detik untuk free atau prepaid key, dan 50/detik untuk member. Fulltext content API memerlukan key.
- License: metadata dinyatakan CC0. PDF tetap memiliki copyright asli dan license harus diperiksa melalui `best_oa_location.license`.

#### Semantic Scholar

- Homepage: https://www.semanticscholar.org/
- Dokumentasi: https://www.semanticscholar.org/product/api dan https://api.semanticscholar.org/api-docs
- Base Academic Graph: `https://api.semanticscholar.org/graph/v1`
- Search: `https://api.semanticscholar.org/graph/v1/paper/search?query={query}`
- Bulk search: `https://api.semanticscholar.org/graph/v1/paper/search/bulk?query={query}`
- Paper: `https://api.semanticscholar.org/graph/v1/paper/{paper_id}`
- Citations: `https://api.semanticscholar.org/graph/v1/paper/{paper_id}/citations`
- References: `https://api.semanticscholar.org/graph/v1/paper/{paper_id}/references`
- Full document: `https://api.semanticscholar.org/graph/v1/paper/{paper_id}/full-document`
- ID yang didukung meliputi Semantic Scholar SHA, `CorpusId:<id>`, `DOI:<doi>`, dan `ARXIV:<id>`.
- Autentikasi dan rate: sebagian endpoint dapat tanpa key, tetapi key direkomendasikan melalui header `x-api-key`. Dokumentasi melaporkan introductory rate 1 RPS dengan key dan shared unauthenticated limit yang dapat di-throttle.
- Fulltext: `full-document` mengembalikan teks dan layout blocks hasil ekstraksi PDF, bukan PDF asli. Ketersediaan dan license mengikuti sumber PDF.
- License: data dapat memiliki CC BY-NC, ODC-BY, atau ketentuan pihak ketiga. Jangan mengasumsikan reusable license untuk seluruh content.

#### arXiv

- Homepage: https://arxiv.org/
- Dokumentasi: https://info.arxiv.org/help/api/user-manual.html dan https://info.arxiv.org/help/api/tou.html
- Query API: `http://export.arxiv.org/api/query?search_query={query}`
- Lookup ID: `http://export.arxiv.org/api/query?id_list={arxiv_ids}`
- Paging: parameter `start` dan `max_results`, response Atom XML.
- PDF: tautan pada response Atom seperti `http://arxiv.org/pdf/<identifier>`.
- Rate dan access: legacy API didokumentasikan maksimum satu request setiap tiga detik dan satu koneksi pada satu waktu. Endpoint HTTPS dan pernyataan tanpa autentikasi secara eksplisit belum diverifikasi.
- License: metadata deskriptif dinyatakan CC0. E-print tetap tunduk pada copyright dan license masing-masing artikel.
- Citation graph melalui arXiv API: `not verified`.

#### CrossRef

- Homepage: https://www.crossref.org/
- Dokumentasi: https://www.crossref.org/documentation/retrieve-metadata/rest-api/ dan https://api.crossref.org/swagger-ui/index.html
- Base API: `https://api.crossref.org/`
- Search: `https://api.crossref.org/works?query.bibliographic={query}`
- DOI: `https://api.crossref.org/works/{doi}`
- Registration agency: `https://api.crossref.org/works/{doi}/agency`
- Journal works: `https://api.crossref.org/journals/{issn}/works`
- Autentikasi dan rate: public access tanpa signup; polite pool memakai `mailto` atau header `agent`; Metadata Plus memakai API key. Dokumentasi melaporkan batas berbeda untuk public, polite, dan Metadata Plus.
- Fulltext dan citation graph: `not verified`. Crossref menyediakan metadata dan tautan fulltext yang didepositkan, bukan jaminan pengunduhan fulltext.
- License: bibliographic metadata dan references dianggap facts; Crossref-generated data dinyatakan CC0. Abstract tetap memiliki copyright publisher atau author.

#### DataCite

- Homepage: https://datacite.org/
- Dokumentasi: https://support.datacite.org/docs/rest-api dan https://support.datacite.org/docs/rate-limit
- Production base: `https://api.datacite.org`
- Single DOI: `https://api.datacite.org/dois/{id}`
- List dan search: `https://api.datacite.org/dois` dan `https://api.datacite.org/dois?query={query}`
- Autentikasi dan rate: public read hanya untuk DOI Findable; create, update, dan authenticated tier memerlukan API key. Dokumentasi melaporkan 3000 request/5 menit untuk authenticated, 1000 untuk identified, dan 500 untuk unidentified.
- Fulltext dan citation graph: `not verified`.
- License: metadata harvesting dinyatakan CC0 menurut dokumentasi resmi.

#### IEEE Xplore

- Homepage: https://ieeexplore.ieee.org/
- Developer portal: https://developer.ieee.org/
- Dokumentasi: https://developer.ieee.org/docs/ dan https://developer.ieee.org/getting_started
- Host API: `https://ieeexploreapi.ieee.org`
- Metadata search: `https://ieeexploreapi.ieee.org/api/v1/search/articles?parameter&apikey=`
- DOI metadata: `https://ieeexploreapi.ieee.org/api/v1/articles/doi/{DOI_Values}`
- Fulltext: `https://ieeexploreapi.ieee.org/api/v1/search/document/{id}/fulltext`
- Autentikasi: registrasi account dan API key diperlukan untuk setiap query. Rate limit publik tidak diverifikasi dan ditampilkan saat registration.
- License dan access: Terms of Use membatasi penggunaan, bulk presentation, penyimpanan content, robot, dan harvest. Fulltext dapat berupa open access atau chargeable sesuai subscription.
- Catatan: contoh fulltext resmi menggunakan HTTP, sehingga skema HTTPS untuk endpoint tersebut belum diverifikasi.

### 16.2 Sumber open access dan fulltext tambahan

#### PubMed dan NCBI E-utilities

- Homepage: https://pubmed.ncbi.nlm.nih.gov/
- Dokumentasi: https://www.ncbi.nlm.nih.gov/books/NBK25500/ dan https://www.ncbi.nlm.nih.gov/books/NBK25501/
- Base E-utilities: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/`
- Search PMID: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term={query}`
- Metadata summary: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={uid_list}`
- Record XML: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={uid}&retmode=xml`
- Citation matching: `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/ecitmatch.cgi`
- Autentikasi dan rate: tanpa API key maksimum 3 request/detik; dengan NCBI API key default 10 request/detik.
- License: abstrak dan materi penulis atau penerbit dapat tetap dilindungi copyright meskipun informasi pemerintah AS umumnya berdomain publik.

#### PubMed Central

- Homepage: https://pmc.ncbi.nlm.nih.gov/
- Developer documentation: https://pmc.ncbi.nlm.nih.gov/tools/developers/
- OAI-PMH: `https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/`
- OAI GetRecord: `https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/?verb=GetRecord&identifier={oai_id}&metadataPrefix={prefix}`
- Metadata prefix yang didokumentasikan: `oai_dc`, `pmc_fm`, dan `pmc` untuk fulltext XML jika izin mengizinkan.
- BioC fulltext: `https://www.ncbi.nlm.nih.gov/research/bionlp/RESTful/pmcoa.cgi/BioC_xml/{ID}/unicode`
- ID Converter: `https://pmc.ncbi.nlm.nih.gov/tools/idconv/api/v1/articles/?ids={ids}&format=json`
- Autentikasi dan rate: OAI-PMH maksimum 3 request/detik dan tidak boleh konkuren. ID Converter meminta parameter `tool` dan `email`.
- License: bervariasi per artikel. PMC Open Access Subset lebih longgar untuk reuse, tetapi banyak artikel tetap bercopyright meskipun gratis dibaca.

#### Europe PMC

- Homepage: https://europepmc.org/
- REST documentation: https://europepmc.org/RestfulWebService
- Base REST: `https://www.ebi.ac.uk/europepmc/webservices/rest`
- Search: `https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={query}&format=json&resultType=core`
- References: `https://www.ebi.ac.uk/europepmc/webservices/rest/{source}/{id}/references`
- Citations: `https://www.ebi.ac.uk/europepmc/webservices/rest/{source}/{id}/citations`
- Full text XML: `https://www.ebi.ac.uk/europepmc/webservices/rest/{id}/fullTextXML`
- Searchable fields: `https://www.ebi.ac.uk/europepmc/webservices/rest/fields`
- Autentikasi dan rate: beberapa endpoint publik berhasil diuji tanpa key, tetapi numeric rate limit belum diverifikasi.
- License: open access subset menggunakan Creative Commons atau lisensi serupa; mayoritas fulltext tetap bercopyright. Bulk retrieval harus melalui layanan resmi.

#### DOAJ

- Homepage: https://doaj.org/
- API documentation: https://doaj.org/api/docs dan https://doaj.org/api/v4/docs
- Base API: `https://doaj.org/api/`
- Search journals: `https://doaj.org/api/v4/search/journals/{query}`
- Search articles: `https://doaj.org/api/v4/search/articles/{query}`
- OAI-PMH: `https://doaj.org/oai.article?verb=ListRecords&metadataPrefix=oai_dc`
- Autentikasi dan rate: pencarian publik berhasil tanpa key; rate resmi 2 request/detik dengan burst terbatas.
- License: metadata jurnal dan artikel dinyatakan CC0 waiver. Fulltext tetap mengikuti license penerbit atau repository.

#### Unpaywall

- Homepage: https://unpaywall.org/
- API documentation: https://unpaywall.org/products/api dan https://unpaywall.org/api/v2
- DOI lookup: `https://api.unpaywall.org/v2/{doi}?email={email}`
- Response penting: `is_oa`, `oa_status`, `best_oa_location`, `oa_locations`, `url_for_landing_page`, `url_for_pdf`, dan `license`.
- Perubahan: `GET /v2/search` dihentikan pada 18 September 2026 dan snapshot semi-annual tidak lagi dibuat. Gunakan OpenAlex untuk search dan snapshot.
- Autentikasi dan rate: parameter `email`, bukan API key; dokumentasi melaporkan 100000 calls/hari.
- License: Terms of Service membatasi reproduksi dan redistribusi. License setiap salinan OA harus dibaca dari `oa_locations[].license`.

#### OpenCitations

- Homepage: https://opencitations.net/
- Index API: `https://api.opencitations.net/index/v2`
- Meta API: `https://api.opencitations.net/meta/v1`
- References: `https://api.opencitations.net/index/v2/references/{id}`
- Citations: `https://api.opencitations.net/index/v2/citations/{id}`
- Citation count: `https://api.opencitations.net/index/v2/citation-count/{id}`
- Metadata: `https://api.opencitations.net/meta/v1/metadata/{ids}`
- SPARQL: `https://sparql.opencitations.net/index` dan `https://sparql.opencitations.net/meta`
- Autentikasi dan rate: access token opsional; rate resmi 180 request/menit per IP.
- License: dataset OpenCitations dinyatakan CC0; teks website dan dokumentasi menggunakan CC BY 4.0.

#### CORE

- Homepage: https://core.ac.uk/
- API documentation: https://api.core.ac.uk/docs/v3
- Search works v3: `https://api.core.ac.uk/v3/search/works/?q={query}&limit={n}`
- Output: `https://api.core.ac.uk/v3/outputs/{id}`
- Status akses: endpoint berhasil dipanggil tanpa key pada uji sub agent, tetapi response memuat `fullText: Not available for public API users.` Satu uji `downloadUrl` menghasilkan HTTP 403.
- Autentikasi dan rate: dokumentasi v2 dan v3 berbeda mengenai API key dan quota. Konfirmasi langsung sebelum implementasi produksi.
- License dan fulltext: rightsholder asal tetap berlaku. Jangan menganggap metadata publik sebagai fulltext publik.

#### BASE

- Homepage: https://www.base-search.net/
- HTTP API: https://api.base-search.net/
- OAI-PMH: `http://oai.base-search.net/oai`
- OAI example: `http://oai.base-search.net/oai?verb=ListRecords&metadataPrefix=oai_dc`
- Metadata fields yang relevan: `oa`, `rightsnorm`, `link`, `doi`, `creator_id`, `collection`, `typenorm`, dan `year`.
- Status akses: HTTP interface memerlukan API key melalui form; OAI dibatasi berdasarkan IP. Uji `Identify` menghasilkan HTTP 403 karena IP belum terdaftar.
- Rate dan license: numeric rate limit dan lisensi dataset tunggal tidak diverifikasi. BASE hanya layak menjadi opsi setelah approval akses.

### 16.3 Plugin dan integrasi pengguna

- Zotero: dokumentasi Web API v3 di https://www.zotero.org/support/dev/web_api/v3/. Public library dapat dibaca tanpa autentikasi; non-public library memerlukan API key atau OAuth. Full-Text Content dan File Uploads terlihat pada indeks API, tetapi URL subhalaman spesifik belum diverifikasi.
- Notion MCP: endpoint hosted https://mcp.notion.com/mcp dan dokumentasi https://developers.notion.com/guides/mcp/overview. Menggunakan OAuth 2.0 dengan PKCE; request tanpa autentikasi menerima 401. Notion bukan sumber paper.
- Google Drive MCP: endpoint https://drivemcp.googleapis.com/mcp/v1 dan https://drivemcp.googleapis.com/mcp/v1self. Memerlukan Google Cloud project dan OAuth 2.0. Drive hanya mengakses file yang diizinkan pengguna dan bukan discovery paper.

### 16.4 Aturan integrasi untuk agent riset

1. Gunakan OpenAlex dan Semantic Scholar untuk metadata serta citation graph.
2. Gunakan arXiv untuk preprint, versi, dan PDF.
3. Gunakan CrossRef dan DataCite untuk metadata DOI dan registration agency.
4. Gunakan IEEE Xplore hanya dengan API key, subscription, dan Terms of Use yang sesuai.
5. Gunakan Europe PMC dan PMC untuk metadata serta fulltext biomedis yang lisensinya mengizinkan.
6. Gunakan DOAJ untuk metadata jurnal dan artikel open access.
7. Gunakan Unpaywall hanya untuk DOI-level OA status dan OA locations, bukan search.
8. Gunakan OpenCitations untuk citation graph dan bibliographic metadata.
9. Treat CORE dan BASE sebagai opsi repository discovery dengan approval akses dan review lisensi terlebih dahulu.
10. Simpan per artikel: `source_url`, `api_endpoint`, `retrieval_method`, `retrieval_date`, `license`, `oa_status`, `http_status`, `auth_required`, `rate_limit`, dan `verification_status`.
11. Deduplikasi berdasarkan DOI, arXiv ID, PMID, PMCID, OpenAlex ID, dan Semantic Scholar ID.
12. Jangan menganggap free to read sebagai open license. Jangan melakukan bulk crawling dari website utama dan patuhi rate limit serta Terms of Use.
13. Bedakan status `documentation_verified`, `live_tested`, dan `not_verified` pada setiap connector.

## 17. Pipeline writing internal wajib

Setiap draft manuscript, section, review comment, dan teks export harus melewati skill project `omni-natural-writing` sebelum integrity gates dan export.

1. Buat draft dengan fakta, angka, dan sitasi yang lengkap.
2. Jalankan `omni-natural-writing` untuk kejelasan, keringkasan, dan naturalness.
3. Verifikasi ulang fakta, angka, sitasi, dan evidence.
4. Lanjutkan ke integrity gates, review, dan export.

Referensi konsep tersedia di `docs/markdown/references/natural-writing-references.md`. Referensi hanya menjadi inspirasi dan tidak disalin ke skill internal.

Skill `omni-natural-writing` adalah artefak internal project yang direncanakan, bukan skill publik yang diinstall.
