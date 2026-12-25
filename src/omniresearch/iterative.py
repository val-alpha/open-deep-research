"""Bounded iterative deep research loop with scoping and evidence-gap audit (F8.1-F8.4)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

from .budget import BudgetExceeded, BudgetTracker
from .tools import SourceRecord, coerce_source, deduplicate_sources

_STOP_WORDS = {
    "the", "and", "for", "with", "that", "from", "into", "about", "using", "based",
    "dan", "yang", "untuk", "dengan", "dari", "pada", "dalam", "atau", "sebagai",
}


def _topic_terms(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z0-9]{3,}", text.lower())
    seen: set[str] = set()
    terms: list[str] = []
    for word in words:
        if word in _STOP_WORDS or word in seen:
            continue
        seen.add(word)
        terms.append(word)
    return terms


def build_research_scope(
    topic: str,
    *,
    sub_questions: list[str] | None = None,
    auto_accept: bool = True,
) -> dict[str, Any]:
    """F8.1: Decompose a research topic into sub-questions and screening criteria."""
    cleaned = topic.strip()
    if not cleaned:
        raise ValueError("topic must not be blank")
    terms = _topic_terms(cleaned)
    needs_clarification = len(terms) < 2 and not auto_accept and not sub_questions
    questions = [q.strip() for q in (sub_questions or []) if q.strip()]
    if not questions:
        questions = [
            f"What are the core methods and definitions for {cleaned}?",
            f"What empirical evidence and benchmarks evaluate {cleaned}?",
            f"What are the main limitations and open challenges in {cleaned}?",
        ]
    return {
        "topic": cleaned,
        "key_terms": terms,
        "sub_questions": questions,
        "screening_criteria": {
            "require_verified_identifier": True,
            "match_terms": terms[:6],
        },
        "auto_accept": auto_accept,
        "needs_clarification": needs_clarification,
        "clarification_prompt": (
            f"Please specify the target domain, evaluation metric, or scope for '{cleaned}'."
            if needs_clarification
            else None
        ),
    }


def _source_matches_question(source: SourceRecord, question: str) -> bool:
    if not source.verified:
        return False
    haystack = " ".join([
        source.title or "",
        str((source.metadata or {}).get("abstract") or ""),
        " ".join(str(tag) for tag in (source.metadata or {}).get("keywords", [])),
    ]).lower()
    terms = _topic_terms(question)
    if not terms:
        return True
    # Match when at least 1 distinctive term (excluding generic framing words) appears in the source
    generic = {"core", "methods", "definitions", "empirical", "evidence", "benchmarks", "evaluate", "main", "limitations", "open", "challenges", "what", "are"}
    specific = [t for t in terms if t not in generic] or terms
    return any(term in haystack for term in specific)


def evaluate_evidence_gaps(
    scope: dict[str, Any],
    sources: list[SourceRecord | dict[str, Any]],
    *,
    min_verified_sources: int = 2,
) -> dict[str, Any]:
    """F8.2: Detect missing sub-question coverage and insufficient verified evidence."""
    coerced = deduplicate_sources(sources)
    verified = [src for src in coerced if src.verified]
    sub_questions: list[str] = list(scope.get("sub_questions") or [])

    uncovered: list[str] = []
    coverage: list[dict[str, Any]] = []
    for question in sub_questions:
        matched_keys = [src.dedup_key() for src in verified if _source_matches_question(src, question)]
        is_covered = len(matched_keys) > 0
        if not is_covered:
            uncovered.append(question)
        coverage.append({
            "question": question,
            "covered": is_covered,
            "matched_sources": matched_keys,
        })

    reasons: list[str] = []
    if len(verified) < min_verified_sources:
        reasons.append(f"verified_sources_below_min ({len(verified)}/{min_verified_sources})")
    if uncovered:
        reasons.append(f"uncovered_sub_questions ({len(uncovered)}/{len(sub_questions)})")

    follow_up_queries: list[str] = []
    if reasons:
        topic = scope.get("topic", "")
        for question in uncovered:
            follow_up_queries.append(question)
        if not follow_up_queries and topic:
            follow_up_queries.append(f"{topic} empirical benchmark evaluation")

    return {
        "sufficient": not reasons,
        "reasons": reasons,
        "verified_count": len(verified),
        "min_verified_sources": min_verified_sources,
        "uncovered_questions": uncovered,
        "coverage": coverage,
        "follow_up_queries": follow_up_queries,
    }


def run_iterative_research(
    topic: str,
    search_fn: Callable[[str, int], list[SourceRecord | dict[str, Any]]],
    *,
    initial_sources: list[SourceRecord | dict[str, Any]] | None = None,
    sub_questions: list[str] | None = None,
    max_iterations: int = 2,
    max_sources: int = 10,
    min_verified_sources: int = 2,
    budget: BudgetTracker | None = None,
    cost_per_iteration_usd: float = 0.0,
    tokens_per_iteration: int = 0,
    auto_accept: bool = True,
) -> dict[str, Any]:
    """F8.3 & F8.4: Execute bounded follow-up search rounds and build an audit trail."""
    if max_iterations < 0:
        raise ValueError("max_iterations must not be negative")
    if max_sources < 1:
        raise ValueError("max_sources must be at least 1")
    if min_verified_sources < 1:
        raise ValueError("min_verified_sources must be at least 1")

    scope = build_research_scope(topic, sub_questions=sub_questions, auto_accept=auto_accept)
    collected: list[SourceRecord] = deduplicate_sources(initial_sources or [])
    seen_keys = {src.dedup_key() for src in collected}
    history: list[dict[str, Any]] = []
    stop_reason = "completed"

    gap = evaluate_evidence_gaps(scope, collected, min_verified_sources=min_verified_sources)
    if gap["sufficient"]:
        stop_reason = "sufficient_evidence"
    elif len(collected) >= max_sources:
        stop_reason = "max_sources_reached"
    elif max_iterations == 0:
        stop_reason = "max_iterations_reached"
    else:
        for iteration in range(1, max_iterations + 1):
            if budget is not None and (cost_per_iteration_usd > 0 or tokens_per_iteration > 0):
                try:
                    budget.record(
                        cost_per_iteration_usd,
                        tokens_per_iteration,
                        stage="S3",
                        operation=f"iterative_search_round_{iteration}",
                        cost_basis="iteration_budget",
                    )
                except BudgetExceeded:
                    stop_reason = "budget_exceeded"
                    break

            queries = gap["follow_up_queries"] or [scope["topic"]]
            raw_candidates: list[SourceRecord] = []
            for query in queries:
                remaining = max(0, max_sources - len(collected))
                if remaining == 0:
                    break
                for item in search_fn(query, remaining):
                    raw_candidates.append(coerce_source(item))

            added = 0
            duplicates = 0
            for candidate in raw_candidates:
                key = candidate.dedup_key()
                if key in seen_keys:
                    duplicates += 1
                    continue
                if len(collected) >= max_sources:
                    break
                seen_keys.add(key)
                collected.append(candidate)
                added += 1

            gap = evaluate_evidence_gaps(scope, collected, min_verified_sources=min_verified_sources)
            history.append({
                "iteration": iteration,
                "queries": queries,
                "candidates_returned": len(raw_candidates),
                "unique_added": added,
                "duplicates_skipped": duplicates,
                "total_unique_sources": len(collected),
                "verified_count": gap["verified_count"],
                "remaining_gaps": gap["reasons"],
            })

            if gap["sufficient"]:
                stop_reason = "sufficient_evidence"
                break
            if len(collected) >= max_sources:
                stop_reason = "max_sources_reached"
                break
            if iteration == max_iterations:
                stop_reason = "max_iterations_reached"

    return {
        "scope": scope,
        "sources": collected,
        "final_gap": gap,
        "iterations": history,
        "stop_reason": stop_reason,
    }


def write_iterations_audit(path: str | Path, result: dict[str, Any]) -> Path:
    """Persist F8.4 iteration audit trail to JSON."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "topic": result["scope"]["topic"],
        "stop_reason": result["stop_reason"],
        "iteration_count": len(result["iterations"]),
        "total_unique_sources": len(result["sources"]),
        "final_gap": result["final_gap"],
        "iterations": result["iterations"],
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target
