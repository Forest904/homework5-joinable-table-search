"""Read-only DuckDB catalog and bounded row-group access to verified V2 artifacts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import time

import duckdb
import pyarrow.parquet as pq

from src.full_tables import ARTIFACTS, load_manifest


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

    def _stats(self) -> dict:
        return {name: ((self.output / name).stat().st_size, (self.output / name).stat().st_mtime_ns)
                for name in (*ARTIFACTS, "manifest.json")}

    def _guard(self) -> None:
        if self._stats() != self._identity:
            raise ValueError("V2 artifacts changed; reopen a verified immutable version")

    def search_tables(self, text: str, *, limit: int = 25, offset: int = 0) -> CatalogPage:
        if type(limit) is not int or limit <= 0 or type(offset) is not int or offset < 0:
            raise ValueError("Catalog limit must be positive and offset non-negative integers")
        if not isinstance(text, str):
            raise ValueError("Catalog query must be text")
        self._guard()
        query = text.strip()
        predicate = """(? = '' OR contains(lower(coalesce(reference_context, '')), lower(?))
            OR contains(lower(coalesce(source, '')), lower(?))
            OR EXISTS (SELECT 1 FROM unnest(columns) AS u(col)
                       WHERE contains(lower(coalesce(col.header, '')), lower(?))))"""
        args = [str(self.output / "catalog.parquet"), query, query, query, query]
        with duckdb.connect(config={"memory_limit": "128MB", "threads": "1"}) as connection:
            total = connection.execute(f"SELECT count(*) FROM read_parquet(?) WHERE {predicate}", args).fetchone()[0]
            result = connection.execute(
                f"SELECT * FROM read_parquet(?) WHERE {predicate} "
                "ORDER BY coalesce(reference_context, source, ''), table_id LIMIT ? OFFSET ?",
                args + [limit, offset]).to_arrow_table().to_pylist()
        self._guard()
        return CatalogPage(result, total, tuple(dict.fromkeys(group_label(row) for row in result)))

    def get_table(self, table_id: str) -> dict | None:
        if not isinstance(table_id, str) or not table_id:
            raise ValueError("A stable table ID is required")
        self._guard()
        started = time.perf_counter()
        with duckdb.connect(config={"memory_limit": "128MB", "threads": "1"}) as connection:
            rows = connection.execute("SELECT row_group, row_in_group FROM read_parquet(?) WHERE table_id = ?",
                                      [str(self.output / "catalog.parquet"), table_id]).fetchall()
        if not rows:
            self._guard()
            return None
        if len(rows) != 1:
            raise ValueError("Duplicate table ID in catalog")
        group, index = rows[0]
        file = pq.ParquetFile(self.output / "full_tables.parquet")
        if not 0 <= group < file.num_row_groups:
            raise ValueError("Invalid catalog row-group locator")
        batch = file.read_row_group(group)
        if not 0 <= index < batch.num_rows:
            raise ValueError("Invalid catalog row locator")
        result = batch.slice(index, 1).to_pylist()[0]
        if result["table_id"] != table_id:
            raise ValueError("Catalog locator/table ID mismatch")
        self._guard()
        self.last_read_ms = (time.perf_counter() - started) * 1000
        return result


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
    lookups = {c["column_index"]: {cell["row_index"]: cell for cell in c["cells"]
                                  if row_offset <= cell["row_index"] < row_offset + row_limit}
               for c in visible}
    rows = []
    for index in range(row_offset, min(table["row_count"], row_offset + row_limit)):
        row = {"Riga originale": index}
        for col in visible:
            key = f"[{col['column_index']}] {col['header'] or '(senza header)'}"
            cell = lookups[col["column_index"]].get(index)
            if cell is None:
                value = "[cella assente]"
            else:
                value = cell["text"] if cell["text_status"] in {"present", "blank"} else f"[{cell['text_status']}]"
                if cell["is_header"]:
                    value = f"[header] {value}"
            row[key] = value
        rows.append(row)
    return rows, len(columns)
