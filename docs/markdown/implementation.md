# Implementasi OmniResearch MVP

## Tujuan dan batas

Dokumen ini menjelaskan scaffold yang benar-benar ada pada branch ini. Implementasi sekarang adalah MVP untuk menguji kontrak pipeline, artefak, anggaran, dan ekspor. Ia belum merupakan integrasi produksi lengkap dengan IEEE Xplore, Notion MCP, CORE, BASE, atau layanan penerbit lain.

## Tahap canonical

Urutan tahap didefinisikan di `src/omniresearch/pipeline.py`:

| Tahap | Nama | Fungsi MVP |
|---|---|---|
| S0 | routing | Menentukan mode run dari spesifikasi |
| S1 | scoping | Menulis lingkup masalah |
| S2 | planning | Menyimpan ResearchSpec sebagai JSON |
| S3 | literature_collect | Mendeduplikasi sumber dari context |
| S4 | screening | Menulis screening dan artefak PRISMA untuk mode journal |
| S5 | knowledge_extract | Membuat knowledge cards |
| S6 | synthesis | Menulis ringkasan sintesis awal |
| S7 | data_analysis | Menghitung metrik sederhana bila data tersedia |
| S8 | figures_tables | Membuat tabel dan SVG sederhana |
| S9 | section_writing | Menulis draf per section |
| S10 | assemble | Merakit manuscript Markdown dan TeX |
| S11 | integrity_gates | Memeriksa sitasi, provenance angka, evidence claim, dan fitness hasil |
| S12 | review_loop | Mengulang penulisan bila gate gagal, dengan batas ronde |
| S13 | style_paraphrase | Menormalkan whitespace dan mengganti U+2014 |
| S14 | export | Mengekspor format yang diminta |
| S15 | archive | Menyimpan manifest dan status run |

## Identifier dan alias

`src/omniresearch/identifiers.py` menyimpan alias kanonik untuk tool dan skill. Pemetaan venue skill memisahkan skill penulisan internal dari tool eksternal. Alias digunakan agar nama plan lama dan implementasi baru tidak saling bertentangan.

## Artefak dan integritas

`ArtifactStore` membuat direktori run, menulis artefak, menghitung SHA-256, dan mencegah path traversal. `BudgetTracker` menolak pelampauan batas USD atau token. Gate S11 menghasilkan `audit/gates.json`; kegagalan dapat memicu review loop sebelum run dinyatakan gagal.

## Ekspor

Markdown dan TeX dihasilkan tanpa dependensi tambahan. DOCX dan PPTX memakai implementasi minimal dalam `export.py`. PDF menggunakan ReportLab bila dependensi optional `pdf` atau `dev` terpasang. Ekspor minimal belum menjamin tata letak akademik penuh untuk semua dokumen.

## Pengujian

Perintah resmi pada sesi ini:

```bash
python -m compileall -q src
python -m pytest tests -vv
```

Tes mencakup validasi spesifikasi, alias, manifest, path traversal, batas anggaran, tool, pipeline, gate failure, PRISMA, ekspor, dan load run paralel. Hasil aktual dicatat di `docs/markdown/verification/` setelah dijalankan ulang.

## Migrasi identifier

Saat menghubungkan adapter live, gunakan identifier kanonik dari modul tersebut, bukan nama alat acak dari dokumen lama. Setiap adapter harus memiliki kontrak input, output, authentication, rate limit, license, dan kegagalan yang terdokumentasi. Jangan menganggap stub retrieval sebagai bukti akses live.
