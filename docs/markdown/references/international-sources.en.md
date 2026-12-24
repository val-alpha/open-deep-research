# International journal and research source register

This register is a selected entry point for research agents, not a claim of an exhaustive list or a quality ranking. Paper metadata was verified through the arXiv and Crossref APIs on 2026-12-24 UTC. Paper titles are retained as bibliographic identifiers, not quoted prose.

## Widely used international venues

| Venue | Official URL | Homepage test from this environment |
|---|---|---|
| Nature | https://www.nature.com/ | HTTP 200 |
| Science | https://www.science.org/ | HTTP 403 from this environment; official URL retained |
| Cell | https://www.cell.com/ | HTTP 403 from this environment; official URL retained |
| PNAS | https://www.pnas.org/ | HTTP 403 from this environment; official URL retained |
| The Lancet | https://www.thelancet.com/ | HTTP 403 from this environment; official URL retained |
| New England Journal of Medicine | https://www.nejm.org/ | HTTP 403 from this environment; official URL retained |
| IEEE Xplore | https://ieeexplore.ieee.org/ | HTTP 200 for the homepage; API access still requires specific verification |
| ACM Digital Library | https://dl.acm.org/ | HTTP 403 from this environment; official URL retained |
| NeurIPS | https://neurips.cc/ | HTTP 200 |
| ICML | https://icml.cc/ | HTTP 200 |
| ICLR | https://iclr.cc/ | HTTP 200 |

HTTP 403 on a homepage does not prove that a venue does not exist or that all of its APIs are closed. Fulltext access can require a subscription, API key, or license approval.

## Foundational papers and methodology

| Paper | Identifier and URL | Verification evidence |
|---|---|---|
| Attention Is All You Need | arXiv:1706.03762, https://arxiv.org/abs/1706.03762 | arXiv API HTTP 200; title matched |
| BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding | DOI 10.18653/v1/N19-1423, https://doi.org/10.18653/v1/N19-1423 | Crossref HTTP 200; title and DOI matched |
| Deep Residual Learning for Image Recognition | DOI 10.1109/CVPR.2016.90, https://doi.org/10.1109/CVPR.2016.90 | Crossref HTTP 200; title and DOI matched |
| Adam: A Method for Stochastic Optimization | arXiv:1412.6980, https://arxiv.org/abs/1412.6980 | arXiv API HTTP 200; title matched |
| PRISMA 2020 explanation and elaboration: updated guidance and exemplars for reporting systematic reviews | DOI 10.1136/bmj.n160, https://doi.org/10.1136/bmj.n160 | Crossref HTTP 200; title and DOI matched |
| The FAIR Guiding Principles for scientific data management and stewardship | DOI 10.1038/sdata.2016.18, https://doi.org/10.1038/sdata.2016.18 | Crossref HTTP 200; title and DOI matched |
| DeepResearch Bench: A Comprehensive Benchmark for Deep Research Agents | arXiv:2506.11763, https://arxiv.org/abs/2506.11763 | arXiv API HTTP 200; title matched; benchmark, not a general paper corpus |

## Rules for agents

1. Use DOI or arXiv ID as the deduplication key, then store the landing page URL and the API endpoint actually called.
2. Do not equate venue reputation with fulltext licensing. Check the license of every PDF or fulltext article.
3. Use Crossref, OpenAlex, DataCite, arXiv, PubMed, Europe PMC, DOAJ, and OpenCitations for metadata within each service's scope.
4. For venues that return HTTP 403 from this environment, use official documentation or authorized credentials; do not bypass restrictions.
5. Store `documentation_verified`, `live_tested`, or `not verified` with the date and response evidence.
