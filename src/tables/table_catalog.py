"""Read-only DuckDB catalog and bounded row-group access to verified V2 artifacts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import hashlib
from tempfile import TemporaryDirectory
from threading import RLock
import time

import duckdb
import pyarrow.parquet as pq

from src.tables.full_tables import ARTIFACTS, load_manifest

SOURCE_DIGEST = hashlib.sha256(Path(__file__).read_bytes()).digest()
COMPACT_GROUP_THRESHOLD = 256
CATALOG_CACHE_LIMIT = 64 * 1024**2


@dataclass(frozen=True)
class CatalogPage:
    items: list[dict]
    total: int
    groups: tuple[str, ...]


def group_label(row: dict) -> str:
    if row["reference_context"]:
        return row["reference_context"]
    return f"Source: {row['source']}" if row["source"] else "Senza contesto"


class TableCatalog:
    """Verify hashes once on open, then guard file identity before/after every read.

    Files must remain immutable for this object's lifetime. No raw-data fallback,
    in-place updates or background building is supported.
    """

    def __init__(self, output: Path):
        self.output = output.resolve()
        self._identity = self._stats()
        self.manifest = load_manifest(self.output)
        # Recheck after the hash verification to detect concurrent file changes.
        if self._stats() != self._identity:
            raise ValueError("V2 artifacts changed while opening catalog")
        self.last_read_ms = 0.0
        self._lock = RLock()
        self._full_reader = None
        self._temporary = None
        self._catalog_path = self.output / 'catalog.parquet'
        self.cache_info = {'compacted': False}
        self._compact_catalog()
        self._guard()

    def _compact_catalog(self) -> None:
        """Repack only metadata into a bounded private temporary cache.

        M2/V2 artifacts are never rewritten. Thousands of tiny row groups make
        the catalog expensive to scan; preserve every field and row verbatim.
        No table cells or raw records are read here.
        """
        started = time.perf_counter()
        with pq.ParquetFile(self._catalog_path) as source:
            self.cache_info['source_row_groups'] = source.num_row_groups
            if source.num_row_groups <= COMPACT_GROUP_THRESHOLD:
                return
            temporary = TemporaryDirectory(prefix='mentor-v2-catalog-')
            path = Path(temporary.name) / 'catalog.parquet'
            rows = 0
            try:
                with pq.ParquetWriter(path, source.schema_arrow, compression='zstd') as writer:
                    for batch in source.iter_batches(batch_size=8192):
                        writer.write_batch(batch, row_group_size=8192)
                        rows += batch.num_rows
                        if path.stat().st_size > CATALOG_CACHE_LIMIT:
                            raise ValueError('Temporary catalog exceeds 64 MiB')
                with pq.ParquetFile(path) as check:
                    if (rows != source.metadata.num_rows or check.metadata.num_rows != rows
                            or not check.schema_arrow.equals(source.schema_arrow)):
                        raise ValueError('Temporary catalog schema/count mismatch')
                    groups = check.num_row_groups
                if path.stat().st_size > CATALOG_CACHE_LIMIT:
                    raise ValueError('Temporary catalog exceeds 64 MiB')
            except BaseException:
                temporary.cleanup()
                raise
        self._temporary = temporary
        self._catalog_path = path
        self._cache_identity = (path.stat().st_size, path.stat().st_mtime_ns)
        self.cache_info.update(compacted=True, bytes=path.stat().st_size, row_groups=groups,
                               preparation_ms=(time.perf_counter() - started) * 1000)

    def close(self) -> None:
        """Release cached footer/temporary metadata when a UI resource is evicted."""
        with self._lock:
            if self._full_reader is not None:
                self._full_reader.close()
                self._full_reader = None
            if self._temporary is not None:
                self._temporary.cleanup()
                self._temporary = None

    def _stats(self) -> dict:
        return {name: ((self.output / name).stat().st_size, (self.output / name).stat().st_mtime_ns)
                for name in (*ARTIFACTS, "manifest.json")}

    def _guard(self) -> None:
        if self._stats() != self._identity:
            raise ValueError("V2 artifacts changed; reopen a verified immutable version")
        if getattr(self, '_temporary', None) is not None:
            info = self._catalog_path.stat()
            if (info.st_size, info.st_mtime_ns) != self._cache_identity:
                raise ValueError('Temporary catalog changed; reopen a verified version')

    def search_tables(self, text: str, *, limit: int = 25, offset: int = 0) -> CatalogPage:
        if type(limit) is not int or limit <= 0 or type(offset) is not int or offset < 0:
            raise ValueError("Catalog limit must be positive and offset non-negative integers")
        if not isinstance(text, str):
            raise ValueError("Catalog query must be text")
        self._guard()
        query = text.strip()
        # Avoid touching nested columns on an empty search: the full catalog can
        # contain very wide tables and an empty query needs no header predicate.
        if query:
            predicate = """(contains(lower(coalesce(reference_context, '')), lower(?))
                OR contains(lower(coalesce(source, '')), lower(?))
                OR len(list_filter(columns, col ->
                    contains(lower(coalesce(col.header, '')), lower(?)))) > 0)"""
            args = [str(self._catalog_path), query, query, query]
        else:
            predicate = "TRUE"
            args = [str(self._catalog_path)]
        with duckdb.connect(config={"memory_limit": "128MB", "threads": "1"}) as connection:
            # Evaluate the expensive header predicate once, retaining only
            # scalar keys. Count and page share the same bounded DuckDB scan.
            total, ids = connection.execute(f"""
                WITH matched AS MATERIALIZED (
                    SELECT table_id, coalesce(reference_context, source, '') AS sort_key
                    FROM read_parquet(?) WHERE {predicate}
                )
                SELECT (SELECT count(*) FROM matched),
                    (SELECT list(table_id ORDER BY sort_key, table_id) FROM (
                        SELECT * FROM matched ORDER BY sort_key, table_id LIMIT ? OFFSET ?
                    ) selected)
                """, args + [limit, offset]).fetchone()
            ids = ids or []
            if ids:
                rows = connection.execute(
                    "SELECT * FROM read_parquet(?) WHERE list_contains(?, table_id)",
                    [str(self._catalog_path), ids]).to_arrow_table().to_pylist()
                by_id = {row['table_id']: row for row in rows}
                if len(rows) != len(ids) or set(by_id) != set(ids):
                    raise ValueError("Catalog IDs missing or duplicated")
                result = [by_id[table_id] for table_id in ids]
            else:
                result = []
        self._guard()
        return CatalogPage(result, total, tuple(dict.fromkeys(group_label(row) for row in result)))

    def describe_tables(self, table_ids: list[str]) -> dict[str, dict]:
        """Fetch only scalar metadata for a bounded candidate page."""
        if len(table_ids) > 25:
            raise ValueError('Metadata requests are limited to one page')
        self._guard()
        with duckdb.connect(config={'memory_limit': '128MB', 'threads': '1'}) as connection:
            rows = connection.execute(
                'SELECT table_id, reference_context, source, row_count, column_count '
                'FROM read_parquet(?) WHERE list_contains(?, table_id)',
                [str(self._catalog_path), table_ids]).to_arrow_table().to_pylist()
        self._guard()
        result = {row['table_id']: row for row in rows}
        if len(rows) != len(set(table_ids)) or set(result) != set(table_ids):
            raise ValueError('Candidate metadata missing or duplicated')
        return result

    def get_table(self, table_id: str) -> dict | None:
        if not isinstance(table_id, str) or not table_id:
            raise ValueError("A stable table ID is required")
        self._guard()
        started = time.perf_counter()
        with duckdb.connect(config={"memory_limit": "128MB", "threads": "1"}) as connection:
            rows = connection.execute("SELECT row_group, row_in_group FROM read_parquet(?) WHERE table_id = ?",
                                      [str(self._catalog_path), table_id]).fetchall()
        if not rows:
            self._guard()
            return None
        if len(rows) != 1:
            raise ValueError("Duplicate table ID in catalog")
        group, index = rows[0]
        # Cache the footer only, never all row groups or all corpus cells.
        with self._lock:
            if self._full_reader is None:
                self._full_reader = pq.ParquetFile(self.output / "full_tables.parquet")
            if not 0 <= group < self._full_reader.num_row_groups:
                raise ValueError("Invalid catalog row-group locator")
            batch = self._full_reader.read_row_group(group)
        if not 0 <= index < batch.num_rows:
            raise ValueError("Invalid catalog row locator")
        result = batch.slice(index, 1).to_pylist()[0]
        if result["table_id"] != table_id:
            raise ValueError("Catalog locator/table ID mismatch")
        self._guard()
        self.last_read_ms = (time.perf_counter() - started) * 1000
        return result


def preview_row_indices(table: dict, row_offset: int, row_limit: int) -> list[int]:
    """Map displayed rows to physical rows; hide rows containing only headers."""
    header_rows, data_rows = set(), set()
    for column in table['columns']:
        for cell in column['cells']:
            (header_rows if cell['is_header'] else data_rows).add(cell['row_index'])
    header_only = header_rows - data_rows
    selected = []
    seen = 0
    for physical_row in range(table['row_count']):
        if physical_row in header_only:
            continue
        if seen >= row_offset:
            selected.append(physical_row)
            if len(selected) == row_limit:
                break
        seen += 1
    return selected


def preview_rows(table: dict, summaries: list[dict], *, row_offset: int = 0,
                 row_limit: int = 25, column_offset: int = 0, column_limit: int = 10,
                 show_empty: bool = False) -> tuple[list[dict], int]:
    """Densify only the requested viewport; original row/column coordinates are kept."""
    for offset in (row_offset, column_offset):
        if type(offset) is not int or offset < 0:
            raise ValueError("Preview offsets must be non-negative")
    if any(type(n) is not int or n <= 0 for n in (row_limit, column_limit)):
        raise ValueError("Preview limits must be positive")
    allowed = {c["column_index"] for c in summaries if show_empty or c["distinct_count"] > 0}
    columns = [c for c in table["columns"] if c["column_index"] in allowed]
    visible = columns[column_offset:column_offset + column_limit]
    indices = preview_row_indices(table, row_offset, row_limit)
    wanted = set(indices)
    lookups = {c["column_index"]: {cell["row_index"]: cell for cell in c["cells"]
                                  if cell["row_index"] in wanted}
               for c in visible}
    rows = []
    for index in indices:
        row = {}
        for col in visible:
            key = f"column_{col['column_index']}"
            cell = lookups[col["column_index"]].get(index)
            if cell is None:
                value = "[cella assente]"
            elif cell["is_header"]:
                value = ""  # An header in a mixed row is not a data value.
            else:
                value = cell["text"] if cell["text_status"] in {"present", "blank"} else f"[{cell['text_status']}]"
            row[key] = value
        rows.append(row)
    return rows, len(columns)
