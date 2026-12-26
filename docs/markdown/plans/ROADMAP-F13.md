# Roadmap F13: Pematangan Standar Publikasi Global untuk Auto Paper dan Auto Journal

Dokumen ini merencanakan tahap **F13** berdasarkan audit nyata terhadap artefak `output/test-f10-auto-paper` dan `output/test-f10-auto-journal` serta kode renderer/writer saat ini. Target utamanya adalah menutup celah tipografi, kualitas abstrak, kelengkapan bibliografi BibTeX, kedalaman PRISMA, dan kesiapan evaluasi empiris agar keluaran mendekati standar konferensi dan jurnal internasional bereputasi (IEEE, ACM, Springer, Elsevier, APA).

## Temuan Audit Awal
- **Abstrak jurnal tertimpa placeholder:** pada `output/test-f10-auto-journal/manuscript/paper.tex`, blok `\begin{abstract}` masih berisi 2 kalimat generik padahal `sections/abstract.md` sudah ditulis LLM sepanjang 284 kata.
- **Format abstrak paper menyalahi konvensi global:** pada `output/test-f10-auto-paper/manuscript/paper.tex`, abstrak memakai `\section*{Abstract}` alih-alih `\begin{abstract}`, `Keywords` ditaruh sebelum Abstract, panjangnya 302 kata, dan memuat `\cite{...}` di dalam abstrak.
- **Metadata & paket PDF belum lengkap:** `ORCID` belum dirender pada kedua `paper.tex`, dan TeX jurnal belum memuat `\usepackage{natbib}` maupun `\usepackage{hyperref}`.
- **Proporsi section & bagian pendukung:** bagian `Conclusion` mencapai 735-760 kata (terlalu panjang dibanding standar umum 150-350 kata). `Acknowledgements`, `Threats to Validity`, dan `Appendix` belum otomatis tersedia; `CRediT` belum muncul pada mode `paper`.
- **Native publisher class:** kedua output F10 masih memakai `\documentclass{article}` alih-alih class penerbit native (`IEEEtran`, `acmart`, `sn-jnl`, `elsarticle`).
- **Kualitas dan jumlah referensi:** kedua output hanya memiliki 9 sumber (8 preprint arXiv dan 1 repositori GitHub), dengan 0/9 entri BibTeX memiliki `doi`, `journal`, `booktitle`, `volume`, `number`, atau `pages`.
- **Kedalaman PRISMA & pemisahan guideline:** `test-f10-auto-journal` mencatat `duplicates_removed: 0`, `records_excluded: 0`, `fulltext_status: "not_performed"`, `fulltext_retrieved: 0`, dan tetap menulis `strobe_checklist.json/.md` padahal konteksnya adalah review literatur.

## Daftar TODO F13
- [x] **F13.1 Perbaikan abstrak, urutan Keywords, ORCID, dan paket PDF dasar:**
  - Pastikan `render_journal_tex()` merender isi aktual `sections/abstract.md` ke dalam `\begin{abstract}...\end{abstract}`, bukan kalimat placeholder statis.
  - Pastikan `render_conference_tex()` memakai `\begin{abstract}...\end{abstract}` standar dan menempatkan `Keywords` sesudah Abstract (bukan sebelum).
  - Tambahkan guard pada writer/renderer untuk membatasi abstrak ke 150-250 kata dan melarang perintah `\cite{...}` atau sitasi kurung siku di dalam abstrak.
  - Render `ORCID` penulis pada blok `\author{...}` atau footnote metadata untuk mode `paper` maupun `journal`.
  - Pastikan kedua renderer memuat `\usepackage{hyperref}` (dan `\usepackage{natbib}` untuk mode jurnal) agar sitasi, DOI, URL, dan `\ref{...}` dapat diklik pada PDF.
- [x] **F13.2 Proporsi section dan bagian akademik pendukung:**
  - Perketat `word_target` untuk `conclusion` menjadi 180-300 kata pada `default_academic_sections()` untuk mode `paper` maupun `journal`.
  - Tambahkan dukungan bagian opsional `Acknowledgements`, `Threats to Validity` (standar CS/SE), dan `Appendix`.
  - Aktifkan dukungan `CRediT` (Author Contributions) secara konsisten pada mode `paper` selain mode `journal`.
- [x] **F13.3 Pengayaan literatur dan kelengkapan BibTeX:**
  - Naikkan default rekomendasi `min_papers` (20-30 untuk original paper dan 30-50 untuk systematic review) dengan tetap mempertahankan override cepat untuk pengujian offline/smoke test.
  - Tambahkan prioritas peringkat untuk artikel peer-reviewed ber-DOI (Crossref/OpenAlex) di atas preprint tanpa venue.
  - Perkaya generator `references.bib` agar mengekstrak dan memformat `doi`, `journal`/`booktitle`, `volume`, `number`, `pages`, dan tipe entri yang sesuai (`@article`, `@inproceedings`, bukan `@misc` untuk semua).
- [x] **F13.4 PRISMA 2020 otomatis, full-text eligibility, dan pemisahan checklist:**
  - Integrasikan ekstraksi teks open-access (arXiv/Unpaywall) untuk mengisi `fulltext_records` secara otomatis beserta alasan eksklusi yang teraudit.
  - Perbaiki generator checklist agar `strobe_checklist.*` dan `consort_checklist.*` hanya dibuat saat `reporting_guideline` secara eksplisit memilihnya (tidak ikut muncul pada review literatur PRISMA murni).
  - Laporkan statistik deduplikasi dan eksklusi judul/abstrak/full-text secara transparan pada diagram dan ringkasan PRISMA.
- [x] **F13.5 Validasi native publisher class dan modul evaluasi empiris:**
  - Uji kompilasi PDF end-to-end dengan `use_native_class=True` (`IEEEtran`, `acmart`, `sn-jnl`, `elsarticle`) dengan fallback aman dan catatan di `audit/run_summary.json` bila class tidak terpasang di lingkungan TeX.
  - Tambahkan opsi tabel/analisis statistik inferensial dasar (uji hipotesis, *p-value*, interval kepercayaan, *effect size*) ketika dataset memiliki kolom grup atau perbandingan baseline.
- [x] **F13.6 Verifikasi, audit ulang, dan regresi:**
  - Tambahkan unit test untuk seluruh guard F13.1-F13.4 (abstrak tanpa sitasi, urutan Keywords, ORCID, `hyperref`, proporsi Conclusion, metadata BibTeX, pemisahan checklist PRISMA vs STROBE).
  - Jalankan ulang audit otomatis pada hasil baru `paper` dan `journal` (mode live) dan pastikan `MISSING_LABELS: []`, semua gate lulus, dan checklist di atas terverifikasi.
