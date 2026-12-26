# Roadmap F12: Paritas Live MCP & Web untuk F10/F11 serta Panduan Pengguna End-to-End

Dokumen ini merencanakan tahap **F12** agar alur kerja live berstandar publikasi F10/F11 (saat ini baru tersedia via Python/CLI) dapat dipakai penuh melalui **MCP**, **Web (`omni-web`)**, dan didokumentasikan dalam satu panduan pengguna terpadu.

## Latar Belakang & Batas Saat Ini
- **Dokumentasi:** ringkasan fitur sudah tersebar di `README.md`, `docs/markdown/implementation.md`, `ROADMAP-F10.md`, dan `ROADMAP-F11.md`, tetapi belum ada satu panduan *end-to-end* yang membahas alur kerja F10/F11 secara utuh.
- **MCP (`src/omniresearch/mcp_server/server.py`):** 5 tool tingkat tinggi (`run_research`, `generate_paper`, `generate_journal`, `get_run_status`, `get_run_artifact`) sudah terdaftar, tetapi masih memanggil `launch_run()` mode offline/demo di `src/omniresearch/workflows.py` (1 sumber fixture `10.0000/example`, `_demo_pdf_compiler`, tanpa `LlmSectionWriter` live, dan tanpa parameter F10 di skema input).
- **Web (`omni-web`):** endpoint `POST /api/runs` dan `GET /api/runs/<run_id>/status` sudah tersedia di atas `workflows.py` yang sama sehingga memiliki batasan identik dengan MCP.

## Daftar TODO F12
- [x] **F12.1 Paritas parameter F10/F11 di `workflows.py`:**
  - Tambahkan parameter opsional `venue`, `use_native_class`, `authors` (`AuthorSpec`), `keywords`, `declarations` (`DeclarationsSpec`), `reporting_guideline` (`auto`/`prisma`/`strobe`/`consort`), `min_papers`, dan `fulltext_records` ke `build_run_spec()` serta `launch_run()`.
  - Tambahkan validasi ketat agar default tetap aman untuk mode offline/demo.
- [x] **F12.2 Integrasi live retrieval, LLM writer, dan `tectonic` di `workflows.py`:**
  - Tambahkan mode eksplisit `live: bool = False` (plus opsi `writer_model` dan `writer_endpoint`) yang memakai adapter live Crossref/OpenAlex/arXiv, `LlmSectionWriter` + `GroundedSectionWriter`, dan `compile_tex_document(..., engine="tectonic")` bila tersedia.
  - Pertahankan pencatatan non-rahasia di `audit/writer_status.json` dan *deterministic fallback* ketika provider mengembalikan error/timeout.
  - Tambahkan pemeriksaan otomatis `MISSING_LABELS` (`\ref{...}` vs `\label{...}`) sebelum menyatakan ekspor PDF sukses.
- [x] **F12.3 Pembaruan skema tool MCP (`src/omniresearch/mcp_server/server.py`):**
  - Perluas `TOOL_INPUT_SCHEMAS` untuk `run_research`, `generate_paper`, dan `generate_journal` agar mendukung parameter F10/F11 dan mode `live`.
  - Tambahkan tes kontrak JSON-RPC MCP (offline + mock live) yang memastikan tidak ada secret bocor dan seluruh parameter tervalidasi.
- [x] **F12.4 Pembaruan API & UI Web (`omni-web`):**
  - Teruskan parameter F10/F11 dan toggle mode `live` dari `POST /api/runs` ke `workflows.py`.
  - Tampilkan status per-section (`audit/writer_status.json`), skor kualitas jurnal, diagram PRISMA, dan tautan unduh `export/supplementary/` pada halaman status run.
- [x] **F12.5 Panduan pengguna *end-to-end* bilingual:**
  - Buat `docs/markdown/USER-GUIDE-F10-F12.md` dan `docs/markdown/USER-GUIDE-F10-F12.en.md` yang merangkum alur kerja lengkap: instalasi, konfigurasi API key/gateway LLM, contoh pemakaian CLI/MCP/Web, `authors`/`keywords`/`declarations`, preset `venue` dan `use_native_class`, `reporting_guideline`, `fulltext_eligibility`, serta struktur `export/supplementary/`.
- [x] **F12.6 Verifikasi & Acceptance:**
  - Uji satu run live MCP `generate_paper` dan `generate_journal` serta satu run via Web `POST /api/runs` (menunggu environment/gateway aktif).
  - Pastikan seluruh tes unit/integrasi hijau dan `MISSING_LABELS: []` pada PDF hasil MCP maupun Web.
