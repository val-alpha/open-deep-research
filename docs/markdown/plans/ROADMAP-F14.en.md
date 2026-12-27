# ROADMAP F14: Deep Research Hardening

This document specifies phase **F14** to improve evidence coverage, multi-hop retrieval quality, and reporting format for **Deep Research** (`mode="report"`) in `val-alpha/open-deep-research`.

## Status Summary

- [x] **F14.1** Adaptive Query Planning (multi-hop sub-questions and search query variations with deterministic fallback).
- [ ] **F14.2** Hybrid Academic + Web Retrieval & Page Extraction (integrate web results, evidence excerpts, and timestamps into the iterative loop).
- [ ] **F14.3** Evidence Matrix & Contradiction Detection (map claims to supporting/conflicting sources and highlight knowledge gaps).
- [ ] **F14.4** Dedicated Deep Research Report Renderer (Executive Summary, Key Findings, Evidence Matrix, Open Gaps, Search Log, References in Markdown & PDF).
- [ ] **F14.5** Live End-to-End Verification & Regression Tests (CLI/MCP/Web verification for `mode="report"`).

## Phase Details

### F14.1 Adaptive Query Planning
- Add `plan_research_queries()` in `src/omniresearch/iterative.py` with optional `llm_planner` support and deterministic fallback using key topic terms and analytical facets (methods/definitions, empirical benchmarks, limitations/challenges).
- Extend `build_research_scope()` to include `query_plan` while preserving backwards compatibility for existing fields.
- Record `planner_mode` in each iteration audit entry.

### F14.2 Hybrid Academic + Web Retrieval & Page Extraction
- Combine academic adapters (Crossref, OpenAlex, arXiv) with optional web search inside a unified hybrid `search_fn`.
- Store verified evidence excerpts (URL, title, snippet, hash/timestamp).

### F14.3 Evidence Matrix & Contradiction Detection
- Build a claim-to-source matrix labeled `supported`, `contradicted`, or `insufficient`.
- Record cross-source conflicts and confidence grounded in source count and type.

### F14.4 Dedicated Deep Research Report Renderer
- Provide a dedicated `mode="report"` renderer distinct from paper/journal templates so reports stay scannable and auditable.

### F14.5 Live End-to-End Verification & Regression Tests
- Add unit regression tests for F14.1 through F14.4 and execute at least one live end-to-end `mode="report"` verification run.
