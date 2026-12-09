"""Independent V2 oracle: two streaming passes and direct set intersections.

No posting backend, MergeList counter or aggregation helpers are used. The first
pass computes exact scope df, the second scores columns and groups tables.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
import math

from src.index.m3_data import iter_columns
from src.data.preprocessing import normalize_values
from src.query.query_builder import QueryColumn
from src.query.engine import ColumnMatch, TableMatch


def search(columns: Callable[[], Iterable[dict]], queries: tuple[QueryColumn, ...], *,
           mode: str = 'Standard', k: int | None = 10,
           source_table_id: str | None = None) -> tuple[list[TableMatch], list[ColumnMatch]]:
    if mode not in {'Standard', 'Informative'} or (k is not None and (type(k) is not int or k <= 0)):
        raise ValueError('Modalità o k non validi.')
    normalized = [tuple(sorted(normalize_values(q.values))) for q in queries]
    if any(not q for q in normalized) or len({q.column_id for q in queries}) != len(queries):
        raise ValueError('Query vuote o duplicate.')
    if not queries:
        return [], []
    dfs = dict.fromkeys({v for q in normalized for v in q}, 0)
    documents = 0
    for row in columns():
        distinct = set(row['values'])
        if distinct:
            documents += 1
            for value in dfs:
                dfs[value] += value in distinct
    if not documents:
        return [], []
    matches = []
    grouped = {}
    for row in columns():
        if row['table_id'] == source_table_id:
            continue
        values = set(row['values'])
        for qi, query in enumerate(normalized):
            intersection = values.intersection(query)
            if not intersection:
                continue
            overlap = len(intersection)
            information = sum(math.log(documents / dfs[v]) for v in sorted(intersection))
            possible = sum(math.log(documents / max(1, dfs[v])) for v in query)
            coverage = overlap / len(query)
            match = ColumnMatch(qi, row['column_id'], row['table_id'], overlap, information,
                                coverage, information / possible if possible else coverage)
            matches.append(match)
            grouped.setdefault(row['table_id'], []).append(match)
    tables = []
    for table_id, candidates in grouped.items():
        best = []
        for qi in range(len(queries)):
            choices = [m for m in candidates if m.query_index == qi]
            if mode == 'Standard':
                choices.sort(key=lambda m: (-m.overlap, -m.information, m.column_id))
            else:
                choices.sort(key=lambda m: (-m.information, -m.overlap, m.column_id))
            best.append(choices[0] if choices else None)
        coverage = sum(m.coverage if m else 0.0 for m in best) / len(queries)
        informative = sum(m.informative_coverage if m else 0.0 for m in best) / len(queries)
        tables.append(TableMatch(table_id, coverage, informative, tuple(best), tuple(candidates)))
    if mode == 'Standard':
        tables.sort(key=lambda m: (-m.coverage, -m.informative_coverage, m.table_id))
    else:
        tables.sort(key=lambda m: (-m.informative_coverage, -m.coverage, m.table_id))
    return tables if k is None else tables[:k], matches


def search_parquet(path: Path, queries: tuple[QueryColumn, ...], *, selected=None, **kwargs):
    """Two bounded reads, including I/O; never load the full corpus in RAM."""
    return search(lambda: iter_columns(path, selected), queries, **kwargs)
