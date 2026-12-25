# Roadmap F11: TODO Poles Tipografi, Tata Letak PDF, & Kedalaman Riset

Dokumen ini mencatat seluruh temuan audit visual pada `output/test-f10-auto-paper/export/paper.pdf` dan `output/test-f10-auto-journal/export/paper.pdf` (commit `c46400f`, 26 Desember 2026) sebagai daftar TODO terstruktur agar tidak ada yang terlewat.

## Sudah Dikerjakan (Selesai pada F11)
- [x] **F11.1 Skala tabel *shrink-only*:** Ganti `\resizebox{\columnwidth}{!}` di `src/omniresearch/templates.py` dengan `\sbox0{...}\ifdim\wd0>...` agar tabel kecil (seperti `Table 3`) tidak membesar raksasa, sementara tabel lebar tetap muat di margin.
- [x] **F11.2 Hapus duplikasi `Abstract` di mode jurnal:** Tambahkan `skip_abstract=True` di `_markdown_parts()` saat dipanggil dari `render_journal_tex()` sehingga `Abstract` hanya muncul satu kali di frontmatter jurnal.
- [x] **F11.3 Hierarki subheading & cegah `Declarations` terbelah:** Promosikan `###` ke `\subsection` bila belum ada `##` di bawah `\section` aktif (`3.1`, bukan `3.0.1`), lalu tambahkan `\usepackage{placeins}` + `\FloatBarrier` sebelum `\section{Declarations}` dan sebelum `References` (plus `\begin{samepage}`/`\nopagebreak`) agar float tidak membelah blok deklarasi.
- [x] **F11.4 Pematahan baris path panjang & pembersihan catatan internal BibTeX:** Tambahkan `\sloppy` di preamble LaTeX agar path panjang seperti `spec/research_spec.json` tidak meluap margin kanan, dan hapus teks internal `Verified: True; License: not recorded` dari field `note` BibTeX (`src/omniresearch/references.py`).

## Berikutnya (Terencana / Belum Dikerjakan)
- [x] **F11.5 Filter korelasi trivial & duplikasi grafik:** Hindari memplot `Figure 1` yang identik dengan `figure_trend`, serta beri guard agar korelasi derivatif trivial (mis. `bytes vs kb`, `r = 1.0`) tidak menjadi `Table 3` / `Figure 5` utama.
- [x] **F11.6 Pengayaan kedalaman akademik & sitasi:**
  - [x] Ambil minimal 5-10 sumber eksternal terverifikasi (selesai: 9 sumber total di `output/test-f10-auto-journal/`, terdiri dari 1 repo GitHub + 8 paper arXiv terverifikasi live via `export.arxiv.org`).
  - [x] Jalankan ulang `output/test-f10-auto-journal/` secara live agar 6/6 section ditulis LLM (selesai: `abstract` via `claude-opus-5-5`, 5 section via `claude-haiku-5-5`, `PDF 96.758 byte`, `DOCX 14.386 byte`, 9 sumber terverifikasi).
  - Hubungkan evaluator *fulltext eligibility* (`src/omniresearch/eval.py`) ke alur PRISMA jurnal (terhubung di `journal.py` & `pipeline.py`; verifikasi kompilasi kelas LaTeX penerbit & live 6/6 LLM menunggu environment/gateway).
  - [x] Tambahkan paritas blok `Declarations` dan ORCID ke ekspor DOCX jurnal (`export_journal_docx`).
  - [x] Tambahkan preset opt-in dan deteksi `kpsewhich` untuk kelas LaTeX resmi penerbit (`IEEEtran.cls`, `acmart.cls`, `sn-jnl.cls`).
