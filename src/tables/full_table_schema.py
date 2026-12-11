"""Typed sparse V2 tables and independent reconstruction of V1 column metrics."""

from __future__ import annotations

from collections import Counter
from typing import Any

import pyarrow as pa

from src.data.column_extractor import extract_table
from src.data.dataset_reader import JsonLine
from src.data.preprocessing import normalize_value


def required(name: str, kind: pa.DataType) -> pa.Field:
    return pa.field(name, kind, nullable=False)


def items(kind: pa.DataType) -> pa.ListType:
    return pa.list_(required("element", kind))


STRING = pa.string()
INTEGER = pa.int64()
LINK = pa.struct([("href", STRING), ("title", STRING), ("link_blue", pa.bool_())])
CELL_METADATA = pa.struct([
    ("class_name", STRING), ("type", STRING), ("rows", items(LINK)),
])
CELL = pa.struct([
    required("row_index", INTEGER), ("text", STRING),
    required("is_header", pa.bool_()), required("text_status", STRING),
    required("cell_metadata", CELL_METADATA),
])
COLUMN = pa.struct([
    required("column_index", INTEGER), required("column_id", STRING),
    ("header", STRING), ("is_key_column", pa.bool_()), required("cells", items(CELL)),
])
TABLE_METADATA = pa.struct([
    ("class_name", STRING), ("type", STRING), ("classe", STRING),
    ("begin_index", STRING), ("end_index", STRING), ("headers_cleaned", items(STRING)),
])
FULL_TABLE_SCHEMA = pa.schema([
    required("table_id", STRING), ("source", STRING), ("reference_context", STRING),
    required("line_number", INTEGER), required("byte_offset", INTEGER),
    required("source_line_sha256", STRING), required("row_count", INTEGER),
    required("column_count", INTEGER), ("key_column", INTEGER),
    required("issues", items(STRING)), required("table_metadata", TABLE_METADATA),
    required("columns", items(COLUMN)),
])
CATALOG_COLUMN = pa.struct([
    required("column_index", INTEGER), required("column_id", STRING),
    ("header", STRING), required("distinct_count", INTEGER),
])
CATALOG_SCHEMA = pa.schema([
    required("table_id", STRING), ("source", STRING), ("reference_context", STRING),
    required("row_count", INTEGER), required("column_count", INTEGER),
    required("issues", items(STRING)), required("columns", items(CATALOG_COLUMN)),
    required("row_group", INTEGER), required("row_in_group", INTEGER),
])

TABLE_FIELDS = {
    "_id", "id", "className", "referenceContext", "cells", "beginIndex", "endIndex",
    "type", "classe", "maxDimensions", "headersCleaned", "keyColumn",
}
CELL_FIELDS = {"Coordinates", "isHeader", "cleanedText", "className", "type", "Rows", "innerHTML"}


def _known_keys(value: dict, allowed: set[str], context: str) -> None:
    if extra := value.keys() - allowed:
        raise ValueError(f"Unsupported metadata in {context}: {sorted(extra)}")


def _string(value: Any, context: str) -> str | None:
    if value is not None:
        if not isinstance(value, str):
            raise ValueError(f"Expected string metadata: {context}")
        value.encode("utf-8", errors="strict")
    return value


def text_status(cell: dict) -> str:
    """Classify text presence separately from header flags, without changing text."""
    if "cleanedText" not in cell:
        return "missing_field"
    if cell["cleanedText"] is None:
        return "json_null"
    return "present" if cell["cleanedText"].strip() else "blank"


def table_metadata(raw: dict) -> dict:
    _known_keys(raw, TABLE_FIELDS, "table")
    headers = raw.get("headersCleaned")
    if headers is not None:
        if not isinstance(headers, list) or any(not isinstance(s, str) for s in headers):
            raise ValueError("Expected list<string> metadata: headersCleaned")
        for item in headers:
            item.encode("utf-8", errors="strict")
    return {
        **{new: _string(raw.get(old), old) for old, new in [
            ("className", "class_name"), ("type", "type"), ("classe", "classe"),
            ("beginIndex", "begin_index"), ("endIndex", "end_index"),
        ]},
        "headers_cleaned": headers,
    }


def cell_metadata(raw: dict) -> dict:
    _known_keys(raw, CELL_FIELDS, "cell")
    rows = raw.get("Rows")
    links = None
    if rows is not None:
        if not isinstance(rows, list):
            raise ValueError("Expected list metadata: Rows")
        links = []
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("Expected object metadata: Rows element")
            _known_keys(row, {"Href", "Title", "LinkBlue"}, "Rows element")
            blue = row.get("LinkBlue")
            if blue is not None and type(blue) is not bool:
                raise ValueError("Expected boolean metadata: LinkBlue")
            links.append({"href": _string(row.get("Href"), "Href"),
                          "title": _string(row.get("Title"), "Title"), "link_blue": blue})
    return {"class_name": _string(raw.get("className"), "cell.className"),
            "type": _string(raw.get("type"), "cell.type"), "rows": links}


def project_table(line: JsonLine, *, max_columns: int = 100000) -> tuple[dict, list[dict]]:
    """Project one accepted record; structural validity remains the V1 contract."""
    diagnostic, columns = extract_table(line, max_columns=max_columns)
    if not diagnostic["accepted"]:
        raise ValueError(f"Invalid V1 table at line {line.line_number}: {diagnostic['issues']}")
    return project_accepted(line, diagnostic, columns), columns


def project_accepted(line: JsonLine, diagnostic: dict, columns: list[dict]) -> dict:
    """Reuse the validated extraction when building both views in one pass."""
    raw = line.record
    key = raw.get("keyColumn")
    if key is not None and type(key) is not int:
        raise ValueError("Expected integer metadata: keyColumn")
    result = {name: diagnostic[name] for name in (
        "table_id", "source", "line_number", "byte_offset", "source_line_sha256",
        "row_count", "column_count", "issues",
    )}
    result.update(reference_context=_string(raw.get("referenceContext"), "referenceContext"),
                  key_column=key, table_metadata=table_metadata(raw), columns=[])
    for column in columns:
        result["columns"].append({name: column[name] for name in (
            "column_index", "column_id", "header", "is_key_column",
        )} | {"cells": []})
    for cell in raw["cells"]:
        index = cell["Coordinates"]["column"]
        result["columns"][index]["cells"].append({
            "row_index": cell["Coordinates"]["row"], "text": cell.get("cleanedText"),
            "is_header": cell["isHeader"], "text_status": text_status(cell),
            "cell_metadata": cell_metadata(cell),
        })
    for column in result["columns"]:
        column["cells"].sort(key=lambda c: c["row_index"])
    return result


def column_metrics(table: dict, column: dict) -> dict:
    """Reconstruct all M2 fields from persisted cells, without V1 extraction counts."""
    cells = column["cells"]
    headers, values = [], []
    nulls: Counter[str] = Counter()
    for cell in cells:
        value = normalize_value(cell["text"])
        if cell["is_header"]:
            if value is not None:
                headers.append(value)
        elif value is not None:
            values.append(value)
        else:
            nulls[cell["text_status"]] += 1
    distinct = sorted(set(values))
    lengths = [len(v.encode("utf-8")) for v in distinct]
    absent = table["row_count"] - len(cells)
    key = table["key_column"]
    key_valid = key is not None and 0 <= key < table["column_count"]
    return {
        "table_id": table["table_id"], "column_id": column["column_id"],
        "source": table["source"], "header": " | ".join(headers) or None,
        "line_number": table["line_number"], "column_index": column["column_index"],
        "row_count": table["row_count"], "header_count": sum(c["is_header"] for c in cells),
        "missing_cell_count": absent, "null_count": absent + sum(nulls.values()),
        "non_null_count": len(values), "distinct_count": len(distinct),
        "distinct_value_utf8_bytes": sum(lengths), "missing_text_count": nulls["missing_field"],
        "json_null_count": nulls["json_null"], "blank_count": nulls["blank"],
        "max_value_utf8_bytes": max(lengths, default=0),
        "overlong_value_count": sum(n > 32766 for n in lengths), "values": distinct,
        "is_key_column": column["column_index"] == key if key_valid else None,
    }


def audit_raw(table: dict, line: JsonLine) -> None:
    """Check every original coordinate directly against the persisted representation."""
    raw = line.record
    if table["table_id"] != raw["_id"]["$oid"] or table["source"] != raw.get("id"):
        raise ValueError("Raw table identity mismatch")
    for name, expected in {"line_number": line.line_number, "byte_offset": line.byte_offset,
                           "source_line_sha256": line.sha256,
                           "row_count": raw["maxDimensions"]["row"] + 1,
                           "column_count": raw["maxDimensions"]["column"] + 1,
                           "reference_context": raw.get("referenceContext"),
                           "key_column": raw.get("keyColumn"),
                           "table_metadata": table_metadata(raw)}.items():
        if table[name] != expected:
            raise ValueError(f"Raw table field mismatch: {name}")
    if [c["column_index"] for c in table["columns"]] != list(range(table["column_count"])):
        raise ValueError("Missing, duplicate or unordered columns")
    original = {(c["Coordinates"]["column"], c["Coordinates"]["row"]): c for c in raw["cells"]}
    seen = set()
    for col in table["columns"]:
        if col["column_id"] != f"mentor:{table['table_id']}:{col['column_index']}":
            raise ValueError("Unstable column ID")
        previous = -1
        for cell in col["cells"]:
            position = col["column_index"], cell["row_index"]
            if cell["row_index"] <= previous or position not in original:
                raise ValueError("Unexpected, duplicate or unordered cell coordinate")
            previous = cell["row_index"]
            source = original[position]
            if (cell["text"] != source.get("cleanedText")
                    or cell["is_header"] != source["isHeader"]
                    or cell["text_status"] != text_status(source)
                    or cell["cell_metadata"] != cell_metadata(source)):
                raise ValueError(f"Raw cell mismatch at {position}")
            seen.add(position)
    if len(seen) != len(raw["cells"]):
        raise ValueError("Lost raw cells")


def catalog_row(table: dict, metrics: list[dict], group: int, index: int) -> dict:
    return {name: table[name] for name in (
        "table_id", "source", "reference_context", "row_count", "column_count", "issues",
    )} | {"row_group": group, "row_in_group": index, "columns": [
        {name: c[name] for name in ("column_index", "column_id", "header", "distinct_count")}
        for c in metrics
    ]}
