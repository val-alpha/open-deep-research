## Methodology

### Study design

This section describes the methods used to characterize the val-alpha/ontology-mcp system, a Model Context Protocol (MCP) server that builds and serves a business ontology over SQL databases [title:val-alpha/ontology-mcp github repository]. The study combines two complementary strands: a specification-level description of the system architecture, and a quantitative characterization of the repository corpus. Because the available evidence consists of repository metadata and the repository's own description, the two strands are reported separately, and claims that could not be independently verified are flagged as such.

### System under study

The system under study is an open-source repository authored by val-alpha, dated 2026 in the source metadata [title:val-alpha/ontology-mcp github repository]. Per its description, the server exposes three capability categories to a connected AI agent: business terms, validated joins, and catalog-gated text-to-SQL tools. Two architectural constraints are stated explicitly: the server requires no API keys, and it contains no LLM internally; the connected agent supplies the reasoning. Under this design, the system functions as an ontology and governance layer between an external agent and SQL databases, rather than as an end-to-end text-to-SQL generator. These functional properties are taken from the repository's self-description. Runtime behavior, including the enforcement of join validation and catalog gating, was not independently exercised in this study and is therefore reported as not verified.

### Data and measurement procedure

The unit of analysis is the repository corpus. The measured corpus comprises 49 tracked files with a combined size of 305,184 bytes, primarily written in Python [title:val-alpha/ontology-mcp github repository]. Measurement proceeded as follows. First, each tracked file was assigned to one of nine top-level directory groups: .claude-plugin, .github, docs, examples, root, scripts, skills, src, and tests. Second, file sizes in bytes were aggregated within groups, and descriptive statistics were computed over the file-level size distribution: mean 6,228.24 bytes, median 3,232.0 bytes, interquartile range 5,200.0 bytes, and maximum 52,436.0 bytes (values rounded to two decimal places where applicable). The summary statistics are reported in Table \ref{tab:table_summary}, and the file-size distribution is visualized in Figure \ref{fig:figure_histogram}.

Group-level composition is reported in Table \ref{tab:table_groups} and visualized in Figure \ref{fig:figure_bar}. The src, tests, and root groups each contain 10 files; skills contains 7; docs contains 5; .github contains 4; and .claude-plugin, examples, and scripts contain 1 file each. Mean file sizes per group range from 728.5 bytes (.github) to 17,592.0 bytes (docs), with src at 9,083.6 bytes and tests at 4,243.4 bytes.

### Consistency checks

Two internal consistency checks were performed. First, the group counts sum to 49, matching the reported file total. Second, group totals implied by multiplying each group count by its reported mean (for example, docs: 5 × 17,592.0 = 87,960 bytes; src: 10 × 9,083.6 = 90,836 bytes; tests: 10 × 4,243.4 = 42,434 bytes) sum to 305,184 bytes, matching the reported corpus size. Both checks pass, which supports the internal consistency of the source metadata. Derived group totals are treated as inferences from reported means and counts rather than as directly observed quantities.

### Analytical scope and inferences

The distributional shape of file sizes was not directly observed from raw file listings. Given that the median (3,232.0 bytes) is substantially below the mean (6,228.24 bytes), and that the maximum (52,436.0 bytes) is approximately 16.2 times the median, a right-skewed size distribution is inferred. This is an inference from summary statistics, not an observation of the underlying per-file data. No longitudinal measurements are available in the source, so trend analysis is out of scope, and no paired variables suitable for correlation analysis are reported; accordingly, this study makes no correlational claims.

### Limitations

The methodology is subject to four limitations. First, the evidence base is a single source, namely repository metadata and the repository's own description; no independent documentation, benchmark, or evaluation data were available. Second, the functional claims, including validated joins, catalog gating, and the absence of an embedded LLM, derive from the project's self-description and were not verified at runtime. Third, file counts and sizes reflect the repository at the measurement point recorded in the metadata and may not represent its current state. Fourth, directory names are used as proxies for functional roles; this approximation is conventional but does not guarantee that every file in a group serves the role its directory name suggests.