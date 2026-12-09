"""V2 sparse Parquet builder with immutable M2 references and complete raw audits.

Real-data commands are gated; importing this module never processes any data.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import time
from typing import Iterator

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from src.layout import ROOT as REPOSITORY_ROOT, source_path
from src.data.column_extractor import ID_VERSION
from src.data.dataset_reader import ReadState, read_jsonl
from src.tables.full_table_schema import (CATALOG_SCHEMA, FULL_TABLE_SCHEMA, audit_raw,
                                   catalog_row, column_metrics, project_table)
from src.index.m3_data import select_table_ids, verify_m2
from src.data.pipeline import COLUMN_SCHEMA, TABLE_SCHEMA, resource_snapshot, sha256_file
from src.data.preprocessing import NORMALIZATION_VERSION

VERSION = "mentor-full-tables-v1"
ARTIFACTS = ("full_tables.parquet", "catalog.parquet", "validation.json")


@dataclass(frozen=True)
class BuildOptions:
    batch_size: int = 128
    batch_bytes: int = 8 * 1024**2
    max_line_bytes: int = 64 * 1024**2
    max_columns: int = 100000
    memory_limit: str = "512MB"
    threads: int = 2
    rss_target_bytes: int = 2 * 1024**3
    disk_budget_bytes: int = 8 * 1024**3
    minimum_free_ram_bytes: int = 4 * 1024**3

    def __post_init__(self):
        for key, value in asdict(self).items():
            if key != "memory_limit" and (type(value) is not int or value <= 0):
                raise ValueError(f"Positive integer budget required: {key}")


def schema_fingerprint() -> str:
    return hashlib.sha256(FULL_TABLE_SCHEMA.serialize().to_pybytes()
                          + CATALOG_SCHEMA.serialize().to_pybytes()).hexdigest()


def code_fingerprints() -> dict:
    result = {}
    for name in ("full_tables", "full_table_schema", "table_catalog", "dataset_reader",
                 "column_extractor", "discovery", "preprocessing", "pipeline", "m3_data"):
        path = source_path(name)
        raw = path.read_bytes()
        blob = subprocess.run(["git", "show", f"HEAD:{path.relative_to(REPOSITORY_ROOT).as_posix()}"], capture_output=True)
        result[name] = {"bytes": hashlib.sha256(raw).hexdigest(),
                        "lf": hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest(),
                        "git_blob": hashlib.sha256(blob.stdout).hexdigest() if blob.returncode == 0 else None}
    return result


def _stat(path: Path) -> tuple[int, int]:
    info = path.stat()
    return info.st_size, info.st_mtime_ns


def _authorize(source: Path, reference: Path, scope: str, authorized: bool) -> None:
    if scope not in {"fixture", "sample", "10k", "full"}:
        raise ValueError("Unknown scope")
    if scope != "fixture" and not authorized:
        raise PermissionError("Real-data build/audit requires separate approval and --authorize-costly")
    if scope == "fixture":
        if (source.is_relative_to(Path("data/raw").resolve())
                or reference.is_relative_to(Path("data/processed/m2").resolve())
                or source.stat().st_size > 8 * 1024**2):
            raise PermissionError("Fixture scope cannot process real M2/raw or inputs larger than 8 MiB")


def _protect_output(source: Path, reference: Path, output: Path) -> None:
    for protected in (source, reference, Path("data/raw").resolve(), Path("data/processed/m2").resolve()):
        if output.is_relative_to(protected) or protected.is_relative_to(output):
            raise ValueError("Output overlaps protected raw/M2 input")


def _reference(source: Path, run: Path, summary: Path | None) -> dict:
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    if summary is not None:
        verify_m2(run, summary)
    expected_names = {"columns.parquet", "tables.parquet", "rejections.jsonl"}
    if (not manifest["complete_input"] or set(manifest["artifact_sha256"]) != expected_names
            or manifest["compatibility"]["normalization"] != NORMALIZATION_VERSION
            or manifest["compatibility"]["id_version"] != ID_VERSION):
        raise ValueError("Incomplete/incompatible M2 reference")
    for name, digest in manifest["artifact_sha256"].items():
        if sha256_file(run / name) != digest:
            raise ValueError(f"Changed M2 reference: {name}")
    for name, schema in (("columns", COLUMN_SCHEMA), ("tables", TABLE_SCHEMA)):
        if not pq.read_schema(run / f"{name}.parquet").equals(schema):
            raise ValueError(f"Unexpected M2 schema: {name}")
    comp = manifest["compatibility"]
    if _stat(source) != (comp["source_size_bytes"], comp["source_mtime_ns"]):
        raise ValueError("Raw metadata no longer matches M2")
    return manifest


def _connection(scratch: Path, options: BuildOptions):
    return duckdb.connect(config={"memory_limit": options.memory_limit,
                                  "threads": str(options.threads),
                                  "temp_directory": str(scratch / "spill")})


def _rows(connection, file: Path, selected: frozenset[str] | None, *, columns=False) -> Iterator[dict]:
    """External order and independent cursor; only a batch of reference rows in RAM."""
    where, params = "", [str(file)]
    if selected is not None:
        where = "WHERE list_contains(?, table_id)" + ("" if columns else " AND accepted")
        params.append(sorted(selected))
    order = "line_number, column_index" if columns else "line_number"
    with connection.cursor() as cursor:
        reader = cursor.execute(f"SELECT * FROM read_parquet(?) {where} ORDER BY {order}", params).to_arrow_reader(128)
        for batch in reader:
            yield from batch.to_pylist()


def _directory_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


class RunBudget:
    """Sample between records/batches; estimates and sampled disk are not hard RSS limits."""

    def __init__(self, output: Path, options: BuildOptions):
        self.output, self.options, self.peak_disk = output, options, 0

    def check(self) -> None:
        resources = resource_snapshot()
        self.peak_disk = max(self.peak_disk, _directory_bytes(self.output))
        if self.peak_disk > self.options.disk_budget_bytes:
            raise ValueError("Run disk budget exceeded; output not promoted")
        if resources.get("process_working_set_bytes", 0) > self.options.rss_target_bytes:
            raise ValueError("RSS target exceeded at checkpoint; output not promoted")


def estimated_payload(value) -> int:
    """Recursive estimate including nested containers, independent of JSON serialization."""
    if isinstance(value, str):
        return 32 + len(value.encode("utf-8"))
    if isinstance(value, dict):
        return 64 + sum(estimated_payload(v) for v in value.values())
    if isinstance(value, list):
        return 32 + sum(8 + estimated_payload(v) for v in value)
    return 8


class SparseWriter:
    """One flush is one real row group; catalog locators are generated at that flush."""

    def __init__(self, output: Path, options: BuildOptions, budget: RunBudget):
        self.tables = pq.ParquetWriter(output / "full_tables.parquet", FULL_TABLE_SCHEMA, compression="zstd")
        try:
            self.catalog = pq.ParquetWriter(output / "catalog.parquet", CATALOG_SCHEMA, compression="zstd")
        except Exception:
            self.tables.close()
            raise
        self.options, self.budget = options, budget
        self.batch, self.size, self.group = [], 0, 0
        self.max_batch_rows = self.max_batch_bytes = self.oversized_tables = 0

    def append(self, table: dict, metrics: list[dict]) -> None:
        size = estimated_payload(table) + estimated_payload(metrics)
        if self.batch and (len(self.batch) >= self.options.batch_size or self.size + size > self.options.batch_bytes):
            self.flush()
        self.batch.append((table, metrics))
        self.size += size
        self.oversized_tables += int(size > self.options.batch_bytes)
        if self.size >= self.options.batch_bytes or len(self.batch) >= self.options.batch_size:
            self.flush()

    def flush(self) -> None:
        if not self.batch:
            return
        self.max_batch_rows = max(self.max_batch_rows, len(self.batch))
        self.max_batch_bytes = max(self.max_batch_bytes, self.size)
        self.tables.write_table(pa.Table.from_pylist([t for t, _ in self.batch], schema=FULL_TABLE_SCHEMA),
                                row_group_size=len(self.batch))
        catalog = [catalog_row(t, m, self.group, i) for i, (t, m) in enumerate(self.batch)]
        self.catalog.write_table(pa.Table.from_pylist(catalog, schema=CATALOG_SCHEMA), row_group_size=len(catalog))
        self.group += 1
        self.batch.clear()
        self.size = 0
        self.budget.check()

    def close(self, *, flush: bool) -> None:
        try:
            if flush:
                self.flush()
        finally:
            try:
                self.tables.close()
            finally:
                self.catalog.close()


@contextmanager
def _source_lines(source: Path, run: Path, selected: frozenset[str] | None,
                  connection, scratch: Path, phase: str, options: BuildOptions, budget: RunBudget):
    """Restore original byte offsets after strict V1 reading of a bounded subset file."""
    state = ReadState()
    if selected is None:
        yield read_jsonl(source, state=state, max_line_bytes=options.max_line_bytes), state
        return
    original_stat = _stat(source)
    references = list(_rows(connection, run / "tables.parquet", selected))
    if len(references) != len(selected):
        raise ValueError("Selection contains missing or rejected table IDs")
    path = scratch / f"{phase}-selected.jsonl"
    with source.open("rb") as original, path.open("xb") as target:
        for row in references:
            original.seek(row["byte_offset"])
            raw = original.readline(options.max_line_bytes + 1)
            if len(raw) > options.max_line_bytes or hashlib.sha256(raw).hexdigest() != row["source_line_sha256"]:
                raise ValueError("Raw offset/hash mismatch in selected row")
            target.write(raw)
            budget.check()
    numbers = [r["line_number"] for r in references]
    def restored():
        for line, row in zip(read_jsonl(path, state=state, max_line_bytes=options.max_line_bytes,
                                        source_line_numbers=numbers), references, strict=True):
            yield replace(line, byte_offset=row["byte_offset"])
    yield restored(), state
    if _stat(source) != original_stat:
        raise ValueError("Raw source changed during selected-row audit")


def _match_reference(line, reference: dict) -> None:
    if any(reference[k] != v for k, v in {"line_number": line.line_number,
                                         "byte_offset": line.byte_offset,
                                         "source_line_sha256": line.sha256}.items()):
        raise ValueError("M2 table provenance mismatch")


def _finish_stream(state: ReadState, reference: dict, selected) -> None:
    if not state.complete:
        raise ValueError("Incomplete raw input consumption")
    if selected is None and (state.digest.hexdigest() != reference["input_sha256"]
                             or state.lines != reference["input_lines"]):
        raise ValueError("Raw SHA-256/line count differs from M2")


def _stored_tables(path: Path):
    file = pq.ParquetFile(path)
    for group in range(file.num_row_groups):
        for index, row in enumerate(file.read_row_group(group).to_pylist()):
            yield group, index, row


def reconcile(source: Path, run: Path, output: Path, reference: dict, selected,
              connection, scratch: Path, options: BuildOptions, budget: RunBudget) -> dict:
    """Second raw pass and exact streaming comparison against every M2 column field."""
    for name, schema in (("full_tables", FULL_TABLE_SCHEMA), ("catalog", CATALOG_SCHEMA)):
        if not pq.read_schema(output / f"{name}.parquet").equals(schema):
            raise ValueError(f"V2 schema mismatch: {name}")
    persisted = iter(_stored_tables(output / "full_tables.parquet"))
    catalogs = iter(_rows_catalog(output / "catalog.parquet"))
    originals = iter(_rows(connection, run / "tables.parquet", selected))
    expected_columns = iter(_rows(connection, run / "columns.parquet", selected, columns=True))
    totals = dict(tables=0, columns=0, nonempty_columns=0, memberships=0, cells=0)
    with _source_lines(source, run, selected, connection, scratch, "audit", options, budget) as (lines, state):
        for line in lines:
            row = next(originals, None)
            if row is None:
                raise ValueError("Unexpected raw row beyond M2")
            _match_reference(line, row)
            if not row["accepted"]:
                continue
            stored = next(persisted, None)
            if stored is None:
                raise ValueError("Missing persisted table")
            group, index, table = stored
            audit_raw(table, line)
            if table["issues"] != row["issues"]:
                raise ValueError("M2 diagnostic mismatch")
            metrics = []
            for col in table["columns"]:
                actual = column_metrics(table, col)
                expected = next(expected_columns, None)
                if (actual != expected or col["header"] != actual["header"]
                        or col["is_key_column"] != actual["is_key_column"]):
                    raise ValueError(f"M2 column mismatch: {col['column_id']}")
                metrics.append(actual)
                totals["columns"] += 1
                totals["nonempty_columns"] += int(actual["distinct_count"] > 0)
                totals["memberships"] += actual["distinct_count"]
                totals["cells"] += len(col["cells"])
            if next(catalogs, None) != catalog_row(table, metrics, group, index):
                raise ValueError("Catalog metadata/locator mismatch")
            totals["tables"] += 1
            budget.check()
        _finish_stream(state, reference, selected)
    if any(next(stream, None) is not None for stream in (persisted, catalogs, originals, expected_columns)):
        raise ValueError("Extra V2 or M2 rows after reconciliation")
    if selected is not None and totals["tables"] != len(selected):
        raise ValueError("Incomplete selection")
    if selected is None:
        for v2, m2 in [("tables", "accepted_tables"), ("columns", "columns"),
                       ("nonempty_columns", "nonempty_columns"), ("memberships", "distinct_memberships")]:
            if totals[v2] != reference["totals"][m2]:
                raise ValueError("Global M2 totals mismatch")
    return {"status": "ok", "scope_totals": totals, "discrepancies": 0,
            "scope_input_sha256": state.digest.hexdigest(), "raw_passes": 1}


def _rows_catalog(path: Path):
    for batch in pq.ParquetFile(path).iter_batches(batch_size=128):
        yield from batch.to_pylist()


def load_manifest(output: Path, *, verify_hashes: bool = True) -> dict:
    """Never rebuild missing data; verify the complete artifact identity on open."""
    result = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    if (result.get("version") != VERSION or not result.get("complete")
            or result["compatibility"]["schema_sha256"] != schema_fingerprint()
            or set(result["artifact_sha256"]) != set(ARTIFACTS)):
        raise ValueError("Incomplete/incompatible V2 manifest")
    for name in ARTIFACTS:
        if verify_hashes and sha256_file(output / name) != result["artifact_sha256"][name]:
            raise ValueError(f"Changed V2 artifact: {name}")
    for name, schema in (("full_tables", FULL_TABLE_SCHEMA), ("catalog", CATALOG_SCHEMA)):
        if not pq.read_schema(output / f"{name}.parquet").equals(schema):
            raise ValueError(f"V2 schema mismatch: {name}")
    if result["validation"]["status"] != "ok" or result["validation"]["discrepancies"] != 0:
        raise ValueError("V2 validation not successful")
    return result


def _pilot_gate(pilot: Path | None, compatibility: dict) -> dict:
    if pilot is None:
        raise PermissionError("Full requires a reconciled 10k pilot and separate approval")
    manifest = load_manifest(pilot)
    p = manifest["compatibility"]
    if (p["scope"] != "10k" or manifest["validation"]["scope_totals"]["tables"] != 10000
            or any(p[k] != compatibility[k] for k in (
                "schema_sha256", "m2_manifest_sha256", "raw_sha256", "code_sha256"))):
        raise ValueError("Pilot incompatible with full build")
    return manifest


def build_tables(source: Path, reference_run: Path, output: Path, *, scope: str = "fixture",
                 selected_ids: frozenset[str] | None = None, options: BuildOptions | None = None,
                 authorize_costly: bool = False, summary: Path | None = None,
                 pilot: Path | None = None, selection_proof: Path | None = None) -> dict:
    """Build only new V2 artifacts; compatible completed runs are reused without raw decoding."""
    source, reference_run, output = source.resolve(), reference_run.resolve(), output.resolve()
    options = options or BuildOptions()
    preparation_started = time.perf_counter()
    _authorize(source, reference_run, scope, authorize_costly)
    _protect_output(source, reference_run, output)
    if scope in {"sample", "10k"} and selected_ids is None:
        raise ValueError("Subset scope requires an explicit deterministic selection")
    if scope == "full" and selected_ids is not None:
        raise ValueError("Full scope cannot have a partial selection")
    if scope == "10k" and len(selected_ids) != 10000:
        raise ValueError("10k scope requires exactly 10000 tables")
    reference = _reference(source, reference_run, summary)
    reference_stats = {name: _stat(reference_run / name)
                       for name in (*reference["artifact_sha256"], "manifest.json")}
    before = _stat(source)
    fingerprints = code_fingerprints()
    comp = {"schema_sha256": schema_fingerprint(), "normalization": NORMALIZATION_VERSION,
            "id_version": ID_VERSION, "scope": scope, "source": str(source),
            "source_metadata": list(before), "raw_sha256": reference["input_sha256"],
            "m2_manifest_sha256": sha256_file(reference_run / "manifest.json"),
            "m2_artifact_sha256": reference["artifact_sha256"],
            "selection_sha256": hashlib.sha256("\n".join(sorted(selected_ids)).encode()).hexdigest()
            if selected_ids is not None else None,
            "code_sha256": {name: value["bytes"] for name, value in fingerprints.items()}}
    if scope == "10k":
        if selection_proof is None:
            raise PermissionError("10k requires the existing M3 selection manifest")
        proof = json.loads(selection_proof.read_text(encoding="utf-8"))["compatibility"]["provenance"]
        if (proof["table_count"] != 10000 or proof["scope"] != "10k"
                or proof["seed"] != 42 or proof["selected_ids_sha256"] != comp["selection_sha256"]
                or proof["m2_manifest_sha256"] != comp["m2_manifest_sha256"]
                or proof["corpus_sha256"] != comp["raw_sha256"]
                or proof["columns_sha256"] != reference["artifact_sha256"]["columns.parquet"]):
            raise ValueError("M3 selection provenance mismatch")
    if scope == "full":
        proof = _pilot_gate(pilot, comp)
        if reference["compatibility"]["scope"] != "full":
            raise ValueError("Full V2 requires the full M2 reference")
        required = max(1, int(proof["resources"]["sampled_peak_disk_bytes"] * 550271 / 10000 * 2))
        options = replace(options, disk_budget_bytes=required)
    comp["options"] = asdict(options)
    if output.exists():
        try:
            saved = load_manifest(output)
            if saved["compatibility"] == comp:
                return saved
        except (OSError, ValueError, KeyError):
            pass
        raise FileExistsError(f"Incompatible/incomplete V2 output: {output}; not overwritten")
    resources = resource_snapshot()
    if scope != "fixture":
        if resources.get("available_physical_bytes", 0) < options.minimum_free_ram_bytes:
            raise ValueError("Preflight requires at least 4 GiB free host RAM (configurable)")
        reserve = 10 * 1024**3 if scope == "full" else 0
        disk_parent = output.parent
        while not disk_parent.exists():
            disk_parent = disk_parent.parent
        if shutil.disk_usage(disk_parent).free < options.disk_budget_bytes + reserve:
            raise ValueError("Insufficient disk for output, temporary data and reserve")
    output.mkdir(parents=True)
    scratch = output / "_tmp"
    scratch.mkdir()
    budget = RunBudget(output, options)
    started = time.perf_counter()
    preparation_seconds = started - preparation_started
    writer = SparseWriter(output, options, budget)
    success = False
    try:
        with _connection(scratch, options) as connection:
            originals = iter(_rows(connection, reference_run / "tables.parquet", selected_ids))
            with _source_lines(source, reference_run, selected_ids, connection, scratch,
                               "build", options, budget) as (lines, state):
                for line in lines:
                    expected = next(originals, None)
                    if expected is None:
                        raise ValueError("Unexpected raw row")
                    _match_reference(line, expected)
                    if expected["accepted"]:
                        table, metrics = project_table(line, max_columns=options.max_columns)
                        if table["table_id"] != expected["table_id"] or table["issues"] != expected["issues"]:
                            raise ValueError("Accepted table differs from M2 registry")
                        writer.append(table, metrics)
                    budget.check()
                _finish_stream(state, reference, selected_ids)
                if next(originals, None) is not None:
                    raise ValueError("Missing raw rows")
            success = True
    finally:
        writer.close(flush=success)
    ingestion = time.perf_counter() - started
    with _connection(scratch, options) as connection:
        validation = reconcile(source, reference_run, output, reference, selected_ids,
                               connection, scratch, options, budget)
    validation["raw_passes"] = 2  # One construction pass plus the independent audit pass.
    audit_seconds = time.perf_counter() - started - ingestion
    if (before != _stat(source)
            or any(_stat(reference_run / name) != stamp for name, stamp in reference_stats.items())):
        raise ValueError("Input changed before promotion")
    _write_json(output / "validation.json", validation)
    budget.check()
    # Delete only the two known subset copies created by this successful run.
    for phase in ("build", "audit"):
        temporary = scratch / f"{phase}-selected.jsonl"
        if temporary.exists():
            temporary.unlink()
    hash_started = time.perf_counter()
    hashes = {name: sha256_file(output / name) for name in ARTIFACTS}
    hashing_seconds = time.perf_counter() - hash_started
    manifest = {"version": VERSION, "complete": True, "compatibility": comp,
                "code_fingerprints": fingerprints,
                "created_at_utc": datetime.now(timezone.utc).isoformat(), "validation": validation,
                "elapsed_seconds": time.perf_counter() - preparation_started,
                "preparation_seconds": preparation_seconds, "ingestion_seconds": ingestion,
                "audit_seconds": audit_seconds, "output_hashing_seconds": hashing_seconds,
                "timing_note": "Wall clock; total includes preparation, excludes final manifest serialization. Single run, uncontrolled cache.",
                "resources": {"before": resources, "after": resource_snapshot(),
                              "sampled_peak_disk_bytes": budget.peak_disk,
                              "max_batch_rows": writer.max_batch_rows,
                              "max_batch_estimated_bytes": writer.max_batch_bytes,
                              "oversized_tables": writer.oversized_tables},
                "software": {"python": platform.python_version(), "pyarrow": pa.__version__, "duckdb": duckdb.__version__},
                "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                "working_tree_dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], text=True)),
                "artifact_sha256": hashes}
    pending = output / "manifest.pending.json"
    _write_json(pending, manifest)
    budget.check()
    manifest["resources"]["sampled_peak_disk_bytes"] = budget.peak_disk
    _write_json(pending, manifest)
    budget.check()
    pending.replace(output / "manifest.json")
    return manifest


def _write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["build", "validate", "inspect"])
    parser.add_argument("--config", type=Path, default=Path("config/v2.yaml"))
    parser.add_argument("--scope", required=True, choices=["fixture", "sample", "10k", "full"])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--authorize-costly", action="store_true")
    parser.add_argument("--pilot", type=Path)
    parser.add_argument("--prepare-fixture-reference", action="store_true",
                        help="Explicitly create/reuse an M2 reference for the small synthetic fixture only")
    args = parser.parse_args(argv)
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    settings = config["scopes"][args.scope]
    if args.prepare_fixture_reference and (args.action != "build" or args.scope != "fixture"):
        raise ValueError("Fixture reference preparation is only allowed for fixture build")
    output = args.output or Path(config["output_root"]) / args.scope
    if args.action == "inspect":
        manifest = load_manifest(output, verify_hashes=False)
        if manifest["compatibility"]["scope"] != args.scope:
            raise ValueError("Requested scope differs from artifact scope")
        print(json.dumps({"scope": manifest["compatibility"]["scope"],
                          "validation": manifest["validation"], "hashes_verified": False}, indent=2))
        return
    source, run = Path(settings["source"]), Path(settings["m2_run"])
    _authorize(source.resolve(), run.resolve(), args.scope, args.authorize_costly)
    if args.prepare_fixture_reference:
        from src.data.pipeline import process_dataset
        process_dataset(source, run, scope="synthetic-v2-fixture")
    options = BuildOptions(**config.get("budgets", {}))
    selected = None
    if args.scope == "10k":
        selected = select_table_ids(run / "tables.parquet", 10000, seed=42)
        index = json.loads(Path(config["m3_10k_manifest"]).read_text(encoding="utf-8"))
        digest = hashlib.sha256("\n".join(sorted(selected)).encode()).hexdigest()
        if digest != index["compatibility"]["provenance"]["selected_ids_sha256"]:
            raise ValueError("M3 10k selection mismatch")
    elif args.scope == "sample":
        discovery = json.loads(Path(config["discovery_manifest"]).read_text(encoding="utf-8"))
        numbers = discovery["source_line_numbers"]
        with duckdb.connect() as connection:
            selected = frozenset(r[0] for r in connection.execute(
                "SELECT table_id FROM read_parquet(?) WHERE accepted AND list_contains(?, line_number)",
                [str(run / "tables.parquet"), numbers]).fetchall())
        if len(selected) != len(numbers):
            raise ValueError("M1 sample selection mismatch")
    if args.action == "build":
        result = build_tables(source, run, output, scope=args.scope, selected_ids=selected,
                              options=options, authorize_costly=args.authorize_costly,
                              summary=Path(config["m2_summary"]) if args.scope != "fixture" else None,
                              pilot=args.pilot,
                              selection_proof=Path(config["m3_10k_manifest"]) if args.scope == "10k" else None)
    else:
        saved = load_manifest(output)
        reference = _reference(source.resolve(), run.resolve(), None)
        if (saved["compatibility"]["scope"] != args.scope
                or saved["compatibility"]["m2_manifest_sha256"] != sha256_file(run / "manifest.json")):
            raise ValueError("Audit scope/reference differs from built artifacts")
        scratch = output / f"_audit-{time.time_ns()}"
        scratch.mkdir()
        with _connection(scratch, options) as connection:
            result = reconcile(source.resolve(), run.resolve(), output, reference, selected,
                               connection, scratch, options, RunBudget(output, options))
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
