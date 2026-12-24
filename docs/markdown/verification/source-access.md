# Verifikasi akses sumber akademik

Tanggal pemeriksaan: 2026-12-24 UTC. Pemeriksaan ini adalah snapshot dari environment sesi, bukan jaminan ketersediaan permanen. Tidak ada kredensial yang ditampilkan atau digunakan.

## Metode

Endpoint publik dipanggil dengan `curl` satu kali per endpoint, dengan timeout 25 detik. Dokumentasi resmi dibaca melalui connector Exa. Status HTTP dicatat bersama isi respons singkat. Tidak ada variabel kredensial sumber akademik yang tersedia pada environment shell, sehingga pengujian dengan API key tidak dijalankan.

## Hasil live

| Sumber | Endpoint uji | Hasil observasi | Kesimpulan |
|---|---|---|---|
| Crossref | `https://api.crossref.org/works?rows=1` | HTTP 200, JSON `status: ok` dan daftar works | Metadata publik berhasil diakses |
| OpenAlex | `https://api.openalex.org/works?per-page=1` | HTTP 200, JSON metadata dan notice shared daily budget tanpa API key | Metadata publik berhasil; quota tanpa key dibatasi per IP |
| arXiv | `https://export.arxiv.org/api/query?search_query=all:electron&max_results=1` | HTTP 200, Atom XML | Metadata preprint berhasil diakses |
| DataCite | `https://api.datacite.org/dois?query=electron&page[size]=1` | HTTP 200, JSON DOI records | Metadata DOI berhasil diakses |
| PubMed E-utilities | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=electron&retmode=json&retmax=1` | HTTP 200, JSON esearch | Metadata biomedis berhasil diakses |
| Europe PMC | `https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=electron&format=json&pageSize=1` | HTTP 200, JSON resultList | Metadata dan pencarian berhasil diakses |
| DOAJ | `https://doaj.org/api/v4/search/articles/electron` | HTTP 200, JSON total dan results | Metadata artikel open access berhasil diakses |
| OpenCitations | `https://api.opencitations.net/index/v2/citation-count/doi:10.1038/nature12373` | HTTP 200, JSON count | Citation count berhasil dengan identifier berprefix `doi:` |
| Semantic Scholar | `https://api.semanticscholar.org/graph/v1/paper/search?query=electron&limit=1` | HTTP 429, pesan too many requests | Akses tidak terverifikasi pada saat uji; gunakan key dan backoff |
| CORE | `https://api.core.ac.uk/v3/search/works?q=electron&limit=1` | HTTP 429, body kosong | Akses tidak terverifikasi; jangan mengulang klaim keberhasilan tanpa respons |
| BASE | `https://api.base-search.net/cgi-bin/BaseHttpSearchInterface.fcgi?func=PerformSearch&query=electron&format=json&hits=1` | HTTP 200 tetapi body berisi `Access denied for IP address` | HTTP 200 bukan keberhasilan akses; approval IP atau API key diperlukan |
| IEEE Xplore | `https://ieeexplore.ieee.org/rest/search` | HTTP 418 dan halaman HTML | Akses API tidak terverifikasi; key, subscription, dan terms diperlukan |
| Notion API | `https://api.notion.com/v1/users` | HTTP 401, Authorization Bearer required | Autentikasi wajib; Notion bukan sumber paper |
| Unpaywall | `https://api.unpaywall.org/v2/10.1038/nature12373?email=research@example.com` | HTTP 422, email contoh ditolak | Perlu email pengguna yang valid; status OA belum terverifikasi |

## Dokumentasi resmi yang dibaca

- Crossref REST API: https://www.crossref.org/documentation/retrieve-metadata/rest-api/
- OpenAlex API reference: https://docs.openalex.org/how-to-use-the-api/rate-limiting-and-authentication
- arXiv API: https://info.arxiv.org/help/api/
- Semantic Scholar API: https://semanticscholar.org/product/api
- CORE API: https://core.ac.uk/documentation/api
- IEEE developer portal: https://developer.ieee.org/
- Notion API introduction: https://developers.notion.com/reference/intro

Dokumentasi Crossref menyatakan REST API publik tanpa sign-up, tetapi sebagian abstract tetap dapat bercopyright. OpenAlex menyatakan data API berlisensi CC0 dan key gratis meningkatkan daily budget. Semantic Scholar menyatakan sebagian endpoint publik di-rate-limit bersama dan key direkomendasikan. CORE menyatakan registrasi API key dan quota. Notion menyatakan header `Authorization: Bearer` dan `Notion-Version`.

## Perbedaan dengan plan

Plan lama memuat klaim bahwa CORE pernah berhasil tanpa key dan memuat angka rate limit tertentu. Hasil sesi ini tidak dapat mengonfirmasi klaim tersebut. Perlakukan klaim CORE, BASE, IEEE, dan rate limit sebagai `not verified` sampai adapter diuji dengan kredensial serta kebijakan resmi yang sesuai.

## Tindakan berikutnya

1. Implementasikan adapter metadata untuk Crossref, OpenAlex, arXiv, DataCite, PubMed, Europe PMC, DOAJ, dan OpenCitations dengan deduplikasi identifier.
2. Tambahkan credential injection melalui environment atau secrets manager untuk Semantic Scholar, CORE, IEEE, Notion, dan Unpaywall.
3. Catat HTTP status, response body singkat, rate limit, license per artikel, dan tanggal verifikasi pada setiap run.
4. Jangan menganggap metadata publik, free to read, atau HTTP 200 sebagai izin redistribusi fulltext.
