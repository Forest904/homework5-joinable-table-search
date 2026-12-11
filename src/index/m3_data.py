"""Read immutable M2 Parquet artifacts; no raw processing or normalization here."""
from __future__ import annotations

import hashlib
import heapq
import json
from pathlib import Path
from collections.abc import Iterator

import pyarrow.parquet as pq

from src.data.pipeline import COLUMN_SCHEMA, TABLE_SCHEMA, sha256_file
from src.data.preprocessing import NORMALIZATION_VERSION


def verify_m2(run: Path, summary_path: Path) -> dict:
    """Verify schemas and all processing hashes without reading the raw corpus."""
    manifest_path = run / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if manifest["compatibility"]["normalization"] != NORMALIZATION_VERSION:
        raise ValueError("Normalization version mismatch")
    if sha256_file(manifest_path) != summary["compatibility"]["processing_manifest_sha256"]:
        raise ValueError("Processing manifest differs from M2 statistics")
    if not manifest["complete_input"] or manifest["input_sha256"] != summary["input_sha256"]:
        raise ValueError("Incomplete/inconsistent M2 provenance")
    for name, digest in manifest["artifact_sha256"].items():
        if sha256_file(run / name) != digest:
            raise ValueError(f"M2 artifact changed: {name}")
    for name, schema in (("columns", COLUMN_SCHEMA), ("tables", TABLE_SCHEMA)):
        if not pq.read_schema(run / (name + ".parquet")).equals(schema):
            raise ValueError(f"Unexpected M2 schema: {name}")
    for field in ("columns", "nonempty_columns", "distinct_memberships", "input_lines"):
        if manifest["totals"][field] != summary["totals"][field]:
            raise ValueError(f"M2 totals disagree: {field}")
    return manifest


def select_table_ids(tables: Path, limit: int | None, seed: int = 42) -> frozenset[str] | None:
    """Smallest SHA-256(seed:table_id), independent of Parquet physical row order."""
    if limit is None:
        return None
    if type(limit) is not int or limit <= 0:
        raise ValueError("Table limit must be positive or None")
    def candidates():
        for batch in pq.ParquetFile(tables).iter_batches(batch_size=1000, columns=["table_id", "accepted"]):
            for row in batch.to_pylist():
                if row["accepted"]:
                    oid = row["table_id"]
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
