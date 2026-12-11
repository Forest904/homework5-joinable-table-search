"""M2 streaming preprocessing, explicit Parquet schemas and global reconciliation."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import os
import shutil
import subprocess
import time
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from src.data.column_extractor import ID_VERSION, extract_table
from src.data.dataset_reader import ReadState, read_jsonl
from src.data.preprocessing import NORMALIZATION_VERSION

VERSION = "mentor-processing-v1"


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
TABLE_SCHEMA = _schema(
    ["source_line_sha256", "table_id", "source", "parse_error"],
    ["line_number", "byte_offset", "row_count", "column_count", "cell_count",
     "header_count", "blank_text_count", "missing_text_count", "json_null_count", "missing_cell_count"],
    [("valid_structure", pa.bool_()), ("accepted", pa.bool_()), ("issues", pa.list_(pa.string()))],
)


def sha256_file(path: Path) -> str:
    """Hash an artifact with bounded memory."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024**2):
            digest.update(chunk)
    return digest.hexdigest()


def code_fingerprint() -> dict[str, str]:
    return {name: sha256_file(Path(__file__).with_name(name + ".py")) for name in
            ("pipeline", "dataset_reader", "column_extractor", "preprocessing", "discovery")}


def resource_snapshot() -> dict:
    """Record real host/process resources; Windows peak working set is process RSS."""
    result = {"logical_cpus": os.cpu_count(), "cpu": platform.processor(),
              "disk_free_bytes": shutil.disk_usage(".").free}
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
                (name, ctypes.c_ulonglong) for name in
                ("total_physical", "available_physical", "total_pagefile", "available_pagefile",
                 "total_virtual", "available_virtual", "available_extended_virtual")]

        class ProcessMemory(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in
                ("peak_working_set", "working_set", "peak_paged_pool", "paged_pool",
                 "peak_nonpaged_pool", "nonpaged_pool", "pagefile", "peak_pagefile")]

        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            result.update(total_physical_bytes=status.total_physical,
                          available_physical_bytes=status.available_physical)
        counters = ProcessMemory()
        counters.cb = ctypes.sizeof(counters)
        current = ctypes.windll.kernel32.GetCurrentProcess
        current.restype = ctypes.c_void_p
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(current()), ctypes.byref(counters), counters.cb):
            result.update(process_peak_working_set_bytes=counters.peak_working_set,
                          process_working_set_bytes=counters.working_set)
    return result


class BatchWriter:
    """Flush on either row or estimated payload budget; one record may exceed it."""

    def __init__(self, path: Path, schema: pa.Schema, rows: int, budget_bytes: int):
        self.writer = pq.ParquetWriter(path, schema, compression="zstd")
        self.schema, self.rows, self.budget_bytes = schema, rows, budget_bytes
        self.batch: list[dict] = []
        self.size = 0
        self.max_batch_rows = self.max_batch_payload_bytes = 0

    def append(self, item: dict) -> None:
        size = 256
        for value in item.values():
            if isinstance(value, str):
                size += len(value.encode("utf-8"))
            elif isinstance(value, list):
                size += sum(len(v.encode("utf-8")) + 8 for v in value)
        if self.batch and (len(self.batch) >= self.rows or self.size + size > self.budget_bytes):
            self.flush()
        self.batch.append(item)
        self.size += size

    def flush(self) -> None:
        if self.batch:
            self.max_batch_rows = max(self.max_batch_rows, len(self.batch))
            self.max_batch_payload_bytes = max(self.max_batch_payload_bytes, self.size)
            self.writer.write_table(pa.Table.from_pylist(self.batch, schema=self.schema))
            self.batch.clear()
            self.size = 0

    def close(self) -> None:
        try:
            self.flush()
        finally:
            self.writer.close()


def connect_analytics(temp_directory: Path, memory_limit: str, threads: int) -> duckdb.DuckDBPyConnection:
    """DuckDB may spill to this run's dedicated directory instead of growing RAM."""
    return duckdb.connect(config={"memory_limit": memory_limit, "threads": str(threads),
                                  "temp_directory": str(temp_directory),
                                  "preserve_insertion_order": "false"})


def reconcile(connection: duckdb.DuckDBPyConnection, columns: Path, tables: Path) -> dict:
    """Fail if IDs, per-column partitions or accepted table/column counts disagree."""
    connection.read_parquet(str(columns)).create_view("checked_columns", replace=True)
    connection.read_parquet(str(tables)).create_view("checked_tables", replace=True)
    result = connection.execute('''
        SELECT count(*) AS columns, count(DISTINCT column_id) AS unique_column_ids,
          count(*) FILTER (WHERE distinct_count > 0) AS nonempty_columns,
          coalesce(sum(distinct_count), 0) AS distinct_memberships,
          coalesce(sum(overlong_value_count), 0) AS overlong_memberships,
          coalesce(max(max_value_utf8_bytes), 0) AS max_value_utf8_bytes,
          count(*) FILTER (WHERE row_count != header_count + null_count + non_null_count
             OR distinct_count > non_null_count OR distinct_count != array_length(values)
             OR distinct_count != list_unique(values)
             OR null_count != missing_cell_count + missing_text_count + json_null_count + blank_count
             OR least(row_count, header_count, null_count, non_null_count, distinct_count) < 0)
             AS invariant_failures
        FROM checked_columns
    ''').fetchone()
    names = [entry[0] for entry in connection.description]
    totals = dict(zip(names, result))
    table_counts = connection.execute('''
        SELECT count(*), count(*) FILTER (WHERE accepted),
               coalesce(sum(column_count) FILTER (WHERE accepted), 0)
        FROM checked_tables
    ''').fetchone()
    totals.update(input_lines=table_counts[0], accepted_tables=table_counts[1],
                  rejected_tables=table_counts[0] - table_counts[1])
    mismatch = connection.execute('''
        SELECT count(*) FROM checked_tables t
        LEFT JOIN (SELECT table_id, count(*) n FROM checked_columns GROUP BY table_id) c USING (table_id)
        WHERE (t.accepted AND coalesce(c.n, 0) != t.column_count)
           OR (NOT t.accepted AND coalesce(c.n, 0) != 0)
    ''').fetchone()[0]
    if (totals["columns"] != totals["unique_column_ids"] or totals["invariant_failures"]
            or totals["columns"] != table_counts[2] or mismatch):
        raise AssertionError(f"Parquet reconciliation failed: {totals}; table mismatches={mismatch}")
    return totals


def process_dataset(
    source: Path, output: Path, *, scope: str, source_line_numbers: Sequence[int] | None = None,
    provenance: dict | None = None, expected_sha256: str | None = None,
    expected_lines: int | None = None, batch_size: int = 1000,
    batch_bytes: int = 8 * 1024**2, max_line_bytes: int = 64 * 1024**2,
    max_columns: int = 100000, memory_limit: str = "512MB", threads: int = 2,
    progress: bool = False,
) -> dict:
    """Produce immutable run artifacts; reuse only a compatible, hash-verified run.

    Conflicting artifacts are never overwritten. All records sharing a duplicate
    table ID are rejected, including the first; diagnostics remain in tables.parquet.
    """
    if min(batch_size, batch_bytes, max_columns, threads) <= 0:
        raise ValueError("Processing budgets must be positive")
    source, output = source.resolve(), output.resolve()
    raw_root = Path("data/raw").resolve()
    if output == source or output == raw_root or raw_root in output.parents:
        raise ValueError("Cannot write processing artifacts into raw data")
    before = source.stat()
    compatibility = {"version": VERSION, "normalization": NORMALIZATION_VERSION, "id_version": ID_VERSION,
        "source": str(source), "source_size_bytes": before.st_size, "source_mtime_ns": before.st_mtime_ns,
        "scope": scope, "source_line_numbers": list(source_line_numbers) if source_line_numbers is not None else None,
        "provenance": provenance, "expected_sha256": expected_sha256, "expected_lines": expected_lines,
        "batch_size": batch_size, "batch_bytes": batch_bytes, "max_line_bytes": max_line_bytes,
        "max_columns": max_columns, "memory_limit": memory_limit, "threads": threads,
        "code_sha256": code_fingerprint()}
    manifest_path = output / "manifest.json"
    if output.exists():
        if manifest_path.exists():
            saved = json.loads(manifest_path.read_text(encoding="utf-8"))
            if saved["compatibility"] == compatibility and all(
                sha256_file(output / name) == digest for name, digest in saved["artifact_sha256"].items()
            ):
                print(f"Reused processing artifacts: {output}", flush=True)
                return saved
        raise FileExistsError(f"Incompatible/incomplete output: {output}; choose a new output directory")
    output.mkdir(parents=True)
    started = time.perf_counter()
    resources_before = resource_snapshot()
    state = ReadState()
    column_writer = BatchWriter(output / "staged-columns.parquet", COLUMN_SCHEMA, batch_size, batch_bytes)
    table_writer = BatchWriter(output / "staged-tables.parquet", TABLE_SCHEMA, batch_size, batch_bytes)
    next_progress = 256 * 1024**2
    try:
        for line in read_jsonl(source, state=state, max_line_bytes=max_line_bytes,
                               source_line_numbers=source_line_numbers):
            table, columns = extract_table(line, max_columns=max_columns)
            table_writer.append(table)
            for column in columns:
                column_writer.append(column)
            if progress and state.bytes_read >= next_progress:
                print(f"Processed {state.lines:,} lines; {state.bytes_read / 1024**3:.2f} GiB", flush=True)
                next_progress = state.bytes_read + 256 * 1024**2
    finally:
        column_writer.close()
        table_writer.close()
    ingestion_seconds = time.perf_counter() - started
    if not state.complete:
        raise RuntimeError("Incomplete input consumption")
    if expected_sha256 is not None and state.digest.hexdigest() != expected_sha256:
        raise ValueError("Input SHA-256 disagrees with provenance; no valid manifest written")
    if expected_lines is not None and state.lines != expected_lines:
        raise ValueError("Input line count disagrees with provenance")
    with connect_analytics(output / "duckdb-temp", memory_limit, threads) as connection:
        connection.read_parquet(str(output / "staged-tables.parquet")).create_view("staged_tables")
        connection.read_parquet(str(output / "staged-columns.parquet")).create_view("staged_columns")
        connection.execute('''CREATE TEMP TABLE duplicate_ids AS
            SELECT table_id FROM staged_tables WHERE table_id IS NOT NULL
            GROUP BY table_id HAVING count(*) > 1''')
        duplicates = connection.execute("SELECT count(*) FROM duplicate_ids").fetchone()[0]
        connection.execute('''COPY (
            SELECT t.* EXCLUDE (accepted, issues),
                   (t.accepted AND d.table_id IS NULL) AS accepted,
                   CASE WHEN d.table_id IS NULL THEN t.issues
                        ELSE list_sort(list_append(t.issues, 'duplicate_table_id')) END AS issues
            FROM staged_tables t LEFT JOIN duplicate_ids d USING (table_id)
        ) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)''', [str(output / "tables.parquet")])
        connection.execute('''COPY (
            SELECT c.* FROM staged_columns c ANTI JOIN duplicate_ids d USING (table_id)
        ) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)''', [str(output / "columns.parquet")])
        # COPY SELECT may change field order/nullability; enforce the published Arrow schemas.
        for name, schema in (("tables", TABLE_SCHEMA), ("columns", COLUMN_SCHEMA)):
            path = output / (name + ".parquet")
            final = output / (name + "-typed.parquet")
            with pq.ParquetWriter(final, schema, compression="zstd") as writer:
                for batch in pq.ParquetFile(path).iter_batches(batch_size=batch_size):
                    writer.write_table(pa.Table.from_batches([batch]).select(schema.names).cast(schema))
            final.replace(path)
        totals = reconcile(connection, output / "columns.parquet", output / "tables.parquet")
        totals["duplicate_table_ids"] = duplicates
        connection.execute('''COPY (
            SELECT line_number, byte_offset, source_line_sha256, table_id, issues, parse_error
            FROM checked_tables WHERE NOT accepted ORDER BY line_number
        ) TO ? (FORMAT JSON, ARRAY false)''', [str(output / "rejections.jsonl")])
    for name in ("staged-columns.parquet", "staged-tables.parquet"):
        (output / name).unlink()  # Only intermediates created by this run, after reconciliation.
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError("Source metadata changed before finalization")
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, check=False)
    manifest = {"compatibility": compatibility, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "input_sha256": state.digest.hexdigest(), "input_lines": state.lines,
        "input_bytes": state.bytes_read, "complete_input": state.complete,
        "max_line_bytes_observed": state.max_line_bytes, "totals": totals,
        "elapsed_seconds": time.perf_counter() - started, "ingestion_seconds": ingestion_seconds,
        "resources_before": resources_before, "resources_after": resource_snapshot(),
        "max_batch_rows": max(column_writer.max_batch_rows, table_writer.max_batch_rows),
        "max_batch_estimated_payload_bytes": max(column_writer.max_batch_payload_bytes, table_writer.max_batch_payload_bytes),
        "software": {"python": platform.python_version(), "platform": platform.platform(),
                     "pyarrow": pa.__version__, "duckdb": duckdb.__version__},
        "git_commit": git.stdout.strip(), "working_tree_dirty": bool(dirty.stdout.strip()),
        "io_conditions": "Uncontrolled single run; elapsed time is not a benchmark; payload budget is not RSS",
        "artifact_sha256": {name: sha256_file(output / name) for name in
                            ("columns.parquet", "tables.parquet", "rejections.jsonl")}}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def run_from_config(config_path: Path, mode: str, output: Path | None = None) -> tuple[dict, Path]:
    """Use the already verified M1 sample by default; full is explicitly selected."""
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    discovery_path = Path(config["results"]["statistics"]) / "discovery-full.json"
    discovery = json.loads(discovery_path.read_text(encoding="utf-8"))
    if not discovery["scan"]["complete_scan"]:
        raise ValueError("Expected complete M1 provenance")
    raw = Path(config["dataset"]["raw_path"])
    stat = raw.stat()
    if (stat.st_size, stat.st_mtime_ns) != (
        discovery["scan"]["source_size_bytes"], discovery["scan"]["source_mtime_ns"]
    ):
        raise ValueError("Raw metadata no longer matches M1; do not silently reuse old provenance")
    options = config["processing"]
    if options["normalization"] != "trim_case_sensitive":
        raise ValueError("Only the documented trim_case_sensitive baseline is implemented")
    source = raw if mode == "full" else Path(discovery["sample_path"])
    provenance = {"m1_manifest_sha256": sha256_file(discovery_path),
                  "corpus_sha256": discovery["scan"]["source_sha256"],
                  "population_lines": discovery["scan"]["scanned_lines"],
                  "seed": config["dataset"]["seed"], "sampling_frame": "entire_file"}
    output = output or Path(options["output_root"]) / mode
    result = process_dataset(source, output, scope=mode, provenance=provenance,
        source_line_numbers=discovery["source_line_numbers"] if mode == "sample" else None,
        expected_sha256=discovery["sample_sha256"] if mode == "sample" else discovery["scan"]["source_sha256"],
        expected_lines=discovery["scan"]["scanned_lines"] if mode == "full" else len(discovery["source_line_numbers"]),
        batch_size=options["batch_size"], batch_bytes=options["batch_bytes"],
        max_line_bytes=config["discovery"]["max_line_bytes"], max_columns=options["max_columns"],
        memory_limit=options["duckdb_memory_limit"], threads=options["duckdb_threads"], progress=True)
    return result, output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/settings.yaml"))
    parser.add_argument("--mode", choices=("sample", "full"), default="sample")
    parser.add_argument("--output", type=Path, help="New output directory; existing incompatible runs are preserved")
    args = parser.parse_args()
    result, output = run_from_config(args.config, args.mode, args.output)
    print(json.dumps({"output": str(output), "totals": result["totals"],
                      "elapsed_seconds": result["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
