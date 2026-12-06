"""Explicit MergeList: complete postings, Python counters, exact heap top-k."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
import heapq
import time

from src.search import Metrics, PostingBackend, SearchHit, prepare_query


@dataclass
class SearchResult:
    hits: list[SearchHit]
    metrics: Metrics


def search(backend: PostingBackend, values: Iterable[str | None], k: int,
           *, excluded_ids: Iterable[str] = (), metrics: Metrics | None = None) -> SearchResult:
    """Never return a partial ranking; count exclusions only after reading posting IDs."""
    started = time.perf_counter()
    metrics = metrics if metrics is not None else Metrics()
    try:
        query = prepare_query(values, k, excluded_ids)
        metrics.query_cardinality = len(query.values)
        if not query.values:
            return SearchResult([], metrics)
        counts = defaultdict(int)
        with backend.snapshot(metrics) as session:
            for value in query.values:
                for page in session.posting_pages(value):
                    phase = time.perf_counter()
                    metrics.postings_read += len(page)
                    for column_id in page:
                        if column_id not in query.excluded_ids:
                            counts[column_id] += 1
                    metrics.counting_time_ms += (time.perf_counter()-phase)*1000
            metrics.candidate_count = len(counts)
            phase = time.perf_counter()
            winners = heapq.nsmallest(query.k, counts.items(), key=lambda item:(-item[1], item[0]))
            metrics.ranking_time_ms = (time.perf_counter()-phase)*1000
            phase = time.perf_counter()
            metadata = session.metadata([column_id for column_id, _ in winners]) if winners else {}
            metrics.metadata_time_ms = (time.perf_counter()-phase)*1000
            hits = [SearchHit(column_id, metadata[column_id]["table_id"],
                    metadata[column_id].get("header"), metadata[column_id].get("source"),
                    overlap, overlap/len(query.values)) for column_id, overlap in winners]
        return SearchResult(hits, metrics)
    finally:
        metrics.total_time_ms = (time.perf_counter()-started)*1000
        metrics.overhead_time_ms = metrics.total_time_ms - sum((metrics.retrieval_time_ms,
            metrics.counting_time_ms, metrics.ranking_time_ms, metrics.metadata_time_ms))
