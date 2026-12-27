"""Shared end-to-end workflow runners for CLI, Web, and MCP parity (F9, F12)."""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from typing import Any, Callable

from .analysis import analyze_dataset
from .compiler import compile_tex_document
from .dataset import load_dataset
from .deep_research import (
    build_evidence_matrix,
    render_deep_research_markdown,
    render_deep_research_tex,
)
from .export import export_pdf_base64
from .iterative import run_iterative_research
from .llm_writer import (
    GroundedSectionWriter,
    LlmSectionWriter,
    default_academic_sections,
    writer_sources_from_records,
)
from .pipeline import ResearchPipeline
from .spec import AuthorSpec, BudgetSpec, DeclarationsSpec, ResearchSpec, SectionSpec
from .store import ArtifactStore
from .tools import SourceRecord, build_default_registry, coerce_source
from .web_runs import RUN_ID_PATTERN, run_detail

MAX_UPLOAD_BYTES = 1024 * 1024  # 1 MiB safety cap for inline dataset uploads
RECOMMENDED_MIN_PAPERS: dict[str, int] = {"report": 5, "paper": 20, "journal": 30}
_VALID_GUIDELINES = {"auto", "prisma", "strobe", "consort", "none"}
_REF_RE = re.compile(r"\\ref\{([^}]+)\}")
_LABEL_RE = re.compile(r"\\label\{([^}]+)\}")


def _default_runs_dir() -> Path:
    configured = os.environ.get("OMNIRESEARCH_RUNS_DIR")
    return Path(configured) if configured else Path("runs")


def _validate_run_id(run_id: str) -> str:
    if not isinstance(run_id, str) or not RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError("invalid run_id; use alphanumeric characters, dots, underscores, or hyphens")
    return run_id


def _demo_pdf_compiler(source: str, **kwargs: Any) -> dict[str, Any]:
    markdown = kwargs.get("markdown", source)
    return {"status": "success", "pdf_base64": export_pdf_base64(markdown)}


def _detect_tectonic_engine() -> str | None:
    resolved = shutil.which("tectonic")
    if resolved:
        return resolved
    win_candidate = Path(r"C:\Users\USER\bin\tectonic.EXE")
    if win_candidate.is_file():
        return str(win_candidate)
    return None


def find_missing_tex_labels(tex_source: str) -> list[str]:
    """Return sorted LaTeX \\ref{...} targets missing a matching \\label{...}."""
    refs = set(_REF_RE.findall(tex_source or ""))
    labels = set(_LABEL_RE.findall(tex_source or ""))
    return sorted(refs - labels)


def _normalize_authors(authors: list[dict[str, Any] | AuthorSpec] | None) -> list[AuthorSpec]:
    if not authors:
        return []
    out: list[AuthorSpec] = []
    for item in authors:
        out.append(item if isinstance(item, AuthorSpec) else AuthorSpec.model_validate(item))
    return out


def _normalize_declarations(declarations: dict[str, Any] | DeclarationsSpec | None) -> DeclarationsSpec:
    if declarations is None:
        return DeclarationsSpec()
    return declarations if isinstance(declarations, DeclarationsSpec) else DeclarationsSpec.model_validate(declarations)


def build_run_spec(
    *,
    run_id: str,
    mode: str,
    topic: str,
    language: str = "en",
    source_language: str = "auto",
    quality_threshold: float = 0.6,
    academic_sections: bool = False,
    venue: str = "none",
    reporting_guideline: str = "auto",
    authors: list[dict[str, Any] | AuthorSpec] | None = None,
    keywords: list[str] | None = None,
    declarations: dict[str, Any] | DeclarationsSpec | None = None,
    min_papers: int = 1,
) -> ResearchSpec:
    """Shared ResearchSpec builder for CLI, Web, and MCP surfaces."""
    _validate_run_id(run_id)
    if reporting_guideline not in _VALID_GUIDELINES:
        raise ValueError(f"reporting_guideline must be one of: {sorted(_VALID_GUIDELINES)}")
    if int(min_papers) < 1:
        raise ValueError("min_papers must be at least 1")
    sections = (
        default_academic_sections(mode=mode)
        if academic_sections and mode in {"paper", "journal"}
        else [
            SectionSpec(id="intro", title="Introduction", word_target=300),
            SectionSpec(id="method", title="Method", word_target=500, depends_on=["intro"]),
        ]
    )
    return ResearchSpec(
        run_id=run_id,
        mode=mode,  # type: ignore[arg-type]
        topic=topic,
        source_language=source_language,  # type: ignore[arg-type]
        language=language,  # type: ignore[arg-type]
        venue=(venue or "none").strip() or "none",
        reporting_guideline=reporting_guideline,  # type: ignore[arg-type]
        quality_threshold=quality_threshold,
        sections=sections,
        required_sources={
            "min_papers": int(min_papers),
            "databases": ["openalex", "s2", "arxiv"],
        },
        authors=_normalize_authors(authors),
        keywords=[str(k).strip() for k in (keywords or []) if str(k).strip()],
        declarations=_normalize_declarations(declarations),
        budget=BudgetSpec(),
    )


def _slug_run_id(prefix: str, topic: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:32] or "run"
    return f"{prefix}-{slug}"


def _verify_live_metadata(item: Any) -> dict[str, Any]:
    rec = coerce_source(item)
    v = rec.verification or {}
    is_verified = (v.get("status") == "verified" and rec.verified) or (
        v.get("status") == "metadata_retrieved"
        and v.get("http_status") == 200
        and bool(v.get("api_endpoint"))
        and bool(v.get("retrieved_at"))
    )
    if is_verified:
        return {
            "status": "verified",
            "title": rec.title,
            "identifier": rec.dedup_key(),
            "api_endpoint": v.get("api_endpoint"),
            "retrieved_at": v.get("retrieved_at"),
            "method": v.get("method") or v.get("adapter") or "live_metadata",
        }
    return {"status": "unverified", "title": rec.title, "identifier": rec.dedup_key()}



def rank_sources_peer_reviewed_first(sources: list[Any]) -> list[Any]:
    """Prioritize peer-reviewed DOI/venue sources ahead of unrefereed preprints (F13.3)."""
    def _score(item: Any) -> int:
        rec = coerce_source(item)
        meta = rec.metadata or {}
        score = 0
        if rec.doi:
            score += 4
        if meta.get("journal") or meta.get("container-title") or meta.get("booktitle") or meta.get("venue"):
            score += 2
        if rec.verified or (rec.verification or {}).get("http_status") == 200:
            score += 1
        return score

    return sorted(sources, key=_score, reverse=True)


def _default_live_source_fetcher(query: str, limit: int) -> list[SourceRecord]:
    raw_results = build_default_registry().call("search_literature", query=query, limit=limit)
    items = raw_results.get("sources", []) if isinstance(raw_results, dict) else (raw_results or [])
    out: list[SourceRecord] = []
    for item in items:
        rec = coerce_source(item)
        if not rec.title:
            continue
        out.append(rec)
    return out


def launch_run(
    *,
    mode: str,
    topic: str,
    run_id: str | None = None,
    runs_dir: str | Path | None = None,
    language: str = "en",
    source_language: str = "auto",
    data: list[float] | None = None,
    data_file: str | Path | None = None,
    dataset_content: str | None = None,
    dataset_filename: str = "upload.csv",
    formats: list[str] | None = None,
    academic_sections: bool = True,
    venue: str = "none",
    use_native_class: bool = False,
    reporting_guideline: str = "auto",
    authors: list[dict[str, Any] | AuthorSpec] | None = None,
    keywords: list[str] | None = None,
    declarations: dict[str, Any] | DeclarationsSpec | None = None,
    min_papers: int = 1,
    fulltext_records: list[dict[str, Any]] | None = None,
    live: bool = False,
    max_sources: int = 5,
    writer_model: str | None = None,
    writer_endpoint: str | None = None,
    api_key: str | None = None,
    source_fetcher: Callable[[str, int], list[Any]] | None = None,
    section_writer: Any = None,
    pdf_compiler: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Launch a validated offline or live OmniResearch run and return summary metadata."""
    if mode not in {"report", "paper", "journal"}:
        raise ValueError("mode must be one of: report, paper, journal")
    if data is not None and (data_file is not None or dataset_content is not None):
        raise ValueError("provide only one of data, data_file, or dataset_content")
    if data_file is not None and dataset_content is not None:
        raise ValueError("provide either data_file or dataset_content, not both")
    if int(max_sources) < 1:
        raise ValueError("max_sources must be at least 1")

    resolved_runs_dir = Path(runs_dir) if runs_dir is not None else _default_runs_dir()
    resolved_runs_dir.mkdir(parents=True, exist_ok=True)
    resolved_id = _validate_run_id(run_id or _slug_run_id(mode, topic))

    dataset: dict[str, Any] | None = None
    if data_file is not None:
        dataset = load_dataset(data_file)
    elif dataset_content is not None:
        raw = dataset_content.encode("utf-8")
        if not raw or len(raw) > MAX_UPLOAD_BYTES:
            raise ValueError("dataset_content must be between 1 and 1048576 bytes")
        ext = Path(dataset_filename).suffix.lower()
        if ext not in {".csv", ".json"}:
            raise ValueError("dataset_filename must end with .csv or .json")
        upload_dir = resolved_runs_dir / resolved_id / "_incoming"
        upload_dir.mkdir(parents=True, exist_ok=True)
        temp_path = upload_dir / f"dataset{ext}"
        temp_path.write_bytes(raw)
        try:
            dataset = load_dataset(temp_path)
            dataset["source_name"] = Path(dataset_filename).name
        finally:
            if temp_path.exists():
                temp_path.unlink()
            if upload_dir.exists() and not any(upload_dir.iterdir()):
                upload_dir.rmdir()

    resolved_data = (
        dataset["numeric_values"]
        if dataset is not None
        else (list(data) if data is not None else [1.0, 2.0, 3.0])
    )
    spec = build_run_spec(
        run_id=resolved_id,
        mode=mode,
        topic=topic,
        language=language,
        source_language=source_language,
        academic_sections=academic_sections,
        venue=venue,
        reporting_guideline=reporting_guideline,
        authors=authors,
        keywords=keywords,
        declarations=declarations,
        min_papers=min_papers,
    )

    if live:
        fetcher = source_fetcher or _default_live_source_fetcher
        iter_result = run_iterative_research(
            topic,
            fetcher,
            max_iterations=2,
            min_verified_sources=max(1, min(int(min_papers), int(max_sources))),
        )
        retrieved = rank_sources_peer_reviewed_first(list(iter_result.get("sources") or []))[: int(max_sources)]
        sources_payload = [
            item.__dict__ if isinstance(item, SourceRecord) else dict(item)
            for item in retrieved
        ]
        citation_verifier: Callable[[Any], dict[str, Any]] | None = _verify_live_metadata
    else:
        verified_source = {
            "title": "Example verified source",
            "doi": "10.0000/example",
            "verified": True,
            "url": "https://example.org/source",
            "verification": {
                "status": "verified",
                "api_endpoint": "https://example.org/verify",
                "retrieved_at": "2026-01-01T00:00:00Z",
                "method": "workflow_fixture",
            },
        }
        iter_result = run_iterative_research(
            topic,
            lambda q, limit: [SourceRecord(**verified_source)],
            max_iterations=1,
            min_verified_sources=1,
        )
        sources_payload = [verified_source]
        citation_verifier = None

    context: dict[str, Any] = {
        "sources": sources_payload,
        "citations": sources_payload,
        "numeric_claims": [{"value": resolved_data[-1] if resolved_data else 0, "provenance": "analysis/metrics.json"}],
        "claims": [{"text": "Example claim", "evidence_artifact": "analysis/metrics.json"}],
        "data": resolved_data,
        "scope": iter_result["scope"],
        "iteration_history": {
            "stop_reason": iter_result["stop_reason"],
            "iterations": iter_result["iterations"],
        },
        "result_fitness": True,
        "use_native_class": bool(use_native_class),
    }
    if dataset is not None:
        context["dataset"] = dataset
    if fulltext_records:
        context["fulltext_records"] = list(fulltext_records)
    if formats is not None:
        context["export_formats"] = formats

    writer_status: dict[str, Any] | None = None
    if live:
        raw_records = [coerce_source(s) for s in sources_payload]
        w_sources = writer_sources_from_records(raw_records)
        metrics = analyze_dataset(dataset) if dataset is not None else {"count": len(resolved_data)}
        primary_writer = section_writer
        if primary_writer is None:
            resolved_key = api_key or os.environ.get("MISTRAL_API_KEY") or os.environ.get("OMNIRESEARCH_WRITER_API_KEY")
            if resolved_key:
                primary_writer = LlmSectionWriter(
                    api_key=resolved_key,
                    model=writer_model,
                    endpoint=writer_endpoint,
                    max_sources_in_context=max(1, int(max_sources)),
                )
        facade = GroundedSectionWriter(primary=primary_writer, raw_sources=raw_records)
        drafts: dict[str, str] = {}
        fig_labels = (["fig:figure_trend", "fig:figure_histogram", "fig:figure_bar"] if dataset is not None else ["fig:main"])
        if mode == "journal":
            fig_labels.append("fig:prisma")
        tab_labels = ["tab:main", "tab:table_summary", "tab:table_groups"] if dataset is not None else ["tab:main"]
        for section in spec.sections:
            drafts[section.id] = facade.write_section(
                section,
                spec.topic,
                w_sources,
                metrics=metrics,
                figure_labels=fig_labels,
                table_labels=tab_labels,
                language=spec.language,
            )
        context["section_drafts"] = drafts
        writer_status = facade.status_report()
        context["writer_status"] = writer_status

    pdf_engine = "demo"
    resolved_compiler: Callable[..., dict[str, Any]]
    if pdf_compiler is not None:
        resolved_compiler = pdf_compiler
        pdf_engine = "custom"
    elif live:
        tectonic_path = _detect_tectonic_engine()
        if tectonic_path:
            tectonic_dir = str(Path(tectonic_path).parent)
            if tectonic_dir not in os.environ.get("PATH", ""):
                os.environ["PATH"] = tectonic_dir + os.pathsep + os.environ.get("PATH", "")
            resolved_compiler = lambda tex, **kw: compile_tex_document(tex, engine="tectonic", timeout=90.0, **kw)
            pdf_engine = "tectonic"
        else:
            resolved_compiler = _demo_pdf_compiler
    else:
        resolved_compiler = _demo_pdf_compiler

    result = ResearchPipeline(
        ArtifactStore(resolved_runs_dir),
        context,
        citation_verifier=citation_verifier,
        pdf_compiler=resolved_compiler,
    ).run(spec)

    run_dir = resolved_runs_dir / resolved_id
    tex_path = run_dir / "manuscript" / "paper.tex"
    missing_labels = (
        find_missing_tex_labels(tex_path.read_text(encoding="utf-8"))
        if tex_path.is_file()
        else []
    )
    manifest = result.get("manifest") or {}
    raw_artifacts = manifest.get("artifacts", [])
    if isinstance(raw_artifacts, dict):
        artifact_paths = sorted(raw_artifacts.keys())
    else:
        artifact_paths = sorted(
            item["path"] if isinstance(item, dict) and "path" in item else str(item)
            for item in raw_artifacts
        )
    summary: dict[str, Any] = {
        "run_id": resolved_id,
        "mode": mode,
        "topic": topic,
        "live": bool(live),
        "venue": spec.venue,
        "reporting_guideline": spec.reporting_guideline,
        "pdf_engine": pdf_engine,
        "missing_labels": missing_labels,
        "status": result["status"],
        "failed_stage": result["failed_stage"],
        "output_dir": str(run_dir.resolve()),
        "artifact_count": len(artifact_paths),
        "artifacts": artifact_paths,
    }
    if writer_status is not None:
        summary["writer_status"] = writer_status
    if mode == "report":
        scope_obj = iter_result.get("scope") or {}
        claims_for_matrix = list(scope_obj.get("sub_questions") or []) or [topic]
        rec_sources = [coerce_source(s) for s in sources_payload]
        matrix = build_evidence_matrix(claims_for_matrix, rec_sources)
        audit_dir = run_dir / "audit"
        export_dir = run_dir / "export"
        audit_dir.mkdir(parents=True, exist_ok=True)
        export_dir.mkdir(parents=True, exist_ok=True)
        matrix_path = audit_dir / "evidence_matrix.json"
        matrix_path.write_text(json.dumps(matrix, indent=2), encoding="utf-8")
        exec_summary = (
            f"Bounded Deep Research synthesis for {topic} based on {len(rec_sources)} source(s) "
            f"(stop reason: {iter_result.get('stop_reason', 'completed')})."
        )
        findings = [
            f"{row['claim']} [{row['status']}, confidence: {row['confidence']}]"
            for row in matrix.get("claims") or []
        ]
        md_report = render_deep_research_markdown(
            topic,
            executive_summary=exec_summary,
            key_findings=findings,
            evidence_matrix=matrix,
            sources=rec_sources,
            iterations=iter_result.get("iterations"),
            stop_reason=str(iter_result.get("stop_reason") or "completed"),
            language=language,
        )
        tex_report = render_deep_research_tex(
            topic,
            executive_summary=exec_summary,
            key_findings=findings,
            evidence_matrix=matrix,
            sources=rec_sources,
            iterations=iter_result.get("iterations"),
            stop_reason=str(iter_result.get("stop_reason") or "completed"),
            language=language,
        )
        md_path = export_dir / "deep_research_report.md"
        tex_path_f14 = export_dir / "deep_research_report.tex"
        md_path.write_text(md_report, encoding="utf-8")
        tex_path_f14.write_text(tex_report, encoding="utf-8")
        summary["deep_research"] = {
            "evidence_matrix": "audit/evidence_matrix.json",
            "report_md": "export/deep_research_report.md",
            "report_tex": "export/deep_research_report.tex",
            "matrix_summary": matrix["summary"],
        }
    return summary


def get_run_status(run_id: str, runs_dir: str | Path | None = None) -> dict[str, Any]:
    """Return S0-S15 status, gate summary, and cumulative cost for a run."""
    _validate_run_id(run_id)
    base = Path(runs_dir) if runs_dir is not None else _default_runs_dir()
    detail = run_detail(base, run_id)
    if detail is None:
        raise FileNotFoundError(f"run not found: {run_id}")
    manifest_path = base / run_id / "run_manifest.json"
    stages = {}
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        stages = manifest.get("stages", {})
    return {
        "run_id": run_id,
        "status": detail.get("status"),
        "mode": detail.get("mode"),
        "stages": stages,
        "gates": detail.get("gates"),
        "quality": detail.get("quality"),
        "cost": detail.get("cost"),
    }


def get_run_artifact(run_id: str, artifact_path: str, runs_dir: str | Path | None = None) -> dict[str, Any]:
    """Read a text artifact strictly inside runs_dir / run_id."""
    _validate_run_id(run_id)
    if not artifact_path or artifact_path.startswith(("/", "\\")) or ".." in Path(artifact_path).parts:
        raise ValueError("invalid artifact_path")
    base = (Path(runs_dir) if runs_dir is not None else _default_runs_dir()).resolve()
    run_root = (base / run_id).resolve()
    target = (run_root / artifact_path).resolve()
    if run_root not in target.parents or not target.is_file():
        raise FileNotFoundError(f"artifact not found: {artifact_path}")
    raw = target.read_bytes()
    preview: str | None
    try:
        preview = raw.decode("utf-8")[:16384]
    except UnicodeDecodeError:
        preview = None
    return {
        "run_id": run_id,
        "artifact_path": artifact_path,
        "size_bytes": len(raw),
        "content": preview,
        "binary": preview is None,
    }


def run_research(topic: str, **kwargs: Any) -> dict[str, Any]:
    return launch_run(mode="report", topic=topic, **kwargs)


def generate_paper(topic: str, **kwargs: Any) -> dict[str, Any]:
    return launch_run(mode="paper", topic=topic, **kwargs)


def generate_journal(topic: str, **kwargs: Any) -> dict[str, Any]:
    return launch_run(mode="journal", topic=topic, **kwargs)
