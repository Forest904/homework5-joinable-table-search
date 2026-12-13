"""Table-level ranking from complete, independently counted MergeList overlaps."""

from collections import defaultdict
from heapq import nsmallest
from math import lcm

from src.search.contracts import Metrics, prepare_query
from src.search.mergelist import count_matches


def column_table(column_id):
    prefix, _, suffix = column_id.rpartition(":")
    if not prefix.startswith("mentor:") or not suffix.isascii() or not suffix.isdecimal():
        raise RuntimeError("Invalid column identity in exact index")
    return prefix.removeprefix("mentor:")


def rank_tables(backend, queries, source_ids, limit):
    prepared = [prepare_query(values, 1) for values in queries]
    denominator = lcm(*(len(query.values) for query in prepared))
    totals = defaultdict(lambda: [0, 0, 0, {}])
    with backend.snapshot(Metrics()) as session:
        for index, query in enumerate(prepared):
            best = {}
            for column_id, overlap in count_matches(session, query, Metrics()).items():
                table_id = column_table(column_id)
                if table_id in source_ids:
                    continue
                previous = best.get(table_id)
                if previous is None or (-overlap, column_id) < (-previous[1], previous[0]):
                    best[table_id] = (column_id, overlap)
            weight = denominator // len(query.values)
            for table_id, (column_id, overlap) in best.items():
                score = totals[table_id]
                score[0] += overlap * weight
                score[1] += 1
                score[2] += overlap
                score[3][index] = (column_id, overlap)
            session.check_deadline()
        winners = nsmallest(limit, totals, key=lambda oid: (*(-value for value in totals[oid][:3]), oid))
        session.check_deadline()
    return len(totals), [(oid, totals[oid][0] / (denominator * len(prepared)), totals[oid][3])
                         for oid in winners]
