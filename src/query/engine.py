"""V2 exact MergeList, per-column IDF and aggregation before table top-k.

V1 modules are unchanged. All query columns share one posting snapshot; no
per-query top-k is allowed before table aggregation.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
import heapq
import math
import time

from src.query.query_builder import QueryColumn
from src.search.contracts import Metrics, PostingBackend, prepare_query
from src.query.frequencies import Frequencies

MODES = ('Standard', 'Informative')


@dataclass(frozen=True)
class ColumnMatch:
    query_index: int
    column_id: str
    table_id: str
    overlap: int
    information: float
    coverage: float
    informative_coverage: float


@dataclass(frozen=True)
class TableMatch:
    table_id: str
    coverage: float
    informative_coverage: float
    best: tuple[ColumnMatch | None, ...]
    matches: tuple[ColumnMatch, ...]


@dataclass
class V2Metrics:
    postings: Metrics = field(default_factory=Metrics)
    query_columns: int = 0
    column_candidates: int = 0
    table_candidates: int = 0
    df_time_ms: float = 0.0
    df_verification_time_ms: float = 0.0
    df_lookup_time_ms: float = 0.0
    identity_time_ms: float = 0.0
    preparation_time_ms: float = 0.0
    match_construction_time_ms: float = 0.0
    df_requests: int = 0
    aggregation_time_ms: float = 0.0
    total_time_ms: float = 0.0


@dataclass
class V2Result:
    queries: tuple[QueryColumn, ...]
    mode: str
    tables: list[TableMatch]
    column_matches: list[ColumnMatch]
    metrics: V2Metrics

    def column_ranking(self, query_index: int) -> list[ColumnMatch]:
        """Explicit evaluation view; column ranks are not table top-k positions."""
        return sorted((m for m in self.column_matches if m.query_index == query_index),
                      key=lambda m: column_key(m, self.mode))


def column_key(match: ColumnMatch, mode: str) -> tuple:
    return ((-match.overlap, -match.information, match.column_id) if mode == 'Standard'
            else (-match.information, -match.overlap, match.column_id))


def table_key(match: TableMatch, mode: str) -> tuple:
    return ((-match.coverage, -match.informative_coverage, match.table_id) if mode == 'Standard'
            else (-match.informative_coverage, -match.coverage, match.table_id))


def prepare_columns(queries: tuple[QueryColumn, ...], mode: str, k: int | None) -> tuple[QueryColumn, ...]:
    if mode not in MODES:
        raise ValueError('Modalità ranking non valida.')
    if k is not None and (type(k) is not int or k <= 0):
        raise ValueError('k deve essere intero positivo oppure None per tutti.')
    if len({q.column_id for q in queries}) != len(queries):
        raise ValueError('Colonne query duplicate.')
    prepared = []
    for query in queries:
        values = prepare_query(query.values, 1).values
        if not values:
            raise ValueError('Una colonna query non può essere vuota.')
        if any(len(v.encode('utf-8')) > 32766 for v in values):
            raise ValueError('Valore query oltre il limite keyword; nessun troncamento.')
        prepared.append(QueryColumn(query.column_id, values))
    return tuple(prepared)


def table_from_column(column_id: str) -> str:
    parts = column_id.split(':')
    if len(parts) != 3 or parts[0] != 'mentor' or not parts[1] or not parts[2].isascii() or not parts[2].isdigit():
        raise ValueError('ID colonna incompatibile con il contratto Mentor V1.')
    return parts[1]


def search(backend: PostingBackend, queries: tuple[QueryColumn, ...], frequencies: Frequencies,
           *, mode: str = 'Standard', k: int | None = 10,
           source_table_id: str | None = None, metrics: V2Metrics | None = None) -> V2Result:
    """Read all postings including source, check df, then exclude source in Python.

    Absent values have ln(N/max(1,df)) in the denominator, as approved. Overlap
    remains positive even when every matched term has zero information weight.
    """
    started = time.perf_counter()
    telemetry = metrics if metrics is not None else V2Metrics()
    prepared = prepare_columns(queries, mode, k)
    terms = tuple(sorted({v for q in prepared for v in q.values}))
    frequencies.validate(terms)
    telemetry.query_columns = len(prepared)
    telemetry.postings.query_cardinality = sum(len(q.values) for q in prepared)
    matches = []
    try:
        if not prepared or frequencies.documents == 0:
            return V2Result(prepared, mode, [], [], telemetry)
        weights = {v: math.log(frequencies.documents / max(1, frequencies.values[v])) for v in terms}
        # A value shared by query columns has one logical posting list. Fan out
        # its streamed IDs to their counters without retaining/caching postings.
        recipients = defaultdict(list)
        counts = [defaultdict(int) for _ in prepared]
        information = [defaultdict(float) for _ in prepared]
        for qi, query in enumerate(prepared):
            for value in query.values:
                recipients[value].append(qi)
        with backend.snapshot(telemetry.postings) as session:
            for value in terms:
                observed = 0
                for page in session.posting_pages(value):
                    phase = time.perf_counter()
                    observed += len(page)
                    telemetry.postings.postings_read += len(page)
                    for column_id in page:
                        if table_from_column(column_id) != source_table_id:
                            for qi in recipients[value]:
                                counts[qi][column_id] += 1
                                information[qi][column_id] += weights[value]
                    telemetry.postings.counting_time_ms += (time.perf_counter() - phase) * 1000
                if observed != frequencies.values[value]:
                    raise ValueError(f'Posting/df incoerenti per {value!r}: {observed} != {frequencies.values[value]}')
        phase = time.perf_counter()
        for qi, query in enumerate(prepared):
            denominator = sum(weights[v] for v in query.values)
            for column_id, overlap in counts[qi].items():
                coverage = overlap / len(query.values)
                matches.append(ColumnMatch(qi, column_id, table_from_column(column_id), overlap,
                                           information[qi][column_id], coverage,
                                           information[qi][column_id] / denominator if denominator else coverage))
            counts[qi].clear()
            information[qi].clear()
        telemetry.match_construction_time_ms = (time.perf_counter() - phase) * 1000
        telemetry.column_candidates = len(matches)
        telemetry.postings.candidate_count = len(matches)
        phase = time.perf_counter()
        grouped = defaultdict(list)
        for match in matches:
            grouped[match.table_id].append(match)
        tables = []
        for table_id, candidates in grouped.items():
            best = [None] * len(prepared)
            for match in candidates:
                qi = match.query_index
                if best[qi] is None or column_key(match, mode) < column_key(best[qi], mode):
                    best[qi] = match
            coverage = sum(m.coverage if m else 0.0 for m in best) / len(prepared)
            informative = sum(m.informative_coverage if m else 0.0 for m in best) / len(prepared)
            tables.append(TableMatch(table_id, coverage, informative, tuple(best), tuple(candidates)))
        telemetry.aggregation_time_ms = (time.perf_counter() - phase) * 1000
        telemetry.table_candidates = len(tables)
        phase = time.perf_counter()
        winners = (sorted(tables, key=lambda m: table_key(m, mode)) if k is None
                   else heapq.nsmallest(k, tables, key=lambda m: table_key(m, mode)))
        telemetry.postings.ranking_time_ms = (time.perf_counter() - phase) * 1000
        return V2Result(prepared, mode, winners, matches, telemetry)
    finally:
        telemetry.total_time_ms = (time.perf_counter() - started) * 1000
        telemetry.postings.total_time_ms = telemetry.total_time_ms
        telemetry.postings.overhead_time_ms = telemetry.total_time_ms - sum((
            telemetry.postings.retrieval_time_ms, telemetry.postings.counting_time_ms,
            telemetry.postings.ranking_time_ms, telemetry.postings.metadata_time_ms,
            telemetry.aggregation_time_ms, telemetry.match_construction_time_ms))
