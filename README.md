# OmniResearch

OmniResearch adalah repositori untuk merancang dan menguji alur riset otonom bilingual. Dokumen perencanaan berada di `docs/markdown/plans/` dan `docs/pdf/plans/`; implementasi MVP berada di `src/omniresearch/`.

## Status saat ini

Implementasi saat ini adalah MVP dan scaffold pengujian, bukan integrasi produksi lengkap dengan semua API penerbit. Pipeline canonical memiliki tahap S0 sampai S15. Artefak run disimpan dengan manifest SHA-256, batas anggaran, gate integritas, dan ekspor Markdown, TeX, PDF, DOCX, serta PPTX.

F5.1 menambahkan ledger biaya per tahap di `audit/cost_log.json`, termasuk untuk run yang gagal. Pipeline masih memakai `demo_fixed_charge`, bukan klaim biaya LLM aktual.

## F5.2 Plugin marketplace MCP

Salin `mcp_servers.example.yaml` ke `mcp_servers.yaml` dan sesuaikan server MCP eksternal. File aktual diabaikan oleh Git. Atur `OMNIRESEARCH_MCP_CONFIG` ke path file tersebut; tanpa variable ini, tidak ada plugin yang dimuat dari CWD.

```bash
export OMNIRESEARCH_MCP_CONFIG=/path/to/mcp_servers.yaml
PYTHONPATH=src python -m omniresearch.mcp_server
```

Method `plugins/list` menampilkan status server tanpa command atau environment. `tools/list` mengagregasi tool core dan plugin dengan nama `plugin__tool`. `tools/call` meneruskan panggilan ke plugin melalui stdio. Config mendukung allowlist tool, timeout, dan environment eksplisit. Plugin dijalankan tanpa shell dengan environment minimal, dan kegagalan satu plugin tidak menyembunyikan tool core. Integrasi katalog marketplace jarak jauh dan klien MCP HTTP dengan registry belum diimplementasikan.

## F5.3 Parafrase multibahasa

Provider default adalah normalisasi deterministik dengan status `normalized_only`. Untuk parafrase aktual melalui Mistral, atur `MISTRAL_API_KEY`, opsional `OMNIRESEARCH_MISTRAL_MODEL`, serta harga token `OMNIRESEARCH_MISTRAL_PROMPT_PRICE_USD_PER_MILLION` dan `OMNIRESEARCH_MISTRAL_COMPLETION_PRICE_USD_PER_MILLION`. Gunakan `--paraphrase-provider mistral`, `--source-language`, dan target `--language en` atau `--language id`.

```bash
export MISTRAL_API_KEY=your-key
export OMNIRESEARCH_MISTRAL_PROMPT_PRICE_USD_PER_MILLION=0.1
export OMNIRESEARCH_MISTRAL_COMPLETION_PRICE_USD_PER_MILLION=0.3
PYTHONPATH=src python -m omniresearch.cli --mode report --topic "AI agents" --source-language en --language id --paraphrase-provider mistral --formats md
```

Nilai harga pada contoh hanya placeholder dan harus diganti dengan harga resmi provider.

Config Mistral divalidasi sebelum run dimulai. Setiap run menulis `manuscript/paraphrase.json` dengan provider, model, source/target language, detected language, status, usage, biaya, token, dan hash input/output. Usage aktual, termasuk error setelah response HTTP, dicatat ke budget. Output ditolak bila menambah atau mengurangi angka, DOI, arXiv, URL, mengubah heading level, bentuk tabel, atau isi code fence. Tanpa kredensial Mistral, verifikasi live parafrase belum dilakukan.

## F5.4 Registry plugin thread-safe

Registry plugin kini melindungi discovery, tool map, status, dan error dengan lock. Setiap koneksi stdio mem serialisasi request JSON-RPC agar response tidak dikonsumsi oleh thread yang salah. Panggilan ke plugin yang sama diproses berurutan, sedangkan plugin berbeda dapat dipanggil konkuren. `close()` terminal dan idempoten, menunggu panggilan aktif selesai, serta menolak operasi setelah shutdown. Tes memakai fixture subprocess nyata dengan delay untuk mereproduksi race sebelum fix dan memverifikasi serialisasi sesudah fix. Satu plugin yang hang dapat menahan panggilan ke plugin yang sama hingga timeout; discovery dan shutdown juga dapat menahan operasi registry selama batas tersebut. Integrasi katalog remote dan klien MCP HTTP dengan registry, serta interop non-Python, tetap belum diimplementasikan atau diverifikasi.

## F5.5 Tilde code fence

Normalizer dan validator parafrase kini mengenali code fence backtick dan tilde, termasuk fence berindentasi. Penutupan harus memakai marker yang sama dan panjang minimal sama dengan pembuka. Isi kode, blank line, trailing whitespace, dan em dash di dalam fence tetap preserved. Penutup yang lebih pendek atau marker lain di dalam kode tidak lagi menutup blok. Indentasi legacy tetap didukung. Parser ini bukan implementasi CommonMark lengkap.

## F5.6a Katalog metadata plugin remote

`RemotePluginCatalog` memuat metadata dari URL katalog dengan HTTP client dan resolver yang dapat di-inject. Schema hanya menerima root `plugins` dan field entry yang diketahui. URL harus HTTPS pada host allowlist, tanpa userinfo, query, fragment, atau port selain 443. Alamat IP literal dan hasil resolusi DNS yang non-public ditolak, serta transport default tidak mengikuti redirect. Literal IPv6 belum didukung pada increment ini.

Katalog ini belum terhubung ke `PluginRegistry`. F5.6b menyediakan klien MCP HTTP dengan tes offline, tetapi integrasi registry, instalasi otomatis, dan verifikasi live tetap belum diimplementasikan atau diverifikasi. Perlindungan DNS pinning atau egress proxy tetap diperlukan untuk deployment yang menangani hostname tidak tepercaya.

## F5.6b Klien MCP HTTP JSON dan SSE

`RemoteMcpClient` mendukung `initialize`, `notifications/initialized`, `tools/list`, dan `tools/call` melalui Streamable HTTP versi 2025-06-18. Setiap message dikirim dengan POST dan header `Accept: application/json, text/event-stream` serta `MCP-Protocol-Version`. Respons JSON dan SSE divalidasi, termasuk ID JSON-RPC, notifikasi server, dan shape tool result. HTTP client dan resolver dapat di-inject untuk tes offline.

Klien ini belum terhubung ke `PluginRegistry` dan belum mendukung GET, session, OAuth, atau verifikasi live. DNS pinning, egress proxy, dan batas ukuran response pada transport tetap menjadi batas deployment.

## Menjalankan pengujian

Persyaratan: Python 3.10 atau lebih baru. Instalasi package juga memasang `python-pptx` untuk export PPTX yang kompatibel dengan OOXML.

```bash
python -m pip install -e '.[dev]'
python -m compileall -q src
python -m pytest tests -vv
```

Contoh CLI:

```bash
PYTHONPATH=src python -m omniresearch.cli --mode report --topic "AI agents" --run-id demo-report --output /tmp/omni-demo-report
PYTHONPATH=src python -m omniresearch.cli --mode paper --topic "AI agents" --run-id demo-paper --output /tmp/omni-demo-paper --formats md,tex,pdf,docx,pptx
```

Contoh laporan live dengan screening dan ranking judul:

```bash
PYTHONPATH=src python -m omniresearch.cli --live --topic "BERT" --run-id live-bert --output /tmp/omni-live-bert --max-sources 1 --candidate-limit 10 --formats md,pdf
```

Contoh paper live dengan data dan ekspor TeX/PDF:

```bash
PYTHONPATH=src python -m omniresearch.cli --live --mode paper --topic "BERT" --run-id live-paper --output /tmp/omni-live-paper --data "1,2,3,4" --formats md,tex,pdf
```

Paper live memerlukan engine TeX untuk PDF dan dependensi `figures` untuk figure. Demo dan tes menggunakan compiler PDF injeksi.

Contoh jurnal live dengan PRISMA metadata, quality score, elsarticle PDF, DOCX, dan PPTX:

```bash
PYTHONPATH=src python -m omniresearch.cli --live --mode journal --topic "BERT" --run-id live-journal --output /tmp/omni-live-journal --max-sources 1 --candidate-limit 10 --quality-threshold 0.6 --formats md,tex,pdf,docx,pptx
```

Jurnal live memerlukan engine TeX dengan package `elsarticle` untuk PDF. PRISMA yang dihasilkan bersifat metadata-only; fulltext eligibility assessment tidak diklaim dilakukan.

Runner live mencatat keputusan screening di `literature/screening.json`. Provenance pencarian saja tidak dianggap sebagai verifikasi sitasi. Sumber yang gagal verifikasi tetap dipertahankan agar gate dapat menolaknya.

## MCP F1

Jalankan server dengan `PYTHONPATH=src python -m omniresearch.mcp_server`. Tool `search_web` memerlukan `EXA_API_KEY` dari environment. Tool `fetch_fulltext` mendukung file lokal, URL, PDF, dan HTML dengan jail path melalui `OMNIRESEARCH_INPUT_DIR` serta pemblokiran target SSRF. Tool `compile_tex` memerlukan engine `tectonic`, `pdflatex`, `xelatex`, atau `lualatex` dan membatasi `output_path` melalui `OMNIRESEARCH_OUTPUT_DIR`.

Hasil demo ditulis ke direktori sementara. CLI demo tidak mengklaim telah mengambil sumber live dari penerbit.

## F6-F9 Data-to-paper, academic writing, iterative loop, dan multi-surface

- **F6 (F6.1-F6.4):** Input dataset terstruktur `--data-file` (CSV/JSON) dengan snapshot ter-hash (`src/omniresearch/dataset.py`), statistik deskriptif/korelasi/grup (`src/omniresearch/analysis.py`), multi-figure otomatis dengan metadata caption/label (`src/omniresearch/figures.py`), multi-tabel `booktabs`, serta bundling `export/figures/*.pdf` dan `export/references.bib` agar `tectonic paper.tex` berjalan langsung dari dalam folder `export/`.
- **F7 (F7.1-F7.5):** Template dan fallback per section untuk 6 section akademik utama (`default_academic_sections()`), `ModelRouter` berbasis peran (`src/omniresearch/model_router.py`), dukungan bahasa `en`/`id` pada `LlmSectionWriter`, evaluasi lokal `evaluate_run_dir()` dan opsi *fulltext eligibility* PRISMA (`src/omniresearch/eval.py`), serta pin `pytest>=7,<9` untuk Python 3.10.
- **F8 (F8.1-F8.4):** Scoping/klarifikasi opsional, evaluator celah bukti, loop pencarian terbatas anggaran/iterasi/sumber tanpa duplikasi, dan jejak audit `literature/iterations.json` (`src/omniresearch/iterative.py`).
- **F9 (F9.1-F9.4):** Lapisan workflow bersama (`src/omniresearch/workflows.py`), 5 tool tingkat tinggi pada server MCP (`run_research`, `generate_paper`, `generate_journal`, `get_run_status`, `get_run_artifact`), serta endpoint `POST /api/runs` dan `GET /api/runs/<run_id>/status` di `omni-web`. Verifikasi live HTTP MCP (`OMNI_LIVE=1`, F9.5) masih `not verified`.

## F10 Standar publikasi akademik (paper dan jurnal)

- **F10.1:** Metadata penulis (`AuthorSpec`: nama, afiliasi, ORCID, *corresponding author*), `keywords`, dan blok `Declarations` (`DeclarationsSpec`: funding, conflict of interest, ethics approval, consent, data availability, code availability) pada `ResearchSpec`, `render_conference_tex()`, dan `render_journal_tex()`. Mode `journal` selalu menampilkan `\section{Declarations}` dengan default `Not applicable.` bila kosong.
- **F10.2:** Injeksi ringkasan `analysis/metrics.json` dan label `fig:*`/`tab:*` ke `LlmSectionWriter`, *numeric guard* untuk menolak angka yang tidak cocok dengan metrik/sumber, sanitasi error non-rahasia ke `audit/writer_status.json`, section `related_work` pada `default_academic_sections(mode="paper")`, serta sub-bagian `## Reproducibility` dan `## Limitations`.
- **F10.3:** Preset venue LaTeX (`default`, `ieee`, `acm` untuk `paper`; `elsarticle`, `springer`, `generic` untuk `journal`), diagram alur PRISMA visual (`figures/prisma_flow.svg/.pdf`), serta checklist opsional `STROBE` dan `CONSORT`.
- **F10.4:** Cross-reference `
ef{tab:...}` dan `
ef{fig:...}` untuk seluruh tabel `booktabs` dan grafik yang dihasilkan, serta paket `export/supplementary/` (`dataset_snapshot.json`, `metrics.json`, skrip reproduksi gambar, tabel CSV, dan `README_REPRODUCE.md`).

## Dokumentasi

- `docs/markdown/plans/PLAN-gabungan-v0-v1.md`: rencana gabungan berbahasa Indonesia.
- `docs/markdown/plans/PLAN-gabungan-v0-v1.en.md`: versi bahasa Inggris.
- `docs/markdown/plans/ROADMAP-F10.md` dan `docs/markdown/plans/ROADMAP-F10.en.md`: roadmap dan status F10 standar publikasi.
- `docs/markdown/plans/ROADMAP-F11.md` dan `docs/markdown/plans/ROADMAP-F11.en.md`: TODO poles tipografi, layout PDF, dan kedalaman riset.
- `docs/markdown/plans/ROADMAP-F12.md` dan `docs/markdown/plans/ROADMAP-F12.en.md`: rencana paritas live MCP & Web untuk F10/F11 serta panduan pengguna end-to-end.
- `docs/markdown/plans/ROADMAP-F13.md` dan `docs/markdown/plans/ROADMAP-F13.en.md`: rencana pematangan standar publikasi global untuk auto paper dan auto journal.
- `docs/markdown/USER-GUIDE-F10-F12.md` dan `docs/markdown/USER-GUIDE-F10-F12.en.md`: panduan pengguna end-to-end untuk CLI, Python, MCP, dan Web.
- `docs/markdown/implementation.md`: tahap pipeline, identifier, dan batas MVP.
- `docs/markdown/verification/`: hasil verifikasi akses dan penerimaan.
- `docs/pdf/plans/`: PDF plan dan blueprint.
- `docs/markdown/FILE-MAP.md` dan `docs/markdown/FILE-MAP.en.md`: pemetaan path lama dan baru.
- `.agents/skills/`: skill internal project.

## Aturan penulisan dan commit

Dokumentasi yang dihasilkan tidak boleh memakai em dash U+2014. Gunakan parafrase yang jelas dan tetap akademis. Pesan commit tidak boleh memuat kata `vibe` atau `mistral`, termasuk trailer atribusi atau co-author.
