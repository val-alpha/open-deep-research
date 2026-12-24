# Academic source access verification

Verification date: 2026-12-24 UTC. This is a point-in-time snapshot from the session environment, not a guarantee of permanent availability. No credentials were displayed or used.

## Method

Each public endpoint was called once with `curl` and a 25 second timeout. Official documentation was read through the Exa connector. HTTP status and a short response excerpt were recorded. No academic source credential variable was available in the shell environment, so authenticated tests were not run.

## Live results

| Source | Test endpoint | Observation | Conclusion |
|---|---|---|---|
| Crossref | `https://api.crossref.org/works?rows=1` | HTTP 200, JSON `status: ok` and a works list | Public metadata access succeeded |
| OpenAlex | `https://api.openalex.org/works?per-page=1` | HTTP 200, metadata JSON and a notice about the shared daily budget without an API key | Public metadata access succeeded; unauthenticated quota is IP-limited |
| arXiv | `https://export.arxiv.org/api/query?search_query=all:electron&max_results=1` | HTTP 200, Atom XML | Preprint metadata access succeeded |
| DataCite | `https://api.datacite.org/dois?query=electron&page[size]=1` | HTTP 200, JSON DOI records | DOI metadata access succeeded |
| PubMed E-utilities | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term=electron&retmode=json&retmax=1` | HTTP 200, JSON esearch | Biomedical metadata access succeeded |
| Europe PMC | `https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=electron&format=json&pageSize=1` | HTTP 200, JSON resultList | Search access succeeded |
| DOAJ | `https://doaj.org/api/v4/search/articles/electron` | HTTP 200, JSON total and results | Open-access article metadata access succeeded |
| OpenCitations | `https://api.opencitations.net/index/v2/citation-count/doi:10.1038/nature12373` | HTTP 200, JSON count | Citation count succeeded with the `doi:` identifier prefix |
| Semantic Scholar | `https://api.semanticscholar.org/graph/v1/paper/search?query=electron&limit=1` | HTTP 429, too many requests | Access was not verified at test time; use a key and backoff |
| CORE | `https://api.core.ac.uk/v3/search/works?q=electron&limit=1` | HTTP 429, empty body | Access was not verified; do not repeat a success claim without a response |
| BASE | `https://api.base-search.net/cgi-bin/BaseHttpSearchInterface.fcgi?func=PerformSearch&query=electron&format=json&hits=1` | HTTP 200 but the body says `Access denied for IP address` | HTTP 200 is not successful access; IP approval or an API key is required |
| IEEE Xplore | `https://ieeexplore.ieee.org/rest/search` | HTTP 418 and an HTML page | API access was not verified; a key, subscription, and terms are required |
| Notion API | `https://api.notion.com/v1/users` | HTTP 401, Authorization Bearer required | Authentication is mandatory; Notion is not a paper source |
| Unpaywall | `https://api.unpaywall.org/v2/10.1038/nature12373?email=research@example.com` | HTTP 422, example email rejected | A valid user email is required; OA status was not verified |

## Official documentation read

- Crossref REST API: https://www.crossref.org/documentation/retrieve-metadata/rest-api/
- OpenAlex API reference: https://docs.openalex.org/how-to-use-the-api/rate-limiting-and-authentication
- arXiv API: https://info.arxiv.org/help/api/
- Semantic Scholar API: https://semanticscholar.org/product/api
- CORE API: https://core.ac.uk/documentation/api
- IEEE developer portal: https://developer.ieee.org/
- Notion API introduction: https://developers.notion.com/reference/intro

Crossref documents a public REST API without sign-up, while some abstracts can remain copyrighted. OpenAlex states that API data is CC0 and a free key increases the daily budget. Semantic Scholar states that some public endpoints share a rate limit and recommends a key. CORE states that registration and quotas apply. Notion requires `Authorization: Bearer` and `Notion-Version` headers.

## Differences from the plan

The older plan says CORE succeeded without a key and lists specific rate limits. This session cannot confirm those claims. Treat CORE, BASE, IEEE, and rate-limit statements as `not verified` until the adapter is tested with appropriate credentials and official policies.

## Next actions

1. Implement metadata adapters for Crossref, OpenAlex, arXiv, DataCite, PubMed, Europe PMC, DOAJ, and OpenCitations with identifier deduplication.
2. Inject credentials through environment variables or a secrets manager for Semantic Scholar, CORE, IEEE, Notion, and Unpaywall.
3. Record HTTP status, a short response excerpt, rate limit, per-article license, and verification date for every run.
4. Do not treat public metadata, free to read, or HTTP 200 as permission to redistribute fulltext.
