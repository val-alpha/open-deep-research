# Roadmap F10: Standar Publikasi Asli (Paper & Jurnal)

Dokumen ini melanjutkan roadmap OmniResearch (`val-alpha/open-deep-research`) setelah F1-F9 (baseline `308911b`, 25 Desember 2026) untuk membawa mode `paper` dan `journal` mendekati standar pengajuan konferensi dan jurnal ilmiah nyata (IMRaD lengkap, transparansi deklarasi, cross-reference visual, dan paket *supplementary*).

## F10.1: Metadata Penulis & Blok *Declarations* Wajib [Selesai]
- Perluas `ResearchSpec` (`src/omniresearch/spec.py`) dengan `authors` (nama, afiliasi, ORCID, *corresponding author*), `keywords`, dan `declarations` (`funding`, `conflicts_of_interest`, `ethics_approval`, `consent`, `data_availability`, `code_availability`).
- Render blok penulis/afiliasi/keywords di `render_conference_tex()` dan `render_journal_tex()`.
- Render bagian **`Declarations`** secara wajib di mode `journal` (LaTeX), otomatis mengisi `Not applicable.` bila belum diisi pengguna. (Paritas DOCX sudah ditambahkan pada F11.6.)

## F10.2: Penulisan Narasi Data-Grounded & *Related Work* [Selesai]
- Suntikkan ringkasan `analysis/metrics.json` dan daftar label `fig:*`/`tab:*` ke konteks `LlmSectionWriter` untuk section `results` dan `discussion`.
- Lengkapi struktur section: `related_work` untuk `paper` via `default_academic_sections(mode="paper")`, serta sub-bagian **`## Reproducibility`** (`method`) dan **`## Limitations`** (`discussion`) pada template deterministik.
- Simpan alasan error terstruktur (non-rahasia, token disanitasi) di `audit/writer_status.json` dan tambahkan *numeric guard* untuk memastikan angka yang dikutip LLM cocok dengan `metrics.json` dan metadata sumber.

## F10.3: Multi-Template *Venue* & *Reporting Guidelines* [Selesai]
- Tambah preset *venue* LaTeX (`default`, `none`, `ieee`, `acm` untuk `paper`; `elsarticle`, `springer`, `generic` untuk `journal`).
- Tambahkan diagram alur PRISMA visual (`figures/prisma_flow.svg/.pdf`) yang terpasang di LaTeX jurnal, serta dukungan checklist opsional `STROBE` dan `CONSORT` (`literature/{strobe,consort}_checklist.{json,md}`).

## F10.4: Cross-Reference Nyata & Paket *Supplementary Material* [Selesai]
- Sematkan seluruh gambar (`fig:*`) dan tabel `booktabs` (`tab:main`, `tab:table_summary`, `tab:table_correlations`, `tab:table_groups`) dengan `\label{...}` dan ringkasan referensi `\ref{tab:...}` / `\ref{fig:...}` di dalam naskah.
- Kemas `export/supplementary/` berisi `dataset_snapshot.json`, `metrics.json`, skrip reproduksi gambar (`reproduce_figures.py` / `reproduce_figure.py`), tabel CSV lengkap (`figures/*.csv`), dan `README_REPRODUCE.md`.

## Status Verifikasi
- `compileall -q src`: lulus tanpa error.
- Suite F10.1-F10.4, F6, F7, F9, `test_llm_writer.py`, `test_journal.py`, `test_pipeline.py`, `test_e2e.py`, `test_spec.py`: seluruhnya lulus (run verifikasi terakhir F10.4: `41 passed in 34.13s`).
- Verifikasi live gateway untuk kriteria 4 dari 6 section LLM (dengan `metrics.json`): `not verified` (menunggu kestabilan gateway LLM lokal).

## Exit Criteria F10
- Mode `journal` selalu menghasilkan blok `Declarations` lengkap dan metadata penulis terstruktur di TeX/PDF.
- Minimal 4 dari 6 section ditulis live oleh LLM (mengutip metrik nyata dari `metrics.json`) saat gateway aktif.
- Seluruh grafik dan tabel yang dihasilkan dirujuk di teks, dan `export/supplementary/` siap diarsipkan.
