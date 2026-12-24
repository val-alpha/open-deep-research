# Acceptance criteria dan hasil verifikasi

Tanggal verifikasi: 2026-12-24 UTC. Dokumen ini memisahkan hasil yang benar-benar dijalankan dari pekerjaan yang masih belum selesai.

## Ringkasan

Implementasi sekarang adalah MVP dengan adapter metadata live untuk Crossref, OpenAlex, dan arXiv. Hasil lokal mendukung klaim pipeline, artefak, anggaran, gate, ekspor dasar, verifikasi DOI/arXiv, serta E2E live dengan screening judul. Ia belum mendukung klaim integrasi produksi lengkap, Web UI, live fulltext semua penerbit, atau kompilasi template venue.

## Hasil eksekusi lokal

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Compile source | `python -m compileall -q src` | Berhasil |
| Install package | `python -m pip install -e '.[dev]'` | Berhasil; pip menampilkan warning environment lama dan notice versi pip |
| Unit dan integrasi | `python -m pytest tests -vv` | 22 passed in 2.43s |
| Smoke report | CLI `--mode report` | Status `done` |
| Smoke paper | CLI `--mode paper --formats md,tex,pdf,docx,pptx` | Status `done`; kelima file ekspor terbentuk |
| CI workflow | Parse `.github/workflows/ci.yml` dengan PyYAML dan periksa GitHub Actions | YAML valid lokal; run `51525334258` pada commit pertama kembali `success` |

Perintah tes yang dipakai secara eksplisit adalah `python -m pytest tests -vv`. Hasil tes lokal dan hasil CI remote dicatat terpisah.

## Pembaruan verifikasi M1

Tanggal pemeriksaan: 2026-12-24 UTC. Tabel berikut adalah hasil yang dijalankan ulang pada sesi ini dan terpisah dari checkpoint MVP sebelumnya.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Compile source | `python -m compileall -q src` | Berhasil |
| Tes lengkap | `python -m pytest tests -vv` | 48 passed in 3.69s |
| Lookup DOI live | `verify_citation` untuk `10.18653/v1/2020.emnlp-main.500` | `verified` melalui Crossref dengan HTTP 200 |
| Lookup arXiv live | `verify_citation` untuk `1706.03762v7` | `verified` melalui arXiv dengan HTTP 200; identifier dinormalisasi ke `1706.03762` |
| E2E live BERT | CLI `--live --topic BERT --max-sources 1 --candidate-limit 10 --formats md,pdf` | Status `done`; memilih `BERT-ATTACK: Adversarial Attack Against BERT Using BERT`; verifikasi melalui lookup Crossref HTTP 200; seluruh gate lulus; `paper.md` dan `paper.pdf` terbentuk |
| Screening artefak | `literature/screening.json` dari run `live-bert-verified` | Table 3 component dan reference entry ditandai tidak relevan; BERT-ATTACK dicatat `included: true` |

Reproduksi sebelum perbaikan memilih `Table 3: Hyperparameters for BERT, CNN, and OnSIDe-BERT-CNN.` dengan DOI component `10.7717/peerj-cs.3239/table-3`. Setelah ranking dan screening, sumber yang dipilih adalah artikel BERT yang relevan.

Review independen juga memverifikasi bahwa provenance pencarian tidak lagi otomatis menjadi `verified`. Tes negatif membuktikan sumber tanpa lookup tetap gagal pada S11 dan tidak diekspor.

## Audit dokumen dan PDF

Checkpoint sebelumnya memindai 47 file teks dan enam PDF. Pada sesi ini, audit ulang memindai 59 file teks dan enam PDF, termasuk metadata PDF. Struktur dokumen menggunakan `docs/markdown/` dan `docs/pdf/`, dengan pemetaan di `docs/markdown/FILE-MAP.md`. Pada checkpoint sebelumnya, kedua plan gabungan memiliki 17 bagian bernomor, 18 identifier FR, dan 16 tahap S0 sampai S15.

| PDF | Halaman | U+2014 | U+FFFD | Control characters | Text block di luar halaman |
|---|---:|---:|---:|---:|---:|
| `docs/pdf/plans/full-plan-omniresearch-all-in-one-autonomous-research-agent.pdf` | 12 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/PLAN-gabungan-v0-v1.en.pdf` | 13 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/v0-blueprint-all-in-one-autonomous-research-agent-deep-research-paper-jurnal.en.pdf` | 3 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/v0-blueprint-all-in-one-autonomous-research-agent-deep-research-paper-jurnal.pdf` | 6 | 0 | 0 | 0 | 0 |
| `docs/pdf/references/natural-writing-references.en.pdf` | 1 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/PLAN.en.pdf` | 3 | 0 | 0 | 0 | 0 |

Total: 38 halaman. Audit sesi ini kembali menemukan 0 U+2014, 0 U+FFFD, dan 0 control character pada teks serta metadata keenam PDF. Contact sheet seluruh halaman telah diperiksa secara visual pada checkpoint sebelumnya. Tidak terlihat clipping atau karakter rusak yang jelas. Beberapa halaman memiliki whitespace besar dan diagram kecil; ini dicatat sebagai catatan keterbacaan untuk perbaikan layout berikutnya, bukan sebagai kegagalan ekstraksi. Inspeksi visual dan pemeriksaan text block di luar halaman tidak dijalankan ulang pada sesi ini. Ejaan yang salah pada Markdown dan PDF sudah diperbaiki menjadi `parafrase`; halaman PDF yang terpengaruh telah dirender ulang dan diperiksa pada checkpoint sebelumnya. Perbandingan karakter terhadap backup menunjukkan tidak ada karakter lain yang hilang.

Audit sesi ini menemukan 0 kemunculan U+2014, 0 U+FFFD, dan 0 control character pada 59 file teks serta enam PDF. Pada checkpoint sebelumnya, pemeriksaan struktur bilingual menemukan jumlah bagian, FR, dan tahap yang sama pada versi Indonesia dan Inggris. Parafrase diperiksa secara manual dan struktural; audit ini bukan tes plagiarisme formal atau detektor AI.

## Kriteria yang belum terpenuhi

- Adapter live untuk seluruh API dan fulltext berizin belum diimplementasikan.
- Autentikasi IEEE, Notion, CORE, Semantic Scholar, BASE, dan Unpaywall belum diuji dengan kredensial pengguna.
- Web UI, plugin marketplace, resume checkpoint produksi, dan kompilasi TeX dengan engine venue belum diuji.
- Threshold similarity, PRISMA quality, latency, dan throughput belum ditentukan.
- Ranking relevansi masih deterministik berbasis judul dan belum memakai semantic similarity atau citation graph.

Detail akses sumber terdapat di `docs/markdown/verification/source-access.md` dan versi English-nya.
