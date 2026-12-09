"""Bounded Mentor discovery: inventory, reservoir sample and structural diagnostics.

This module does not preprocess the corpus or write search columns. Only sampled
records are decoded; a full scan counts physical lines and hashes original bytes.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import random
import subprocess
import sys
import time
from typing import Any

import duckdb
import yaml

VERSION = "mentor-discovery-v1"


def _unique_json_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field; refusing implicit overwrite")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Non-standard JSON constant: {value}")


def sample_jsonl(
    source: Path, *, sample_size: int, seed: int, max_lines: int | None,
    max_line_bytes: int = 64 * 1024**2, max_sample_bytes: int = 128 * 1024**2,
    report_progress: bool = False,
) -> tuple[dict[str, Any], list[tuple[int, bytes]]]:
    """Reservoir-sample physical lines, including malformed ones, without bias filtering.

    Limits fail explicitly, rather than truncating records or excluding large
    tables. SHA-256 is labeled as a whole-file hash only after reaching EOF.
    """
    if sample_size <= 0 or (max_lines is not None and max_lines <= 0):
        raise ValueError("sample_size and max_lines must be positive")
    if max_line_bytes <= 0 or max_sample_bytes <= 0:
        raise ValueError("byte limits must be positive")
    before = source.stat()
    rng = random.Random(seed)
    digest = hashlib.sha256()
    sample: list[tuple[int, bytes]] = []
    line_count = byte_count = sample_bytes = max_record_bytes = 0
    started = time.perf_counter()
    next_progress_bytes = 256 * 1024**2
    with source.open("rb") as stream:
        magic = stream.read(4)
        if magic.startswith((b"\x1f\x8b", b"PK\x03\x04", b"BZh", b"\xfd7zX")):
            raise ValueError("Expected uncompressed JSONL; compressed source detected")
        stream.seek(0)
        while max_lines is None or line_count < max_lines:
            raw = stream.readline(max_line_bytes + 1)
            if not raw:
                break
            if len(raw) > max_line_bytes:
                raise ValueError(f"Line {line_count + 1} exceeds max_line_bytes; not truncated")
            line_count += 1
            byte_count += len(raw)
            max_record_bytes = max(max_record_bytes, len(raw))
            digest.update(raw)
            if report_progress and byte_count >= next_progress_bytes:
                print(f"Read {byte_count / 1024**3:.2f}/{before.st_size / 1024**3:.2f} GiB; "
                      f"{line_count} physical lines", file=sys.stderr, flush=True)
                next_progress_bytes = byte_count + 256 * 1024**2
            slot = line_count - 1 if line_count <= sample_size else rng.randrange(line_count)
            if slot < sample_size:
                replaced_bytes = len(sample[slot][1]) if slot < len(sample) else 0
                new_size = sample_bytes + len(raw) - replaced_bytes
                if new_size > max_sample_bytes:
                    raise ValueError("Reservoir exceeds max_sample_bytes; reduce sample_size")
                if slot < len(sample):
                    sample[slot] = (line_count, raw)
                else:
                    sample.append((line_count, raw))
                sample_bytes = new_size
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError("Source changed during discovery; results discarded")
    complete = byte_count == before.st_size
    manifest = {
        "source_size_bytes": before.st_size, "source_mtime_ns": before.st_mtime_ns,
        "scanned_lines": line_count, "scanned_bytes": byte_count,
        "complete_scan": complete, "scanned_bytes_sha256": digest.hexdigest(),
        "source_sha256": digest.hexdigest() if complete else None,
        "max_scanned_line_bytes": max_record_bytes, "sample_bytes": sample_bytes,
        "scan_seconds": time.perf_counter() - started,
        "sampling_frame": "entire_file" if complete else "prefix_only",
        "sample_size_requested": sample_size, "seed": seed,
        "max_lines": max_lines, "max_line_bytes": max_line_bytes,
        "max_sample_bytes": max_sample_bytes,
    }
    return manifest, sorted(sample)


def deep_size(value: Any) -> int:
    """Approximate a decoded record's Python object footprint, excluding shared objects."""
    pending = [value]
    seen: set[int] = set()
    total = 0
    while pending:
        item = pending.pop()
        if id(item) in seen:
            continue
        seen.add(id(item))
        total += sys.getsizeof(item)
        if isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, (list, tuple, set)):
            pending.extend(item)
    return total


def _position(value: Any) -> tuple[int, int] | None:
    if not isinstance(value, dict):
        return None
    row, column = value.get("row"), value.get("column")
    if type(row) is not int or type(column) is not int or min(row, column) < 0:
        return None
    return row, column


def inspect_table(record: Any) -> dict[str, Any]:
    """Diagnose actual coordinates and conservative baseline counts in one record.

    Bad schemas are reported, not repaired. Provisional search cardinalities are
    provided only for structurally valid tables; this is not a column extractor.
    """
    if not isinstance(record, dict):
        return {"record_id": None, "issues": ["not_an_object"], "valid_structure": False,
                "counts": {}, "columns": [], "field_types": {}}
    issues: set[str] = set()
    counts: Counter[str] = Counter()
    oid = record.get("_id")
    oid = oid.get("$oid") if isinstance(oid, dict) else None
    if not isinstance(oid, str) or not oid:
        issues.add("missing_stable_id")
        oid = None
    dimensions = _position(record.get("maxDimensions"))
    if dimensions is None:
        issues.add("invalid_dimensions")
    rows = dimensions[0] + 1 if dimensions else None
    width = dimensions[1] + 1 if dimensions else None
    cells = record.get("cells")
    if not isinstance(cells, list):
        issues.add("invalid_cells")
        cells = []
    seen: set[tuple[int, int]] = set()
    headers_by_row: Counter[int] = Counter()
    per_column: dict[int, Counter[str]] = defaultdict(Counter)
    values: dict[int, set[str]] = defaultdict(set)
    coordinate_shapes: Counter[str] = Counter()
    for cell in cells:
        counts["cells"] += 1
        if not isinstance(cell, dict):
            issues.add("invalid_cell")
            continue
        coordinates = cell.get("Coordinates")
        coordinate_shapes[",".join(sorted(coordinates)) if isinstance(coordinates, dict)
                          else type(coordinates).__name__] += 1
        position = _position(coordinates)
        if position is None:
            issues.add("invalid_coordinates")
            continue
        row, column = position
        if dimensions and (row > dimensions[0] or column > dimensions[1]):
            issues.add("out_of_bounds")
            continue
        if position in seen:
            counts["duplicate_coordinates"] += 1
            issues.add("duplicate_coordinates")
        seen.add(position)
        per_column[column]["present_count"] += 1
        header = cell.get("isHeader")
        counts["isHeader_type_" + type(header).__name__] += 1
        if type(header) is not bool:
            issues.add("invalid_header_flag")
            continue
        if header:
            counts["header_cells"] += 1
            headers_by_row[row] += 1
            per_column[column]["header_count"] += 1
        text = cell.get("cleanedText")
        if "cleanedText" not in cell:
            counts["missing_text_field"] += 1
            category = "missing_text_count"
        elif text is None:
            counts["json_null_text"] += 1
            category = "json_null_count"
        elif not isinstance(text, str):
            counts["non_string_text"] += 1
            issues.add("non_string_text")
            continue
        elif not text.strip():
            counts["blank_text"] += 1
            category = "blank_count"
        else:
            try:
                text_bytes = len(text.encode("utf-8"))
            except UnicodeEncodeError:
                issues.add("invalid_unicode_text")
                continue
            counts["max_text_utf8_bytes"] = max(counts["max_text_utf8_bytes"], text_bytes)
            category = "non_null_count"
            if not header:
                values[column].add(text.strip())
                if text.strip() in {"0", "-", "NA", "null"}:
                    counts["literal_" + text.strip()] += 1
        if not header:
            per_column[column][category] += 1
        html = cell.get("innerHTML")
        if isinstance(html, str) and any(word in html.lower() for word in ("rowspan", "colspan")):
            counts["cells_with_span_markup"] += 1
    if not headers_by_row:
        issues.add("no_headers")
    if any(row > 0 for row in headers_by_row):
        issues.add("headers_after_first_row")
    if len(headers_by_row) > 1:
        issues.add("multiple_header_rows")
    if rows is not None and width is not None:
        counts["unoccupied_coordinates"] = rows * width - len(seen)
        if counts["unoccupied_coordinates"]:
            issues.add("unoccupied_coordinates")
    nonfatal = {"no_headers", "headers_after_first_row", "multiple_header_rows", "unoccupied_coordinates"}
    valid = not (issues - nonfatal)
    key_column = record.get("keyColumn")
    key_valid = type(key_column) is int and width is not None and 0 <= key_column < width
    counts["key_column_in_bounds"] = int(key_valid)
    profiles = []
    if valid and width is not None and rows is not None:
        for column in range(width):
            item = per_column[column]
            absent = rows - item["present_count"]
            nulls = absent + sum(item[key] for key in ("missing_text_count", "json_null_count", "blank_count"))
            profiles.append({
                "column_index": column, "row_count": rows, "header_count": item["header_count"],
                "missing_cell_count": absent, "null_count": nulls,
                "non_null_count": item["non_null_count"], "distinct_count": len(values[column]),
                "distinct_value_utf8_bytes": sum(len(value.encode("utf-8")) for value in values[column]),
            })
    return {"record_id": oid, "source_id": record.get("id"), "rows": rows, "width": width,
            "valid_structure": valid, "issues": sorted(issues), "counts": dict(counts),
            "headers_by_row": {str(row): count for row, count in headers_by_row.items()}, "columns": profiles,
            "coordinate_shapes": dict(coordinate_shapes),
            "field_types": {key: type(value).__name__ for key, value in record.items()}}


def summarize(sample: list[tuple[int, bytes]], manifest: dict[str, Any]) -> dict[str, Any]:
    """Aggregate sampled diagnostics with DuckDB; retain source line IDs for auditing."""
    profiles = []
    counters: Counter[str] = Counter()
    issues: Counter[str] = Counter()
    field_types: dict[str, Counter[str]] = defaultdict(Counter)
    coordinate_shapes: Counter[str] = Counter()
    metrics: list[tuple[str, float]] = []
    decoded_sizes = []
    seen_ids: set[str] = set()
    for line_number, raw in sample:
        try:
            record = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_json_fields,
                                parse_constant=_reject_json_constant)
        except (ValueError, UnicodeDecodeError, RecursionError) as error:
            counters["malformed_sampled_lines"] += 1
            profiles.append({"line_number": line_number, "issues": [type(error).__name__],
                             "valid_structure": False, "columns": []})
            continue
        decoded_sizes.append(deep_size(record))
        profile = inspect_table(record)
        profile["line_number"] = line_number
        profile["source_line_sha256"] = hashlib.sha256(raw).hexdigest()
        oid = profile.get("record_id")
        if oid:
            if oid in seen_ids:
                counters["duplicate_sampled_ids"] += 1
            seen_ids.add(oid)
        counters["decoded_sampled_records"] += 1
        counters["valid_structure_records"] += int(profile["valid_structure"])
        for key, value in profile["counts"].items():
            if key == "max_text_utf8_bytes":
                counters[key] = max(counters[key], value)
            else:
                counters[key] += value
        issues.update(profile["issues"])
        coordinate_shapes.update(profile.get("coordinate_shapes", {}))
        for field, kind in profile["field_types"].items():
            field_types[field][kind] += 1
        for key in ("rows", "width"):
            if profile.get(key) is not None:
                metrics.append((key, profile[key]))
        for column in profile["columns"]:
            for key, value in column.items():
                if key != "column_index":
                    metrics.append(("column_" + key, value))
            counters["profiled_columns"] += 1
            counters["nonempty_profiled_columns"] += int(column["distinct_count"] > 0)
            counters["distinct_memberships"] += column["distinct_count"]
            counters["distinct_value_utf8_bytes"] += column["distinct_value_utf8_bytes"]
        profiles.append(profile)
    with duckdb.connect(config={"threads": "1", "memory_limit": "64MB"}) as connection:
        connection.execute("CREATE TABLE metrics (metric VARCHAR, value DOUBLE)")
        if metrics:
            connection.executemany("INSERT INTO metrics VALUES (?, ?)", metrics)
        aggregates = connection.execute(
            "SELECT metric, count(*), min(value), avg(value), quantile_cont(value, 0.5), "
            "quantile_cont(value, 0.95), max(value) FROM metrics GROUP BY metric ORDER BY metric"
        ).fetchall()
    distributions = {row[0]: dict(zip(("n", "min", "mean", "median", "p95", "max"), row[1:]))
                     for row in aggregates}
    frame_population = (manifest["scanned_lines"] if manifest["complete_scan"] else
                        manifest["source_size_bytes"] * manifest["scanned_lines"] /
                        manifest["scanned_bytes"] if manifest["scanned_bytes"] else 0)
    factor = frame_population / len(sample) if sample else 0
    return {
        "sampled_line_count": len(sample), "counts": dict(counters),
        "table_issue_counts": dict(issues), "coordinate_shapes": dict(coordinate_shapes),
        "field_types": {field: dict(types) for field, types in field_types.items()},
        "distributions": distributions, "sampled_records": profiles,
        "conditional_estimates": {
            "population_lines": frame_population,
            "population_basis": "counted_physical_lines" if manifest["complete_scan"] else "file_bytes_divided_by_prefix_mean_line_bytes",
            "columns": factor * counters["profiled_columns"],
            "nonempty_columns": factor * counters["nonempty_profiled_columns"],
            "distinct_memberships": factor * counters["distinct_memberships"],
            "distinct_values_utf8_payload_bytes": factor * counters["distinct_value_utf8_bytes"],
            "decoded_all_records_python_bytes": factor * sum(decoded_sizes),
            "max_sampled_decoded_record_python_bytes": max(decoded_sizes, default=0),
            "limitations": ["Preliminary point estimates, no confidence intervals or guarantees.",
                            "Prefix samples cannot establish corpus representativeness.",
                            "UTF-8 payload excludes metadata, compression, Parquet and Elasticsearch overhead.",
                            "Recursive sys.getsizeof is interpreter-dependent and is not process RSS.",
                            "Only sampled lines were decoded; full-file JSON/schema validity is not established."],
        },
    }


def run_discovery(config_path: Path, *, full_scan: bool = False) -> dict[str, Any]:
    """Create or reuse compatible discovery artifacts; never write into data/raw."""
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    source = Path(config["dataset"]["raw_path"])
    options = config["discovery"]
    mode = "full" if full_scan else "prefix"
    destination = Path(config["results"]["statistics"]) / f"discovery-{mode}.json"
    sample_path = Path(config["discovery"].get("output_root", Path(config["dataset"]["processed_path"]).parent / "discovery")) / f"{mode}-sample.jsonl"
    source_stat = source.stat()
    parameters = {"sample_size": options["sample_size"], "seed": config["dataset"]["seed"],
                  "max_lines": None if full_scan else options["scan_lines"],
                  "max_line_bytes": options["max_line_bytes"], "max_sample_bytes": options["max_sample_bytes"]}
    compatibility = {"version": VERSION, "parameters": parameters, "source": source.as_posix(),
                     "sample_path": sample_path.as_posix(), "destination": destination.as_posix(),
                     "source_size_bytes": source_stat.st_size, "source_mtime_ns": source_stat.st_mtime_ns,
                     "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    if destination.exists() and sample_path.exists():
        existing = json.loads(destination.read_text(encoding="utf-8"))
        if (existing.get("compatibility") == compatibility and
                hashlib.sha256(sample_path.read_bytes()).hexdigest() == existing["sample_sha256"]):
            print(f"Reused compatible artifacts: {destination}")
            return existing
    raw_directory = source.parent.resolve()
    if any(raw_directory == path.resolve() or raw_directory in path.resolve().parents
           for path in (destination, sample_path)):
        raise ValueError("Discovery outputs cannot be written into the raw directory")
    manifest, sample = sample_jsonl(source, report_progress=full_scan, **parameters)
    summary = summarize(sample, manifest)
    sample_path.parent.mkdir(parents=True, exist_ok=True)
    with sample_path.open("wb") as stream:
        for _, raw in sample:
            stream.write(raw)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, check=False)
    result = {"compatibility": compatibility, "scan": manifest, "summary": summary,
              "created_at_utc": datetime.now(timezone.utc).isoformat(),
              "python": platform.python_version(), "platform": platform.platform(),
              "duckdb": duckdb.__version__, "git_commit": commit.stdout.strip(),
              "working_tree_dirty": bool(dirty.stdout.strip()),
              "io_conditions": "Uncontrolled discovery I/O; scan_seconds is not a benchmark",
              "sample_path": sample_path.as_posix(),
              "sample_sha256": hashlib.sha256(sample_path.read_bytes()).hexdigest(),
              "source_line_numbers": [line_number for line_number, _ in sample]}
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(f"Wrote {destination}; sample saved locally to {sample_path}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/settings.yaml"))
    parser.add_argument("--full-scan", action="store_true", help="Read/hash the entire file; obtain approval before costly scans")
    args = parser.parse_args()
    result = run_discovery(args.config, full_scan=args.full_scan)
    print(json.dumps({"scan": result["scan"], "sample_counts": result["summary"]["counts"]}, indent=2))


if __name__ == "__main__":
    main()
