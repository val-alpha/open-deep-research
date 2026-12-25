# OmniResearch MVP implementation

## Purpose and boundaries

This document describes the implementation that actually exists in this repository. The current implementation is an MVP with live metadata adapters for Crossref, OpenAlex, and arXiv, citation verification, stdio MCP, and an end-to-end report runner. It is not yet a complete production integration with IEEE Xplore, Notion MCP, CORE, BASE, or other publisher services.

## Canonical stages

The stage order is defined in `src/omniresearch/pipeline.py`:

| Stage | Name | MVP function |
|---|---|---|
| S0 | routing | Determines the run mode from the specification |
| S1 | scoping | Writes the problem scope |
| S2 | planning | Stores ResearchSpec as JSON |
| S3 | literature_collect | Deduplicates sources from context |
| S4 | screening | Writes screening and PRISMA artifacts for journal mode |
| S5 | knowledge_extract | Creates knowledge cards |
| S6 | synthesis | Writes the initial synthesis summary |
| S7 | data_analysis | Calculates simple metrics when data is available |
| S8 | figures_tables | Creates simple tables and SVG figures |
| S9 | section_writing | Writes section drafts |
| S10 | assemble | Assembles the manuscript in Markdown and TeX |
| S11 | integrity_gates | Checks citations, numeric provenance, claim evidence, and result fitness |
| S12 | review_loop | Repeats writing when a gate fails, within the round limit |
| S13 | style_paraphrase | Normalizes whitespace and replaces U+2014 |
| S14 | export | Exports requested formats |
| S15 | archive | Stores the manifest and run status |

## Identifier and alias handling

`src/omniresearch/identifiers.py` stores canonical aliases for tools and skills. The venue skill mapping separates internal writing skills from external tools. Aliases prevent old plan names and new implementations from conflicting.

## Artifacts and integrity

`ArtifactStore` creates run directories, writes artifacts, calculates SHA-256 hashes, and prevents path traversal. `BudgetTracker` rejects spending or token limit overruns. The S11 gate produces `audit/gates.json`; failures can trigger the review loop before a run is marked failed.

## F5.1 Budget and cost ledger

- `BudgetTracker` keeps the USD and token hard stops, uses `Decimal` for USD comparisons, and exposes spending and entries through read-only properties.
- Every `record` appends an entry with a sequence, UTC timestamp, stage, operation, cost_basis, cost, tokens, and totals after the record. A record that exceeds the limit does not change spending or the ledger. Restored initial spending is recorded as an `opening_balance` entry.
- `BudgetSpec` rejects non-finite `usd_max` values so spec and tracker validation stay consistent.
- The pipeline uses a fixed `demo_fixed_charge` for each stage that actually runs. This value is not a claim of actual LLM cost.
- `audit/cost_log.json` contains the snapshot and entries for successful and failed runs, including runs that fail before the first entry. A cost log write failure changes the result to `failed` without masking the original stage error.

## Live metadata, verification, and screening

- Crossref, OpenAlex, and arXiv adapters store the endpoint, timestamp, HTTP status, and license when available. URL errors are sanitized so credentials do not enter code, provenance, or run artifacts.
- Citation verification does not accept `verified=True` or search provenance with status `metadata_retrieved` as verification evidence. DOIs and arXiv identifiers require a matching API lookup, title lookup requires an exact title match, placeholder evidence is rejected, and network failures are recorded explicitly.
- The MCP server uses JSON-RPC 2.0 over stdio for `initialize`, `tools/list`, `tools/call`, `ping`, and the `exit` notification. JSON output is ASCII-escaped for safe Windows cp1252 streams.
- `search_web` uses the Exa REST API with `EXA_API_KEY`. `search_literature` uses scholarly adapters and returns `sources` and `errors` with status `success`, `partial`, or `error`.
- `fetch_fulltext` supports local files and HTTP with PDF extraction through pypdf and HTML-to-text conversion. Local paths are confined by `OMNIRESEARCH_INPUT_DIR`, private and link-local targets are blocked including redirects, and URL errors are sanitized.
- The MCP `compile_tex` tool normalizes TeX and calls only tectonic, pdflatex, xelatex, or lualatex by basename. `output_path` is confined by `OMNIRESEARCH_OUTPUT_DIR`. Unsafe file and shell commands are rejected, and the process tree is terminated on timeout. A TeX engine must be installed.
- MCP schemas for F1 tools reject additional properties. Size limits, timeouts, retries, and search result counts are fixed by the server rather than the client.
- `LiveResearchRunner` requests `candidate_limit` records per adapter, deduplicates them, screens artifacts and reference entries, and ranks titles plus abstracts or summaries before selecting `max_sources`.
- Relevance scoring is deterministic, not semantic similarity. Single-token candidates without a title prefix or abstract/summary evidence are rejected with `insufficient_topic_evidence`. Screening decisions are written to `literature/screening.json` with `relevant`, `included`, `score`, and `reasons` fields.
- Selected sources that pass screening but fail verification remain in the run so the S11 gate can reject them. Screened artifacts do not enter `sources.json`, but remain recorded in `screening.json`.
- The live CLI accepts `--max-sources` and `--candidate-limit`. Example commands and actual results are recorded in `docs/markdown/verification/acceptance-criteria.en.md` and its Indonesian version.

## F5.2 MCP plugin marketplace

- `mcp_servers.yaml` defines external servers with name, command, args, env, enabled, timeout_seconds, and an optional tool allowlist. The actual file is ignored by Git. `OMNIRESEARCH_MCP_CONFIG` must point to that file; without it, plugins are not loaded from the working directory.
- Plugins are discovered through JSON-RPC `initialize` and `tools/list`. Tools are exposed as `plugin__tool`, while `plugins/list` reports status without command or environment values.
- Subprocesses run without a shell and with a minimal environment. Timeouts and process-tree cleanup are enforced, errors exclude command and environment values, and one failed plugin does not hide core tools.
- This implementation is a local registry over stdio. Integration of a remote marketplace catalog and MCP HTTP client with the registry, plus automatic plugin installation, have not been implemented. Interoperability has only been tested with the Python fixture plugin; non-Python plugins have not been verified.

## F5.3 Multilingual paraphrasing

- `ParaphraseProvider` can be injected into the pipeline and live runner. `ResearchSpec.source_language` separates the source language from the target `language`, so cross-language en-to-id requests can be made through the CLI. The default `DeterministicParaphraseProvider` only normalizes text and records `normalized_only`.
- `MistralParaphraseProvider` uses Mistral chat completions with structured JSON. `MISTRAL_API_KEY` and per-million-token pricing are required before an API call; prices can be set through environment variables or constructor injection. HTTP transport can be injected for offline tests.
- S13 writes `manuscript/paraphrase.json` with provider, model, source and target languages, detected language, status, usage, cost, total tokens, and SHA-256 hashes for input and output. Actual usage is recorded through `BudgetTracker`, including errors after an HTTP response; spending that exceeds the limit is recorded before the run fails.
- Fail-closed validation compares protected tokens in both directions, including numeric signs, with locale-aware decimal normalization. Heading levels, table shapes, and exact code blocks, including indented fences, are also checked. Prose normalization preserves code blocks and nested-list indentation. Output that adds or removes numbers, DOIs, arXiv identifiers, URLs, or changes structure is rejected at S13.
- The CLI supports `--source-language`, `--language`, `--paraphrase-provider`, and `--mistral-model`. Mistral config is validated before a run starts. Live Mistral verification has not been performed because credentials and official pricing are unavailable in the verification environment.

## F5.4 Thread-safe plugin registry

- `PluginRegistry` protects discovery, the tool map, status, and errors with a lock. Concurrent discovery performs only one initialization and one `tools/list` request per plugin.
- `_PluginConnection` serializes `start`, `request`, `notify`, and `close` on each stdio connection. Request ID allocation and response consumption are serialized so they cannot be consumed by the wrong thread. Calls to the same plugin are processed sequentially, while different plugins can be called concurrently.
- `close()` is terminal and idempotent. It waits for all active calls to finish, rejects new calls during shutdown, and rejects operations after shutdown completes. If cleanup fails, the state remains terminal and the error is retained for the next close call. Concurrent shutdown is coordinated, and a `close()` call from within the same registry call is rejected to prevent deadlock.
- Integration tests use a real subprocess fixture with delays to reproduce the race before the fix, discovery by six threads, matching of six results after serialization, and shutdown during an active call. One hung plugin can block calls to that plugin until timeout; discovery and shutdown can also block registry operations for that bound. Non-Python interoperability and registry integration for the remote catalog and MCP HTTP client remain unverified boundaries.

## F5.5 Tilde code fence

- `writing.py` provides a shared fence parser for the normalizer and validator. Backtick and tilde fences with at least three markers are supported, including indented fences.
- A closing fence must use the same marker type and a length at least equal to the opening fence. Only whitespace may follow the closing marker. Other marker types inside code remain code content.
- Behavior changed from the previous implementation: a backtick opener with an invalid info string is no longer recognized as a fence, and a shorter closing marker no longer closes the fence. The remaining document is treated as code fail-closed. Legacy arbitrary indentation remains accepted; the CommonMark three-space indentation limit is not enforced.
- `_code_blocks` compares the opening fence, code content, and closing fence so changes to fence type or length are rejected. Prose normalization does not change whitespace or em dashes inside code blocks.
- Regression tests cover indented tilde fences, preservation of blank lines and em dashes, shorter closing markers, and rejection of fence type changes. This parser is not a complete CommonMark implementation and does not claim verification of every CommonMark edge case.

## F5.6a Remote plugin metadata catalog

- `remote_plugins.py` provides `RemotePluginCatalog` and `RemotePluginMetadata`. HTTP clients and resolvers can be injected for offline tests; the default transport uses HTTPS with a redirect handler that rejects redirects.
- The catalog schema accepts only a `plugins` root. Entries may contain only `name`, `url`, `description`, `version`, `tools`, `timeout_seconds`, and `enabled`. Commands, environments, and other fields are rejected so metadata cannot become hidden execution configuration.
- Catalog and plugin URLs require an exact host allowlist, HTTPS, port 443, and no userinfo, query, or fragment. Non-public literal IPs and every non-public address returned by the resolver are rejected before a request. IPv6 literals are not supported in this increment. HTTP errors do not expose URLs or credentials.
- This catalog is metadata only and is not connected to `PluginRegistry`. F5.6b provides a separate MCP HTTP client; registry integration, plugin installation, DNS pinning, egress proxies, transport-level response size limits, and live verification remain deployment boundaries.
- Security research used the OWASP MCP Security Cheat Sheet (`https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html`) and the official Streamable HTTP documentation (`https://modelcontextprotocol.io/specification/draft/basic/transports/streamable-http`).

## F5.6b MCP HTTP client for JSON and SSE

- `remote_mcp.py` provides `RemoteMcpClient` for one plugin endpoint. Supported methods are `initialize`, `notifications/initialized`, `tools/list`, and `tools/call` with protocol version 2025-06-18.
- Every message is sent as an HTTP POST with `Accept: application/json, text/event-stream`, `Content-Type: application/json`, and `MCP-Protocol-Version: 2025-06-18` headers. Requests require HTTP 200; notifications require HTTP 202 with an empty body.
- Both `application/json` and `text/event-stream` responses are supported. The SSE parser handles comments, events, multiline data, server notifications, and the final response. JSON-RPC IDs, message structure, initialize results, tool definitions, duplicate names, and tool result shapes are validated fail-closed.
- HTTP clients and resolvers can be injected. URL and DNS validation runs before every POST, requests are serialized with a lock, and public errors do not expose URLs or credentials. The default transport rejects redirects.
- The client is not connected to `PluginRegistry` and does not support GET, sessions, OAuth, cancellation, or live verification. DNS pinning, egress proxies, and transport-level response size limits remain deployment boundaries.
- Research specification: `https://modelcontextprotocol.io/specification/2025-06-18/basic/transports` and the OWASP MCP Security Cheat Sheet.

## F5.6c MCP HTTP client integrated with PluginRegistry

- `plugins.py` now accepts a mix of `PluginConfig` (stdio) and `RemotePluginConfig` (HTTP) in a single `PluginRegistry`. Each plugin is registered with a unique name, and its tools are mapped as `plugin_name__tool_name`.
- `RemotePluginConfig` supports fields `url`, `tools`, `enabled`, `timeout_seconds`, `allowed_hosts`, plus injectable `http_client` and `resolver` for offline tests.
- `_RemotePluginConnection` manages the lifecycle of `RemoteMcpClient` per remote plugin: initialization, tool listing, tool calls, and shutdown. Connections are initialized during discovery and closed when the registry is closed.
- `_ensure_discovered_impl` handles both plugin types uniformly: failure on one plugin does not hide others; errors are logged and server status shows `error`.
- `server_status` covers all plugins (stdio and remote) with status `disabled`, `ready`, or `error`, plus tool lists per plugin.
- Remote plugins do not yet support live verification, GET, sessions, or OAuth. DNS pinning, egress proxies, and transport-level response size limits remain deployment boundaries.

## F5.6d Transport security hardening for MCP HTTP

- `HttpClient` now accepts `pinned_addresses` (a map of host to allowed IP addresses) and `max_response_bytes` (a response body size limit). Requests to unpinned hosts are rejected, and oversized responses fail closed.
- `post` and `get` validate the host against `pinned_addresses` before sending; an unpinned host raises `AdapterError`.
- `_validate_url` and `_normalize_host` now support IPv6 literals (for example `2001:4860:4860::8888`) with validation that the address is global and non-private.
- `RemoteMcpClient` accepts `pinned_addresses` and `max_response_bytes` and passes them to its internal `HttpClient`, so every POST to a plugin endpoint respects the pin policy and response size limit.
- Live verification of the MCP HTTP transport remains `not verified` because no live endpoint or credentials are available. Egress proxy remains a deployment boundary.

## F5.7 Egress proxy support

- `HttpClient` now accepts a `proxies` parameter (a scheme-to-proxy-URL map). When `proxies` is non-empty and no `opener` is injected, `HttpClient` builds an opener through `urllib.request.ProxyHandler` so outbound requests use the configured proxy.
- `RemoteMcpClient` accepts a `proxies` parameter and passes it to its internal `HttpClient`. An injected client is preserved as-is.
- Offline tests cover proxy opener construction, injected `opener` taking priority over `proxies`, and forwarding `proxies` to the internal HTTP client.
- Live verification through a proxy remains `not verified` because no live proxy or endpoint is available.

## F5.8 Plugin installation planning from the remote catalog

- New module `omniresearch/install.py` converts validated catalog metadata into `RemotePluginConfig` through `plan_remote_install` and `plan_catalog_install`. Every entry is revalidated with `_validate_url` and `_parse_config`, so non-HTTPS URLs, hosts outside the allowlist, and credentials in URLs are rejected fail-closed.
- `render_install_yaml` renders an `mcp_servers` YAML document that `_parse_config` on PluginRegistry can read back. Rendering performs no network access, executes no plugin code, and writes nothing to disk.
- Bug fix in `plugins.py`: remote config `allowed_hosts` previously read an undefined variable (`allowed_hosts_raw`) and `RemoteCatalogError` was not imported at module scope. Both are fixed, with regression tests covering remote config with and without `allowed_hosts`.
- Actual installation to disk, live catalog verification, and remote plugin execution remain `not verified` and are outside this increment.

## F5.9 Plugin installation write to disk

- `write_install_yaml` in `omniresearch/install.py` writes the registry YAML to an explicit file named `mcp_servers.yaml` inside an existing parent directory. The write is atomic through a `.tmp` file and `os.replace`, with `fsync` before the replace.
- Fail-closed: other filenames are rejected, a missing parent directory is rejected, symlinks on the target, the parent, or the temporary file are rejected, an existing file is rejected without an explicit `overwrite=True`, and `overwrite` must be a boolean. Target and parent paths must resolve directly.
- The function executes no plugin and performs no network access. The written file can be read back by the PluginRegistry `_parse_config` (verified in a round-trip test).
- Live verification against a remote catalog and execution of the written plugin remain `not verified`.

## F5.10 Plugin installation CLI from a catalog snapshot

- New module `omniresearch/install_cli.py` provides a separate `omni-install` entry point, decoupled from the report CLI. It loads a local JSON catalog snapshot (no network fetch), plans the installation through `plan_catalog_install`, and writes `mcp_servers.yaml` through `write_install_yaml`.
- Arguments: `--catalog` (snapshot JSON path), `--output-dir` (an existing directory), `--allowed-hosts` (comma-separated allowlist, required), and `--overwrite` (optional). Fail-closed errors exit with code 2.
- The snapshot is validated: the `{"plugins": [...]}` schema is required, and non-object entries or invalid fields are rejected. The written file can be read back by PluginRegistry through `_parse_config` (verified in tests).
- Remote catalog fetching and live verification remain `not verified`; this CLI only accepts local snapshots.

## F5.11 Remote catalog fetch in the installation CLI

- `omni-install` now accepts `--catalog-url` as an alternative to `--catalog` (mutually exclusive). The URL is validated and fetched through `RemotePluginCatalog`, so every F5.6a safeguard applies: mandatory HTTPS, host allowlist, non-public DNS validation, redirect rejection, and catalog schema validation.
- The optional `--snapshot-out` saves the validated catalog as a local JSON snapshot so subsequent installations can run offline from `--catalog`.
- Non-HTTPS URLs and combining `--catalog` with `--catalog-url` are rejected with exit code 2. A real-network live fetch is not exercised in CI and remains `not verified`; tests inject `RemotePluginCatalog`.

## F5.12 Installation verification with omni-doctor

- `omniresearch/install_cli.py` now provides an `omni-doctor` entry point and a `check_installed` function that compares an installed `mcp_servers.yaml` against a local catalog snapshot.
- The installed config is re-read and validated through `_parse_config`; the snapshot is validated through `_load_catalog_snapshot` and `plan_catalog_install`. The report identifies `missing`, `extra`, and `mismatched` plugins (URL, tools, enabled, timeout, allowed_hosts).
- stdio entries are now compared: a stdio entry absent from the catalog is reported as `extra`, a remote-to-stdio (or reverse) type change is reported as `mismatched`, and `command` differences on stdio plugins are detected. Previously stdio entries were ignored, so the report could wrongly claim `healthy`.
- `omni-doctor` prints a JSON report and exits with code 0 when healthy, 1 when differences exist, and 2 for invalid input. The operation is read-only and does not modify the installation.

## F5.13 Plugin uninstall with omni-uninstall

- `omniresearch/install_cli.py` adds `uninstall_plugins`, `build_uninstall_parser`, and an `omni-uninstall` entry point that removes named plugins from an installed `mcp_servers.yaml`.
- The file is re-read and validated through `_parse_config` before modification; unknown names, duplicates, empty lists, and removing the last plugin fail closed. The rewrite is atomic through a `.tmp` file, `fsync`, and `os.replace`; other entries are preserved unchanged.
- `omni-uninstall` prints the removed plugin names and exits with code 0 on success, 2 on invalid input.

## F5.14 Registry summary without discovery

- `omniresearch/install_cli.py` adds `summarize_registry_config`, `build_registry_parser`, and an `omni-registry` entry point that loads an installed config through `PluginRegistry.from_file` and summarizes each plugin without discovery.
- Summarizing starts no plugin process and performs no network request. The JSON output includes name, type (stdio or remote), enabled status, declared tools, and for remote plugins the url and allowed_hosts.
- Configs with duplicate names or invalid YAML fail closed through `PluginRegistry.from_file`.

## F5.15 Installation CLI security audit

- An internal audit of every YAML path in the installation CLIs (`omni-install`, `omni-uninstall`, `omni-doctor`, `omni-registry`, and `PluginRegistry.from_file`) confirmed all use `yaml.safe_load`; no `yaml.load` or object injection is possible.
- Ten new security tests in `tests/test_install_security.py` prove fail-closed behavior against `!!python/object/apply` tags, corrupt YAML, missing files, snapshots with unknown keys, entries outside the allowlist, and detection of changed `allowed_hosts` in the installed file.
- This audit is test-based verification of existing code, not an external penetration test.

## F5.16 Registry discovery from the installed config

- Offline end-to-end tests in `tests/test_install_discovery.py` prove that the `mcp_servers.yaml` written by `omni-install` loads through `PluginRegistry.from_file` and drives remote plugin discovery with an injected fake MCP client (no network, no real processes).
- Verified flow: install to disk, load the registry, `list_tools` returns the prefixed tool `alpha__echo`, `server_status` shows `ready`, `call_tool` round-trips, and an initialize failure is recorded per plugin without stopping the registry.
- Live verification against a real remote MCP server remains `not verified`; discovery is tested through injection only.

## F5.17 Console script entry points for installation commands

- `pyproject.toml` now declares five console scripts: `omniresearch` (the existing report CLI), `omni-install`, `omni-uninstall`, `omni-doctor`, and `omni-registry`. All point to functions in `omniresearch.cli` or `omniresearch.install_cli`.
- `tests/test_entry_points.py` keeps them consistent: the `[project.scripts]` declaration must exactly match the expected list, and every target must be importable and callable.
- The commands can be invoked directly after installing the package (`pip install -e .`). Verifying a real package installation in another environment is not exercised in CI and remains `not verified`.

## F5.18 Dry-run mode in omni-install

- `omni-install --dry-run` prints the installation plan as JSON (`dry_run`, `target`, and the plugin list with name, url, tools, enabled, timeout_seconds, allowed_hosts) without writing any file, including `mcp_servers.yaml` and the catalog snapshot.
- Dry-run is strictly offline: combining `--dry-run` with `--catalog-url` is rejected with exit code 2, so the preview mode never performs a network fetch. Local catalog validation, host allowlist, and schema checks still run in full, so the printed plan is identical to what would be written.
- Six tests in `tests/test_install_dry_run.py` cover: plan printed without files written, dry-run then a real install producing a consistent YAML, snapshot skipped during dry-run, invalid catalog JSON rejected, host outside the allowlist rejected, and a remote catalog rejected during dry-run.

## F5.19 Dry-run mode in omni-uninstall

- `omni-uninstall ... --dry-run` validates plugin names and the config file in full (unknown, duplicates, last plugin), then prints the names that would be removed with a `dry-run: nothing written` marker, without rewriting `mcp_servers.yaml`.
- `uninstall_plugins` accepts a keyword-only `dry_run: bool`; non-boolean values are rejected. When True, the function returns the names that would be removed after all validation, without writing.
- Six tests in `tests/test_uninstall_dry_run.py` cover: file unchanged after a CLI dry-run, name validation still active, the API returning names without writing, rejection of non-boolean `dry_run`, rejection of removing the last plugin, and a real uninstall still working.

## F5.20 Opt-in live catalog verification harness

- `tests/test_live_verification.py` adds a live verification harness that is skipped by default. To run it, set `OMNI_LIVE=1`, `OMNI_CATALOG_URL`, and `OMNI_ALLOWED_HOSTS`.
- Tests perform read-only GET requests through `RemotePluginCatalog`, so every F5.6a safeguard stays active: mandatory HTTPS, host allowlist, non-public DNS validation, redirect rejection, and schema validation.
- Without those environment variables the default suite stays deterministic and performs no network access. The first test proves catalog fetching through `RemotePluginCatalog` and validates that every entry uses HTTPS and has a name; the second proves rejection of a catalog URL whose host is outside the allowlist. Live configuration was unavailable in this session, so both tests were reported `SKIPPED`; live verification remains `not verified`.

## F5.21 omni-doctor against a remote catalog

- `omni-doctor` now accepts `--catalog-url` as an alternative source to `--snapshot`. The two options are mutually exclusive and exactly one is required; with neither, the CLI exits with code 2.
- `check_installed_entries` extracts the comparison logic from `check_installed` so doctor can use entries fetched from a remote catalog directly without writing a snapshot first. `check_installed` remains a snapshot-based wrapper and its behavior is unchanged.
- Remote fetching goes through `RemotePluginCatalog`, so every F5.6a safeguard stays active: mandatory HTTPS, host allowlist, DNS validation, redirect rejection, and schema validation. A non-HTTPS URL is rejected with exit code 2.
- Four new tests in `tests/test_install_doctor.py`: doctor healthy against a stubbed remote catalog, rejection of a non-HTTPS URL, rejection of a missing or duplicate source, and mismatch reporting (exit 1) when a plugin URL changed in the remote catalog.

## F4a Web UI backend foundation (M4)

- New stdlib-only module `omniresearch/web_server.py` provides an HTTP server bound by default to `127.0.0.1`. Endpoints: `GET /api/health`, `GET /api/runs` (demo data), `POST /api/chat` (JSON `{"message": ...}` with a deterministic offline reply), and `GET /api/chat/stream?message=...` (SSE with `start`, `message`, `done` events).
- The server performs no network egress and never calls an LLM. Chat replies are deterministic (`chat_reply`) so tests stay offline. The `omni-web` entry point adds `--host` (loopback 127.x.x.x only) and `--port`.
- The frontend `web/src/App.tsx` connects ChatPanel to `POST /api/chat` through the Vite proxy (`web/vite.config.ts`, `OMNI_WEB_PORT` default 8765). When the backend is unreachable, chat shows a fallback message. The run list and Figure/Graph panels still use demo data.
- Eight tests in `tests/test_web_server.py` start a real HTTP server on an ephemeral loopback port and cover health, runs, deterministic chat, rejection of invalid payloads (broken JSON, empty or non-string message, extra keys, empty body), well-formed SSE, and 404. End-to-end verification ran a real backend plus Vite dev: chat POST through the proxy was answered by the backend, SSE produced three events, and after the backend was stopped the proxy returned 500 so the frontend takes the fallback branch. The frontend build passed with TypeScript checking. No live LLM or live run yet.

## F4b Actual run summaries for the Web UI

- New read-only module `omniresearch/web_runs.py` reads runs from the CLI root (`--output`): per-run `run_manifest.json` for stage statuses and artifacts, `spec/research_spec.json` for topic/mode, and `literature/quality.json` (`aggregate`) for quality. Every file is capped at 1 MB and fails closed (skipped when invalid).
- `GET /api/runs` with `--runs-dir` now returns a rich summary per run: id, title (topic), mode, status (done when S15 is done, failed when any stage failed, otherwise running), quality, artifact count, and stage list. Without `--runs-dir`, `/api/runs` still uses demo data with a `source` field distinguishing the two.
- New detail endpoint `GET /api/runs/{id}` returns the full summary including the artifact list (path, kind, stage, size); unknown runs or invalid ids return 404. Scanning only accepts names matching the ArtifactStore alphabet and rejects path traversal.
- Frontend `App.tsx` fetches `/api/runs` on mount and uses actual data for the run table when available; on failure or empty data, the table keeps using demo data. Figure/Graph panels remain demo data.
- Six tests in `tests/test_web_runs.py` cover a full journal summary, status variants, fallback without spec, rejection of invalid/mismatched/traversal runs, sorting and compact shape, and a missing root. Additional tests in `tests/test_web_server.py` cover the detail endpoint and 404s. Real end-to-end verification in the consolidation session: a CLI journal demo (`--mode journal --run-id e2e-journal`) produced an actual run with 38 artifacts, a backend started with `--runs-dir` returned that run (title from spec, journal mode, done status, quality 0.77 from the aggregate), and the detail endpoint returned 38 real artifacts. Figure/Graph panels and live LLM remain unconnected.

## F4c Actual run figures in Figure Studio

- `web_runs.py` adds `read_run_file`: only `figures/figure.svg`, `figures/figure.png`, and `figures/figure.json` are served, capped at 1 MB, with paths resolved inside the run directory (traversal attempts and other names fail closed).
- New endpoint `GET /api/runs/{id}/figure/{svg|png|json}` returns the file with the correct content type; unknown runs, formats outside the allowlist, or missing files return 404.
- Frontend `FigurePanel` fetches `figure/json` (caption) and `figure/svg` from the first done run and renders the actual SVG in a frame; without a completed run or when fetching fails, the panel keeps the demo SVG.
- One endpoint test in `tests/test_web_server.py` covers svg/png/json, 404 for unknown formats, runs without figures, and extra path segments. Real end-to-end verification: the demo-journal figure JSON returned its caption and metadata, and the 28,063-byte SVG was served as `image/svg+xml`.

## F4d Run detail panel from actual data

- `web_runs.py` adds `run_detail`: extends the summary with gate results from `audit/gates.json`, quality details (aggregate, passed, threshold, issues) from `literature/quality.json`, and a cost snapshot from `audit/cost_log.json`. Audit files are read read-only and fail closed; missing files become null fields.
- New endpoint `GET /api/runs/{id}/detail` returns the detail payload; unknown runs or other path shapes return 404. The summary route `GET /api/runs/{id}` is unchanged.
- Frontend `RunDetailPanel` fetches the detail endpoint for the completed run (or the first run) and shows mode, status, the gate list with pass/fail statuses, the passed-gate count, and quality against its threshold. Without a backend, the panel keeps the demo placeholder.
- The detail endpoint test is extended in `tests/test_web_server.py`: gates read from gates.json, failures passed through, and unknown runs return 404. Real end-to-end verification: the demo-journal detail showed 6 of 6 gates passed, quality aggregate 0.767 (threshold 0.6), and a cost snapshot with actual cost entries.

## F4e Actual run research graph

- `web_runs.py` adds `run_graph`: builds a read-only graph payload from run artifacts. Nodes come from the spec topic plus each section in `spec/research_spec.json`, and from each titled source in `literature/sources.json`. Edges follow `depends_on` between sections and connect every source to the topic node.
- The `MAX_GRAPH_NODES` limit (64) caps the node count; the `truncated` field is true when the limit is reached. Non-dict sources or sources without a title are skipped; missing files yield a minimal graph containing only the topic node.
- The `GET /api/runs/{id}/graph` endpoint returns the graph payload; unknown runs or other path shapes return 404. Summary and detail routes are unchanged.
- The frontend `GraphPanel` fetches the graph endpoint for the completed run (or the first run) and renders a deterministic SVG with the actual nodes and edges, including a summary of section, source, and edge counts. Without a backend, the panel falls back to the demo graph.
- New tests in `tests/test_web_server.py`: a full graph with 2 sections and 2 sources (depends_on edges and source-to-topic edges), a minimal run without a spec yielding only the topic node, and 404 for unknown runs.

## F4i Gate nodes in the research graph

- `run_graph` now reads `audit/gates.json` and adds one `gate:<name>` node for every gate with a boolean `passed` result. Gate nodes connect from the topic (`topic` to `gate:<name>`), and a failed gate with a non-empty `failures` list adds a reverse edge `gate:<name>` to topic with `kind: "failure"`.
- Gate entries without a boolean `passed` or non-dict entries are skipped. Counts now include `gates` and `gates_passed`. The `MAX_GRAPH_NODES` limit and `truncated` flag still apply.
- The frontend `GraphPanel` renders gate nodes with status colors: green for passed, red for failed, and the summary now includes `x/y gates passed`.
- The graph test is extended: a gates.json with a passed gate, a failed gate, and an invalid entry (non-boolean) proves only the first two become nodes, there is exactly one failure edge, and the counts match. Full suite 346 tests pass (2 skipped).

## F4h omni-web argument validation tests

- Four new tests in `tests/test_web_server.py` cover the rejection paths of `omniresearch.web_server.main` before the server starts: a non-loopback host (`0.0.0.0`) is rejected, out-of-range ports (0 and 70000) are rejected, a missing `--runs-dir` is rejected, and a non-integer port is rejected by argparse.
- All rejections exit through `SystemExit` with code 2, matching the `parser.error` convention of the other CLI entry points. The `main` behavior itself is unchanged; this increment closes an argument-validation coverage gap that was previously untested.
- The full suite rises from 342 to 346 passing tests (2 skipped), with no web backend behavior change.

## F4g Run selector in Figure and Graph panels

- `FigurePanel` and `GraphPanel` now track a selected run (`selectedId`) and compute the list of completed runs explicitly. When more than one run is completed, the panel shows a run selector dropdown; the default remains the first completed run.
- Changing the selection refetches the figure, table, and graph through the effect keyed on the selected run id. Without completed runs, the panels still show demo content.
- No backend changes: the figure, table, graph, summary, and detail endpoints are unchanged. The change is limited to `web/src/App.tsx`.
- The frontend build is verified with a clean TypeScript check; the backend suite is unaffected and still passes 23 focused tests.

## F4f Actual run tables in Figure Studio

- `web_runs.py` adds `TABLE_FILES` (`figures/table.csv`, `figures/table.json`, `figures/table.md`) to the `read_run_file` allowlist with content types `text/csv`, `application/json`, and `text/markdown`. The keys `table-csv`, `table-json`, and `table-md` are used so figure keys are not shadowed; the 1 MB limit and fail-closed path resolution still apply.
- The `GET /api/runs/{id}/figure/table-csv`, `table-json`, and `table-md` endpoints serve table artifacts from a run; unknown keys still return 404.
- The frontend `FigurePanel` fetches the table CSV and renders it as an HTML table below the run figure, with headers and cells from the actual artifact. Without a table, the panel only shows the figure.
- The `test_run_figure_endpoint` test is extended: table-json returns the caption, table-csv returns CSV with the correct content type, table-md returns Markdown, and unknown keys still return 404.

## Paper mode F2

- Paper mode requires S7 and S8. `result_fitness` rejects paper runs without data, sources, a figure, or a table.
- Paper S8 writes `data/values.json`, SVG/PDF/PNG figures, `figures/reproduce_figure.py`, `figures/figure.json`, and Markdown, booktabs, CSV, and JSON tables. Report mode can use a stdlib SVG fallback when the `figures` extra is unavailable.
- The figure reproduction script is standalone, embeds the values passed to `make_figure`, and does not depend on the run layout or an `omniresearch` import.
- `templates.py` renders the manuscript as a generic conference LaTeX document with a figure, booktabs table, and bibliography. Markdown table lines in sections are preserved as text. `manuscript/references.bib` contains canonical references and verification status.
- Paper PDFs are compiled through `compile_tex_document` with confined figure and bibliography assets. Validation fails closed for whitespace or comment variants that could bypass the allowlist. Demos and tests inject `pdf_compiler`.
- The review loop writes `review/reviews.json`. After gates pass, review notes are removed from sections and the manuscript, and TeX is regenerated after paraphrase. Failed runs still retain review items.
- Demo and live CLI runs use the same `--data` option and accept only finite numbers. Paper mode requires `figures` dependencies for PDF/PNG figures and a TeX engine for the paper PDF.

## Journal mode F3

- Journal normalizes screening decisions and records `not_selected_quota` for relevant candidates not selected because of the quota. An exclusion without a reason fails the PRISMA gate.
- S4 writes `literature/prisma_flow.json` with identification, deduplication, screening, exclusions, and inclusion. The flow has status `metadata_only`; fulltext retrieval and eligibility assessment are marked `not_performed`, not claimed complete. Setting `deduplication_complete=false` marks a partial list with `duplicates_removed=null` and status `not_assessed`.
- The PRISMA checklist is written in JSON and Markdown with evidence for each item. Overall status remains `partial` because fulltext appraisal has not been performed.
- S11 writes `literature/quality.json` and adds `prisma` and `quality` gates. Quality scoring uses actual citation verification, relevance, metadata completeness, and provenance with 40/30/20/10 percent weights. The default threshold is 0.6 and can be changed with `--quality-threshold`.
- Journal TeX uses the `elsarticle` document class and `elsarticle-num` bibliography style. BibTeX keys are connected with `\cite` so References are rendered. Journal PDFs are compiled through `compile_tex_document`; CI tests still use an injected compiler.
- Journal DOCX files have headings, Times New Roman styles, and PRISMA and quality audit sections. Journal PPTX files are generated from actual artifacts with `python-pptx` to produce complete OOXML packages. This DOCX does not claim an official Elsevier CSL.
- ArtifactStore upserts each path so rewrites update SHA-256 and the stage without duplicate entries.
- Quality scoring is metadata-based and does not replace fulltext methodological appraisal.

## Exports

Markdown and TeX are generated without additional dependencies. DOCX and PPTX for report and paper modes use minimal implementations in `export.py`; journal mode uses the audit structure described in F3. PDF uses ReportLab for report mode or the TeX compiler for paper and journal modes. Minimal exports do not yet guarantee full academic layout for every document.

## Testing

The official commands for this session are:

```bash
python -m compileall -q src
python -m pytest tests -vv
```

Tests cover specification validation, aliases, manifests, path traversal, budget limits, tools, pipeline behavior, gate failure, PRISMA, exports, live runner screening, and parallel load runs. Actual results are recorded in `docs/markdown/verification/` after being rerun.

## Identifier migration

When connecting live adapters, use canonical identifiers from that module instead of random tool names from older documents. Every adapter must have a documented input and output contract, authentication, rate limit, license, and failure behavior. Do not treat a stub retrieval as evidence of live access.

## LLM Writer with citation guard

- The `llm_writer.py` module adds an LLM-based section writer for the S3 build context stage. `LlmSectionWriter` sends the topic, section, and a list of verified sources to an OpenAI-compatible chat completions endpoint (Mistral by default) and receives a Markdown draft per section.
- The prompt context contains only sources that passed verification: dedup key, title, identifier, authors, year, and a truncated abstract. Unverified sources never enter the prompt.
- The citation guard validates every bracket and author-year citation in the LLM output. A citation that does not originate from an approved key or author-year pair rejects the draft with `LlmWriterError`, so fabricated citations never reach the S11 gate.
- `GroundedSectionWriter` tries the LLM writer and falls back to `DeterministicSectionWriter`, which mirrors the legacy templates, when credentials are missing or the request fails. Per-section status (`llm`, `deterministic`, `fallback: <error>`) is recorded in the `writer_status` context for audit.
- Configuration uses environment variables: `MISTRAL_API_KEY`, `OMNIRESEARCH_WRITER_MODEL` (default `mistral-small-latest`), and `OMNIRESEARCH_WRITER_ENDPOINT`. Credential values are never written to artifacts or logs.
- Live LLM is not verified in this implementation session because no active LLM credential exists in the environment; the live path is recorded as `not verified`. The deterministic fallback and citation guard are fully verified by `tests/test_llm_writer.py` (8 cases).
