# Register sumber jurnal dan penelitian internasional

Register ini adalah titik masuk terpilih untuk agent riset, bukan klaim daftar terlengkap atau peringkat kualitas. Metadata paper diverifikasi melalui API arXiv dan Crossref pada 2026-12-24 UTC. Judul paper dipertahankan sebagai identifier bibliografis, bukan kutipan prosa.

## Venue internasional yang umum digunakan

| Venue | URL resmi | Hasil uji homepage dari environment |
|---|---|---|
| Nature | https://www.nature.com/ | HTTP 200 |
| Science | https://www.science.org/ | HTTP 403 dari environment; URL resmi tetap dicatat |
| Cell | https://www.cell.com/ | HTTP 403 dari environment; URL resmi tetap dicatat |
| PNAS | https://www.pnas.org/ | HTTP 403 dari environment; URL resmi tetap dicatat |
| The Lancet | https://www.thelancet.com/ | HTTP 403 dari environment; URL resmi tetap dicatat |
| New England Journal of Medicine | https://www.nejm.org/ | HTTP 403 dari environment; URL resmi tetap dicatat |
| IEEE Xplore | https://ieeexplore.ieee.org/ | HTTP 200 untuk homepage; API tetap memerlukan verifikasi khusus |
| ACM Digital Library | https://dl.acm.org/ | HTTP 403 dari environment; URL resmi tetap dicatat |
| NeurIPS | https://neurips.cc/ | HTTP 200 |
| ICML | https://icml.cc/ | HTTP 200 |
| ICLR | https://iclr.cc/ | HTTP 200 |

HTTP 403 pada homepage bukan bukti bahwa venue tidak ada atau bahwa semua API-nya tertutup. Akses fulltext dapat memerlukan subscription, API key, atau persetujuan lisensi.

## Paper foundational dan metodologi

| Paper | Identifier dan URL | Bukti verifikasi |
|---|---|---|
| Attention Is All You Need | arXiv:1706.03762, https://arxiv.org/abs/1706.03762 | API arXiv HTTP 200; judul cocok |
| BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding | DOI 10.18653/v1/N19-1423, https://doi.org/10.18653/v1/N19-1423 | Crossref HTTP 200; judul dan DOI cocok |
| Deep Residual Learning for Image Recognition | DOI 10.1109/CVPR.2016.90, https://doi.org/10.1109/CVPR.2016.90 | Crossref HTTP 200; judul dan DOI cocok |
| Adam: A Method for Stochastic Optimization | arXiv:1412.6980, https://arxiv.org/abs/1412.6980 | API arXiv HTTP 200; judul cocok |
| PRISMA 2020 explanation and elaboration: updated guidance and exemplars for reporting systematic reviews | DOI 10.1136/bmj.n160, https://doi.org/10.1136/bmj.n160 | Crossref HTTP 200; judul dan DOI cocok |
| The FAIR Guiding Principles for scientific data management and stewardship | DOI 10.1038/sdata.2016.18, https://doi.org/10.1038/sdata.2016.18 | Crossref HTTP 200; judul dan DOI cocok |
| DeepResearch Bench: A Comprehensive Benchmark for Deep Research Agents | arXiv:2506.11763, https://arxiv.org/abs/2506.11763 | API arXiv HTTP 200; judul cocok; benchmark, bukan corpus paper umum |

## Aturan penggunaan untuk agent

1. Gunakan DOI atau arXiv ID sebagai kunci deduplikasi, lalu simpan URL landing page dan endpoint API yang benar-benar dipanggil.
2. Jangan menyamakan reputasi venue dengan lisensi penuh. Setiap PDF atau fulltext harus diperiksa lisensinya per artikel.
3. Gunakan Crossref, OpenAlex, DataCite, arXiv, PubMed, Europe PMC, DOAJ, dan OpenCitations untuk metadata sesuai cakupan masing-masing.
4. Untuk venue yang mengembalikan HTTP 403 dari environment, gunakan dokumentasi resmi atau kredensial yang diizinkan; jangan melakukan bypass.
5. Simpan status `documentation_verified`, `live_tested`, atau `not verified` beserta tanggal dan bukti respons.
