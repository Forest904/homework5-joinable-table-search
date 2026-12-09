"""Extract exact search columns using the M1 coordinate/header contract."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from src.data.dataset_reader import JsonLine
from src.data.discovery import inspect_table
from src.data.preprocessing import normalize_value

ID_VERSION = "mentor-oid-column-v1"
TERM_LIMIT_BYTES = 32766  # Diagnostic only: long terms are retained for M3 validation.


def extract_table(line: JsonLine, *, max_columns: int = 100000) -> tuple[dict, list[dict]]:
    """Return table diagnostics and every column, including empty columns.

    Structurally invalid records yield diagnostics and no search columns. Duplicate
    table IDs are handled globally by the pipeline, never by choosing a first row.
    """
    record = line.record
    if isinstance(record, dict):
        dimensions = record.get("maxDimensions")
        width = dimensions.get("column") if isinstance(dimensions, dict) else None
        if type(width) is int and width >= max_columns:
            raise ValueError("Table exceeds max_columns resource budget; run stopped")
    profile = inspect_table(record) if line.error is None else {
        "record_id": None, "valid_structure": False, "issues": ["malformed_json"],
        "counts": {}, "columns": [],
    }
    issues = list(profile["issues"])
    source = record.get("id") if isinstance(record, dict) else None
    oid = profile.get("record_id")
    for value in (source, oid):
        if value is not None:
            try:
                if not isinstance(value, str):
                    raise ValueError("Non-string metadata")
                value.encode("utf-8")
            except (ValueError, UnicodeEncodeError):
                issues.append("invalid_metadata")
    metadata_invalid = "invalid_metadata" in issues
    # Keep a valid ID even if unrelated metadata is invalid: global duplicate
    # detection must also see IDs on rejected records.
    def safe_metadata(value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        try:
            value.encode("utf-8")
            return value
        except UnicodeEncodeError:
            return None
    counts = profile["counts"]
    table = {
        "line_number": line.line_number, "byte_offset": line.byte_offset,
        "source_line_sha256": line.sha256,
        "table_id": safe_metadata(oid), "source": safe_metadata(source),
        "row_count": profile.get("rows"), "column_count": profile.get("width"),
        "valid_structure": profile["valid_structure"] and not metadata_invalid,
        "accepted": profile["valid_structure"] and not metadata_invalid,
        "issues": sorted(set(issues)), "parse_error": line.error,
        "cell_count": counts.get("cells", 0), "header_count": counts.get("header_cells", 0),
        "blank_text_count": counts.get("blank_text", 0),
        "missing_text_count": counts.get("missing_text_field", 0),
        "json_null_count": counts.get("json_null_text", 0),
        "missing_cell_count": counts.get("unoccupied_coordinates"),
    }
    if not table["accepted"]:
        return table, []
    values: dict[int, set[str]] = defaultdict(set)
    headers: dict[int, list[tuple[int, str]]] = defaultdict(list)
    missing: dict[int, Counter[str]] = defaultdict(Counter)
    for cell in record["cells"]:
        column, row = cell["Coordinates"]["column"], cell["Coordinates"]["row"]
        text = cell.get("cleanedText")
        normalized = normalize_value(text)
        if cell["isHeader"]:
            if normalized is not None:
                headers[column].append((row, normalized))
        elif normalized is not None:
            values[column].add(normalized)
        else:
            kind = ("missing_text_count" if "cleanedText" not in cell else
                    "json_null_count" if text is None else "blank_count")
            missing[column][kind] += 1
    columns = []
    key = record.get("keyColumn")
    key_valid = type(key) is int and 0 <= key < table["column_count"]
    for profile_column in profile["columns"]:
        index = profile_column["column_index"]
        ordered_values = sorted(values[index])
        lengths = [len(value.encode("utf-8")) for value in ordered_values]
        assert len(ordered_values) == profile_column["distinct_count"]
        columns.append({
            **profile_column, "table_id": oid, "column_id": f"mentor:{oid}:{index}",
            "source": source, "line_number": line.line_number,
            "header": " | ".join(text for _, text in sorted(headers[index])) or None,
            "values": ordered_values, "is_key_column": index == key if key_valid else None,
            "missing_text_count": missing[index]["missing_text_count"],
            "json_null_count": missing[index]["json_null_count"],
            "blank_count": missing[index]["blank_count"],
            "max_value_utf8_bytes": max(lengths, default=0),
            "overlong_value_count": sum(length > TERM_LIMIT_BYTES for length in lengths),
        })
    return table, columns
