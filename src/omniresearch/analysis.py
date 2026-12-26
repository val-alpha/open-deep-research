"""Scientific statistical analysis for structured datasets (F6.2)."""

from __future__ import annotations

import math
import statistics
from typing import Any


def _quantile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        raise ValueError("cannot compute quantile of empty sequence")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * q
    low = math.floor(pos)
    high = math.ceil(pos)
    if low == high:
        return sorted_values[low]
    weight = pos - low
    return sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight


def _descriptive_stats(values: list[float], missing: int) -> dict[str, Any]:
    if not values:
        return {"count": 0, "missing": missing}
    ordered = sorted(values)
    q1 = _quantile(ordered, 0.25)
    median = _quantile(ordered, 0.5)
    q3 = _quantile(ordered, 0.75)
    std = statistics.stdev(values) if len(values) > 1 else 0.0
    return {
        "count": len(values),
        "missing": missing,
        "sum": round(sum(values), 6),
        "mean": round(statistics.mean(values), 6),
        "median": round(median, 6),
        "std": round(std, 6),
        "q1": round(q1, 6),
        "q3": round(q3, 6),
        "iqr": round(q3 - q1, 6),
        "min": round(ordered[0], 6),
        "max": round(ordered[-1], 6),
    }


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    mx = statistics.mean(xs)
    my = statistics.mean(ys)
    dx = [x - mx for x in xs]
    dy = [y - my for y in ys]
    denom_x = math.sqrt(sum(v * v for v in dx))
    denom_y = math.sqrt(sum(v * v for v in dy))
    if denom_x == 0.0 or denom_y == 0.0:
        return None
    return round(sum(a * b for a, b in zip(dx, dy)) / (denom_x * denom_y), 6)


_UNIT_GROUPS = (
    {"b", "byte", "bytes", "kb", "kilobyte", "kilobytes", "mb", "megabyte", "megabytes", "gb", "gigabyte", "gigabytes"},
    {"ms", "millisecond", "milliseconds", "s", "sec", "second", "seconds", "min", "minute", "minutes", "h", "hr", "hour", "hours"},
    {"mm", "cm", "m", "meter", "meters", "km", "kilometer", "kilometers"},
)


def is_trivial_correlation_pair(col_a: str, col_b: str, pearson_r: float | None) -> bool:
    """Return True for unit-conversion or exact collinear pairs (e.g. bytes vs kb, r = 1.0)."""
    if pearson_r is None or abs(abs(pearson_r) - 1.0) > 1e-4:
        return False
    a = col_a.strip().lower()
    b = col_b.strip().lower()
    if a == b:
        return True
    return any(a in group and b in group for group in _UNIT_GROUPS)


def welch_t_test(group_a: list[float], group_b: list[float]) -> dict[str, Any] | None:
    """Compute Welch two-sample t-test, 95% CI, and Cohen's d (F13.5)."""
    n_a, n_b = len(group_a), len(group_b)
    if n_a < 2 or n_b < 2:
        return None
    mean_a = statistics.mean(group_a)
    mean_b = statistics.mean(group_b)
    var_a = statistics.variance(group_a)
    var_b = statistics.variance(group_b)
    mean_diff = mean_a - mean_b
    se_sq = (var_a / n_a) + (var_b / n_b)
    if se_sq <= 0.0:
        return {
            "n_a": n_a,
            "n_b": n_b,
            "mean_a": round(mean_a, 6),
            "mean_b": round(mean_b, 6),
            "mean_diff": round(mean_diff, 6),
            "ci95_low": round(mean_diff, 6),
            "ci95_high": round(mean_diff, 6),
            "t_stat": 0.0,
            "df": float(n_a + n_b - 2),
            "p_value": 1.0,
            "cohens_d": 0.0,
            "p_method": "degenerate_zero_variance",
        }
    se = math.sqrt(se_sq)
    t_stat = mean_diff / se
    denom = ((var_a / n_a) ** 2) / (n_a - 1) + ((var_b / n_b) ** 2) / (n_b - 1)
    df = (se_sq ** 2) / denom if denom > 0.0 else float(n_a + n_b - 2)
    pooled_var = (((n_a - 1) * var_a) + ((n_b - 1) * var_b)) / (n_a + n_b - 2)
    cohens_d = mean_diff / math.sqrt(pooled_var) if pooled_var > 0.0 else 0.0
    p_method = "normal_approx"
    t_crit = 1.96
    try:
        from scipy import stats as scipy_stats  # type: ignore[import-not-found]
        p_val = float(2.0 * scipy_stats.t.sf(abs(t_stat), df))
        t_crit = float(scipy_stats.t.ppf(0.975, df))
        p_method = "scipy_t"
    except Exception:
        p_val = math.erfc(abs(t_stat) / math.sqrt(2.0))
    return {
        "n_a": n_a,
        "n_b": n_b,
        "mean_a": round(mean_a, 6),
        "mean_b": round(mean_b, 6),
        "mean_diff": round(mean_diff, 6),
        "ci95_low": round(mean_diff - t_crit * se, 6),
        "ci95_high": round(mean_diff + t_crit * se, 6),
        "t_stat": round(t_stat, 6),
        "df": round(df, 4),
        "p_value": round(p_val, 6),
        "cohens_d": round(cohens_d, 6),
        "p_method": p_method,
    }


def analyze_dataset(dataset: dict[str, Any]) -> dict[str, Any]:
    """Compute descriptive stats, correlations, and group summaries for a loaded dataset."""
    rows: list[dict[str, Any]] = dataset.get("rows", [])
    columns: dict[str, str] = dataset.get("columns", {})
    numeric_cols = [col for col, col_type in columns.items() if col_type == "numeric"]
    categorical_cols = [col for col, col_type in columns.items() if col_type in {"categorical", "boolean"}]
    primary_col = dataset.get("primary_numeric_column") or (numeric_cols[0] if numeric_cols else None)

    descriptive: dict[str, dict[str, Any]] = {}
    summary_rows: list[dict[str, Any]] = []
    for col in numeric_cols:
        vals = [float(row[col]) for row in rows if row.get(col) is not None]
        missing = len(rows) - len(vals)
        stats = _descriptive_stats(vals, missing)
        descriptive[col] = stats
        if stats["count"] > 0:
            summary_rows.append({
                "column": col,
                "count": stats["count"],
                "mean": stats["mean"],
                "median": stats["median"],
                "std": stats["std"],
                "iqr": stats["iqr"],
                "min": stats["min"],
                "max": stats["max"],
            })

    correlations: dict[str, float | None] = {}
    correlation_rows: list[dict[str, Any]] = []
    skipped_trivial_correlations: list[str] = []
    for i, col_a in enumerate(numeric_cols):
        for col_b in numeric_cols[i + 1:]:
            pairs = [
                (float(row[col_a]), float(row[col_b]))
                for row in rows
                if row.get(col_a) is not None and row.get(col_b) is not None
            ]
            r = _pearson([p[0] for p in pairs], [p[1] for p in pairs])
            key = f"{col_a}__{col_b}"
            correlations[key] = r
            if is_trivial_correlation_pair(col_a, col_b, r):
                skipped_trivial_correlations.append(key)
                continue
            correlation_rows.append({
                "pair": f"{col_a} vs {col_b}",
                "n": len(pairs),
                "pearson_r": r if r is not None else "n/a",
            })

    group_summaries: dict[str, dict[str, dict[str, Any]]] = {}
    group_rows: list[dict[str, Any]] = []
    primary_group_col: str | None = None
    for cat_col in categorical_cols:
        buckets: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            raw_key = row.get(cat_col)
            label = "(missing)" if raw_key is None else str(raw_key)
            buckets.setdefault(label, []).append(row)
        if not (1 <= len(buckets) <= 20):
            continue
        if primary_group_col is None:
            primary_group_col = cat_col
        col_summary: dict[str, dict[str, Any]] = {}
        for group_label in sorted(buckets):
            group_items = buckets[group_label]
            means: dict[str, float] = {}
            for num_col in numeric_cols:
                vals = [float(item[num_col]) for item in group_items if item.get(num_col) is not None]
                if vals:
                    means[num_col] = round(statistics.mean(vals), 6)
            col_summary[group_label] = {"count": len(group_items), "numeric_means": means}
            if cat_col == primary_group_col:
                row_entry: dict[str, Any] = {
                    "group_column": cat_col,
                    "group": group_label,
                    "count": len(group_items),
                }
                for num_col in numeric_cols:
                    row_entry[f"mean_{num_col}"] = means.get(num_col, "n/a")
                group_rows.append(row_entry)
        group_summaries[cat_col] = col_summary

    inferential_tests: list[dict[str, Any]] = []
    inferential_rows: list[dict[str, Any]] = []
    if primary_group_col and primary_col:
        grouped_vals: dict[str, list[float]] = {}
        for row in rows:
            g = row.get(primary_group_col)
            v = row.get(primary_col)
            if g is not None and v is not None:
                grouped_vals.setdefault(str(g), []).append(float(v))
        if len(grouped_vals) == 2:
            g_a, g_b = sorted(grouped_vals.keys())
            wt = welch_t_test(grouped_vals[g_a], grouped_vals[g_b])
            if wt is not None:
                entry = {
                    "group_column": primary_group_col,
                    "metric_column": primary_col,
                    "group_a": g_a,
                    "group_b": g_b,
                    **wt,
                }
                inferential_tests.append(entry)
                inferential_rows.append({
                    "comparison": f"{g_a} vs {g_b} ({primary_col})",
                    "mean_diff": entry["mean_diff"],
                    "ci95": f"[{entry['ci95_low']}, {entry['ci95_high']}]",
                    "t_stat": entry["t_stat"],
                    "p_value": entry["p_value"],
                    "cohens_d": entry["cohens_d"],
                })

    result: dict[str, Any] = {
        "row_count": len(rows),
        "column_count": len(columns),
        "primary_numeric_column": primary_col,
        "primary_group_column": primary_group_col,
        "descriptive": descriptive,
        "correlations": correlations,
        "group_summaries": group_summaries,
        "summary_rows": summary_rows,
        "correlation_rows": correlation_rows,
        "skipped_trivial_correlations": skipped_trivial_correlations,
        "group_rows": group_rows,
        "inferential_tests": inferential_tests,
        "inferential_rows": inferential_rows,
    }
    if primary_col and primary_col in descriptive and descriptive[primary_col]["count"] > 0:
        primary_stats = descriptive[primary_col]
        for key in ("count", "sum", "mean", "min", "max"):
            result[key] = primary_stats[key]
    else:
        result["count"] = len(rows)
    return result
