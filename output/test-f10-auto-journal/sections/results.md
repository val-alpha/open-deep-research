## Results

### Repository composition

The ontology-mcp artifact is a Model Context Protocol (MCP) server that builds and serves a business ontology over connected SQL databases [title:val-alpha/ontology-mcp github repository]. Its exposed surface combines three elements: business terms, validated joins, and catalog-gated text-to-SQL tools that any connected agent can call. The server embeds no language model and requires no API keys; the connected agent supplies all reasoning. The tracked repository contains 49 files totaling 305,184 bytes, written primarily in Python. Table \ref{tab:table_summary} reports the overall size statistics, and Table \ref{tab:table_groups} reports the per-directory breakdown.

### Size distribution

Tracked files average 6,228.24 bytes, while the median is 3,232.00 bytes, about half the mean. The standard deviation is 9,073.18 bytes and the interquartile range is 5,200.00 bytes, so the distribution is strongly right-skewed: a small number of large modules coexists with many compact support files. Individual files range from 77 to 52,436 bytes. In kilobytes, the mean is 6.08 KB, the median 3.16 KB, and the maximum 51.21 KB. Figure \ref{fig:figure_histogram} shows the distribution of file sizes.

### Directory structure

Implementation and testing are balanced. The src and tests groups each contain 10 files, with means of 9,083.60 and 4,243.40 bytes respectively. Documentation carries the largest per-file footprint: the 5 files in docs average 17,592.00 bytes (17.18 KB). The root directory contributes 10 files averaging 4,353.50 bytes, and a dedicated skills group contributes 7 files averaging 3,229.29 bytes. Three groups are singletons: scripts at 11,370.00 bytes, examples at 2,739.00 bytes, and .claude-plugin at 791.00 bytes. The .github group contains 4 files averaging 728.50 bytes. Figure \ref{fig:figure_bar} compares mean file sizes across groups.

### Delivered capability

The functional result is an ontology-mediated tool surface rather than a free-form database connection. Agents query curated terms and pre-validated join paths, and text-to-SQL generation passes through catalog gating. Because no model runs inside the server, the same ontology serves any MCP-compatible agent without vendor coupling. The server operates over the protocol's client-server, JSON-RPC structure, which recent surveys identify as the mechanism for semantic interoperability across fragmented tool ecosystems [arxiv:2508.19239].

### Relation to prior evidence

Two empirical studies of the MCP ecosystem motivate this gated design. An analysis of 1,899 open-source MCP servers found strong health metrics overall but identified eight distinct vulnerabilities, only three of which overlap with traditional software vulnerabilities [arxiv:2506.13538]. A cross-registry study of 67,057 servers documented widespread conditions enabling server hijacking and invocation manipulation, and its MCPInspect analysis tool flagged 833 vulnerable servers and 18 with suspicious tool descriptions [arxiv:2510.16558]. A server that holds no keys, embeds no model, and gates SQL generation through a catalog narrows the metadata-driven manipulation channels these studies describe. No direct security evaluation of ontology-mcp appears in the available sources, so this alignment is architectural rather than measured.

The ontology layer also matches a visible convergence in agent design. Ontology-to-tools compilation enforces semantic constraints during generation rather than through post-hoc validation [arxiv:2602.03439]; validated joins and catalog gating apply the same principle to relational data. Ontology-grounded data agents reduce exploration overhead and constrain data processing, outperforming the strongest baselines by up to 10.82 points on KramaBench and DiscoveryBench [arxiv:2611.12114]. In industrial asset operations, agents that preserve explicit asset and temporal bindings avoid wrong-asset retrieval and cross-step context loss [arxiv:2612.18004]; validated joins serve the analogous role for SQL by fixing how tables may be related. This schema-first orientation is consistent with schema-based knowledge construction paradigms, which prioritize structure, normalization, and consistency [arxiv:2510.20345].

### Evidence limits

The quantitative evidence available for this artifact covers repository composition only. No source reports task-level accuracy, latency, or security measurements for ontology-mcp's text-to-SQL tools, so end-to-end query quality cannot be quantified here and would require a dedicated evaluation.