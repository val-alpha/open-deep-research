"""Multi-figure generation for structured datasets (F6.3)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .tools import _FIGURE_LOCK


def _save_figure(figure: Any, base_path: Path) -> dict[str, str]:
    saved: dict[str, str] = {}
    for suffix in (".svg", ".pdf", ".png"):
        target = base_path.with_suffix(suffix)
        with _FIGURE_LOCK:
            figure.savefig(target)
        saved[suffix.lstrip(".")] = f"figures/{target.name}"
    return saved


def _reproduction_script(dataset_name: str, figure_names: list[str]) -> str:
    names_literal = json.dumps(figure_names)
    return "\n".join([
        "from pathlib import Path",
        "",
        f"DATASET_NAME = {json.dumps(dataset_name)}",
        f"FIGURES = {names_literal}",
        "DATA_DIR = Path(__file__).resolve().parent.parent / 'data'",
        "FIGURES_DIR = Path(__file__).resolve().parent",
        "",
        "def main() -> None:",
        "    from omniresearch.analysis import analyze_dataset",
        "    from omniresearch.dataset import load_dataset",
        "    from omniresearch.figures import make_dataset_figures",
        "    dataset = load_dataset(DATA_DIR / DATASET_NAME)",
        "    metrics = analyze_dataset(dataset)",
        "    make_dataset_figures(dataset, metrics, FIGURES_DIR)",
        "",
        "if __name__ == '__main__':",
        "    main()",
        "",
    ])


def make_dataset_figures(
    dataset: dict[str, Any],
    metrics: dict[str, Any],
    figures_dir: str | Path,
    *,
    topic: str = "OmniResearch dataset",
) -> list[dict[str, Any]]:
    """Generate multiple publication figures matched to dataset column types."""
    out_dir = Path(figures_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = dataset.get("rows", [])
    columns: dict[str, str] = dataset.get("columns", {})
    numeric_cols = [col for col, col_type in columns.items() if col_type == "numeric"]
    primary_col = metrics.get("primary_numeric_column") or (numeric_cols[0] if numeric_cols else None)
    if not primary_col:
        return []

    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    primary_values = [float(row[primary_col]) for row in rows if row.get(primary_col) is not None]
    if not primary_values:
        return []

    generated: list[dict[str, Any]] = []
    specs_to_build: list[tuple[str, str, str]] = [
        ("figure_trend", "line", f"Trend of {primary_col} for {topic}"),
        ("figure_histogram", "histogram", f"Distribution of {primary_col} for {topic}"),
    ]

    primary_group_col = metrics.get("primary_group_column")
    group_map = metrics.get("group_summaries", {}).get(primary_group_col, {}) if primary_group_col else {}
    if primary_group_col and group_map:
        specs_to_build.append(
            ("figure_bar", "bar", f"Mean {primary_col} by {primary_group_col} for {topic}")
        )

    from .analysis import is_trivial_correlation_pair

    skipped_trivial = set(metrics.get("skipped_trivial_correlations") or [])
    second_num_col = None
    for candidate in numeric_cols[1:]:
        pair_key = f"{primary_col}__{candidate}"
        rev_key = f"{candidate}__{primary_col}"
        r_val = (metrics.get("correlations") or {}).get(pair_key)
        if r_val is None:
            r_val = (metrics.get("correlations") or {}).get(rev_key)
        if pair_key in skipped_trivial or rev_key in skipped_trivial or is_trivial_correlation_pair(primary_col, candidate, r_val):
            continue
        second_num_col = candidate
        break
    if second_num_col:
        specs_to_build.append(
            ("figure_scatter", "scatter", f"Relationship between {primary_col} and {second_num_col}")
        )

    script_name = "reproduce_figures.py"
    for name, kind, caption in specs_to_build:
        figure = Figure(figsize=(6.4, 3.6))
        FigureCanvasAgg(figure)
        axis = figure.add_subplot(111)

        if kind == "line":
            axis.plot(range(1, len(primary_values) + 1), primary_values, marker="o")
            axis.set_xlabel("Observation index")
            axis.set_ylabel(primary_col.replace("_", " ").capitalize())
            axis.set_title(f"{primary_col.replace('_', ' ').title()} Trend")
        elif kind == "histogram":
            bins = min(10, max(2, len(set(primary_values))))
            axis.hist(primary_values, bins=bins, edgecolor="white")
            axis.set_xlabel(primary_col.replace("_", " ").capitalize())
            axis.set_ylabel("Frequency")
            axis.set_title(f"{primary_col.replace('_', ' ').title()} Distribution")
        elif kind == "bar":
            labels = list(group_map.keys())
            means = [
                float(group_map[label]["numeric_means"].get(primary_col, 0.0))
                for label in labels
            ]
            axis.bar(labels, means)
            axis.set_xlabel(primary_group_col.replace("_", " ").capitalize())
            axis.set_ylabel(f"Mean {primary_col.replace('_', ' ')}")
            axis.set_title(
                f"Mean {primary_col.replace('_', ' ').title()} by {primary_group_col.replace('_', ' ').title()}"
            )
            if len(labels) > 4:
                axis.tick_params(axis="x", rotation=25)
        elif kind == "scatter" and second_num_col:
            pairs = [
                (float(row[primary_col]), float(row[second_num_col]))
                for row in rows
                if row.get(primary_col) is not None and row.get(second_num_col) is not None
            ]
            if not pairs:
                continue
            axis.scatter([p[0] for p in pairs], [p[1] for p in pairs])
            axis.set_xlabel(primary_col.replace("_", " ").capitalize())
            axis.set_ylabel(second_num_col.replace("_", " ").capitalize())
            axis.set_title(
                f"{primary_col.replace('_', ' ').title()} vs {second_num_col.replace('_', ' ').title()}"
            )

        figure.tight_layout()
        paths = _save_figure(figure, out_dir / name)
        metadata = {
            "id": name,
            "kind": kind,
            "label": f"fig:{name}",
            "caption": caption,
            "path": paths["svg"],
            "pdf": paths["pdf"],
            "png": paths["png"],
            "script_path": f"figures/{script_name}",
            "data_artifact": "data/dataset_snapshot.json",
        }
        (out_dir / f"{name}.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        generated.append(metadata)

    input_name = f"input.{dataset.get('format', 'csv')}"
    (out_dir / script_name).write_text(
        _reproduction_script(input_name, [item["id"] for item in generated]),
        encoding="utf-8",
    )
    (out_dir / "figures_index.json").write_text(json.dumps(generated, indent=2), encoding="utf-8")
    return generated
