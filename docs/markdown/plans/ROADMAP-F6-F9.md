# Roadmap F6-F9: Autonomous Academic Research, Data-to-Paper, dan Multi-Surface

Dokumen ini melanjutkan roadmap implementasi OmniResearch (`val-alpha/open-deep-research`) setelah fondasi F1-F5 (baseline `HEAD a41e6ba`, 25 Desember 2026). Seluruh fase di bawah dirancang agar tetap selaras dengan prinsip utama repo: deterministik-pertama, teraudit (manifest SHA-256 dan ledger biaya), bebas halusinasi sitasi, dan dapat dijalankan melalui CLI, Web UI, maupun MCP agent.

## Posisi Baseline (F1-F5)

| Fase | Status Ringkas | Catatan Utama |
| --- | --- | --- |
| F1-F3 | Selesai (MVP) | Pipeline kanonik S0-S15, `search_web`/`fetch_fulltext`/`compile_tex`, manifest SHA-256, mode `report`/`paper`/`journal`, PRISMA metadata-only, ekspor MD/TeX/PDF/DOCX/PPTX. |
| F4 (F4a-F4i) | Selesai (viewer offline) | Backend `omni-web`, Figure Studio (SVG/PNG/JSON dan tabel CSV/JSON/MD), detail run (gates/quality/cost), graph editor termasuk node gate, run selector. |
| F5 (F5.1-F5.21) | Selesai (fondasi operasional) | Budget ledger per tahap, registry plugin MCP thread-safe, `RemotePluginCatalog` dan `RemoteMcpClient` (DNS pinning, egress proxy), CLI `omni-install`/`omni-uninstall`/`omni-doctor`/`omni-registry`, harness live opt-in `OMNI_LIVE=1`, plus `LlmSectionWriter` dengan citation guard dan fallback deterministik. |
| F6 (F6.1-F6.4) | Selesai (terverifikasi lokal) | Input `--data-file` (CSV/JSON) dengan snapshot ter-hash, `analyze_dataset()`, multi-figure (`make_dataset_figures()`), multi-tabel `booktabs`, dan bundling aset `export/` untuk `tectonic`. |
| F7 (F7.1-F7.5) | Selesai (terverifikasi lokal) | Full-section writer (6 section akademik + fallback per section + prompt bilingual), `ModelRouter`, verifikasi bilingual parafrase, PRISMA fulltext eligibility & golden eval harness, pin `pytest>=7,<9`. |
| F8 (F8.1-F8.4) | Selesai (terverifikasi lokal) | `build_research_scope()`, `evaluate_evidence_gaps()`, `run_iterative_research()` (batas iterasi/sumber/anggaran + deduplikasi), dan jejak audit `literature/iterations.json`. |
| F9 (F9.1-F9.4) | Selesai (terverifikasi lokal; F9.5 `not verified`) | Lapisan bersama `workflows.py`, 5 high-level MCP tools, endpoint `POST /api/runs` & `GET /api/runs/<id>/status` di `omni-web`. Verifikasi live HTTP MCP (`OMNI_LIVE=1`, F9.5) masih `not verified`. |

Celah yang masih perlu ditutup untuk memenuhi target produk penuh:
- Riset agen masih linear (satu pass) tanpa loop evaluasi celah bukti (*evidence gap*).
- Analisis data (`run_analysis`) dan visualisasi (`make_figure`) baru menangani list angka sederhana (`--data "1,2,3,4"`) dan satu grafik garis.
- `export/paper.tex` masih memerlukan penataan path relatif `figures/` dan `references.bib` agar `tectonic` bersih dalam 1-2 pass.
- `omni-web` masih bersifat *read-only viewer* dan server MCP belum mengekspos alur *end-to-end* tingkat tinggi untuk agen eksternal.

## F6: Data-to-Paper & Auto-Visual Engine

**Tujuan:** Mengubah mode `paper` dan `journal` agar dapat memproses dataset nyata (bukan hanya list angka CLI) menjadi analisis statistik, multi-tabel, dan multi-gambar akademis yang otomatis tertaut di naskah.

### Deliverable F6
- **F6.1 Input dataset terstruktur:** Tambah dukungan `--data-file` untuk format CSV dan JSON (opsional Excel/.xlsx) dengan validasi skema, deteksi tipe kolom (numerik/kategorikal/waktu), serta penyimpanan snapshot ter-hash di folder `data/`.
- **F6.2 Analisis statistik ilmiah:** Perluas `run_analysis()` agar menghasilkan statistik deskriptif lengkap (mean, median, std, IQR, min/max), korelasi antar kolom numerik, ringkasan per kelompok, dan uji dasar yang terdokumentasi di `analysis/metrics.json`.
- **F6.3 Multi-figure & skrip reproduksi otomatis:** Perluas `make_figure()` dengan beberapa jenis plot sesuai tipe data (trend/line, bar perbandingan, histogram distribusi, scatter korelasi), lengkap dengan metadata caption/label di `figures/figure_*.json` dan `reproduce_figure.py` (tetap thread-safe dengan `_FIGURE_LOCK`).
- **F6.4 Multi-tabel `booktabs` & bundling `export/`:** Buat beberapa tabel hasil analisis dalam format Markdown, CSV, JSON, dan LaTeX `booktabs`, lalu pastikan direktori `export/` menyertakan salinan/path relatif yang valid untuk `figures/` dan `references.bib` sehingga `tectonic` mengompilasi `paper.tex` secara bersih tanpa rerun `.bbl` berlebih.

### Kriteria Selesai (Exit Criteria) F6
- Run `--mode paper --data-file sample.csv --formats md,tex,pdf,docx,pptx` berjalan dari awal hingga selesai dan menghasilkan minimal 2 grafik berbeda dan 2 tabel `booktabs` yang direferensikan di teks.
- `tectonic` mengompilasi `export/paper.tex` langsung dari dalam folder `export/` dengan exit code 0 dan tanpa error path aset.
- Seluruh tes deterministik baru dan suite `tests/test_load.py` lulus tanpa warning glyph `matplotlib`.

## F7: Academic Writing, Model Routing & Verification

**Tujuan:** Menstabilkan kualitas penulisan standar akademis di seluruh section (bukan hanya pendahuluan) sambil mengendalikan biaya token dan mencegah halusinasi referensi.

### Deliverable F7
- **F7.1 Full-section `LlmSectionWriter`:** Aktifkan penulisan berbasis LLM dengan citation guard untuk seluruh section utama (Abstrak, Pendahuluan, Metodologi, Hasil, Diskusi, Kesimpulan) dengan fallback deterministik per section jika gateway gagal.
- **F7.2 Model routing berbasis peran:** Pisahkan konfigurasi model antara tahap murah/cepat (*summarization*, ekstraksi metadata, kompresi konteks) dan tahap penulisan/review akhir. Catat setiap panggilan dan token ke `audit/cost_log.json`.
- **F7.3 Verifikasi live parafrase & konsistensi bahasa:** Jalankan uji opt-in live pada provider parafrase dengan tetap menjaga validator angka, DOI, arXiv, URL, heading level, tabel, dan code fence untuk target `--language id` dan `--language en`.
- **F7.4 Peningkatan standar jurnal & evaluasi kualitas:** Tambahkan opsi *fulltext eligibility* bertahap di PRISMA (di luar metadata-only), siapkan *golden evaluation set* kecil (5-10 topik) untuk mengukur akurasi sitasi, cakupan klaim, dan keterbacaan naskah secara berkala.
- **F7.5 Reproduksibilitas environment:** Pertahankan pin `pytest>=7,<9` di `pyproject.toml` (atau verifikasi dukungan Python 3.11+ dan pytest 9.x) agar setup lokal lintas OS langsung hijau.

### Kriteria Selesai (Exit Criteria) F7
- Minimal satu run live `paper` dan satu run live `journal` menulis mayoritas section via LLM tanpa sitasi fiktif yang lolos gate.
- `audit/cost_log.json` mencatat model, token, dan biaya aktual per peran model secara akurat.
- Tersedia skrip evaluasi lokal sederhana yang menghasilkan skor kualitas dan rasio sitasi terverifikasi pada *golden set*.

## F8: Bounded Iterative Deep Research Loop

**Tujuan:** Mengubah pipeline riset dari satu lintasan linear menjadi siklus riset agen yang iteratif, terukur, dan tetap dibatasi anggaran.

### Deliverable F8
- **F8.1 Scoping & klarifikasi opsional:** Tambahkan langkah *scoping* sebelum S0 untuk memecah topik yang terlalu luas menjadi sub-pertanyaan dan kriteria *screening* yang jelas (terinspirasi pola *brief generation*, dengan opsi auto-accept untuk mode non-interaktif/CLI).
- **F8.2 Evaluator celah bukti (*evidence gap check*):** Setelah sintesis awal, jalankan pemeriksaan deterministik dan opsional LLM untuk mendeteksi klaim yang belum didukung sumber terverifikasi atau sub-pertanyaan yang masih kosong.
- **F8.3 Loop pencarian terbatas (*bounded retry*):** Izinkan 1-2 putaran pencarian lanjutan + `fetch_fulltext` terarah khusus untuk menutup celah bukti, dengan batas keras `max_iterations`, `max_sources`, dan `budget_limit` di `cost_log.json`.
- **F8.4 Jejak audit iterasi:** Simpan riwayat tiap putaran (query baru, kandidat baru, sumber yang lolos/ditolak, perubahan cakupan bukti) ke `literature/iterations.json` agar dapat ditampilkan di Graph editor `omni-web`.

### Kriteria Selesai (Exit Criteria) F8
- Simulasi offline membuktikan loop berhenti tepat saat bukti mencukupi atau saat batas iterasi/anggaran tercapai.
- `literature/iterations.json` merekam setiap keputusan query lanjutan dan memverifikasi bahwa sumber duplikat tidak dihitung ulang.

## F9: Unified Multi-Surface Access (Web, CLI, MCP)

**Tujuan:** Menyatukan seluruh kemampuan deep riset, auto paper, dan auto jurnal agar dapat dipicu, dipantau, dan dikonsumsi secara setara lewat CLI, browser, maupun agen MCP eksternal.

### Deliverable F9
- **F9.1 Kontrak *high-level tools* pada MCP server:** Tambahkan tool tingkat tinggi di `omniresearch.mcp_server` seperti `run_research`, `generate_paper`, `generate_journal`, `get_run_status`, dan `get_run_artifact` agar agen MCP eksternal tidak perlu merangkai puluhan panggilan kecil.
- **F9.2 Peluncur run & unggah dataset di `omni-web`:** Tambahkan endpoint backend dan panel UI di `web/` untuk membuat run baru (pilih mode `report`/`paper`/`journal`, topik, bahasa, unggah CSV/JSON, format ekspor) dengan validasi jalur aman dan batas ukuran file.
- **F9.3 Pemantauan progres live S0-S15:** Tampilkan status tahap berjalan, log ringkas gate, biaya kumulatif, dan tautan unduh artefak (PDF/DOCX/PPTX/TeX/MD/SVG/CSV) langsung di `omni-web` melalui *polling* ringan.
- **F9.4 Paritas konfigurasi CLI & Web/MCP:** Pastikan semua opsi inti (`--mode`, `--data-file`, `--language`, `--paraphrase-provider`, `--max-iterations`, `--formats`) memakai skema spesifikasi (`ResearchSpec`) tunggal yang sama di CLI, Web, dan MCP.
- **F9.5 Penutupan verifikasi live MCP:** Jalankan harness `OMNI_LIVE=1` untuk transport MCP HTTP, egress proxy, dan `omni-doctor --catalog-url` menggunakan endpoint uji nyata, lalu dokumentasikan hasilnya di `docs/markdown/verification/`.

### Kriteria Selesai (Exit Criteria) F9
- Satu alur lengkap (unggah CSV -> jalankan `paper`/`journal` -> pantau S0-S15 -> unduh PDF/DOCX/PPTX) berhasil diuji langsung dari `omni-web`.
- Agen MCP eksternal dapat memicu run, memantau status, dan membaca daftar artefak melalui tool tingkat tinggi tanpa error skema.
- Dokumen verifikasi live MCP HTTP dan katalog jarak jauh tercatat dengan bukti hasil uji.

## Urutan Prioritas Eksekusi

1. **F6** terlebih dahulu (memberikan nilai langsung untuk auto paper & jurnal dari data nyata dan membereskan compile `tectonic`).
2. **F7** berikutnya (memastikan kualitas penulisan, parafrase, sitasi, dan efisiensi biaya).
3. **F8** setelah penulisan dan evaluasi stabil (menambahkan kecerdasan loop riset tanpa mengorbankan determinisme dan batas anggaran).
4. **F9** sebagai lapisan integrasi akhir yang membuka seluruh alur di Web, CLI, dan MCP agent secara seragam.

## Catatan Operasional & Aturan Repo

- Gunakan `pytest>=7,<9` saat bekerja di Python 3.10 sampai kompatibilitas dengan `pytest 9.x` terverifikasi.
- Pastikan dokumentasi bilingual (`*.md` dan `*.en.md`) tetap sinkron dan tidak memakai em dash U+2014.
- Jangan pernah menyalin kredensial live ke catatan, kode, maupun log verifikasi.
- Pesan commit tidak boleh memuat kata `vibe`, `mistral`, maupun trailer atribusi apa pun.
