# Abstract

Text-to-SQL systems often fail not on SQL syntax but on business semantics: which terms mean what, which joins are valid, and which parts of a catalog an agent may access. This paper presents ontology-mcp, a Model Context Protocol (MCP) server that builds and serves a business ontology over SQL databases [title:val-alpha/ontology-mcp github repository]. The server exposes three artifacts to any connected AI agent: curated business terms, validated joins, and catalog-gated text-to-SQL tools. Its design is deliberately zero-LLM: the server contains no language model and requires no API keys, and the connected agent acts as the reasoning component. This separation concentrates semantic authority in a deterministic, catalog-gated layer while delegating inference to the client agent, so that the ontology, rather than model-internal assumptions, constrains query generation. We characterize the released artifact, which comprises 49 tracked files totaling 305,184 bytes, primarily Python, distributed across source, test, documentation, skill, example, and configuration directories [title:val-alpha/ontology-mcp github repository]. We also state the limits of the present evidence explicitly: the repository metadata available for this section contains no benchmark results, accuracy measurements, latency figures, or security evaluations. Consequently, any claim that the system improves text-to-SQL correctness or enforces access control is a design objective rather than a verified finding. We therefore frame the contribution as an architectural pattern, a zero-LLM, catalog-gated semantic layer for agent-facing SQL access, and we identify the empirical studies, including correctness benchmarks and gate-enforcement tests, that would be required to validate it.

# Introduction

Topic: val-alpha/ontology-mcp: A Zero-LLM Catalog-Gated Business Ontology MCP Server for SQL Databases

This report uses 1 verified metadata record(s) and retains 1 metadata record(s). Fulltext was not downloaded; this is a metadata-based report.


# Methodology

Metadata was retrieved from Crossref, OpenAlex, and arXiv adapters. DOI, arXiv ID, or exact title matching is required for citation verification. Retrieval errors and unavailable licenses are recorded rather than hidden.


# Results

Descriptive metrics, tables, and figures are recorded under analysis/metrics.json and figures/. Only verified artifacts generated during this run are summarized in this section.


# Discussion

Findings for val-alpha/ontology-mcp: A Zero-LLM Catalog-Gated Business Ontology MCP Server for SQL Databases reflect the bounded evidence set retained after screening and integrity checks. Limitations include metadata-only scope where fulltext assessment was not performed.


# Conclusion

This work completes a reproducible analysis pipeline for val-alpha/ontology-mcp: A Zero-LLM Catalog-Gated Business Ontology MCP Server for SQL Databases with auditable provenance and verified citations recorded in literature/sources.json.
