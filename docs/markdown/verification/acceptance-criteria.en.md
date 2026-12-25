# Acceptance criteria and verification results

Verification date: 2026-12-24 UTC. This document separates results actually executed from work that remains incomplete.

## Summary

The current implementation is an MVP with live metadata adapters for Crossref, OpenAlex, and arXiv. Local results support claims about report, paper, and journal pipelines, artifacts, budgets, integrity gates including metadata PRISMA and journal quality, Markdown, TeX, PDF, DOCX, and PPTX exports, DOI and arXiv verification, and live end-to-end runs. They do not support claims of complete production integration, a Web UI, live fulltext from every publisher, an official Elsevier CSL, or other venue templates.

## Local execution results

| Check | Command or evidence | Result |
|---|---|---|
| Compile source | `python -m compileall -q src` | Passed |
| Install package | `python -m pip install -e '.[dev]'` | Passed; pip displayed legacy environment warnings and a pip version notice |
| Unit and integration tests | `python -m pytest tests -vv` | 22 passed in 2.43s |
| Report smoke test | CLI `--mode report` | Status `done` |
| Paper smoke test | CLI `--mode paper --formats md,tex,pdf,docx,pptx` | Status `done`; all five export files were created |
| CI workflow | Parsed `.github/workflows/ci.yml` with PyYAML and checked GitHub Actions | Valid YAML locally; run `51525334258` on the first commit returned `success` |

The explicit test command used here is `python -m pytest tests -vv`. Local test results and remote CI results are recorded separately.

## M1 verification update

Verification date: 2026-12-24 UTC. The following table records checks rerun in this session and is separate from the previous MVP checkpoint.

| Check | Command or evidence | Result |
|---|---|---|
| Compile source | `python -m compileall -q src` | Passed |
| Full test suite | `python -m pytest tests -vv` | 48 passed in 3.69s |
| Live DOI lookup | `verify_citation` for `10.18653/v1/2020.emnlp-main.500` | `verified` through Crossref with HTTP 200 |
| Live arXiv lookup | `verify_citation` for `1706.03762v7` | `verified` through arXiv with HTTP 200; identifier normalized to `1706.03762` |
| Live BERT E2E | CLI `--live --topic BERT --max-sources 1 --candidate-limit 10 --formats md,pdf` | Status `done`; selected `BERT-ATTACK: Adversarial Attack Against BERT Using BERT`; verified through a Crossref lookup with HTTP 200; all gates passed; `paper.md` and `paper.pdf` were created |
| Artifact screening | `literature/screening.json` from run `live-bert-verified` | The Table 3 component and reference entries were marked irrelevant; BERT-ATTACK was recorded as `included: true` |

The reproduction before the fix selected `Table 3: Hyperparameters for BERT, CNN, and OnSIDe-BERT-CNN.` with component DOI `10.7717/peerj-cs.3239/table-3`. After ranking and screening, the selected source was a relevant BERT article.

An independent review also verified that search provenance no longer automatically becomes `verified`. Negative tests prove that a source without lookup still fails at S11 and is not exported.

## F1 verification update

Verification date: 2026-12-24 UTC. The following results cover MCP search, fetch, compile, and the F1 report pipeline.

| Check | Command or evidence | Result |
|---|---|---|
| Full test suite | `python -m pytest tests -vv` | 80 passed in 4.07s |
| Live Exa search | MCP `tools/call` `search_web` | Passed; found `BERT-ATTACK: Adversarial Attack Against BERT Using BERT` |
| Live fulltext fetch | MCP `tools/call` `fetch_fulltext` on the ACL page | Passed; 14,240 characters of text were extracted |
| Live TeX compile | MCP `tools/call` `compile_tex` with Tectonic 0.17.0 | Status `success`; a PDF with `%PDF` header was created |
| MCP security boundaries | Regression tests and MCP `fetch_fulltext "../secret.txt"` | Path traversal, SSRF targets, and client numeric arguments were rejected; compile output was confined to the allowed root |
| Live literature search | `search_literature` for the BERT topic | Status `partial`; two sources succeeded and OpenAlex HTTP 429 was recorded |
| Live F1 report | Run `f1-live-report-ranked` | Status `done`; selected `Revisiting Few-sample BERT Fine-tuning`, arXiv `2006.05987`, verified through arXiv; all gates passed; Markdown and PDF were created |

Tectonic 0.17.0 was downloaded to a temporary directory only for verification. The TeX engine is not a Python dependency and must be installed in the production environment. The final run `f1-final-report` also returned `done` with BERT-ATTACK verified through Crossref HTTP 200.

## F2/M2 verification update

Verification date: 2026-12-24 UTC. The following results cover paper mode, data-backed artifacts, integrity gates, the review loop, and PDF compilation with an external TeX engine.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F2 tests | `python -m pytest tests/test_pipeline.py tests/test_compiler.py tests/test_tools.py tests/test_e2e.py -vv` | 41 passed in 14.98s |
| Full test suite | `python -m pytest tests -vv` | 98 passed in 19.79s |
| Live paper | CLI `--live --mode paper --run-id f2-live-paper-final --data 1,2,3,4 --formats md,tex,pdf` | Status `done`; all gates passed; `paper.md`, `paper.tex`, and `paper.pdf` with `%PDF` header were created |
| Data artifacts | `data/values.json`, SVG/PDF/PNG figures, `reproduce_figure.py`, Markdown/booktabs/CSV tables | Created from numeric input and reproducible |
| Bibliography | `references.bib` and run manifest | Canonical references and verification status were recorded |
| Review loop | `review/reviews.json` plus unresolved/resolved tests | Major comments return to the related section; notes are removed after gates pass; failed runs still record review items |
| Reviewer regressions | TeX asset bypass, CLI data, demo PDF, figure reproduction, SVG fallback, and non-finite value tests | 41 focused tests passed; asset bypass variants were rejected |

The template is a generic conference LaTeX template with a TeX denylist, not an official NeurIPS, ICML, ICLR, or IEEE template. CI tests use an injected `pdf_compiler` and do not require an external TeX engine. Live verification used Tectonic 0.17.0 in a temporary directory.

## F3/M3 verification update

Verification date: 2026-12-24 UTC. The following results cover journal mode, PRISMA metadata screening, quality scoring, elsarticle PDF, DOCX, and PPTX.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F3 tests | `python -m pytest tests/test_journal.py -vv` | 7 passed in 6.56s |
| Full test suite | `python -m pytest tests -vv` | 107 passed in 35.63s |
| Journal live | CLI `--live --mode journal --run-id f3-live-journal-release --max-sources 1 --candidate-limit 10 --quality-threshold 0.6` | Status `done`; all six gates passed; an elsarticle PDF with `%PDF` header was created |
| PRISMA artifact | `literature/prisma_flow.json` and `literature/prisma_checklist.json` | 20 identified, 20 screened, 1 included; status `metadata_only`; fulltext `not_performed`; quota exclusions have reasons |
| Quality artifact | `literature/quality.json` | Aggregate 0.967 with threshold 0.6; all sources verified; quality gate passed |
| DOCX and PPTX | ZIP/XML validation and `python-pptx` round-trip on the live run | DOCX contains styles and review audits; PPTX opens with four slides and complete relationships and masters |
| Citations and integrity | TeX, PDF, and release-run manifest | `\cite` and References `[1]` were rendered; 34 unique manifest entries had matching SHA-256 hashes; PDF text extraction had 0 U+FFFD |
| Negative gates | Low-quality and missing-exclusion-reason tests | Both runs failed at S11 with the corresponding gate |
| F2 regression | Run `f2-live-paper-verified` | Status `done`; References `[1]` were rendered; 32 unique manifest entries had matching hashes |

Live verification used Tectonic 0.17.0 and the `elsarticle` document class. CI tests do not require an external TeX engine. The implemented PRISMA workflow is metadata screening, not a claim of full PRISMA 2020 compliance. Quality scoring is metadata-based. Journal DOCX has an academic structure but does not use an official Elsevier CSL because Pandoc and CSL were unavailable in the verification environment.

Human visual preview of the journal PDF, DOCX, and PPTX has not been performed. Validation covered PDF headers, text extraction, ZIP structure, XML parsing, a `python-pptx` round-trip, and manifest SHA-256 verification.

## F5.1 verification update

Verification date: 2026-12-24 UTC. The following results cover the F5.1 budget and cost ledger.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.1 tests | `python -m pytest tests/test_store_budget.py tests/test_pipeline.py tests/test_spec.py -vv` | 35 passed in 21.77s |
| Full test suite | `python -m pytest tests -vv` | 123 passed in 54.10s with 1 warning |
| Reviewer regressions | Exact USD boundaries with `Decimal`, read-only properties, opening balance, non-finite spec values, and cost log I/O failures | Regression tests were added for every medium and low review finding |
| Cost ledger | `audit/cost_log.json` on a successful run | Per-stage entries with sequence, UTC timestamp, operation, cost_basis, cost, tokens, and totals |
| Failed run | Run with `tokens_max=5` | Failed at S0 and `audit/cost_log.json` was still written with `entry_count=0` |
| F5.1 CLI smoke | CLI `--mode report --run-id f5-ledger-smoke --formats md` | Status `done`; 16 entries matched 16 `done` stages; spending was 0.016 USD and 160 tokens; cost log manifest hash matched |
| Negative validation | Tests for NaN, infinity, boolean tokens, float tokens, and invalid initial state | Rejected without changing spending or the ledger |

Pipeline costs still use `demo_fixed_charge`, not actual LLM costs. The matplotlib glyph `U+FFFE` warning in `test_load` already appeared on the baseline before the F5.1 changes; warning counts can vary during parallel tests.

## F5.2 verification update

Verification date: 2026-12-24 UTC. The following results cover the local MCP plugin marketplace registry.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.2 tests | `python -m pytest tests/test_plugins.py tests/test_mcp.py -vv` | 25 passed in 2.49s |
| Full test suite | `python -m pytest tests -vv` | 141 passed in 34.77s with 1 warning |
| F5.2 reviewer regressions | Unknown notifications, plugin requests, LF-only framing, result shape validation, graceful exit, explicit config, and sanitized core errors | Regression tests were added for the relevant low and informational findings |
| Plugin stdio smoke | `python -m omniresearch.mcp_server` with `OMNIRESEARCH_MCP_CONFIG` and a fake plugin | 4 responses; core and `fake__echo` tools appeared; `fake__hidden` was blocked by the allowlist; status `ready`; echo `smoke` succeeded; output was ASCII |
| Plugin security | Environment, discovery failure, invalid config, and timeout tests | Parent secrets were not inherited; one failed plugin did not hide core tools; invalid config and timeout produced structured errors |

This implementation is a local registry over stdio. A remote marketplace catalog, automatic plugin installation, and HTTP transport have not been implemented. The matplotlib glyph `U+FFFE` warning remains from the baseline.

## F5.3 verification update

Verification date: 2026-12-24 UTC. The following results cover multilingual paraphrase providers and S13 integration.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.3 tests | `python -m pytest tests/test_paraphrase.py tests/test_pipeline.py tests/test_store_budget.py tests/test_spec.py -vv` | 59 passed in 12.88s |
| Full test suite | `python -m pytest tests -vv` | 165 passed in 29.41s with 1 warning |
| F5.3 reviewer regressions | Code block whitespace, blank lines, indented fences, prose versus code em dash, numeric signs, provider-error cost, fail-fast config, added tokens, structure, locale, and cross-language | Regression tests were added for the previous findings |
| Deterministic CLI smoke | CLI `--source-language en --language id --paraphrase-provider deterministic` | Status `done`; provenance recorded `normalized_only`, source `en`, target `id`, and S13 used `demo_fixed_charge` |
| Negative config | CLI `--paraphrase-provider mistral` without `MISTRAL_API_KEY` | Exit 2 during initial config validation with `MISTRAL_API_KEY is not configured`; no run or live call was made |
| Offline Mistral adapter | Fake HTTP client with structured JSON and test pricing | Provider, model, detected language, usage, cost, total tokens, and provenance were recorded; errors after a response also carried cost into the ledger |

Live Mistral verification was not performed because credentials and official pricing are unavailable. The default provider remains deterministic normalization and is not claimed to be an LLM paraphrase.

## F5.4 verification update

Verification date: 2026-12-24 UTC. The following results cover the MCP plugin registry for multithreaded hosts.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.4 tests | `python -m pytest tests/test_plugins.py tests/test_mcp.py -vv` | 30 passed in 4.01s |
| Full test suite | `python -m pytest tests -vv` | 170 passed in 30.71s |
| Concurrent discovery | Six threads called `list_tools` together with a subprocess fixture | One plugin initialization; all results were identical |
| Serialized calls | Six `echo` calls with delays to reproduce the race before the fix | Six results matched their own requests; requests on the same connection were serialized |
| Concurrent shutdown | `close()` was called during one active call | Waited for the call to finish before closing the subprocess |
| Terminal close | `close()` was called twice and registry operations were retried | The second close was idempotent; operations after close were rejected with `plugin registry is closed` |
| Failed close | `connection.close()` cleaned up the subprocess and then raised an error | State remained terminal; operations were rejected and the next close reported `plugin registry close failed` |

One hung plugin can block calls to that plugin until timeout. Discovery and shutdown can also block registry operations for that bound. The registry remains local over stdio. A remote marketplace catalog, automatic installation, HTTP transport, and non-Python interoperability have not been implemented or verified.

## F5.5 verification update

Verification date: 2026-12-24 UTC. The following results cover tilde code fence support in the paraphrase normalizer and validator.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.5 tests | `python -m pytest tests/test_paraphrase.py -vv` | 25 passed in 3.82s |
| Full test suite | `python -m pytest tests -vv` | 174 passed in 31.66s |
| Compile source and tests | `python -m compileall -q src tests` | Successful |
| Document audit | Scan of text files using this session's criteria | 0 U+2014, 0 U+FFFD, and 0 control characters |
| Indented tilde fence | Tests for preserving whitespace, blank lines, and em dashes inside code | Code content remained intact and validation passed |
| Malformed fence | Test with a closing marker shorter than the opener | Treated as code content and em dash inside it was preserved |
| Fence type change | Test changing backtick fences to tilde fences | Rejected with `code fences changed` |

The parser supports backtick and tilde fences with matching closing markers. Complete CommonMark compliance for every edge case is not claimed.

## F5.6a verification update

Verification date: 2026-12-24 UTC. The following results cover the remote plugin metadata catalog with injectable transport and resolver.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.6a tests | `python -m pytest tests/test_remote_plugins.py -vv` | 26 passed in 0.12s |
| Full test suite | `python -m pytest tests -vv` | 200 passed in 31.54s |
| Compile source and tests | `python -m compileall -q src tests` | Successful |
| Schema and metadata | Tests for valid entries, unknown fields, duplicates, tools, timeout, and enabled | Metadata validated; execution configuration rejected |
| URL security | Tests for HTTPS, allowlist, userinfo, query, fragment, port, literal IPs, private DNS, trailing dots, control characters, and redirects | Risky cases rejected before a request |
| Error sanitization | AdapterError test with credentials in the URL | Public error was only `remote catalog request failed` |

EXA research used the OWASP MCP Security Cheat Sheet and official Streamable HTTP documentation. F5.6a is metadata only. F5.6b adds an MCP HTTP client with offline tests; registry integration and live verification remain `not verified`.

## F5.6b verification update

Verification date: 2026-12-24 UTC. The following results cover the MCP HTTP client for JSON and SSE using offline transport.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.6b tests | `python -m pytest tests/test_remote_mcp.py tests/test_remote_plugins.py tests/test_adapters.py -vv` | 54 passed in 0.20s |
| Full test suite | `python -m pytest tests -vv` | 222 passed in 39.89s |
| Compile source and tests | `python -m compileall -q src tests` | Successful |
| JSON flow | Initialize, initialized notification, tools/list, and tools/call with a fake HTTP client | Requests and responses matched; protocol 2025-06-18 headers verified |
| SSE flow | Server notification followed by a final response with a matching ID | SSE parsed and tool list succeeded |
| Transport security | Redirect, private DNS, ID mismatch, JSON-RPC error, failed notification, and invalid tool result | Rejected with sanitized public errors |
| HttpClient.post | Fake opener returned status, body, and headers | Complete HTTP response returned without changing post_json |

The client is not connected to the registry and does not support GET, sessions, OAuth, or live verification. DNS pinning, egress proxies, and transport-level response size limits remain deployment boundaries.

## F5.6c verification update

Verification date: 2026-12-24 UTC. The following results cover integration of the MCP HTTP client with PluginRegistry for remote (HTTP) plugins alongside stdio plugins.

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.6c tests | `python -m pytest tests/test_plugins.py -vv` | 24 passed in 4.09s |
| Full test suite | `python -m pytest tests -vv` | 225 passed in 32.97s |
| Compile source and tests | `python -m compileall -q src tests` | Successful |
| Remote plugin configuration | RemotePluginConfig with name, url, tools, enabled, timeout_seconds, allowed_hosts | Configuration validated; stdio and remote types supported |
| Registry integration | PluginRegistry accepts a mix of PluginConfig and RemotePluginConfig | Remote and stdio plugins registered together; tool map unique |
| Remote plugin call | call_tool via injected RemoteMcpClient | Tool result validated fail-closed |
| Failure handling | Discovery failure recorded as error; server status shows error | Registry remains functional for other plugins |

Remote plugins do not yet support live verification, GET, sessions, or OAuth. DNS pinning, egress proxies, and transport-level response size limits remain deployment boundaries.

## F5.7 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.7 tests | `python -m pytest tests/test_remote_mcp.py tests/test_adapters.py -q` | 39 passed |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

`HttpClient` and `RemoteMcpClient` support `proxies` for egress proxy. Live verification through a proxy remains `not verified`. The full suite was run and passed (236 tests).

## F5.8 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.8 tests | `python -m pytest tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 90 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

Increment F5.8 adds offline plugin installation planning and fixes the `allowed_hosts` bug in remote config. The full suite passed (245 tests). Live catalog verification and installation to disk remain `not verified`.

## F5.9 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.9 tests | `python -m pytest tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 99 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.9 adds `write_install_yaml`: atomic write, fail-closed against symlinks and implicit overwrite, no plugin execution. The full suite passed (253 tests). Live catalog verification and plugin execution remain `not verified`.

## F5.10 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.10 tests | `python -m pytest tests/test_install_cli.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 108 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.10 adds a plugin installation CLI from a local catalog snapshot with fail-closed validation. The full suite passed (261 tests). Remote catalog fetching and live verification remain `not verified`.

## F5.11 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.11 tests | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 112 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.11 adds remote catalog fetch to the installation CLI through `RemotePluginCatalog` with test injection. The full suite passed (265 tests). A real-network live fetch and live verification remain `not verified`.

## F5.12 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.12 tests | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 120 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.12 adds `omni-doctor` for offline installation verification against a catalog snapshot. The full suite passed (273 tests). Live verification remains `not verified`.

## F5.12.1 verification update

| Check | Command or evidence | Result |
|---|---|---|
| stdio and field mismatch regression tests | `python -m pytest tests/test_install_doctor.py -q` | 14 passed |
| Full suite | `python -m pytest -q` | 290 collected, exit=0 |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.12.1 fixes a review finding: stdio entries are no longer ignored by `check_installed`. A stdio entry absent from the catalog is reported as `extra`, a plugin type change is reported as `mismatched`, and stdio `command` differences are detected. New tests cover stdio entries, type changes, and mismatches on tools, enabled, timeout_seconds, and allowed_hosts. The corrupt-file assertion is tightened to `PluginInstallError`, and redundant imports are cleaned up.

## F5.13 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.13 tests | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_install_uninstall.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 127 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.13 adds safe atomic plugin uninstall, completing the installation lifecycle (install, doctor, uninstall). The full suite passed (280 tests). Live verification remains `not verified`.

## F5.14 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.14 tests | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_install_uninstall.py tests/test_install_registry.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 137 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.14 adds a discovery-free registry summary through `omni-registry`. The full suite passed (290 tests). Live verification remains `not verified`.

## F5.15 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.15 tests | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_install_uninstall.py tests/test_install_registry.py tests/test_install_security.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 147 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.15 adds test-based security verification for every installation CLI. The full suite passed (300 tests). External penetration testing and live verification remain `not verified`.

## F5.16 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.16 tests | `python -m pytest tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_doctor.py tests/test_install_uninstall.py tests/test_install_registry.py tests/test_install_security.py tests/test_install_discovery.py tests/test_remote_plugins.py tests/test_plugins.py tests/test_remote_mcp.py -q` | 150 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.16 proves the offline end-to-end integration: the installed config drives PluginRegistry discovery. The full suite passed (303 tests). Live verification remains `not verified`.

## F5.17 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Entry point tests | `python -m pytest tests/test_entry_points.py -q` | 2 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on modified files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.17 declares five console scripts with consistency guard tests. The full suite passed (305 tests). Verifying a real package installation in another environment remains `not verified`.

## F5.18 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.18 tests | `python -m pytest tests/test_install_dry_run.py tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_security.py tests/test_install_discovery.py tests/test_entry_points.py -q` | 39 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F5.18 adds a strictly offline dry-run mode to `omni-install`: remote catalog fetch is rejected during dry-run. The full suite passed (311 tests). Live remote catalog fetch verification remains `not verified`.

## F5.19 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused F5.18 and F5.19 tests | `python -m pytest tests/test_install_dry_run.py tests/test_uninstall_dry_run.py tests/test_install_cli.py tests/test_install_cli_remote.py tests/test_install_security.py tests/test_install_discovery.py tests/test_entry_points.py -q` | 39 passed |
| Uninstall dry-run tests | `python -m pytest tests/test_uninstall_dry_run.py -q` | 6 passed |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F5.19 adds a dry-run mode to `omni-uninstall` with fail-closed rules intact, including rejecting removal of the last plugin. The full suite passed (317 tests). Live verification remains `not verified`.

## F5.20 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Optional live tests | `python -m pytest tests/test_live_verification.py -q -ra` | 2 skipped, exit=0 |
| Skip reason | `OMNI_LIVE`, `OMNI_CATALOG_URL`, and `OMNI_ALLOWED_HOSTS` unset in the environment | Live configuration unavailable |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F5.20 adds two optional live tests for the remote catalog, skipped by default until live configuration is set. The default suite stays deterministic and performs no network access (319 collected, 2 skipped). Live verification remains `not verified` because live credentials and endpoints are unavailable.

## F5.21 verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused tests | `python -m pytest tests/test_install_doctor.py tests/test_install_security.py -q` | 28 passed |
| Full suite | `python -m pytest tests/ -q` | 329 passed, 2 skipped (live) |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on changed files | 0 U+2014, 0 U+FFFD, 0 control characters |

F5.21 adds `--catalog-url` to `omni-doctor` as an alternative catalog source to `--snapshot`, fetched through `RemotePluginCatalog` with all F5.6a safeguards active. The comparison logic is extracted into `check_installed_entries`; `check_installed` remains compatible. Four new tests cover a stubbed remote fetch, non-HTTPS rejection, mutually exclusive source validation, and mismatch reporting. Live catalog verification remains `not verified` because no live endpoint is available.

## F4a verification update

| Check | Command or evidence | Result |
|---|---|---|
| Web backend tests | `python -m pytest tests/test_web_server.py tests/test_entry_points.py -q` | 10 passed, exit=0 |
| End-to-end proxy | Backend `127.0.0.1:8765` plus Vite dev `127.0.0.1:5173`; POST `/api/chat` through proxy | Deterministic backend reply received |
| End-to-end SSE | `GET /api/chat/stream?message=halo` through proxy | Three events: start, message, done |
| Fallback | Backend stopped, POST through proxy | HTTP 500; frontend takes the `catch` branch (fallback message) |
| Frontend build | `npm run build` in `web/` | Passed, TypeScript check clean (28.92 kB JS) |
| Full suite | `python -m pytest -q` | 331 collected, exit=0 |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F4a adds the offline Web UI backend foundation (health, demo runs, deterministic chat, SSE) plus frontend connection through the Vite proxy with fallback. The run list and Figure/Graph panels still use demo data. Live LLM and live run remain `not verified` (not implemented yet).

## F4b verification update

| Check | Command or evidence | Result |
|---|---|---|
| F4b and web backend tests | `python -m pytest tests/test_web_runs.py tests/test_web_server.py -q` | 18 passed, exit=0 |
| End-to-end actual run | CLI journal demo `--mode journal --run-id e2e-journal`, backend `create_server(runs_dir=...)`, `GET /api/runs` and `/api/runs/e2e-journal` | Actual run listed: title from spec, journal mode, done, quality 0.77 from the aggregate, 38 artifacts |
| Detail endpoint | `GET /api/runs/e2e-journal` | 200 with 38 real artifacts (path, kind, produced_by_stage, size) |
| Full suite | `python -m pytest tests/ -q` | 339 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F4b connects the Web UI run table to actual runs through manifests and specs, with a detail endpoint. Figure/Graph panels remain demo data and live LLM remains `not verified` (not implemented yet).

## F4c verification update

| Check | Command or evidence | Result |
|---|---|---|
| Figure endpoint tests | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 21 passed, exit=0 |
| End-to-end real figure | Backend `--runs-dir`, `GET /api/runs/demo-journal/figure/json` and `/figure/svg` | Correct JSON caption; 28,063-byte SVG, `image/svg+xml` |
| Frontend build | `npm run build` in `web/` | Passed, TypeScript check clean (30.40 kB JS) |
| Full suite | `python -m pytest -q` | 342 collected, exit=0 |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F4c connects Figure Studio to completed-run figure artifacts (svg, png, json) through a fail-closed allowlisted endpoint. The graph editor remains demo data and live LLM remains `not verified` (not implemented yet).

## F4d verification update

| Check | Command or evidence | Result |
|---|---|---|
| Full web tests | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 21 passed, exit=0 |
| End-to-end real detail | Backend `--runs-dir`, `GET /api/runs/demo-journal/detail` | 6 of 6 gates passed; quality aggregate 0.767 (threshold 0.6); cost snapshot with actual entries |
| Summary route intact | `GET /api/runs/demo-journal` | 200, unchanged |
| Detail 404 | `GET /api/runs/nope/detail` | 404 |
| Frontend build | `npm run build` in `web/` | Passed, TypeScript check clean (31.64 kB JS) |
| Full suite | `python -m pytest -q` | 342 collected, exit=0 |
| Compile | `python -m compileall -q src tests` | Success |
| Character audit | Byte scan on src, tests, docs, web | 0 U+2014, 0 U+FFFD |

F4d connects the run detail panel to actual gates, quality, and cost from run audit files. The graph editor remains demo data and live LLM remains `not verified` (not implemented yet).

## F4e verification update

| Check | Command or evidence | Result |
|---|---|---|
| Full web tests | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 23 passed, exit=0 |
| Graph endpoint tests | `test_run_graph_endpoint`, `test_run_graph_endpoint_minimal_run` | Full graph with 2 sections and 2 sources and correct edges; minimal run yields only the topic node; 404 for unknown runs |
| Real end-to-end graph | Backend `--runs-dir`, `GET /api/runs/demo-journal/graph` | Title "Review sistematis BERT"; counts topics=1, sections=2, sources=1, edges=2; truncated false; edges section:intro to section:method and source:0 to topic |
| Summary route intact | `GET /api/runs/demo-journal` | 200, unchanged |
| Graph 404 | `GET /api/runs/nope/graph` | 404 |
| Frontend build | `npm run build` in `web/` | Passed, clean TypeScript check (33.36 kB JS) |
| Full suite | `python -m pytest` | 342 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Passed |
| Character audit | Byte scan of src, tests, docs, web | 0 U+2014, 0 U+FFFD |

## F4i verification update

| Check | Command or evidence | Result |
|---|---|---|
| Graph test with gates | `test_run_graph_endpoint` | gate:citation (passed) and gate:quality (failed) nodes present; non-boolean entry skipped; exactly one failure edge; counts gates=2, gates_passed=1, edges=6 |
| Web-focused suite | `pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 27 passed, exit=0 |
| Real end-to-end graph | Backend `--runs-dir`, `GET /api/runs/demo-journal/graph` | counts gates=6, gates_passed=6, edges=8; 6 gate nodes with passed=true; no failure edges; truncated false |
| Frontend build | `npm run build` in `web/` | Passed, clean TypeScript check (34.50 kB JS) |
| Full suite | `python -m pytest` | 346 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Passed |
| Character audit | U+2014 and U+FFFD scan of changed files | 0 and 0 |

## F4h verification update

| Check | Command or evidence | Result |
|---|---|---|
| Focused tests | `pytest tests/test_web_server.py -k web_main` | 4 passed |
| Web-focused suite | `pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 27 passed, exit=0 |
| Full suite | `python -m pytest` | 346 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Passed |
| Character audit | U+2014 and U+FFFD scan of `tests/test_web_server.py` | 0 and 0 |

## F4g verification update

| Check | Command or evidence | Result |
|---|---|---|
| Frontend build | `npm run build` in `web/` | Passed, clean TypeScript check (34.37 kB JS) |
| Backend suite | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 23 passed, exit=0 |
| Compile | `python -m compileall -q src tests` | Passed |
| Character audit | U+2014 and U+FFFD scan of `web/src/App.tsx` | 0 and 0 |
| Diff scope | `git status --porcelain` | Only `web/src/App.tsx` changed |

## F4f verification update

| Check | Command or evidence | Result |
|---|---|---|
| Full web tests | `python -m pytest tests/test_web_server.py tests/test_web_runs.py tests/test_entry_points.py -q` | 23 passed, exit=0 |
| Table endpoint tests | table-json, table-csv, table-md in `test_run_figure_endpoint` | Caption passed through, correct CSV/Markdown content types, unknown key 404 |
| Real end-to-end tables | Backend `--runs-dir`, `GET /api/runs/demo-journal/figure/table-csv` | CSV content `index,value` rows 1..3; table-json 200 application/json; table-md Markdown; figure json caption still correct |
| Frontend build | `npm run build` in `web/` | Passed, clean TypeScript check (33.90 kB JS) |
| Full suite | `python -m pytest` | 342 passed, 2 skipped, exit=0 |
| Compile | `python -m compileall -q src tests` | Passed |
| Character audit | Byte scan of src, tests, docs, web | 0 U+2014, 0 U+FFFD |

## Document and PDF audit

The previous checkpoint scanned 47 text files and six PDFs. In this session, the repeated audit scanned 69 text files and six PDFs, including PDF metadata. The document structure uses `docs/markdown/` and `docs/pdf/`, with mapping in `docs/markdown/FILE-MAP.en.md`. At the previous checkpoint, both combined plans had 17 numbered sections, 18 FR identifiers, and 16 stages from S0 through S15.

| PDF | Pages | U+2014 | U+FFFD | Control characters | Text blocks outside page |
|---|---:|---:|---:|---:|---:|
| `docs/pdf/plans/full-plan-omniresearch-all-in-one-autonomous-research-agent.pdf` | 12 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/PLAN-gabungan-v0-v1.en.pdf` | 13 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/v0-blueprint-all-in-one-autonomous-research-agent-deep-research-paper-jurnal.en.pdf` | 3 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/v0-blueprint-all-in-one-autonomous-research-agent-deep-research-paper-jurnal.pdf` | 6 | 0 | 0 | 0 | 0 |
| `docs/pdf/references/natural-writing-references.en.pdf` | 1 | 0 | 0 | 0 | 0 |
| `docs/pdf/plans/PLAN.en.pdf` | 3 | 0 | 0 | 0 | 0 |

Total: 38 pages. This session's audit again found 0 U+2014, 0 U+FFFD, and 0 control characters in the text and metadata of all six PDFs. Contact sheets for all pages were visually inspected at the previous checkpoint. No clear clipping or garbled characters were seen. Some pages have large whitespace and small diagrams; this is recorded as a readability note for a later layout improvement, not as an extraction failure. Visual inspection and text-block-outside-page checks were not rerun in this session. A spelling error in Markdown and PDF was corrected to `parafrase` at the previous checkpoint; affected PDF pages were re-rendered and inspected. Character comparison against the backup confirmed that no other characters were lost.

This session's audit found 0 occurrences of U+2014, 0 U+FFFD, and 0 control characters in 69 text files and six PDFs. At the previous checkpoint, the bilingual structural check found the same number of sections, FR identifiers, and stages in Indonesian and English. Paraphrase was reviewed manually and structurally; this audit is not a formal plagiarism test or AI detector.

## Unmet criteria

- Live adapters for all APIs and licensed fulltext have not been implemented.
- Authentication for IEEE, Notion, CORE, Semantic Scholar, BASE, and Unpaywall has not been tested with user credentials.
- The Web UI is still a static prototype. Live Mistral paraphrase verification, the production resume checkpoint, registry integration for a remote marketplace catalog and MCP HTTP client, automatic plugin installation, and TeX compilation with venue templates other than elsarticle have not been implemented or tested.
- Complete CommonMark compliance for every code fence edge case is not claimed; F5.5 coverage is limited to backtick and tilde fences with matching closing markers.
- IPv6 literals in the remote catalog are not supported in F5.6a.
- Plugin interoperability has only been verified with the Python fixture; registry integration for the remote catalog and MCP HTTP client, plus non-Python interoperability, have not been implemented or verified.
- TeX compilation uses a denylist and is not a full OS sandbox; do not compile untrusted TeX without additional isolation.
- Thresholds for similarity, latency, and throughput have not been defined; the default journal quality threshold of 0.6 has been tested.
- Human visual preview of the journal PDF, DOCX, and PPTX has not been performed.
- Journal DOCX does not use an official Elsevier CSL.
- Relevance ranking is still deterministic and based on titles plus abstracts or summaries, without a semantic similarity model or citation graph.

Source access details are in `docs/markdown/verification/source-access.md` and its English version.
