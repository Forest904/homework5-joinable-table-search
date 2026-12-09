"""Independent exact baseline: direct intersections, no postings or shared counting."""
from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from src.index.m3_data import iter_columns
from src.search.contracts import SearchHit, prepare_query


def search(columns: Iterable[dict], values: Iterable[str | None], k: int,
           *, excluded_ids: Iterable[str] = ()) -> list[SearchHit]:
    query = prepare_query(values, k, excluded_ids)
    if not query.values:
        return []
    query_values = frozenset(query.values)
    matches = []
    for column in columns:
        if column["column_id"] in query.excluded_ids:
            continue
        overlap = len(query_values.intersection(column["values"]))
        if overlap:
            matches.append(SearchHit(column["column_id"], column["table_id"], column.get("header"),
                                     column.get("source"), overlap, overlap/len(query_values)))
    # Full sort is intentional: independent reference for the heap implementation.
    return sorted(matches, key=lambda hit:(-hit.overlap, hit.column_id))[:query.k]


def search_parquet(path: Path, values: Iterable[str | None], k: int,
                   *, selected: frozenset[str] | None = None, excluded_ids: Iterable[str] = ()) -> list[SearchHit]:
    return search(iter_columns(path, selected), values, k, excluded_ids=excluded_ids)
