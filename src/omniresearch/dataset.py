"""Structured dataset loading, schema validation, and column type inference (F6.1)."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from io import StringIO
from pathlib import Path
from typing import Any

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?$")
_BOOL_VALUES = {"true", "false"}


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


def _try_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
        return number if math.isfinite(number) else None
    return None


def _try_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in _BOOL_VALUES:
            return lowered == "true"
    return None


def _infer_column_type(values: list[Any]) -> str:
    non_missing = [value for value in values if not _is_missing(value)]
    if not non_missing:
        return "empty"
    if all(_try_bool(value) is not None for value in non_missing):
        return "boolean"
    if all(_try_float(value) is not None for value in non_missing):
        return "numeric"
    if all(isinstance(value, str) and bool(_ISO_DATE_RE.match(value.strip())) for value in non_missing):
        return "datetime"
    return "categorical"


def _coerce_value(value: Any, column_type: str) -> Any:
    if _is_missing(value):
        return None
    if column_type == "boolean":
        parsed = _try_bool(value)
        return parsed if parsed is not None else value
    if column_type == "numeric":
        parsed = _try_float(value)
        return parsed if parsed is not None else value
    if isinstance(value, str):
        return value.strip()
    return value


def _parse_csv(text: str) -> tuple[list[str], list[dict[str, Any]]]:
    reader = csv.DictReader(StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV dataset must include a header row")
    headers = [name.strip() for name in reader.fieldnames]
    if any(not name for name in headers):
        raise ValueError("CSV dataset header contains an empty column name")
    if len(headers) != len(set(headers)):
        raise ValueError("CSV dataset header contains duplicate column names")
    rows: list[dict[str, Any]] = []
    for raw_row in reader:
        if None in raw_row:
            raise ValueError("CSV row has more columns than header")
        row = {name: raw_row.get(orig) for orig, name in zip(reader.fieldnames, headers)}
        if all(_is_missing(val) for val in row.values()):
            continue
        rows.append(row)
    if not rows:
        raise ValueError("CSV dataset must contain at least one data row")
    return headers, rows


def _parse_json(text: str) -> tuple[list[str], list[dict[str, Any]]]:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON dataset: {exc}") from exc
    if not isinstance(payload, list) or not payload:
        raise ValueError("JSON dataset must be a non-empty array of row objects")
    rows: list[dict[str, Any]] = []
    headers: list[str] = []
    seen: set[str] = set()
    for index, item in enumerate(payload):
        if not isinstance(item, dict):
            raise ValueError(f"JSON dataset row {index} must be an object")
        for key in item.keys():
            if not isinstance(key, str) or not key.strip():
                raise ValueError(f"JSON dataset row {index} has an invalid column name")
            if key not in seen:
                seen.add(key)
                headers.append(key)
        rows.append(dict(item))
    if not headers:
        raise ValueError("JSON dataset rows must contain at least one column")
    return headers, rows


def load_dataset(path: str | Path, *, numeric_column: str | None = None) -> dict[str, Any]:
    """Load, validate, and profile a CSV or JSON dataset for pipeline runs."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"dataset file not found: {source}")
    suffix = source.suffix.lower()
    if suffix not in {".csv", ".json"}:
        raise ValueError(f"unsupported dataset format '{suffix}'; use .csv or .json")
    raw_bytes = source.read_bytes()
    if not raw_bytes:
        raise ValueError("dataset file is empty")
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("dataset file must be valid UTF-8") from exc
    if suffix == ".csv":
        headers, raw_rows = _parse_csv(text)
        data_format = "csv"
    else:
        headers, raw_rows = _parse_json(text)
        data_format = "json"

    columns: dict[str, str] = {}
    for col in headers:
        columns[col] = _infer_column_type([row.get(col) for row in raw_rows])

    rows = [
        {col: _coerce_value(row.get(col), columns[col]) for col in headers}
        for row in raw_rows
    ]

    numeric_columns = [col for col, col_type in columns.items() if col_type == "numeric"]
    if numeric_column is not None:
        if numeric_column not in columns:
            raise ValueError(f"numeric column '{numeric_column}' not found in dataset")
        if columns[numeric_column] != "numeric":
            raise ValueError(f"column '{numeric_column}' is not numeric")
        primary_numeric_column: str | None = numeric_column
    else:
        primary_numeric_column = numeric_columns[0] if numeric_columns else None

    numeric_values: list[float] = []
    if primary_numeric_column is not None:
        for row in rows:
            value = row.get(primary_numeric_column)
            if value is None:
                continue
            if not math.isfinite(float(value)):
                raise ValueError(f"non-finite numeric value in column '{primary_numeric_column}'")
            numeric_values.append(float(value))

    return {
        "source_name": source.name,
        "format": data_format,
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "row_count": len(rows),
        "columns": columns,
        "primary_numeric_column": primary_numeric_column,
        "numeric_values": numeric_values,
        "rows": rows,
        "raw_bytes": raw_bytes,
    }


def snapshot_payload(dataset: dict[str, Any]) -> dict[str, Any]:
    """Return a JSON-serializable dataset snapshot without raw file bytes."""
    return {
        "source_name": dataset["source_name"],
        "format": dataset["format"],
        "sha256": dataset["sha256"],
        "row_count": dataset["row_count"],
        "columns": dataset["columns"],
        "primary_numeric_column": dataset["primary_numeric_column"],
        "rows": dataset["rows"],
    }
