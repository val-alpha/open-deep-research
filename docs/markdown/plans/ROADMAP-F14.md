# ROADMAP F14: Penguatan Deep Research

Dokumen ini merinci tahap **F14** untuk meningkatkan kualitas, cakupan bukti, dan format laporan mode **Deep Research** (`mode="report"`) pada `val-alpha/open-deep-research`.

## Status Ringkas

- [x] **F14.1** Adaptive Query Planning (multi-hop sub-question & variasi kueri pencarian dengan fallback deterministik).
- [x] **F14.2** Hybrid Academic + Web Retrieval & Page Extraction (integrasi hasil web + kutipan bukti + timestamp dalam loop iteratif).
- [x] **F14.3** Evidence Matrix & Contradiction Detection (pemetaan klaim ke sumber pendukung/bertentangan serta identifikasi gap).
- [x] **F14.4** Dedicated Deep Research Report Renderer (Executive Summary, Key Findings, Evidence Matrix, Open Gaps, Search Log, References ke Markdown & PDF).
- [x] **F14.5** Live End-to-End Verification & Regression Tests (verifikasi CLI/MCP/Web untuk `mode="report"`).

## Rincian Tahapan

### F14.1 Adaptive Query Planning
- Tambahkan `plan_research_queries()` di `src/omniresearch/iterative.py` dengan dukungan opsional `llm_planner` serta fallback deterministik berbasis istilah kunci dan aspek (definisi/metode, benchmark/bukti empiris, limitasi/tantangan).
- Perluas `build_research_scope()` agar menyertakan `query_plan` tanpa memutus kompatibilitas field lama.
- Catat `planner_mode` di setiap entri audit iterasi.

### F14.2 Hybrid Academic + Web Retrieval & Page Extraction
- Gabungkan adapter akademik (Crossref, OpenAlex, arXiv) dengan pencarian web opsional dalam satu `search_fn` hibrida.
- Simpan cuplikan bukti terverifikasi (URL, judul, excerpt, hash/timestamp).

### F14.3 Evidence Matrix & Contradiction Detection
- Bangun matriks klaim vs sumber dengan status `supported`, `contradicted`, atau `insufficient`.
- Catat konflik antar-sumber dan tingkat keyakinan berbasis jumlah dan tipe sumber.

### F14.4 Dedicated Deep Research Report Renderer
- Sediakan renderer khusus `mode="report"` di luar template paper/jurnal agar laporan ringkas, mudah dipindai, dan siap diaudit.

### F14.5 Live End-to-End Verification & Regression Tests
- Tambahkan uji regresi unit untuk F14.1 sampai F14.4 dan jalankan minimal satu verifikasi live penuh untuk `mode="report"`.
