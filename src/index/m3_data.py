"""Read immutable M2 Parquet artifacts; no raw processing or normalization here."""
from __future__ import annotations

import hashlib
import heapq
import json
from pathlib import Path
from collections.abc import Iterator

import pyarrow.parquet as pq

from src.data.artifacts import sha256_file
from collections.abc import Sequence
import pyarrow as pa
import duckdb

def _schema(strings: Sequence[str], integers: Sequence[str], extra: list) -> pa.Schema:
    return pa.schema([(name, pa.string()) for name in strings]
                     + [(name, pa.int64()) for name in integers] + extra)


COLUMN_SCHEMA = _schema(
    ["table_id", "column_id", "source", "header"],
    ["line_number", "column_index", "row_count", "header_count", "missing_cell_count",
     "null_count", "non_null_count", "distinct_count", "distinct_value_utf8_bytes",
     "missing_text_count", "json_null_count", "blank_count", "max_value_utf8_bytes",
     "overlong_value_count"],
    [("values", pa.list_(pa.string())), ("is_key_column", pa.bool_())],
)
from src.data.preprocessing import NORMALIZATION_VERSION


def verify_columns(run: Path, summary_path: Path) -> dict:
    """Verify retained columns and original provenance; other M2 files are retired."""
    manifest_path = run / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if manifest["compatibility"]["normalization"] != NORMALIZATION_VERSION:
        raise ValueError("Normalization version mismatch")
    if sha256_file(manifest_path) != summary["compatibility"]["processing_manifest_sha256"]:
        raise ValueError("Processing manifest differs from M2 statistics")
    if not manifest["complete_input"] or manifest["input_sha256"] != summary["input_sha256"]:
        raise ValueError("Incomplete/inconsistent M2 provenance")
    if sha256_file(run / 'columns.parquet') != manifest['artifact_sha256']['columns.parquet']:
        raise ValueError('Retained columns changed')
    if not pq.read_schema(run / 'columns.parquet').equals(COLUMN_SCHEMA):
        raise ValueError('Unexpected retained column schema')
    for field in ("columns", "nonempty_columns", "distinct_memberships", "input_lines"):
        if manifest["totals"][field] != summary["totals"][field]:
            raise ValueError(f"M2 totals disagree: {field}")
    return manifest


def select_table_ids(columns: Path, limit: int | None, seed: int = 42) -> frozenset[str] | None:
    """Same seeded selection, deriving accepted table IDs from retained columns."""
    if limit is None:
        return None
    if type(limit) is not int or limit <= 0:
        raise ValueError("Table limit must be positive or None")
    def candidates():
        with duckdb.connect(config={'memory_limit': '128MB', 'threads': '1'}) as connection:
            reader = connection.execute('SELECT DISTINCT table_id FROM read_parquet(?)',
                                        [str(columns)]).to_arrow_reader(batch_size=1000)
            for batch in reader:
                for oid in batch.column(0).to_pylist():
                    yield hashlib.sha256(f"{seed}:{oid}".encode()).digest(), oid
    chosen = heapq.nsmallest(limit, candidates())
    if len(chosen) != limit:
        raise ValueError("Requested more accepted tables than available")
    return frozenset(oid for _, oid in chosen)


def iter_columns(path: Path, selected: frozenset[str] | None = None, batch_size: int = 256) -> Iterator[dict]:
    """Read M2 columns in bounded batches; retain stored values exactly."""
    for batch in pq.ParquetFile(path).iter_batches(batch_size=batch_size):
        for row in batch.to_pylist():
            if selected is None or row["table_id"] in selected:
                yield row


def scope_expectations(columns: Path, selected: frozenset[str] | None, values: list[str]) -> dict:
    """Derive document and term counts from this exact scope, including zero df."""
    documents = empty = memberships = 0
    frequencies = dict.fromkeys(values, 0)
    for row in iter_columns(columns, selected):
        if row["distinct_count"] == 0:
            empty += 1
            continue
        documents += 1
        stored = set(row["values"])
        if len(stored) != row["distinct_count"]:
            raise ValueError("Stored M2 distinct_count disagrees with values")
        memberships += len(stored)
        for value in frequencies:
            frequencies[value] += value in stored
    return {"documents": documents, "empty_columns": empty,
            "memberships": memberships, "frequencies": frequencies}
