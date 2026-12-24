# OmniResearch

OmniResearch adalah repositori untuk merancang dan menguji alur riset otonom bilingual. Dokumen perencanaan berada di `docs/plans/`; implementasi MVP berada di `src/omniresearch/`.

## Status saat ini

Implementasi saat ini adalah MVP dan scaffold pengujian, bukan integrasi produksi lengkap dengan semua API penerbit. Pipeline canonical memiliki tahap S0 sampai S15. Artefak run disimpan dengan manifest SHA-256, batas anggaran, gate integritas, dan ekspor Markdown, TeX, PDF, DOCX, serta PPTX.

## Menjalankan pengujian

Persyaratan: Python 3.10 atau lebih baru.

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

Hasil demo ditulis ke direktori sementara. CLI demo tidak mengklaim telah mengambil sumber live dari penerbit.

## Dokumentasi

- `docs/plans/PLAN-gabungan-v0-v1.md`: rencana gabungan berbahasa Indonesia.
- `docs/plans/PLAN-gabungan-v0-v1.en.md`: versi bahasa Inggris.
- `docs/implementation.md`: tahap pipeline, identifier, dan batas MVP.
- `docs/verification/`: hasil verifikasi akses dan penerimaan.

## Aturan penulisan dan commit

Dokumentasi yang dihasilkan tidak boleh memakai em dash U+2014. Gunakan parafrase yang jelas dan tetap akademis. Pesan commit tidak boleh memuat kata `vibe` atau `mistral`, termasuk trailer atribusi atau co-author.
