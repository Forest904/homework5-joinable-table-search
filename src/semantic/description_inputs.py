"""Build the typed, reusable input for offline Ollama descriptions."""
import argparse
from itertools import groupby
import json
from pathlib import Path
import time
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq

from src.lexical.generation import read_manifest, write_json
from src.lexical.indexes import parquet_rows
from src.semantic.descriptions import (INPUT_VERSION, canonical, column_profile, compact, coverage,
                                       coverage_counts, data_value, file_digest, inputs, prepared_blocks)

TEXT = pa.string()
NUMBER = pa.int64()
COLUMN = pa.struct([
    ("column_id", TEXT), ("column_index", NUMBER), ("header", TEXT), ("type", TEXT),
    ("is_key_column", pa.bool_()), ("date_min", TEXT), ("date_max", TEXT),
])
EXAMPLE = pa.struct([("row_index", NUMBER), ("values", pa.list_(TEXT))])
BLOCK = pa.struct([("start", NUMBER), ("examples", pa.list_(EXAMPLE))])
LEGACY_BLOCK = pa.struct([("context", TEXT), ("headers", pa.list_(TEXT)), ("rows", pa.list_(pa.list_(TEXT)))])
SCHEMA = pa.schema([
    ("table_id", TEXT), ("row_count", NUMBER), ("column_count", NUMBER),
    ("has_context", pa.bool_()), ("context", TEXT), ("representative_headers", pa.list_(TEXT)),
    ("status", TEXT), ("skip_reason", TEXT),
    ("data_positions", NUMBER), ("present", NUMBER), ("missing", NUMBER),
    ("columns", pa.list_(COLUMN)), ("blocks", pa.list_(BLOCK)),
    ("legacy_blocks", pa.list_(LEGACY_BLOCK)),
], metadata={b"description_input_version": INPUT_VERSION.encode()})
SOURCE_FILES = ("catalog.parquet", "columns.parquet", "cells.parquet")


def examples(columns):
    rows = {}
    for index, column in enumerate(columns):
        for cell in column["cells"]:
            if (value := data_value(cell)) is not None:
                rows.setdefault(cell["row_index"], [None] * len(columns))[index] = compact(value, 32)
    seen = set()
    selected = []
    for _ in range(5):
        if not rows:
            break

        def score(item):
            position, values = item
            populated = {(index, value) for index, value in enumerate(values) if value is not None}
            return len(populated - seen), len(populated), -position

        position, values = max(rows.items(), key=score)
        if not score((position, values))[0]:
            break
        seen.update((index, value) for index, value in enumerate(values) if value is not None)
        selected.append({"row_index": position, "values": values})
        del rows[position]
    return selected


def prepare(table):
    columns = table["columns"]
    positions, present = coverage_counts(table)
    skipped = coverage(table, (positions, present))
    headers = list(dict.fromkeys(header for column in columns if (header := compact(column["header"], 32))))
    count = min(8, len(headers))
    representative = [headers[i * (len(headers) - 1) // max(1, count - 1)] for i in range(count)]
    profiles = [column_profile(column) for column in columns]
    return {
        "table_id": table["table_id"], "row_count": table["row_count"], "column_count": table["column_count"],
        "has_context": bool(table["reference_context"]), "context": compact(table["reference_context"], 96),
        "representative_headers": representative, "status": "skipped" if skipped else "ready",
        "skip_reason": skipped["reason"] if skipped else None, "data_positions": positions, "present": present,
        "missing": positions - present,
        "columns": [profile | {"header": column["header"], "column_index": column["column_index"]}
                    for profile, column in zip(profiles, columns, strict=True)],
        "blocks": [{"start": start, "examples": examples(columns[start:start+4])}
                   for start in range(0, len(columns), 4)] if not skipped else [],
        "legacy_blocks": [{key: payload[key] for key in ("context", "headers", "rows")}
                          for payload, _ in inputs(table, profiles)] if not skipped else [],
    }


def table_rows(source):
    def groups(filename, fields):
        return groupby(parquet_rows(source / filename, fields), key=lambda row: row["table_id"])

    column_groups = groups("columns.parquet", ["table_id", "column_id", "column_index", "header", "is_key_column"])
    cell_groups = groups("cells.parquet", ["table_id", "column_index", "row_index", "text", "text_status", "is_header"])
    cell_group = next(cell_groups, None)
    for table in parquet_rows(source / "catalog.parquet", ["table_id", "reference_context", "row_count", "column_count"]):
        oid = table["table_id"]
        column_group = next(column_groups, None)
        if column_group is None or column_group[0] != oid:
            raise ValueError(f"Missing columns for {oid}")
        columns = list(column_group[1])
        if [col["column_index"] for col in columns] != list(range(table["column_count"])):
            raise ValueError(f"Invalid columns for {oid}")
        for column in columns:
            column["cells"] = []
        if cell_group and cell_group[0] == oid:
            for cell in cell_group[1]:
                columns[cell["column_index"]]["cells"].append(cell)
            cell_group = next(cell_groups, None)
        yield table | {"columns": columns}
    if next(column_groups, None) or cell_group:
        raise ValueError("Unmatched cells or columns")


def build(source, output):
    source, output = source.resolve(), output.resolve()
    if output == source or output in source.parents:
        raise ValueError("Choose a separate output directory")
    manifest = read_manifest(source)
    identity = {"version": INPUT_VERSION, "snapshot": file_digest(source / "manifest.json"),
                "source_generation": manifest["generation"],
                "source_artifacts": {name: manifest["artifacts"][name]["sha256"] for name in SOURCE_FILES},
                "transform_sha256": file_digest(Path(__file__)),
                "worker_sha256": file_digest(Path(__file__).with_name("descriptions.py")),
                "sampling": {"block_columns": 4, "examples_per_block": 5, "representative_headers": 8}}
    if output.exists():
        saved = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
        if any(saved.get(key) != value for key, value in identity.items()) or (
            file_digest(output / "description_inputs.parquet") != saved["parquet_sha256"]
        ):
            raise ValueError("Existing description inputs are incompatible")
        return saved
    def stamp(name):
        state = (source / name).stat()
        return state.st_size, state.st_mtime_ns

    before = {name: stamp(name) for name in SOURCE_FILES}
    for name in SOURCE_FILES:
        if file_digest(source / name) != identity["source_artifacts"][name]:
            raise ValueError(f"Source digest differs from the snapshot for {name}")
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.with_name(f".{output.name}.{uuid4().hex}")
    staging.mkdir()
    target = staging / "description_inputs.parquet"
    started = time.perf_counter()
    totals = {"ready": 0, "skipped": 0}
    reasons = {}
    batch, size = [], 0
    with pq.ParquetWriter(target, SCHEMA, compression="zstd") as writer:
        for table in table_rows(source):
            row = prepare(table)
            if row["status"] == "ready":
                for mode in ("equivalent", "curated"):
                    list(prepared_blocks(row, mode))
            else:
                reason = row["skip_reason"]
                reasons[reason] = reasons.get(reason, 0) + 1
            totals[row["status"]] += 1
            row_size = len(canonical(row).encode())
            if batch and (len(batch) == 128 or size + row_size > 8 * 1024**2):
                writer.write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
                batch, size = [], 0
            batch.append(row)
            size += row_size
        if batch:
            writer.write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
    if sum(totals.values()) != manifest["totals"]["accepted_tables"]:
        raise ValueError("Description input count differs from the snapshot")
    if any(stamp(name) != original for name, original in before.items()) or (
        file_digest(source / "manifest.json") != identity["snapshot"]
    ):
        raise ValueError("Source snapshot changed during the description input build")
    result = identity | {"totals": totals, "skip_reasons": reasons, "parquet_sha256": file_digest(target),
                         "parquet_bytes": target.stat().st_size, "seconds": time.perf_counter() - started}
    write_json(staging / "manifest.json", result)
    staging.rename(output)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.snapshot, args.output), indent=2))


if __name__ == "__main__":
    main()
