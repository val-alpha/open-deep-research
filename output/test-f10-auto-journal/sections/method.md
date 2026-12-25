## Methodology

### Methodological Overview

The methodology of this study combines two complementary components: (i) a design description of the ontology-mcp server, reconstructed from the repository's own documentation and file manifest [title:val-alpha/ontology-mcp github repository], and (ii) a quantitative characterization of the implementation artifact through static, file-level analysis. The unit of analysis is a single server implementation, in contrast to ecosystem-scale studies that evaluated 1,899 open-source MCP servers [arxiv:2506.13538] and 67,057 servers across six public registries [arxiv:2510.16558]. Because the analyzed evidence contains no benchmark, ablation, or user-study results for the system, the methodology is explicitly restricted to design-level description and repository measurement, and no performance claims are made.

### System Design and Architectural Commitments

ontology-mcp is a Model Context Protocol (MCP) server that builds and serves a business ontology over connected SQL databases [title:val-alpha/ontology-mcp github repository]. It exposes three artifact classes to any connected AI agent: business terms, validated joins, and catalog-gated text-to-SQL tools. The design rests on two architectural commitments.

First, the server is deliberately model-free: it contains no LLM and requires no API keys, and the connected agent supplies all reasoning [title:val-alpha/ontology-mcp github repository]. The server therefore behaves as deterministic semantic infrastructure, while the agent acts as the reasoning component. This separation addresses a risk documented for the MCP ecosystem, where AI-driven, non-deterministic control flow threatens sustainability, security, and maintainability [arxiv:2506.13538]: by excluding inference from the server, non-determinism is confined to the host-side agent. It also allows the ontology layer to be maintained and audited independently of any model provider.

Second, the server communicates through MCP, the client-server protocol built on JSON-RPC that has emerged as a de facto standard for connecting foundation models with external tools and that prior surveys identify as a convergence point for context-aware integration architectures [arxiv:2508.19239]. The ontology is consequently agent-agnostic: any MCP-compatible agent can consume it.

### Ontology Model

The ontology is schema-level and symbolic rather than instance-level or embedding-based. It comprises two knowledge artifacts and one operational artifact:

- **Business terms**: named, human-readable domain concepts defined over the connected SQL databases, giving the agent a vocabulary that maps business language onto physical tables.
- **Validated joins**: inter-table join paths that are validated before being served, so that the agent retrieves pre-approved relational structure instead of inferring joins by exploration.
- **Catalog-gated text-to-SQL tools**: the text-to-SQL capability exposed as discrete tools whose visibility is controlled by a catalog.

This places the system in the schema-based paradigm of knowledge representation and corresponds to the ontology engineering layer of the classical three-layered pipeline of ontology engineering, knowledge extraction, and knowledge fusion [arxiv:2510.20345]. In contrast to embedding-oriented representations studied in LLM-era knowledge graph embedding research [arxiv:2501.07766], the symbolic form is chosen so that constraints can be enforced mechanically at query time.

Two properties of this model follow from prior evidence. Serving validated joins gives the agent explicit, typed relational references, which mitigates the cross-step context loss observed when agents pass unstructured text between steps and can bind measurements to identically named entities [arxiv:2612.18004]. Pre-validated relational structure likewise plays the role of verified proposals in OGDA's proposer-verifier ontology construction loop [arxiv:2611.12114]: it reduces exploration overhead by letting the agent consult a compact ontology instead of probing raw schemas, the mechanism credited for OGDA's improvements over heterogeneous data lakes [arxiv:2611.12114].

The analyzed repository metadata documents the contract of these artifacts but does not specify the join-validation algorithm or the catalog admission procedure. The corresponding mechanisms are therefore described here at the level of their interfaces; characterizing their implementation would require direct inspection of the source tree.

### Catalog-Gated Tool Exposure

Text-to-SQL is not offered as a free-form generation surface. Following the ontology-to-tools compilation paradigm, in which ontological specifications are compiled into executable tool interfaces that agents must use, the ontology is operationalized as tools and semantic constraints are enforced during generation rather than through post-hoc validation [arxiv:2602.03439]. The catalog is the enforcement point: only admitted tools are visible to the agent, and each tool is anchored to the ontology artifacts, namely terms and validated joins.

The catalog also functions as a metadata control surface. Ecosystem-scale analysis identifies eight distinct vulnerabilities in MCP servers, only three of which overlap with traditional software vulnerabilities [arxiv:2506.13538], and cross-entity analysis further shows that after integration, attacker-controlled tool metadata can shape LLM reasoning and induce attacker-intended operations that hosts execute without independent verification [arxiv:2510.16558]. Keeping the exposed tool set small, first-party, and curated limits the metadata available for such manipulation. This alignment is argued from architecture; the analyzed evidence includes no adversarial evaluation of the gating mechanism.

### Implementation and Repository Characterization Protocol

The implementation is written primarily in Python [title:val-alpha/ontology-mcp github repository]. The tracked repository contains 49 files totaling 305,184 bytes, partitioned into nine top-level groups: .claude-plugin, .github, docs, examples, root, scripts, skills, src, and tests. The quantitative protocol proceeds in four steps:

1. Acquisition of the repository snapshot and its tracked-file manifest.
2. Partitioning of files into the nine top-level groups.
3. Measurement of per-file byte sizes and per-group counts and mean sizes in bytes and KB.
4. Synthesis of global descriptive statistics and their visualization.

Table \ref{tab:table_groups} reports the group-level counts and means, and Table \ref{tab:table_summary} reports the global size distribution: mean 6,228.24 bytes, median 3,232.0 bytes, interquartile range 5,200.0 bytes, and maximum 52,436.0 bytes. Figure \ref{fig:figure_histogram} shows the file-size histogram, Figure \ref{fig:figure_bar} compares groups, and Figure \ref{fig:figure_trend} summarizes the per-group byte profile.

Three structural observations inform the design description. First, the src and tests groups each contain 10 files, so executable and test code are maintained at comparable granularity. Second, docs has the highest mean file size (17,592.0 bytes across 5 files), followed by scripts (11,370.0 bytes across 1 file) and src (9,083.6 bytes across 10 files), a profile consistent with documentation-heavy maintenance around a compact source core. Third, the presence of a skills group (7 files), an examples group, a scripts group, and a .claude-plugin manifest indicates packaging for agent-side integration beyond the protocol server itself. These observations are descriptive; the analyzed metadata does not include the health, security, or maintainability metrics used in ecosystem-scale MCP studies [arxiv:2506.13538, arxiv:2510.16558].

### Scope and Limitations

Three limitations bound the methodology. First, the join-validation and catalog-admission procedures are not documented in the analyzed sources, so the corresponding mechanisms are described at the level of their contracts rather than their algorithms. Second, no empirical performance evidence for ontology-mcp is available in the analyzed material; accordingly, the methodology includes no benchmark protocol and supports no performance claims. Third, the security alignment of the catalog gate is architectural rather than experimental; establishing it would require threat-driven testing of the kind performed in prior MCP security analyses [arxiv:2506.13538, arxiv:2510.16558], which lies outside the present scope.