"""Tests for F6.1 structured dataset loading, validation, and CLI snapshot."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from omniresearch.cli import main as cli_main
from omniresearch.dataset import load_dataset, snapshot_payload


def test_load_csv_infers_types_and_hashes(tmp_path: Path) -> None:
    csv_path = tmp_path / "experiment.csv"
    raw = (
        "date,group,score,passed\n"
        "2026-01-01,baseline,10.5,true\n"
        "2026-01-02,candidate,14.2,false\n"
    )
    csv_path.write_text(raw, encoding="utf-8")

    dataset = load_dataset(csv_path)

    assert dataset["source_name"] == "experiment.csv"
    assert dataset["format"] == "csv"
    assert dataset["sha256"] == hashlib.sha256(csv_path.read_bytes()).hexdigest()
    assert dataset["row_count"] == 2
    assert dataset["columns"] == {
        "date": "datetime",
        "group": "categorical",
        "score": "numeric",
        "passed": "boolean",
    }
    assert dataset["primary_numeric_column"] == "score"
    assert dataset["numeric_values"] == [10.5, 14.2]
    assert dataset["rows"][0]["passed"] is True
    assert dataset["rows"][1]["score"] == 14.2

    snapshot = snapshot_payload(dataset)
    assert "raw_bytes" not in snapshot
    assert snapshot["sha256"] == dataset["sha256"]


def test_load_json_dataset(tmp_path: Path) -> None:
    json_path = tmp_path / "metrics.json"
    rows = [
        {"run": "a", "accuracy": 0.81},
        {"run": "b", "accuracy": 0.87},
    ]
    json_path.write_text(json.dumps(rows), encoding="utf-8")

    dataset = load_dataset(json_path)

    assert dataset["format"] == "json"
    assert dataset["row_count"] == 2
    assert dataset["columns"] == {"run": "categorical", "accuracy": "numeric"}
    assert dataset["numeric_values"] == [0.81, 0.87]


def test_load_dataset_rejects_invalid_inputs(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path / "missing.csv")

    bad_ext = tmp_path / "notes.txt"
    bad_ext.write_text("hello", encoding="utf-8")
    with pytest.raises(ValueError, match="unsupported dataset format"):
        load_dataset(bad_ext)

    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_dataset(empty_csv)

    header_only = tmp_path / "header_only.csv"
    header_only.write_text("a,b\n", encoding="utf-8")
    with pytest.raises(ValueError, match="at least one data row"):
        load_dataset(header_only)

    bad_json = tmp_path / "bad.json"
    bad_json.write_text('{"not": "a list"}', encoding="utf-8")
    with pytest.raises(ValueError, match="non-empty array"):
        load_dataset(bad_json)

    nan_csv = tmp_path / "nan.csv"
    nan_csv.write_text("x\n1.0\nnan\n", encoding="utf-8")
    # "nan" is non-finite, so column falls back to categorical rather than silently entering numeric_values
    ds = load_dataset(nan_csv)
    assert ds["columns"]["x"] == "categorical"
    assert ds["numeric_values"] == []


def test_cli_rejects_both_data_and_data_file(tmp_path: Path) -> None:
    csv_path = tmp_path / "d.csv"
    csv_path.write_text("v\n1\n2\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        cli_main(["--mode", "paper", "--data", "1,2", "--data-file", str(csv_path)])
    assert exc.value.code == 2


def test_cli_paper_with_data_file_writes_snapshot_and_table(tmp_path: Path) -> None:
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text("label,value\nA,2.5\nB,5.0\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    code = cli_main([
        "--mode",
        "paper",
        "--topic",
        "Dataset test",
        "--run-id",
        "ds-run",
        "--output",
        str(out_dir),
        "--data-file",
        str(csv_path),
        "--formats",
        "md,tex,pdf",
    ])

    assert code == 0
    run_dir = out_dir / "ds-run"
    snapshot_file = run_dir / "data" / "dataset_snapshot.json"
    input_copy = run_dir / "data" / "input.csv"
    table_csv = run_dir / "figures" / "table.csv"

    assert snapshot_file.is_file()
    assert input_copy.read_bytes() == csv_path.read_bytes()
    snapshot = json.loads(snapshot_file.read_text(encoding="utf-8"))
    assert snapshot["sha256"] == hashlib.sha256(csv_path.read_bytes()).hexdigest()
    assert snapshot["columns"] == {"label": "categorical", "value": "numeric"}
    assert "label,value" in table_csv.read_text(encoding="utf-8")
