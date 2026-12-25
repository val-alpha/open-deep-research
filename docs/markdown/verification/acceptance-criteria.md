# Acceptance criteria dan hasil verifikasi

Tanggal verifikasi: 2026-12-24 UTC. Dokumen ini memisahkan hasil yang benar-benar dijalankan dari pekerjaan yang masih belum selesai.

## Ringkasan

Implementasi sekarang adalah MVP dengan adapter metadata live untuk Crossref, OpenAlex, dan arXiv. Hasil lokal mendukung klaim pipeline report, paper, dan journal, artefak, anggaran, gate integritas termasuk PRISMA metadata dan quality jurnal, ekspor Markdown, TeX, PDF, DOCX, dan PPTX, verifikasi DOI/arXiv, serta E2E live. Ia belum mendukung klaim integrasi produksi lengkap, Web UI, live fulltext semua penerbit, CSL Elsevier resmi, atau template venue lain.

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

## Pembaruan verifikasi F1

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup MCP search, fetch, compile, dan pipeline report F1.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes lengkap | `python -m pytest tests -vv` | 80 passed in 4.07s |
| Exa search live | MCP `tools/call` `search_web` | Berhasil; menemukan `BERT-ATTACK: Adversarial Attack Against BERT Using BERT` |
| Fetch fulltext live | MCP `tools/call` `fetch_fulltext` pada halaman ACL | Berhasil; 14.240 karakter teks diekstrak |
| Compile TeX live | MCP `tools/call` `compile_tex` dengan Tectonic 0.17.0 | Status `success`; PDF dengan header `%PDF` terbentuk |
| Boundary keamanan MCP | Tes regresi serta MCP `fetch_fulltext "../secret.txt"` | Path traversal, target SSRF, dan argumen numeric klien ditolak; output compile dibatasi root yang diizinkan |
| Literature search live | `search_literature` untuk topik BERT | Status `partial`; dua sumber berhasil dan OpenAlex HTTP 429 tercatat |
| F1 report live | Run `f1-live-report-ranked` | Status `done`; memilih `Revisiting Few-sample BERT Fine-tuning`, arXiv `2006.05987`, terverifikasi melalui arXiv; seluruh gate lulus; MD dan PDF terbentuk |

Tectonic 0.17.0 diunduh ke folder sementara hanya untuk verifikasi. Engine TeX bukan dependensi Python dan harus dipasang pada environment produksi. Run final `f1-final-report` juga berstatus `done` dengan `BERT-ATTACK` terverifikasi melalui Crossref HTTP 200.

## Pembaruan verifikasi F2/M2

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup paper mode, artifact berbasis data, integrity gate, review loop, dan kompilasi PDF dengan engine TeX eksternal.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F2 | `python -m pytest tests/test_pipeline.py tests/test_compiler.py tests/test_tools.py tests/test_e2e.py -vv` | 41 passed in 14.98s |
| Tes lengkap | `python -m pytest tests -vv` | 98 passed in 19.79s |
| Paper live | CLI `--live --mode paper --run-id f2-live-paper-final --data 1,2,3,4 --formats md,tex,pdf` | Status `done`; seluruh gate lulus; `paper.md`, `paper.tex`, dan `paper.pdf` dengan header `%PDF` terbentuk |
| Artifact data | `data/values.json`, figure SVG/PDF/PNG, `reproduce_figure.py`, tabel Markdown/booktabs/CSV | Terbentuk dari input numerik dan dapat direproduksi |
| Bibliografi | `references.bib` dan manifest run | Referensi kanonik serta status verifikasi tercatat |
| Review loop | `review/reviews.json` dan tes unresolved/resolved | Major comment kembali ke section terkait; catatan dihapus setelah gate lulus; run gagal tetap mencatat review item |
| Regresi reviewer | Tes bypass aset TeX, CLI data, PDF demo, reproduksi figure, fallback SVG, dan nilai non-finite | 41 tes fokus lulus; variasi bypass aset ditolak |

Template yang digunakan adalah konferensi LaTeX generik dengan denylist TeX, bukan template resmi NeurIPS, ICML, ICLR, atau IEEE. Tes CI memakai `pdf_compiler` injeksi dan tidak memerlukan engine TeX eksternal. Verifikasi live memakai Tectonic 0.17.0 di folder sementara.

## Pembaruan verifikasi F3/M3

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup journal mode, PRISMA metadata screening, quality scoring, elsarticle PDF, DOCX, dan PPTX.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F3 | `python -m pytest tests/test_journal.py -vv` | 7 passed in 6.56s |
| Tes lengkap | `python -m pytest tests -vv` | 107 passed in 35.63s |
| Journal live | CLI `--live --mode journal --run-id f3-live-journal-release --max-sources 1 --candidate-limit 10 --quality-threshold 0.6` | Status `done`; keenam gate lulus; elsarticle PDF dengan header `%PDF` terbentuk |
| PRISMA artifact | `literature/prisma_flow.json` dan `literature/prisma_checklist.json` | 20 identified, 20 screened, 1 included; status `metadata_only`; fulltext `not_performed`; exclusion quota memiliki reason |
| Quality artifact | `literature/quality.json` | Aggregate 0,967 dengan threshold 0,6; seluruh sumber terverifikasi; gate quality lulus |
| DOCX dan PPTX | ZIP/XML validation dan round-trip `python-pptx` pada run live | DOCX memiliki style dan audit review; PPTX terbuka dengan empat slide serta relasi dan master yang lengkap |
| Sitasi dan integritas | TeX, PDF, dan manifest run release | `\cite` dan References `[1]` terrender; 34 entry manifest unik dengan seluruh SHA-256 cocok; ekstraksi PDF memiliki 0 U+FFFD |
| Negative gates | Tes low quality dan missing exclusion reason | Kedua run gagal pada S11 dengan gate yang sesuai |
| Regresi F2 | Run `f2-live-paper-verified` | Status `done`; References `[1]` terrender; 32 entry manifest unik dan seluruh hash cocok |

Verifikasi live memakai Tectonic 0.17.0 dan document class `elsarticle`. Tes CI tidak memerlukan engine TeX eksternal. PRISMA yang diimplementasikan adalah screening metadata, bukan klaim PRISMA 2020 penuh. Quality score bersifat metadata-based. DOCX jurnal memiliki struktur akademik tetapi belum memakai CSL Elsevier resmi karena Pandoc dan CSL tidak tersedia pada environment verifikasi.

Pratinjau visual manusia untuk PDF, DOCX, dan PPTX jurnal belum dilakukan. Validasi yang dilakukan mencakup header PDF, ekstraksi teks, struktur ZIP, parsing XML, round-trip `python-pptx`, dan verifikasi SHA-256 manifest.

## Pembaruan verifikasi F5.1

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup budget dan cost ledger F5.1.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.1 | `python -m pytest tests/test_store_budget.py tests/test_pipeline.py tests/test_spec.py -vv` | 35 passed in 21.77s |
| Tes lengkap | `python -m pytest tests -vv` | 123 passed in 54.10s dengan 1 warning |
| Regresi review | Batas USD tepat dengan `Decimal`, properti read-only, opening balance, spec non-finite, dan kegagalan I/O cost log | Seluruh temuan review medium dan low telah ditambahkan regresinya |
| Cost ledger | `audit/cost_log.json` pada run sukses | Entry per tahap dengan sequence, timestamp UTC, operation, cost_basis, biaya, token, dan total |
| Failed run | Run dengan `tokens_max=5` | Status gagal pada S0 dan `audit/cost_log.json` tetap ditulis dengan `entry_count=0` |
| Smoke CLI F5.1 | CLI `--mode report --run-id f5-ledger-smoke --formats md` | Status `done`; 16 entry sesuai 16 stage `done`; spending 0,016 USD dan 160 token; hash manifest cost log cocok |
| Validasi negatif | Tes NaN, infinity, token boolean, token float, dan initial state tidak valid | Ditolak tanpa mengubah spending atau ledger |

Biaya pipeline masih berbasis `demo_fixed_charge`, bukan biaya LLM aktual. Warning glyph `U+FFFE` dari matplotlib pada `test_load` sudah muncul pada baseline sebelum perubahan F5.1; jumlah warning pada test parallel dapat bervariasi.

## Pembaruan verifikasi F5.2

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup registry plugin marketplace MCP lokal.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.2 | `python -m pytest tests/test_plugins.py tests/test_mcp.py -vv` | 25 passed in 2.49s |
| Tes lengkap | `python -m pytest tests -vv` | 141 passed in 34.77s dengan 1 warning |
| Regresi review F5.2 | Notifikasi unknown method, request plugin, LF-only, validasi shape, graceful exit, config eksplisit, dan error core | Seluruh temuan low dan informational yang relevan telah ditambahkan regresinya |
| Smoke stdio plugin | `python -m omniresearch.mcp_server` dengan `OMNIRESEARCH_MCP_CONFIG` dan fake plugin | 4 respons; tool core dan `fake__echo` muncul; `fake__hidden` ditolak allowlist; status `ready`; echo `smoke` berhasil; output ASCII |
| Keamanan plugin | Tes environment, discovery failure, config invalid, dan timeout | Parent secret tidak diwariskan; satu plugin gagal tidak menyembunyikan tool core; config invalid dan timeout menghasilkan error terstruktur |

Implementasi ini adalah registry lokal melalui stdio. Katalog marketplace jarak jauh, instalasi plugin otomatis, dan transport HTTP belum diimplementasikan. Warning glyph `U+FFFE` dari matplotlib tetap berasal dari baseline.

## Pembaruan verifikasi F5.3

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup provider parafrase multibahasa dan integrasi S13.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.3 | `python -m pytest tests/test_paraphrase.py tests/test_pipeline.py tests/test_store_budget.py tests/test_spec.py -vv` | 59 passed in 12.88s |
| Tes lengkap | `python -m pytest tests -vv` | 165 passed in 29.41s dengan 1 warning |
| Regresi review F5.3 | Code block whitespace, blank line, fence berindentasi, em dash di prose versus code, tanda angka, biaya error provider, fail-fast config, token tambahan, struktur, locale, dan cross-language | Seluruh temuan sebelumnya telah ditambahkan regresinya |
| Smoke CLI deterministik | CLI `--source-language en --language id --paraphrase-provider deterministic` | Status `done`; provenance mencatat `normalized_only`, source `en`, target `id`, dan S13 memakai `demo_fixed_charge` |
| Negative config | CLI `--paraphrase-provider mistral` tanpa `MISTRAL_API_KEY` | Exit 2 pada validasi config awal dengan `MISTRAL_API_KEY is not configured`; tidak ada run atau panggilan live |
| Adapter Mistral offline | HTTP client fake dengan JSON terstruktur dan pricing test | Provider, model, detected language, usage, cost, total token, dan provenance tercatat; error setelah response juga membawa biaya ke ledger |

Verifikasi live Mistral tidak dilakukan karena kredensial dan harga resmi tidak tersedia. Provider default tetap normalisasi deterministik dan tidak diklaim sebagai parafrase LLM.

## Pembaruan verifikasi F5.4

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup registry plugin MCP yang aman untuk host multi-threaded.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.4 | `python -m pytest tests/test_plugins.py tests/test_mcp.py -vv` | 30 passed in 4.01s |
| Tes lengkap | `python -m pytest tests -vv` | 170 passed in 30.71s |
| Discovery konkuren | Enam thread memanggil `list_tools` bersamaan dengan subprocess fixture | Satu inisialisasi plugin; seluruh hasil identik |
| Serialized calls | Enam panggilan `echo` dengan delay untuk mereproduksi race sebelum fix | Enam result cocok dengan request masing masing; request pada koneksi yang sama di serialisasi |
| Shutdown konkuren | `close()` dipanggil selama satu panggilan aktif | Menunggu panggilan selesai sebelum menutup subprocess |
| Terminal close | `close()` dipanggil dua kali lalu operasi registry dicoba | Close kedua idempoten; operasi setelah close ditolak dengan `plugin registry is closed` |
| Close gagal | `connection.close()` tetap membersihkan subprocess lalu melempar error | State tetap terminal; operasi ditolak dan close berikutnya melaporkan `plugin registry close failed` |

Satu plugin yang hang dapat menahan panggilan ke plugin yang sama hingga timeout. Discovery dan shutdown juga dapat menahan operasi registry selama batas tersebut. Registry tetap lokal melalui stdio. Katalog marketplace jarak jauh, instalasi otomatis, transport HTTP, dan interop non-Python belum diimplementasikan atau diverifikasi.

## Pembaruan verifikasi F5.5

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup dukungan tilde code fence pada normalizer dan validator parafrase.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.5 | `python -m pytest tests/test_paraphrase.py -vv` | 25 passed in 3.82s |
| Tes lengkap | `python -m pytest tests -vv` | 174 passed in 31.66s |
| Compile source dan test | `python -m compileall -q src tests` | Berhasil |
| Audit dokumen | Pemindaian file teks dengan kriteria sesi ini | 0 U+2014, 0 U+FFFD, dan 0 control character |
| Tilde berindentasi | Tes preservasi whitespace, blank line, dan em dash di dalam kode | Isi kode tetap utuh dan validator lulus |
| Malformed fence | Tes penutup lebih pendek dari pembuka | Tetap diperlakukan sebagai isi kode dan em dash di dalamnya preserved |
| Perubahan fence | Tes mengubah backtick menjadi tilde | Ditolak dengan `code fences changed` |

Parser mendukung backtick dan tilde dengan penutupan marker yang cocok. Kepatuhan CommonMark lengkap untuk seluruh edge case tidak diklaim.

## Pembaruan verifikasi F5.6a

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup katalog metadata plugin remote dengan transport dan resolver injectable.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.6a | `python -m pytest tests/test_remote_plugins.py -vv` | 26 passed in 0.12s |
| Tes lengkap | `python -m pytest tests -vv` | 200 passed in 31.54s |
| Compile source dan test | `python -m compileall -q src tests` | Berhasil |
| Schema dan metadata | Tes entry valid, field tidak dikenal, duplikasi, tools, timeout, dan enabled | Metadata tervalidasi; config eksekusi ditolak |
| Keamanan URL | Tes HTTPS, allowlist, userinfo, query, fragment, port, IP literal, DNS privat, trailing dot, control character, dan redirect | Semua kasus berisiko ditolak sebelum request |
| Error sanitasi | Tes AdapterError dengan URL berisi kredensial | Error publik hanya `remote catalog request failed` |

Riset EXA menggunakan OWASP MCP Security Cheat Sheet dan dokumentasi resmi Streamable HTTP. F5.6a adalah metadata saja. F5.6b menambahkan klien MCP HTTP dengan tes offline; integrasi registry dan verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.6b

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup klien MCP HTTP dengan JSON dan SSE menggunakan transport offline.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.6b | `python -m pytest tests/test_remote_mcp.py tests/test_remote_plugins.py tests/test_adapters.py -vv` | 54 passed in 0.20s |
| Tes lengkap | `python -m pytest tests -vv` | 222 passed in 39.89s |
| Compile source dan test | `python -m compileall -q src tests` | Berhasil |
| Alur JSON | Initialize, initialized notification, tools/list, dan tools/call dengan fake HTTP client | Semua request dan respons cocok; header protokol 2025-06-18 terverifikasi |
| Alur SSE | Notifikasi server diikuti respons akhir dengan ID yang cocok | SSE diparse dan tool list berhasil |
| Keamanan transport | Redirect, DNS privat, ID mismatch, JSON-RPC error, notification gagal, dan tool result invalid | Ditolak dengan error publik yang tersanitasi |
| HttpClient.post | Opener fake mengembalikan status, body, dan header | Response HTTP lengkap dikembalikan tanpa mengubah post_json |

Klien belum terhubung ke registry dan belum mendukung GET, session, OAuth, atau verifikasi live. DNS pinning, egress proxy, dan batas ukuran response pada transport tetap menjadi batas deployment.

## Pembaruan verifikasi F5.6c

Tanggal pemeriksaan: 2026-12-24 UTC. Hasil berikut mencakup integrasi klien MCP HTTP dengan PluginRegistry untuk plugin remote (HTTP) bersama plugin stdio.

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.6c | `python -m pytest tests/test_plugins.py -vv` | 24 passed in 4.09s |
| Tes lengkap | `python -m pytest tests -vv` | 225 passed in 32.97s |
| Compile source dan test | `python -m compileall -q src tests` | Berhasil |
| Konfigurasi remote plugin | RemotePluginConfig dengan nama, url, tools, enabled, timeout_seconds, allowed_hosts | Konfigurasi tervalidasi; tipe stdio dan remote didukung |
| Integrasi registry | PluginRegistry menerima campuran PluginConfig dan RemotePluginConfig | Plugin remote dan stdio terdaftar bersama; tool map unik |
| Pemanggilan remote | call_tool melalui RemoteMcpClient injek | Respons tool diverifikasi fail-closed |
| Penanganan gagal | Discovery gagal dicatat sebagai error; status server menunjukkan error | Registry tetap berfungsi untuk plugin lain |

Plugin remote belum mendukung verifikasi live, GET, session, atau OAuth. DNS pinning, egress proxy, dan batas ukuran response pada transport tetap menjadi batas deployment.

## Pembaruan verifikasi F5.7

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.7 | `python -m pytest tests/test_remote_mcp.py tests/test_adapters.py -q` | 39 passed |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

`HttpClient` dan `RemoteMcpClient` mendukung `proxies` untuk egress proxy. Verifikasi live melewati proxy tetap `not verified`. Suite lengkap dijalankan dan lulus (236 tes).

## Pembaruan verifikasi F5.8

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.8 | `python -m pytest tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 90 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

Increment F5.8 menambahkan perencanaan instalasi plugin offline dan perbaikan bug `allowed_hosts` pada konfigurasi remote. Suite lengkap lulus (245 tes). Verifikasi live katalog dan instalasi ke disk tetap `not verified`.

## Pembaruan verifikasi F5.9

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.9 | `python -m pytest tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 99 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.9 menambahkan `write_install_yaml`: penulisan atomik, fail-closed terhadap symlink dan overwrite implisit, tanpa eksekusi plugin. Suite lengkap lulus (253 tes). Verifikasi live katalog dan eksekusi plugin tetap `not verified`.

## Pembaruan verifikasi F5.10

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.10 | `python -m pytest tests/test_install_cli.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 108 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.10 menambahkan CLI instalasi plugin dari snapshot katalog lokal dengan validasi fail-closed. Suite lengkap lulus (261 tes). Fetch katalog jarak jauh dan verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.11

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.11 | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 112 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.11 menambahkan fetch katalog jarak jauh pada CLI instalasi melalui `RemotePluginCatalog` dengan injeksi tes. Suite lengkap lulus (265 tes). Fetch live jaringan nyata dan verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.12

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.12 | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 120 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.12 menambahkan `omni-doctor` untuk verifikasi instalasi offline terhadap snapshot katalog. Suite lengkap lulus (273 tes). Verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.12.1

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes regresi stdio dan field mismatch | `python -m pytest tests/test_install_doctor.py -q` | 14 passed |
| Suite lengkap | `python -m pytest -q` | 290 collected, exit=0 |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.12.1 memperbaiki temuan review: entry stdio tidak lagi diabaikan pada `check_installed`. Entry stdio di luar katalog dilaporkan sebagai `extra`, perubahan tipe plugin dilaporkan sebagai `mismatched`, dan perbedaan `command` stdio dideteksi. Tes baru mencakup stdio entry, perubahan tipe, dan mismatch pada tools, enabled, timeout_seconds, dan allowed_hosts. Assertion file rusak diperketat menjadi `PluginInstallError`, dan import redundan dirapikan.

## Pembaruan verifikasi F5.13

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.13 | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_install_uninstall.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 127 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.13 menambahkan uninstall plugin aman dan atomik, melengkapi siklus instalasi (install, doctor, uninstall). Suite lengkap lulus (280 tes). Verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.14

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.14 | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_install_uninstall.py tests/test_install_registry.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 137 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.14 menambahkan ringkasan registry tanpa discovery melalui `omni-registry`. Suite lengkap lulus (290 tes). Verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.15

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.15 | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_install_uninstall.py tests/test_install_registry.py tests/test_install_security.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 147 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.15 menambahkan audit keamanan berbasis tes untuk seluruh CLI instalasi. Suite lengkap lulus (300 tes). Pengujian penetrasi eksternal dan verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.16

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.16 | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_install_uninstall.py tests/test_install_registry.py tests/test_install_security.py tests/test_install_discovery.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 150 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.16 membuktikan integrasi end-to-end offline: config hasil instalasi menggerakkan discovery PluginRegistry. Suite lengkap lulus (303 tes). Verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.17

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes entry point | `python -m pytest tests/test_entry_points.py -q` | 2 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.17 mendeklarasikan lima console script dengan tes penjaga konsistensi. Suite lengkap lulus (305 tes). Verifikasi instalasi package nyata di environment lain tetap `not verified`.

## Pembaruan verifikasi F5.18

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.18 | `python -m pytest tests/test_install_dry_run.py tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_security.py tests/test_install_discovery.py tests/test_entry_points.py -q` | 39 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F5.18 menambahkan mode dry-run pada `omni-install` yang murni offline: fetch katalog remote ditolak saat dry-run. Suite lengkap lulus (311 tes). Verifikasi fetch katalog remote live tetap `not verified`.

## Pembaruan verifikasi F5.19

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus F5.18 dan F5.19 | `python -m pytest tests/test_install_dry_run.py tests/test_uninstall_dry_run.py tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_security.py tests/test_install_discovery.py tests/test_entry_points.py -q` | 39 passed |
| Tes dry-run uninstall | `python -m pytest tests/test_uninstall_dry_run.py -q` | 6 passed |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F5.19 menambahkan mode dry-run pada `omni-uninstall` dengan fail-closed tetap aktif, termasuk penolakan penghapusan plugin terakhir. Suite lengkap lulus (317 tes). Verifikasi live tetap `not verified`.

## Pembaruan verifikasi F5.20

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes live opsional | `python -m pytest tests/test_live_verification.py -q -ra` | 2 skipped, exit=0 |
| Alasan skip | `OMNI_LIVE`, `OMNI_CATALOG_URL`, `OMNI_ALLOWED_HOSTS` belum diatur pada environment | Konfigurasi live tidak tersedia |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F5.20 menambahkan dua tes live opsional untuk katalog remote, dilewati secara default sampai konfigurasi live diatur. Suite default tetap deterministik dan tanpa akses jaringan (319 tes terkumpul, 2 di-skip). Verifikasi live tetap `not verified` karena kredensial dan endpoint live belum tersedia.

## Pembaruan verifikasi F5.21

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus | `python -m pytest tests/test_install_doctor.py tests/test_install_security.py -q` | 28 passed |
| Suite penuh | `python -m pytest tests/ -q` | 329 passed, 2 skipped (live) |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada file yang diubah | 0 U+2014, 0 U+FFFD, 0 control character |

F5.21 menambahkan `--catalog-url` pada `omni-doctor` sebagai sumber katalog alternatif selain `--snapshot`, melalui `RemotePluginCatalog` dengan pengaman F5.6a aktif. Logika perbandingan diekstrak ke `check_installed_entries`; `check_installed` tetap kompatibel. Empat tes baru mencakup fetch remote yang di-stub, penolakan non-HTTPS, validasi sumber mutually exclusive, dan pelaporan mismatch. Verifikasi live katalog tetap `not verified` karena endpoint live belum tersedia.

## Pembaruan verifikasi F4a

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes backend web | `python -m pytest tests/test_web_server.py tests/test_entry_points.py -q` | 10 passed, exit=0 |
| End-to-end proxy | Backend `127.0.0.1:8765` + Vite dev `127.0.0.1:5173`; POST `/api/chat` lewat proxy | Balasan backend deterministik diterima |
| End-to-end SSE | `GET /api/chat/stream?message=halo` lewat proxy | Tiga event: start, message, done |
| Fallback | Backend dihentikan, POST lewat proxy | HTTP 500; frontend masuk branch `catch` (pesan fallback) |
| Build frontend | `npm run build` di `web/` | Lulus, TypeScript check bersih (28.92 kB JS) |
| Suite penuh | `python -m pytest -q` | 331 collected, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F4a menambahkan fondasi backend Web UI offline (health, runs demo, chat deterministik, SSE) serta koneksi frontend melalui Vite proxy dengan fallback. Daftar run dan panel Figure/Graph masih data demo. LLM live dan run live tetap `not verified` (belum diimplementasikan).

## Pembaruan verifikasi F4b

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes F4b dan backend web | `python -m pytest tests/test_web_runs.py tests/test_web_server.py -q` | 18 passed, exit=0 |
| End-to-end run aktual | CLI journal demo `--mode journal --run-id e2e-journal`, backend `create_server(runs_dir=...)`, `GET /api/runs` dan `/api/runs/e2e-journal` | Run aktual muncul: title dari spec, mode journal, done, quality 0.77 dari aggregate, 38 artefak |
| Detail endpoint | `GET /api/runs/e2e-journal` | 200 dengan 38 artefak nyata (path, kind, produced_by_stage, size) |
| Suite penuh | `python -m pytest tests/ -q` | 339 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F4b menghubungkan tabel run Web UI ke run aktual melalui manifest dan spec, dengan endpoint detail. Panel Figure/Graph masih data demo dan LLM live tetap `not verified` (belum diimplementasikan).

## Pembaruan verifikasi F4c

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes figure endpoint | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 21 passed, exit=0 |
| End-to-end figure nyata | Backend `--runs-dir`, `GET /api/runs/demo-journal/figure/json` dan `/figure/svg` | JSON caption benar; SVG 28.063 byte, `image/svg+xml` |
| Build frontend | `npm run build` di `web/` | Lulus, TypeScript check bersih (30.40 kB JS) |
| Suite penuh | `python -m pytest -q` | 342 collected, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F4c menghubungkan Figure Studio ke artefak figure run selesai (svg, png, json) melalui endpoint allowlist fail-closed. Graph editor masih data demo dan LLM live tetap `not verified` (belum diimplementasikan).

## Pembaruan verifikasi F4d

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes web lengkap | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 21 passed, exit=0 |
| End-to-end detail nyata | Backend `--runs-dir`, `GET /api/runs/demo-journal/detail` | 6 dari 6 gate lulus; quality aggregate 0.767 (threshold 0.6); snapshot biaya dengan entri aktual |
| Rute summary tetap | `GET /api/runs/demo-journal` | 200, tidak berubah |
| Detail 404 | `GET /api/runs/nope/detail` | 404 |
| Build frontend | `npm run build` di `web/` | Lulus, TypeScript check bersih (31.64 kB JS) |
| Suite penuh | `python -m pytest -q` | 342 collected, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F4d menghubungkan panel Detail run ke gates, quality, dan biaya aktual dari file audit run. Graph editor masih data demo dan LLM live tetap `not verified` (belum diimplementasikan).

## Pembaruan verifikasi F4e

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes web lengkap | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 23 passed, exit=0 |
| Graph endpoint tes | `test_run_graph_endpoint`, `test_run_graph_endpoint_minimal_run` | Graph 2 section + 2 sumber dengan edge benar; run minimal hanya topic node; 404 untuk run tidak dikenal |
| End-to-end graph nyata | Backend `--runs-dir`, `GET /api/runs/demo-journal/graph` | Title "Review sistematis BERT"; counts topics=1, sections=2, sources=1, edges=2; truncated false; edge section:intro ke section:method dan source:0 ke topic |
| Rute summary tetap | `GET /api/runs/demo-journal` | 200, tidak berubah |
| Graph 404 | `GET /api/runs/nope/graph` | 404 |
| Build frontend | `npm run build` di `web/` | Lulus, TypeScript check bersih (33.36 kB JS) |
| Suite penuh | `python -m pytest` | 342 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

## Pembaruan verifikasi F4i

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes graph dengan gates | `test_run_graph_endpoint` | Node gate:citation (lulus) dan gate:quality (gagal) ada; entri non-boolean dilewati; edge failure tepat satu; counts gates=2, gates_passed=1, edges=6 |
| Suite web fokus | `pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 27 passed, exit=0 |
| End-to-end graph nyata | Backend `--runs-dir`, `GET /api/runs/demo-journal/graph` | counts gates=6, gates_passed=6, edges=8; 6 node gate dengan passed=true; tanpa edge failure; truncated false |
| Build frontend | `npm run build` di `web/` | Lulus, TypeScript check bersih (34.50 kB JS) |
| Suite penuh | `python -m pytest` | 346 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | U+2014 dan U+FFFD pada file berubah | 0 dan 0 |

## Pembaruan verifikasi F4h

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes fokus | `pytest tests/test_web_server.py -k web_main` | 4 passed |
| Suite web fokus | `pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 27 passed, exit=0 |
| Suite penuh | `python -m pytest` | 346 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | U+2014 dan U+FFFD pada `tests/test_web_server.py` | 0 dan 0 |

## Pembaruan verifikasi F4g

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Build frontend | `npm run build` di `web/` | Lulus, TypeScript check bersih (34.37 kB JS) |
| Suite backend | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 23 passed, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian U+2014 dan U+FFFD pada `web/src/App.tsx` | 0 dan 0 |
| Perubahan | `git status --porcelain` | Hanya `web/src/App.tsx` berubah |

## Pembaruan verifikasi F4f

| Pemeriksaan | Perintah atau bukti | Hasil |
|---|---|---|
| Tes web lengkap | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 23 passed, exit=0 |
| Tabel endpoint tes | table-json, table-csv, table-md pada `test_run_figure_endpoint` | Caption diteruskan, content type CSV/Markdown benar, kunci tak dikenal 404 |
| End-to-end tabel nyata | Backend `--runs-dir`, `GET /api/runs/demo-journal/figure/table-csv` | Isi CSV `index,value` baris 1..3; table-json 200 application/json; table-md Markdown; figure json caption tetap benar |
| Build frontend | `npm run build` di `web/` | Lulus, TypeScript check bersih (33.90 kB JS) |
| Suite penuh | `python -m pytest` | 342 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Berhasil |
| Audit karakter | Pemindaian byte pada src, tests, docs, web | 0 U+2014, 0 U+FFFD |

## Audit dokumen dan PDF

Checkpoint sebelumnya memindai 47 file teks dan enam PDF. Pada sesi ini, audit ulang memindai 69 file teks dan enam PDF, termasuk metadata PDF. Struktur dokumen menggunakan `docs/markdown/` dan `docs/pdf/`, dengan pemetaan di `docs/markdown/FILE-MAP.md`. Pada checkpoint sebelumnya, kedua plan gabungan memiliki 17 bagian bernomor, 18 identifier FR, dan 16 tahap S0 sampai S15.

| PDF | Halaman | U+2014 | U+FFFD | Control characters | Text block di luar halaman |
|---|---:|---:|---:|---:|---:|
| `docs/pdf/plans/full-plan-omniresearch-all-in-one-autonomous-research-agent.pdf` | 12 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/PLAN-gabungan-v0-v1.en.pdf` | 13 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/v0-blueprint-all-in-one-autonomous-research-agent-deep-research-paper-jurnal.en.pdf` | 3 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/v0-blueprint-all-in-one-autonomous-research-agent-deep-research-paper-jurnal.pdf` | 6 | 0 | 0 | 0 | 0 |
| `docs/pdf/references/natural-writing-references.en.pdf` | 1 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/PLAN.en.pdf` | 3 | 0 | 0 | 0 | 0 |

Total: 38 halaman. Audit sesi ini kembali menemukan 0 U+2014, 0 U+FFFD, dan 0 control character pada teks serta metadata keenam PDF. Contact sheet seluruh halaman telah diperiksa secara visual pada checkpoint sebelumnya. Tidak terlihat clipping atau karakter rusak yang jelas. Beberapa halaman memiliki whitespace besar dan diagram kecil; ini dicatat sebagai catatan keterbacaan untuk perbaikan layout berikutnya, bukan sebagai kegagalan ekstraksi. Inspeksi visual dan pemeriksaan text block di luar halaman tidak dijalankan ulang pada sesi ini. Ejaan yang salah pada Markdown dan PDF sudah diperbaiki menjadi `parafrase`; halaman PDF yang terpengaruh telah dirender ulang dan diperiksa pada checkpoint sebelumnya. Perbandingan karakter terhadap backup menunjukkan tidak ada karakter lain yang hilang.

Audit sesi ini menemukan 0 kemunculan U+2014, 0 U+FFFD, dan 0 control character pada 69 file teks serta enam PDF. Pada checkpoint sebelumnya, pemeriksaan struktur bilingual menemukan jumlah bagian, FR, dan tahap yang sama pada versi Indonesia dan Inggris. Parafrase diperiksa secara manual dan struktural; audit ini bukan tes plagiarisme formal atau detektor AI.

## Kriteria yang belum terpenuhi

- Adapter live untuk seluruh API dan fulltext berizin belum diimplementasikan.
- Autentikasi IEEE, Notion, CORE, Semantic Scholar, BASE, dan Unpaywall belum diuji dengan kredensial pengguna.
- Web UI masih prototype statis. Verifikasi live parafrase Mistral, resume checkpoint produksi, integrasi katalog marketplace jarak jauh dan klien MCP HTTP dengan registry, instalasi plugin otomatis, dan kompilasi TeX dengan template venue selain elsarticle belum diimplementasikan atau diuji.
- Kepatuhan CommonMark lengkap untuk seluruh edge case code fence belum diklaim; cakupan F5.5 terbatas pada backtick dan tilde dengan penutupan marker yang cocok.
- Literal IPv6 pada katalog remote belum didukung pada F5.6a.
- Interop plugin hanya diverifikasi dengan fixture Python; integrasi katalog remote dan klien MCP HTTP dengan registry, serta interop non-Python, belum diimplementasikan atau diverifikasi.
- Kompilasi TeX memakai denylist dan bukan sandbox OS penuh; jangan kompilasi TeX tidak tepercaya tanpa isolasi tambahan.
- Threshold similarity, latency, dan throughput belum ditentukan; threshold quality jurnal default 0,6 telah diuji.
- Pratinjau visual manusia untuk PDF, DOCX, dan PPTX jurnal belum dilakukan.
- DOCX jurnal belum memakai CSL Elsevier resmi.
- Ranking relevansi masih deterministik berbasis judul dan abstract/summary, belum memakai model semantic similarity atau citation graph.

Detail akses sumber terdapat di `docs/markdown/verification/source-access.md` dan versi English-nya.
