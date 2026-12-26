# Panduan Pengguna End-to-End (F10-F12)

Panduan ini merangkum cara menjalankan **Deep Research**, **Auto Paper**, dan **Auto Journal** di `val-alpha/open-deep-research` dengan standar publikasi **F10-F12** melalui **CLI**, **Python**, **MCP**, dan **Web (`omni-web`)**.

## 1. Instalasi & Prasyarat

- Python 3.10 atau lebih baru.
- `tectonic` (atau `pdflatex`/`xelatex`/`lualatex`) untuk kompilasi PDF dari LaTeX.

```bash
python -m pip install -e ".[dev]"
python -m pytest tests/test_f10_standards.py tests/test_f12_workflows.py
```

## 2. Konfigurasi API Key & Gateway LLM

`LlmSectionWriter` mendukung endpoint OpenAI-compatible (`/v1/chat/completions`), termasuk gateway lokal maupun provider langsung:

- `MISTRAL_API_KEY` atau `OMNIRESEARCH_WRITER_API_KEY`: API key untuk penulis LLM (jangan pernah commit key ke Git).
- `OMNIRESEARCH_WRITER_ENDPOINT`: URL endpoint `/v1/chat/completions`.
- `OMNIRESEARCH_WRITER_MODEL`: nama model (contoh: `claude-opus-5-5` atau `claude-haiku-5-5`).
- `EXA_API_KEY`: opsional, khusus tool `search_web`.

Jika key tidak tersedia atau provider gagal (`HTTP 503`/timeout), pipeline otomatis memakai *deterministic fallback* dan mencatat alasan yang sudah disanitasi ke `audit/writer_status.json`.

## 3. Cara Pakai via Python (`workflows.py`)

```python
from omniresearch.workflows import generate_journal

result = generate_journal(
    topic="val-alpha/ontology-mcp: Business Ontology MCP Server over SQL Databases",
    run_id="demo-journal",
    runs_dir="output",
    venue="springer",
    use_native_class=False,
    reporting_guideline="strobe",
    authors=[
        {
            "name": "Val Alpha",
            "affiliation": "Val Labs",
            "orcid": "0000-0000-0000-0001",
            "corresponding": True,
        }
    ],
    keywords=["ontology", "MCP", "text-to-SQL"],
    declarations={
        "funding": "Self-funded by Val Labs.",
        "conflicts_of_interest": "None declared.",
        "data_availability": "Included in export/supplementary/.",
        "code_availability": "https://github.com/val-alpha/ontology-mcp",
    },
    data_file="data.csv",
    min_papers=5,
    live=True,
    max_sources=9,
    formats=["md", "tex", "pdf", "docx", "pptx"],
)
print(result["status"], result["missing_labels"], result["writer_status"])
```

## 4. Cara Pakai via CLI

```bash
PYTHONPATH=src python -m omniresearch.cli --live --mode paper --topic "Ontology MCP" --run-id demo-paper --output output --data-file data.csv --formats md,tex,pdf,docx,pptx
PYTHONPATH=src python -m omniresearch.cli --live --mode journal --topic "Ontology MCP" --run-id demo-journal --output output --quality-threshold 0.6 --formats md,tex,pdf,docx,pptx
```

## 5. Cara Pakai via MCP (`omni-core`)

Jalankan server stdio:

```bash
PYTHONPATH=src python -m omniresearch.mcp_server
```

Tool tingkat tinggi `run_research`, `generate_paper`, dan `generate_journal` kini menerima seluruh parameter F10-F12 (`venue`, `use_native_class`, `reporting_guideline`, `authors`, `keywords`, `declarations`, `min_papers`, `fulltext_records`, `live`, `max_sources`, `writer_model`, `writer_endpoint`). Default `live` adalah `false` agar pengujian offline tetap deterministik.

## 6. Cara Pakai via Web (`omni-web`)

```bash
PYTHONPATH=src python -m omniresearch.web_server --runs-dir output --port 8765
```

- `POST /api/runs`: menerima JSON dengan `mode`, `topic`, serta seluruh parameter F10-F12 dan `live`.
- `GET /api/runs/<run_id>/status`: mengembalikan status tahap `S0-S15`, ringkasan gate, skor kualitas, biaya, dan `writer_status` bila tersedia.

## 7. Preset Venue, Guideline, & Struktur Output

- **Preset `venue`:**
  - `paper`: `default`, `ieee`, `acm` (opsional `use_native_class=true` untuk `IEEEtran.cls` / `acmart.cls` bila terpasang di sistem).
  - `journal`: `elsarticle`, `springer`, `generic` (opsional `use_native_class=true` untuk `sn-jnl.cls`).
- **Guideline pelaporan jurnal (`reporting_guideline`):** `auto`, `prisma`, `strobe`, `consort`, atau `none`.
- **Fulltext eligibility:** kirim `fulltext_records` (atau field `fulltext` di `sources`) agar `S4` menulis `literature/fulltext_eligibility.json` dan memperbarui `literature/prisma_flow.json`.
- **Output utama:**
  - `export/paper.pdf`, `export/paper.tex`, `export/paper.docx`, `export/slides.pptx`, `export/references.bib`.
  - `export/supplementary/`: `dataset_snapshot.json`, `metrics.json`, skrip reproduksi grafik, CSV tabel, dan `README_REPRODUCE.md`.
  - `audit/writer_status.json`, `audit/gates.json`, `audit/cost_log.json`, dan `run_manifest.json` (SHA-256).
## 8. Standar Publikasi F13 & Injeksi Skill Penulisan

Mulai tahap F13, alur paper dan jurnal menerapkan pengamanan penulisan dan reproduksibilitas berikut secara otomatis:

- **Abstrak & urutan `Keywords`:** `render_journal_tex()` merender isi aktual `sections/abstract.md` ke dalam `\begin{abstract}`, `render_conference_tex()` memakai `\begin{abstract}` dengan `Keywords` sesudahnya, dan `sanitize_abstract_text()` menghapus `\cite{...}` serta membatasi abstrak maksimal 250 kata.
- **Metadata & paket PDF:** ORCID penulis dirender sebagai tautan `\href{https://orcid.org/...}{...}`; kedua renderer memuat `\usepackage[hidelinks]{hyperref}` (serta `\usepackage{natbib}` pada mode jurnal).
- **Bagian pendukung & proporsi:** `default_academic_sections()` menargetkan `abstract` dan `conclusion` masing-masing 220 kata dan mendukung opsi `include_threats_to_validity=True`. `DeclarationsSpec` menerima field opsional `author_contributions` (CRediT) dan `acknowledgements`, serta renderer mendukung `appendix` (`\appendix`).
- **Bibliografi & PRISMA:** `sources_to_bib()` mengekstrak `journal`/`booktitle`/`volume`/`number`/`pages`/`publisher` dan memilih tipe `@article`/`@inproceedings`. `rank_sources_peer_reviewed_first()` memprioritaskan sumber peer-reviewed ber-DOI di atas preprint (`RECOMMENDED_MIN_PAPERS`: `report: 5`, `paper: 20`, `journal: 30`). Checklist PRISMA dipisahkan dari STROBE/CONSORT sesuai `reporting_guideline`, dan TeX jurnal menampilkan jumlah `duplicates_removed`, `records_excluded`, serta status `fulltext_eligibility` aktual.
- **Statistik inferensial & native class:** `analyze_dataset()` otomatis menghitung `welch_t_test()` (Welch's *t*-test, 95% CI, Cohen's *d*, dan *p*-value via `scipy_t` atau `normal_approx`) ketika `primary_group_col` memiliki 2 grup. `use_native_class=True` diteruskan penuh ke preset `IEEEtran`, `acmart`, `sn-jnl`, dan `elsarticle` (membutuhkan file `.cls` terpasang pada lingkungan TeX lokal).
- **Injeksi skill penulisan otomatis:** `LlmSectionWriter.system_prompt()` secara default (`use_writing_skill=True`) memuat aturan gaya dari `.agents/skills/omni-natural-writing/SKILL.md` (`language="id"`) atau `.agents/skills/omni-natural-writing-en/SKILL.md` (`language="en"`).
