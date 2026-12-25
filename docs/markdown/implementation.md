# Implementasi OmniResearch MVP

## Tujuan dan batas

Dokumen ini menjelaskan implementasi yang benar-benar ada pada repo ini. Implementasi sekarang adalah MVP dengan adapter metadata live untuk Crossref, OpenAlex, dan arXiv, verifikasi sitasi, MCP stdio, serta laporan E2E. Ia belum merupakan integrasi produksi lengkap dengan IEEE Xplore, Notion MCP, CORE, BASE, atau layanan penerbit lain.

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

## F5.1 Budget dan cost ledger

- `BudgetTracker` mempertahankan hard stop USD dan token, memakai `Decimal` untuk perbandingan USD, serta mengekspos spending dan entries melalui properti read-only.
- Setiap `record` menulis entry append-only dengan sequence, timestamp UTC, stage, operation, cost_basis, biaya, token, dan total setelah pencatatan. Pencatatan yang melampaui batas tidak mengubah spending atau ledger. Spending awal yang dipulihkan dicatat sebagai entry `opening_balance`.
- `BudgetSpec` menolak `usd_max` non-finite agar validasi spec dan tracker konsisten.
- Pipeline memakai biaya tetap `demo_fixed_charge` untuk setiap tahap yang benar-benar dijalankan. Nilai ini bukan klaim biaya LLM aktual.
- `audit/cost_log.json` berisi snapshot dan entries untuk run selesai maupun gagal, termasuk run yang gagal sebelum entry pertama. Kegagalan penulisan cost log mengubah result menjadi `failed` tanpa menutupi error tahap asli.

## F5.2 Plugin marketplace MCP

- `mcp_servers.yaml` mendefinisikan server eksternal dengan name, command, args, env, enabled, timeout_seconds, dan allowlist tools opsional. File aktual diabaikan oleh Git. `OMNIRESEARCH_MCP_CONFIG` harus menunjuk ke file tersebut; tanpa variable ini, plugin tidak dimuat dari CWD.
- Plugin di-discovery melalui JSON-RPC `initialize` dan `tools/list`. Tool diekspos sebagai `plugin__tool`, sedangkan `plugins/list` menampilkan status tanpa command atau environment.
- Subprocess dijalankan tanpa shell dengan environment minimal. Timeout dan penutupan process tree diterapkan, error tidak memuat command atau environment, dan kegagalan satu plugin tidak menyembunyikan tool core.
- Implementasi ini adalah registry lokal melalui stdio. Integrasi katalog marketplace jarak jauh dan klien MCP HTTP dengan registry, serta instalasi plugin otomatis, belum diimplementasikan. Interop baru diuji dengan fixture plugin Python; plugin non-Python belum diverifikasi.

## F5.3 Parafrase multibahasa

- `ParaphraseProvider` dapat di-inject ke pipeline dan live runner. `ResearchSpec.source_language` memisahkan bahasa sumber dari target `language`, sehingga cross-language en-ke-id dapat diminta melalui CLI. Provider default `DeterministicParaphraseProvider` hanya menormalkan teks dan mencatat status `normalized_only`.
- `MistralParaphraseProvider` memakai Mistral chat completions dengan JSON terstruktur. `MISTRAL_API_KEY` dan harga token per juta token wajib dikonfigurasi sebelum API call; harga dapat disetel melalui environment atau injeksi constructor. Transport HTTP dapat di-inject untuk tes offline.
- S13 menulis `manuscript/paraphrase.json` berisi provider, model, source/target language, detected language, status, usage, biaya, total token, serta SHA-256 input dan output. Usage aktual dicatat ke `BudgetTracker`, termasuk error setelah response HTTP; spend yang melampaui batas tetap tercatat sebelum run gagal.
- Validasi fail-closed membandingkan token proteksi dua arah termasuk tanda angka dan normalisasi desimal locale. Heading level, bentuk tabel, dan isi code fence termasuk fence berindentasi juga dicek. Normalisasi prose tetap menjaga code block dan indentasi nested list. Output yang menambah atau mengurangi angka, DOI, arXiv, URL, atau mengubah struktur ditolak pada S13.
- CLI mendukung `--source-language`, `--language`, `--paraphrase-provider`, dan `--mistral-model`. Config Mistral divalidasi sebelum run dimulai. Verifikasi live Mistral belum dilakukan karena kredensial dan harga resmi tidak tersedia pada environment verifikasi.

## F5.4 Registry plugin thread-safe

- `PluginRegistry` melindungi discovery, tool map, status, dan error dengan lock. Discovery konkuren hanya menjalankan satu inisialisasi dan satu `tools/list` untuk setiap plugin.
- `_PluginConnection` mem serialisasi `start`, `request`, `notify`, dan `close` pada setiap koneksi stdio. Alokasi request ID dan konsumsi response di serialisasi agar tidak dikonsumsi oleh thread yang salah. Panggilan ke plugin yang sama diproses berurutan, sedangkan plugin berbeda dapat dipanggil konkuren.
- `close()` terminal dan idempoten. Ia menunggu seluruh panggilan aktif selesai, menolak panggilan baru selama shutdown, dan menolak operasi setelah shutdown selesai. Bila cleanup gagal, state tetap terminal dan error disimpan untuk panggilan close berikutnya. Shutdown konkuren dikoordinasikan, sedangkan panggilan `close()` dari dalam panggilan registry yang sama ditolak untuk mencegah deadlock.
- Tes integrasi memakai subprocess fixture nyata dengan delay untuk mereproduksi race sebelum fix, discovery oleh enam thread, pencocokan enam result sesudah serialisasi, serta shutdown selama panggilan aktif. Satu plugin yang hang dapat menahan panggilan ke plugin yang sama hingga timeout; discovery dan shutdown juga dapat menahan operasi registry selama batas tersebut. Interop non-Python serta integrasi katalog remote dan klien MCP HTTP dengan registry tetap menjadi batas yang belum diverifikasi.

## F5.5 Tilde code fence

- `writing.py` menyediakan parser fence bersama untuk normalizer dan validator. Backtick dan tilde dengan minimal tiga marker didukung, termasuk fence berindentasi.
- Penutupan harus memakai jenis marker yang sama dan panjang minimal sama dengan pembuka. Baris penutup hanya boleh berisi whitespace setelah marker. Marker lain di dalam kode tetap diperlakukan sebagai isi kode.
- Perubahan dari implementasi lama: opener backtick dengan info string invalid tidak lagi dikenali sebagai fence, dan penutup yang lebih pendek tidak lagi menutup fence. Sisa dokumen diperlakukan sebagai kode secara fail-closed. Indentasi apa pun yang didukung implementasi lama tetap diterima; batas indentasi 3 spasi CommonMark tidak diberlakukan.
- `_code_blocks` membandingkan opening fence, isi kode, dan closing fence agar perubahan jenis atau panjang fence ditolak. Normalisasi prose tetap tidak mengubah whitespace atau em dash di dalam code block.
- Tes regresi mencakup tilde berindentasi, preservasi blank line dan em dash, penutup lebih pendek, serta penolakan perubahan jenis fence. Parser ini bukan implementasi CommonMark lengkap dan tidak mengklaim seluruh edge case CommonMark terverifikasi.

## F5.6a Katalog metadata plugin remote

- `remote_plugins.py` menyediakan `RemotePluginCatalog` dan `RemotePluginMetadata`. HTTP client dan resolver dapat di-inject untuk tes offline; transport default menggunakan HTTPS dengan redirect handler yang menolak redirect.
- Schema katalog hanya menerima root `plugins`. Entry hanya boleh berisi `name`, `url`, `description`, `version`, `tools`, `timeout_seconds`, dan `enabled`. Command, environment, dan field lain ditolak agar metadata tidak menjadi config eksekusi tersembunyi.
- URL katalog dan plugin diverifikasi dengan allowlist host exact, HTTPS, port 443, tanpa userinfo, query, atau fragment. IP literal non-public dan seluruh alamat yang dikembalikan resolver non-public ditolak sebelum request. Literal IPv6 belum didukung pada increment ini. Error HTTP tidak memuat URL atau kredensial.
- Katalog ini adalah metadata saja dan belum terhubung ke `PluginRegistry`. F5.6b menyediakan klien MCP HTTP secara terpisah; integrasi registry, instalasi plugin, DNS pinning, egress proxy, batas ukuran response pada transport, dan verifikasi live tetap menjadi batas deployment.
- Riset keamanan menggunakan OWASP MCP Security Cheat Sheet (`https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html`) dan dokumentasi resmi Streamable HTTP (`https://modelcontextprotocol.io/specification/draft/basic/transports/streamable-http`).

## F5.6b Klien MCP HTTP JSON dan SSE

- `remote_mcp.py` menyediakan `RemoteMcpClient` untuk satu endpoint plugin. Metode yang didukung adalah `initialize`, `notifications/initialized`, `tools/list`, dan `tools/call` dengan protocol version 2025-06-18.
- Setiap message dikirim sebagai HTTP POST dengan header `Accept: application/json, text/event-stream`, `Content-Type: application/json`, dan `MCP-Protocol-Version: 2025-06-18`. Request membutuhkan respons HTTP 200; notifikasi membutuhkan HTTP 202 tanpa body.
- Respons `application/json` dan `text/event-stream` didukung. Parser SSE menangani komentar, event, data multiline, notifikasi server, dan response akhir. ID JSON-RPC, struktur message, initialize result, definisi tool, duplikasi nama, dan shape tool result diverifikasi fail-closed.
- HTTP client dan resolver dapat di-inject. Validasi URL serta resolusi DNS dilakukan sebelum setiap POST, request di serialisasi dengan lock, dan error publik tidak memuat URL atau kredensial. Transport default menolak redirect.
- Klien belum terhubung ke `PluginRegistry` dan belum mendukung GET, session, OAuth, cancellation, atau verifikasi live. DNS pinning, egress proxy, dan batas ukuran response pada transport tetap menjadi batas deployment.
- Spesifikasi riset: `https://modelcontextprotocol.io/specification/2025-06-18/basic/transports` dan OWASP MCP Security Cheat Sheet.

## F5.6c Integrasi klien MCP HTTP dengan PluginRegistry

- `plugins.py` sekarang menerima campuran `PluginConfig` (stdio) dan `RemotePluginConfig` (HTTP) dalam satu `PluginRegistry`. Setiap plugin terdaftar dengan nama unik dan tool-nya dipetakan sebagai `nama_plugin__nama_tool`.
- `RemotePluginConfig` mendukung field `url`, `tools`, `enabled`, `timeout_seconds`, `allowed_hosts`, serta `http_client` dan `resolver` yang dapat di-inject untuk tes offline.
- `_RemotePluginConnection` mengelola siklus hidup `RemoteMcpClient` untuk setiap plugin remote: inisialisasi, daftar alat, pemanggilan alat, dan penutupan. Koneksi diinisialisasi saat discovery dan ditutup saat registry ditutup.
- `_ensure_discovered_impl` menangani kedua tipe plugin secara seragam: discovery gagal pada satu plugin tidak menyembunyikan plugin lain; error dicatat dan status server menunjukkan `error`.
- `server_status` mencakup semua plugin (stdio dan remote) dengan status `disabled`, `ready`, atau `error`, serta daftar alat per plugin.
- Plugin remote belum mendukung verifikasi live, GET, session, atau OAuth. DNS pinning, egress proxy, dan batas ukuran response pada transport tetap menjadi batas deployment.

## F5.6d Harding keamanan transport MCP HTTP

- `HttpClient` sekarang menerima `pinned_addresses` (peta host ke daftar alamat IP yang diizinkan) dan `max_response_bytes` (batas ukuran body respons). Request ke host yang tidak terdaftar dalam pin ditolak, dan respons yang melebihi batas ukuran ditolak fail-closed.
- `post` dan `get` memvalidasi host terhadap `pinned_addresses` sebelum mengirim request; host yang tidak dipin menghasilkan `AdapterError`.
- `_validate_url` dan `_normalize_host` sekarang mendukung literal IPv6 (misalnya `2001:4860:4860::8888`) dengan validasi bahwa alamat tersebut global dan non-private.
- `RemoteMcpClient` menerima parameter `pinned_addresses` dan `max_response_bytes`, lalu melewatkannya ke `HttpClient` internal sehingga setiap POST ke endpoint plugin mematuhi kebijakan pin dan batas ukuran respons.
- Verifikasi live transport MCP HTTP tetap `not verified` karena tidak ada endpoint atau kredensial live yang tersedia. Egress proxy tetap menjadi batas deployment.

## F5.7 Dukungan egress proxy

- `HttpClient` sekarang menerima parameter `proxies` (peta skema ke URL proxy). Ketika `proxies` tidak kosong dan tidak ada `opener` yang diinject, `HttpClient` membangun opener melalui `urllib.request.ProxyHandler` sehingga request keluar melewati proxy yang dikonfigurasi.
- `RemoteMcpClient` menerima parameter `proxies` dan melewatkannya ke `HttpClient` internal. Klien yang diinject tetap dipertahankan apa adanya.
- Tes offline mencakup pembangunan opener proxy, prioritas `opener` diinject di atas `proxies`, dan penerusan `proxies` ke klien HTTP internal.
- Verifikasi live melewati proxy tetap `not verified` karena tidak ada proxy atau endpoint live yang tersedia.

## F5.8 Rencana instalasi plugin dari katalog remote

- Modul baru `omniresearch/install.py` mengubah metadata katalog tervalidasi menjadi `RemotePluginConfig` melalui `plan_remote_install` dan `plan_catalog_install`. Setiap entri divalidasi ulang dengan `_validate_url` dan `_parse_config`, sehingga URL non-HTTPS, host di luar allowlist, dan kredensial dalam URL ditolak fail-closed.
- `render_install_yaml` merender dokumen YAML `mcp_servers` yang dapat dibaca kembali oleh `_parse_config` pada PluginRegistry. Render tidak melakukan akses jaringan, tidak mengeksekusi kode plugin, dan tidak menulis ke disk.
- Perbaikan bug pada `plugins.py`: `allowed_hosts` pada konfigurasi remote sebelumnya membaca variabel yang tidak terdefinisi (`allowed_hosts_raw`) dan `RemoteCatalogError` tidak di-import pada lingkup modul. Keduanya diperbaiki; tes regresi mencakup konfigurasi remote dengan dan tanpa `allowed_hosts`.
- Instalasi aktual ke disk, verifikasi live katalog, dan eksekusi plugin remote tetap `not verified` dan berada di luar increment ini.

## F5.9 Penulisan instalasi plugin ke disk

- `write_install_yaml` di `omniresearch/install.py` menulis YAML registry ke file eksplisit bernama `mcp_servers.yaml` pada direktori induk yang sudah ada. Penulisan atomik melalui file `.tmp` dan `os.replace`, dengan `fsync` sebelum replace.
- Fail-closed: nama file lain ditolak, direktori induk yang tidak ada ditolak, symlink pada target, parent, atau file sementara ditolak, file yang sudah ada ditolak tanpa `overwrite=True` eksplisit, dan `overwrite` wajib boolean. Path target dan parent harus resolve langsung.
- Fungsi tidak mengeksekusi plugin dan tidak melakukan akses jaringan. File yang dihasilkan dapat dibaca kembali oleh `_parse_config` PluginRegistry (diverifikasi pada tes round-trip).
- Verifikasi live dengan katalog jarak jauh dan eksekusi plugin yang ditulis tetap `not verified`.

## F5.10 CLI instalasi plugin dari snapshot katalog

- Modul baru `omniresearch/install_cli.py` menyediakan entry point `omni-install` yang terpisah dari CLI report. Ia memuat snapshot katalog JSON lokal (bukan fetch jaringan), merencanakan instalasi melalui `plan_catalog_install`, dan menulis `mcp_servers.yaml` melalui `write_install_yaml`.
- Argumen: `--catalog` (path snapshot JSON), `--output-dir` (direktori yang sudah ada), `--allowed-hosts` (allowlist dipisah koma, wajib), dan `--overwrite` (opsional). Error fail-closed keluar dengan kode 2.
- Snapshot tervalidasi: skema `{"plugins": [...]}` wajib, entri non-objek dan field tidak valid ditolak. File hasil dapat dibaca PluginRegistry melalui `_parse_config` (diverifikasi pada tes).
- Fetch katalog jarak jauh dan verifikasi live tetap `not verified`; CLI ini hanya menerima snapshot lokal.

## F5.11 Fetch katalog jarak jauh pada CLI instalasi

- `omni-install` sekarang menerima `--catalog-url` sebagai alternatif `--catalog` (keduanya saling eksklusif). URL diverifikasi dan difetch melalui `RemotePluginCatalog`, sehingga semua pengaman F5.6a aktif: HTTPS wajib, allowlist host, validasi DNS non-public, penolakan redirect, dan validasi skema katalog.
- `--snapshot-out` opsional menyimpan katalog tervalidasi sebagai snapshot JSON lokal sehingga instalasi berikutnya dapat berjalan offline dari `--catalog`.
- URL non-HTTPS dan kombinasi `--catalog` bersama `--catalog-url` ditolak dengan kode keluar 2. Fetch live melalui jaringan nyata tidak diuji pada CI dan tetap `not verified`; tes memakai injeksi `RemotePluginCatalog`.

## F5.12 Pemeriksaan instalasi dengan omni-doctor

- Modul `omniresearch/install_cli.py` menambahkan entry point `omni-doctor` dan fungsi `check_installed` untuk membandingkan file `mcp_servers.yaml` terinstal dengan snapshot katalog lokal.
- Config terinstal dibaca ulang dan divalidasi melalui `_parse_config`; snapshot divalidasi melalui `_load_catalog_snapshot` dan `plan_catalog_install`. Laporan mengidentifikasi plugin `missing`, `extra`, dan `mismatched` (URL, tools, enabled, timeout, allowed_hosts).
- Entry stdio ikut dibandingkan: entry stdio yang tidak ada di katalog dilaporkan sebagai `extra`, perubahan tipe remote ke stdio (atau sebaliknya) dilaporkan sebagai `mismatched`, dan perbedaan `command` pada plugin stdio juga terdeteksi. Sebelumnya entry stdio diabaikan sehingga laporan bisa salah menyatakan `healthy`.
- `omni-doctor` mencetak laporan JSON dan keluar dengan kode 0 saat sehat, 1 saat ada perbedaan, dan 2 saat input tidak valid. Operasi hanya baca dan tidak mengubah file instalasi.

## F5.13 Uninstall plugin dengan omni-uninstall

- `omniresearch/install_cli.py` menambahkan `uninstall_plugins`, `build_uninstall_parser`, dan entry point `omni-uninstall` untuk menghapus plugin bernama dari `mcp_servers.yaml` terinstal.
- File dibaca ulang dan divalidasi melalui `_parse_config` sebelum diubah; nama yang tidak dikenal, duplikat, daftar kosong, dan penghapusan plugin terakhir ditolak fail-closed. Penulisan ulang atomik melalui file `.tmp`, `fsync`, dan `os.replace`; entri lain dipertahankan tanpa perubahan.
- `omni-uninstall` mencetak nama plugin yang dihapus dan keluar dengan kode 0 saat berhasil, 2 saat input tidak valid.

## F5.14 Ringkasan registry tanpa discovery

- `omniresearch/install_cli.py` menambahkan `summarize_registry_config`, `build_registry_parser`, dan entry point `omni-registry` untuk memuat file instalasi melalui `PluginRegistry.from_file` dan meringkas setiap plugin tanpa discovery.
- Meringkas tidak memulai proses plugin dan tidak melakukan request jaringan. Output JSON mencakup nama, tipe (stdio atau remote), status enabled, tools yang dideklarasikan, dan untuk remote: url serta allowed_hosts.
- Config dengan nama duplikat atau YAML tidak valid ditolak fail-closed melalui `PluginRegistry.from_file`.

## F5.15 Audit keamanan CLI instalasi

- Audit internal semua jalur YAML pada CLI instalasi (`omni-install`, `omni-uninstall`, `omni-doctor`, `omni-registry`, dan `PluginRegistry.from_file`) mengonfirmasi seluruhnya memakai `yaml.safe_load`; tidak ada `yaml.load` atau object injection yang mungkin.
- Sepuluh tes keamanan baru di `tests/test_install_security.py` membuktikan fail-closed terhadap tag `!!python/object/apply`, YAML korup, file hilang, snapshot dengan key tak dikenal, entri di luar allowlist, dan deteksi `allowed_hosts` yang diubah pada file terinstal.
- Audit ini verifikasi berbasis tes pada kode yang ada, bukan pengujian penetrasi eksternal.

## F5.16 Discovery registry dari config hasil instalasi

- Tes end-to-end offline di `tests/test_install_discovery.py` membuktikan bahwa file `mcp_servers.yaml` yang ditulis `omni-install` dapat dimuat `PluginRegistry.from_file` dan menggerakkan discovery plugin remote dengan injeksi fake MCP client (tanpa jaringan dan tanpa proses nyata).
- Alur terverifikasi: install ke disk, load registry, `list_tools` menghasilkan tool berprefix `alpha__echo`, `server_status` menunjukkan `ready`, `call_tool` round-trip berhasil, dan kegagalan initialize tercatat sebagai error per plugin tanpa menghentikan registry.
- Verifikasi live terhadap server MCP jarak jauh nyata tetap `not verified`; discovery diuji hanya melalui injeksi.

## F5.17 Entry point console script untuk perintah instalasi

- `pyproject.toml` kini mendeklarasikan lima console script: `omniresearch` (CLI report yang ada), `omni-install`, `omni-uninstall`, `omni-doctor`, dan `omni-registry`. Semua mengarah ke fungsi di `omniresearch.cli` atau `omniresearch.install_cli`.
- `tests/test_entry_points.py` menjaga konsistensi: deklarasi `[project.scripts]` harus persis sama dengan daftar yang diharapkan, dan setiap target harus dapat di-import serta callable.
- Perintah dapat dipanggil langsung setelah package terinstal (`pip install -e .`). Verifikasi instalasi package nyata di environment lain tidak diuji pada CI dan tetap `not verified`.

## F5.18 Mode dry-run pada omni-install

- `omni-install --dry-run` mencetak rencana instalasi sebagai JSON (`dry_run`, `target`, dan daftar plugin dengan name, url, tools, enabled, timeout_seconds, allowed_hosts) tanpa menulis file apa pun, termasuk `mcp_servers.yaml` dan snapshot katalog.
- Dry-run murni offline: kombinasi `--dry-run` dengan `--catalog-url` ditolak dengan exit code 2, sehingga mode preview tidak pernah melakukan fetch jaringan. Validasi katalog lokal, allowlist host, dan skema tetap berjalan penuh, sehingga rencana yang dicetak identik dengan yang akan ditulis.
- Enam tes di `tests/test_install_dry_run.py` mencakup: plan dicetak tanpa file tertulis, dry-run lalu instalasi nyata menghasilkan YAML yang konsisten, snapshot tidak ditulis saat dry-run, katalog JSON tidak valid ditolak, host di luar allowlist ditolak, dan katalog remote ditolak pada dry-run.

## F5.19 Mode dry-run pada omni-uninstall

- `omni-uninstall ... --dry-run` memvalidasi nama plugin dan file config secara penuh (tidak dikenal, duplikat, plugin terakhir), lalu mencetak nama yang akan dihapus beserta penanda `dry-run: nothing written`, tanpa menulis ulang `mcp_servers.yaml`.
- Fungsi `uninstall_plugins` menerima keyword-only `dry_run: bool`; nilai non-boolean ditolak. Saat True, fungsi mengembalikan nama yang akan dihapus setelah seluruh validasi, tanpa menulis.
- Enam tes di `tests/test_uninstall_dry_run.py` mencakup: file tidak berubah setelah dry-run CLI, validasi nama tetap aktif, API mengembalikan nama tanpa menulis, penolakan `dry_run` non-boolean, penolakan penghapusan plugin terakhir, dan path instalasi nyata tetap berfungsi.

## F5.20 Harness verifikasi live katalog (opt-in)

- `tests/test_live_verification.py` menambahkan harness verifikasi live yang di-skip secara default. Untuk menjalankannya, set `OMNI_LIVE=1`, `OMNI_CATALOG_URL`, dan `OMNI_ALLOWED_HOSTS`.
- Pengujian hanya melakukan GET read-only melalui `RemotePluginCatalog`, sehingga semua pengaman F5.6a tetap aktif: HTTPS wajib, allowlist host, validasi DNS non-public, penolakan redirect, dan validasi skema.
- Tanpa variabel environment, suite default tetap deterministik dan tidak melakukan akses jaringan. Tes pertama membuktikan fetch katalog melalui `RemotePluginCatalog` dan memvalidasi setiap entry memakai HTTPS serta memiliki nama; tes kedua membuktikan penolakan URL katalog yang host-nya di luar allowlist. Pada sesi ini konfigurasi live belum tersedia sehingga kedua tes dilaporkan `SKIPPED`; verifikasi live tetap `not verified`.

## F5.21 omni-doctor terhadap katalog remote

- `omni-doctor` kini menerima `--catalog-url` sebagai sumber alternatif selain `--snapshot`. Kedua opsi bersifat mutually exclusive dan tepat satu wajib diisi; tanpa salah satu keduanya CLI keluar dengan kode 2.
- `check_installed_entries` mengekstrak logika perbandingan dari `check_installed` sehingga doctor dapat memakai entri katalog hasil fetch remote langsung tanpa menulis snapshot lebih dulu. `check_installed` tetap sebagai wrapper berbasis snapshot dan perilakunya tidak berubah.
- Fetch remote memakai `RemotePluginCatalog`, sehingga pengaman F5.6a tetap aktif: HTTPS wajib, allowlist host, validasi DNS, penolakan redirect, dan validasi skema. URL non-HTTPS ditolak dengan kode 2.
- Empat tes baru di `tests/test_install_doctor.py`: doctor sehat terhadap katalog remote hasil stub, penolakan URL non-HTTPS, penolakan sumber yang kurang atau ganda, dan pelaporan mismatch (exit 1) saat URL plugin berubah di katalog remote.

## F4a Fondasi backend Web UI M4

- Modul baru `omniresearch/web_server.py` (stdlib-only) menyediakan server HTTP yang mengikat default ke `127.0.0.1`. Endpoint: `GET /api/health`, `GET /api/runs` (data demo), `POST /api/chat` (JSON `{"message": ...}`, balasan deterministik offline), dan `GET /api/chat/stream?message=...` (SSE dengan event `start`, `message`, `done`).
- Server tidak melakukan network egress dan tidak memanggil LLM. Reply chat deterministik (`chat_reply`) sehingga tes tetap offline. Entry point `omni-web` menambahkan `--host` (wajib loopback 127.x.x.x) dan `--port` untuk menjalankan server.
- Frontend `web/src/App.tsx` menghubungkan ChatPanel ke `POST /api/chat` melalui Vite proxy (`web/vite.config.ts`, target `OMNI_WEB_PORT` default 8765). Bila backend tidak terjangkau, chat menampilkan pesan fallback. Daftar run dan panel Figure/Graph masih data demo.
- Delapan tes di `tests/test_web_server.py` menjalankan server HTTP nyata pada loopback port ephemeral dan menguji health, runs, chat deterministik, penolakan payload tidak valid (JSON rusak, pesan kosong atau bukan string, key tambahan, body kosong), SSE well-formed, dan 404. Verifikasi end-to-end dilakukan dengan server backend + Vite dev: chat POST lewat proxy terjawab backend, SSE menghasilkan tiga event, dan setelah backend dihentikan proxy mengembalikan 500 sehingga frontend masuk branch fallback. Build frontend lulus dengan TypeScript check. Belum ada LLM live atau run live.

## F4b Ringkasan run aktual untuk Web UI

- Modul baru `omniresearch/web_runs.py` membaca run secara read-only dari root CLI (`--output`): `run_manifest.json` per run untuk status stage dan artefak, `spec/research_spec.json` untuk topic/mode, dan `literature/quality.json` (`aggregate`) untuk quality. Semua file dibatasi 1 MB dan gagal tertutup (skip bila tidak valid).
- `GET /api/runs` dengan `--runs-dir` kini mengembalikan summary kaya per run: id, title (topic), mode, status (done bila S15 done, failed bila ada stage failed, sisanya running), quality, jumlah artifacts, dan daftar stage. Tanpa `--runs-dir`, `/api/runs` tetap memakai data demo dengan field `source` yang membedakannya.
- Endpoint detail baru `GET /api/runs/{id}` mengembalikan ringkasan lengkap termasuk daftar artefak (path, kind, stage, size); run tidak dikenal atau id tidak valid mengembalikan 404. Pemindaian hanya menerima nama run sesuai alfabet ArtifactStore dan menolak path traversal.
- Frontend `App.tsx` mengambil `/api/runs` saat mount dan memakai data aktual untuk tabel run bila tersedia; bila gagal atau kosong, tabel tetap memakai data demo. Panel Figure/Graph masih data demo.
- Enam tes di `tests/test_web_runs.py` mencakup summary journal lengkap, varian status, fallback tanpa spec, penolakan run invalid/mismatch/traversal, pengurutan dan bentuk ringkas, serta root hilang. Tes tambahan di `tests/test_web_server.py` mencakup endpoint detail dan 404. Verifikasi end-to-end nyata pada sesi konsolidasi: CLI journal demo (`--mode journal --run-id e2e-journal`) menghasilkan run aktual dengan 38 artefak, backend dengan `--runs-dir` mengembalikan run tersebut (title dari spec, mode journal, status done, quality 0.77 dari aggregate), dan detail endpoint mengembalikan 38 artefak nyata. Panel Figure/Graph dan LLM live tetap belum terhubung.

## F4c Figure run aktual pada Figure Studio

- `web_runs.py` menambahkan `read_run_file`: hanya `figures/figure.svg`, `figures/figure.png`, dan `figures/figure.json` yang dilayani, dengan batas 1 MB dan resolusi path di dalam run directory (path traversal dan nama lain ditolak fail-closed).
- Endpoint baru `GET /api/runs/{id}/figure/{svg|png|json}` mengembalikan file dengan content type yang benar; 404 untuk run tidak dikenal, format di luar allowlist, atau file yang tidak ada.
- Frontend `FigurePanel` mengambil `figure/json` (caption) dan `figure/svg` dari run berstatus done pertama, lalu menampilkan SVG aktual dalam frame; tanpa run selesai atau bila fetch gagal, panel tetap memakai demo SVG.
- Satu tes endpoint di `tests/test_web_server.py` mencakup svg/png/json, 404 format tidak dikenal, run tanpa figures, dan path ekstra. Verifikasi end-to-end nyata: figure JSON run demo-journal mengembalikan caption dan metadata, serta SVG 28.063 byte terkirim dengan `image/svg+xml`.

## F4d Panel detail run dari data aktual

- `web_runs.py` menambahkan `run_detail`: memperluas summary dengan hasil gate dari `audit/gates.json`, detail quality (aggregate, passed, threshold, issues) dari `literature/quality.json`, dan snapshot biaya dari `audit/cost_log.json`. File audit dibaca read-only dan fail-closed; file yang tidak ada menjadi field null.
- Endpoint baru `GET /api/runs/{id}/detail` mengembalikan payload detail; 404 untuk run tidak dikenal atau format path lain. Rute summary `GET /api/runs/{id}` tidak berubah.
- Frontend `RunDetailPanel` mengambil endpoint detail untuk run selesai (atau run pertama) dan menampilkan mode, status, daftar gate dengan status lulus/gagal, jumlah gate lulus, dan quality terhadap threshold. Tanpa backend, panel tetap memakai placeholder demo.
- Tes endpoint detail diperluas di `tests/test_web_server.py`: gates dibaca dari gates.json, failures diteruskan, dan run tidak dikenal 404. Verifikasi end-to-end nyata: detail run demo-journal menunjukkan 6 dari 6 gate lulus, quality aggregate 0.767 (threshold 0.6), dan snapshot biaya dengan entri biaya aktual.

## F4e Research graph run aktual

- `web_runs.py` menambahkan `run_graph`: membangun payload graph read-only dari artefak run. Node berasal dari `topic` spesifikasi plus setiap section pada `spec/research_spec.json`, dan dari setiap sumber bertitle di `literature/sources.json`. Edge mengikuti `depends_on` antar section dan menghubungkan setiap sumber ke node topic.
- Batas `MAX_GRAPH_NODES` (64) membatasi jumlah node; field `truncated` bernilai true bila batas tercapai. Sumber non-dict atau tanpa title dilewati; file yang hilang menghasilkan graph minimal berisi topic saja.
- Endpoint `GET /api/runs/{id}/graph` mengembalikan payload graph; 404 untuk run tidak dikenal atau path lain. Rute summary dan detail tidak berubah.
- Frontend `GraphPanel` mengambil endpoint graph untuk run selesai (atau run pertama) dan merender SVG deterministik dengan node dan edge aktual, lengkap dengan ringkasan jumlah section, sumber, dan edge. Tanpa backend, panel kembali ke graph demo.
- Tes baru di `tests/test_web_server.py`: graph lengkap dengan 2 section dan 2 sumber (edge `depends_on` dan source ke topic), run minimal tanpa spesifikasi menghasilkan hanya node topic, dan 404 untuk run tidak dikenal.

## F4i Node gate pada research graph

- `run_graph` kini membaca `audit/gates.json` dan menambahkan satu node `gate:<nama>` untuk setiap gate dengan hasil boolean `passed`. Node gate terhubung dari topic (`topic` ke `gate:<nama>`), dan gate yang gagal dengan daftar `failures` tidak kosong menambahkan edge balik `gate:<nama>` ke topic dengan `kind: "failure"`.
- Entri gate tanpa `passed` boolean atau non-dict dilewati. Counts kini mencakup `gates` dan `gates_passed`. Batas `MAX_GRAPH_NODES` dan flag `truncated` tetap berlaku.
- Frontend `GraphPanel` merender node gate dengan warna status: hijau untuk lulus, merah untuk gagal, dan ringkasan kini menyertakan `x/y gate lulus`.
- Tes graph diperluas: gates.json dengan gate lulus, gate gagal, dan entri tidak valid (non-boolean) membuktikan hanya dua gate pertama yang menjadi node, edge failure tepat satu, dan counts sesuai. Suite penuh 346 tes lulus (2 skipped).

## F4h Tes validasi argumen omni-web

- Empat tes baru di `tests/test_web_server.py` menguji jalur penolakan `omniresearch.web_server.main` sebelum server berjalan: host non-loopback (`0.0.0.0`) ditolak, port di luar rentang (0 dan 70000) ditolak, `--runs-dir` yang tidak ada ditolak, dan port non-integer ditolak oleh argparse.
- Semua penolakan keluar melalui `SystemExit` dengan kode 2, sesuai konvensi `parser.error` pada entry point CLI lain. Perilaku `main` sendiri tidak diubah; increment ini menambal celah verifikasi argumen yang sebelumnya tidak teruji.
- Suite penuh naik dari 342 menjadi 346 tes lulus (2 skipped), tanpa perubahan perilaku pada backend web.

## F4g Pemilih run pada Figure dan Graph

- `FigurePanel` dan `GraphPanel` kini menyimpan pilihan run (`selectedId`) dan menghitung daftar run selesai secara eksplisit. Bila ada lebih dari satu run selesai, panel menampilkan dropdown pemilih run; default tetap run selesai pertama.
- Perubahan pilihan memicu pengambilan ulang figure, tabel, dan graph melalui efek yang bergantung pada id run terpilih. Tanpa run selesai, panel tetap menampilkan konten demo.
- Tidak ada perubahan backend: endpoint figure, tabel, graph, summary, dan detail tetap sama. Perubahan terbatas pada `web/src/App.tsx`.
- Build frontend diverifikasi dengan TypeScript check bersih; suite backend tidak terpengaruh dan tetap 23 tes fokus lulus.

## F4f Tabel run aktual pada Figure Studio

- `web_runs.py` menambahkan `TABLE_FILES` (`figures/table.csv`, `figures/table.json`, `figures/table.md`) ke allowlist `read_run_file` dengan content type `text/csv`, `application/json`, dan `text/markdown`. Kunci `table-csv`, `table-json`, dan `table-md` dipakai agar tidak menimpa kunci figure; batas 1 MB dan resolusi path fail-closed tetap berlaku.
- Endpoint `GET /api/runs/{id}/figure/table-csv`, `table-json`, dan `table-md` melayani artefak tabel dari run; kunci tak dikenal tetap 404.
- Frontend `FigurePanel` mengambil CSV tabel dan merendernya sebagai tabel HTML di bawah figure run, dengan header dan sel dari artefak aktual. Tanpa tabel, panel hanya menampilkan figure.
- Tes `test_run_figure_endpoint` diperluas: table-json mengembalikan caption, table-csv mengembalikan CSV dengan content type benar, table-md mengembalikan Markdown, dan kunci tak dikenal tetap 404.

## Paper mode F2

- Paper mewajibkan S7 dan S8. `result_fitness` menolak paper tanpa data, sources, figure, atau table.
- Paper S8 menulis `data/values.json`, figure SVG/PDF/PNG, `figures/reproduce_figure.py`, `figures/figure.json`, serta tabel Markdown, booktabs, CSV, dan JSON. Report mode dapat memakai fallback SVG stdlib bila dependensi `figures` tidak tersedia.
- Script reproduksi figure mandiri, memakai nilai yang benar-benar diberikan ke `make_figure`, dan tidak bergantung pada layout run atau impor `omniresearch`.
- `templates.py` merender manuscript menjadi konferensi LaTeX generik dengan figure, table booktabs, dan bibliography. Baris tabel Markdown di section dipertahankan sebagai teks. `manuscript/references.bib` berisi referensi kanonik dan status verifikasi.
- PDF paper dikompilasi melalui `compile_tex_document` dengan asset figure dan bibliography yang dibatasi. Validasi gagal tertutup untuk variasi spasi atau komentar yang dapat melewati allowlist. Demo dan tes memakai `pdf_compiler` injeksi.
- Review loop menulis `review/reviews.json`. Setelah gate lulus, catatan review dihapus dari section dan manuscript, lalu TeX diregenerasi setelah paraphrase. Run gagal tetap menyimpan review item.
- CLI demo dan live memakai `--data` yang sama, hanya menerima angka finite. Paper memerlukan dependensi `figures` untuk PDF/PNG figure dan engine TeX untuk PDF paper.

## Journal mode F3

- Journal menormalkan decision screening dan mencatat `not_selected_quota` untuk kandidat relevan yang tidak terpilih karena quota. Exclusion tanpa reason membuat gate PRISMA gagal.
- S4 menulis `literature/prisma_flow.json` dengan identifikasi, deduplikasi, screening, eksklusi, dan inclusion. Flow berstatus `metadata_only`; fulltext retrieval dan eligibility assessment ditandai `not_performed`, bukan diklaim selesai. Parameter `deduplication_complete=false` menandai daftar parsial dengan `duplicates_removed=null` dan status `not_assessed`.
- Checklist PRISMA ditulis dalam JSON dan Markdown dengan evidence untuk setiap item. Status keseluruhan tetap `partial` karena fulltext appraisal belum dilakukan.
- S11 menulis `literature/quality.json` dan menambahkan gate `prisma` serta `quality`. Quality score memakai verifikasi sitasi aktual, relevansi, kelengkapan metadata, dan provenance dengan bobot 40/30/20/10 persen. Threshold default 0,6 dapat diubah melalui `--quality-threshold`.
- Journal TeX memakai document class `elsarticle` dan bibliography `elsarticle-num`. Key BibTeX dihubungkan dengan `\cite` agar References terrender. PDF jurnal dikompilasi melalui `compile_tex_document`; tes CI tetap memakai compiler injeksi.
- DOCX jurnal memiliki heading, style Times New Roman, serta audit PRISMA dan quality. PPTX jurnal dibuat dari artifact aktual dengan `python-pptx` agar paket OOXML lengkap. DOCX ini bukan klaim CSL Elsevier resmi.
- ArtifactStore melakukan upsert per path sehingga penulisan ulang memperbarui SHA-256 dan stage tanpa entry duplikat.
- Quality score bersifat metadata-based dan tidak menggantikan penilaian metodologis fulltext.

## Ekspor

Markdown dan TeX dihasilkan tanpa dependensi tambahan. DOCX dan PPTX untuk report dan paper memakai implementasi minimal dalam `export.py`; jurnal memakai struktur audit yang dijelaskan pada bagian F3. PDF menggunakan ReportLab untuk report atau compiler TeX untuk paper dan journal. Ekspor minimal belum menjamin tata letak akademik penuh untuk semua dokumen.

## Live metadata, verifikasi, dan screening

- Adapter Crossref, OpenAlex, dan arXiv menyimpan endpoint, timestamp, HTTP status, dan license bila tersedia. Error URL disanitasi agar kredensial tidak masuk ke kode, provenance, atau artefak run.
- Verifikasi sitasi tidak menerima flag `verified=True` atau provenance pencarian `metadata_retrieved` sebagai bukti verifikasi. DOI dan arXiv diverifikasi melalui lookup API yang cocok identifier, title lookup memakai kecocokan judul eksak, evidence placeholder ditolak, dan kegagalan jaringan dicatat secara eksplisit.
- MCP server memakai JSON-RPC 2.0 melalui stdio untuk `initialize`, `tools/list`, `tools/call`, `ping`, dan notifikasi `exit`. Keluaran JSON di-escape menjadi ASCII agar aman pada stream Windows cp1252.
- `search_web` memakai Exa REST dengan `EXA_API_KEY`. `search_literature` memakai adapter akademik dan mengembalikan `sources` serta `errors` dengan status `success`, `partial`, atau `error`.
- `fetch_fulltext` mendukung file lokal dan HTTP dengan ekstraksi PDF melalui pypdf serta HTML menjadi teks. Path lokal dibatasi oleh `OMNIRESEARCH_INPUT_DIR`, target private atau link-local diblokir termasuk redirect, dan error URL tersanitasi.
- Tool MCP `compile_tex` menormalkan TeX dan memanggil hanya tectonic, pdflatex, xelatex, atau lualatex berdasarkan basename. `output_path` dibatasi oleh `OMNIRESEARCH_OUTPUT_DIR`. Perintah file dan shell berbahaya ditolak, serta process tree dihentikan pada timeout. Engine TeX harus terpasang.
- Schema MCP untuk tool F1 menolak properti tambahan. Batas ukuran, timeout, retry, dan jumlah hasil search ditetapkan oleh server, bukan klien.
- `LiveResearchRunner` meminta `candidate_limit` record per adapter, melakukan deduplikasi, menyaring artifact dan reference entry, lalu memberi peringkat berdasarkan judul dan abstract atau summary sebelum memilih `max_sources`.
- Skor relevansi bersifat deterministik, bukan similaritas semantik. Kandidat single-token tanpa prefix judul atau bukti abstract/summary ditolak dengan `insufficient_topic_evidence`. Keputusan screening ditulis ke `literature/screening.json` dengan field `relevant`, `included`, `score`, dan `reasons`.
- Sumber yang lolos screening tetapi gagal verifikasi tetap dipertahankan agar gate S11 dapat menolaknya. Artifact yang tersaring tidak masuk ke `sources.json`, tetapi tetap tercatat di `screening.json`.
- CLI live menerima `--max-sources` dan `--candidate-limit`. Contoh perintah dan hasil aktual dicatat di `docs/markdown/verification/acceptance-criteria.md` beserta versi English-nya.

## Pengujian

Perintah resmi pada sesi ini:

```bash
python -m compileall -q src
python -m pytest tests -vv
```

Tes mencakup validasi spesifikasi, alias, manifest, path traversal, batas anggaran, tool, pipeline, gate failure, PRISMA, ekspor, dan load run paralel. Hasil aktual dicatat di `docs/markdown/verification/` setelah dijalankan ulang.

## Migrasi identifier

Saat menghubungkan adapter live, gunakan identifier kanonik dari modul tersebut, bukan nama alat acak dari dokumen lama. Setiap adapter harus memiliki kontrak input, output, authentication, rate limit, license, dan kegagalan yang terdokumentasi. Jangan menganggap stub retrieval sebagai bukti akses live.

## LLM Writer dengan guard sitasi

- Modul `llm_writer.py` menambahkan penulis bab berbasis LLM untuk stage S3 build context. `LlmSectionWriter` mengirim topik, bab, dan daftar sumber terverifikasi ke endpoint chat completions yang kompatibel OpenAI (default Mistral), lalu menerima draf Markdown per bab.
- Konteks yang dikirim hanya berisi sumber yang lolos verifikasi: key dedup, judul, identifier, penulis, tahun, dan abstrak terpotong. Sumber unverified tidak pernah masuk prompt.
- Guard sitasi memvalidasi setiap sitasi bracket dan author-year pada output LLM. Sitasi yang tidak berasal dari key atau penulis-tahun sumber yang disetujui menolak draf dengan `LlmWriterError`, sehingga sitasi fiktif tidak pernah sampai ke gate S11.
- `GroundedSectionWriter` mencoba penulis LLM dan jatuh kembali ke `DeterministicSectionWriter` yang identik dengan template lama saat kredensial tidak ada atau request gagal. Status per bab (`llm`, `deterministic`, `fallback: <error>`) dicatat di context `writer_status` untuk audit.
- Konfigurasi memakai environment: `MISTRAL_API_KEY`, `OMNIRESEARCH_WRITER_MODEL` (default `mistral-small-latest`), dan `OMNIRESEARCH_WRITER_ENDPOINT`. Nilai kredensial tidak pernah dicatat ke artefak atau log.
- Live LLM belum diverifikasi pada sesi implementasi karena tidak ada kredensial LLM aktif di environment; jalur live tercatat sebagai `not verified`. Fallback deterministik dan guard sitasi terverifikasi penuh oleh `tests/test_llm_writer.py` (8 kasus).
