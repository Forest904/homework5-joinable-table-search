"""Manual and differential V2 contracts, independently of live Elasticsearch."""
from contextlib import contextmanager
import math
import random

import pytest

from src.query.query_builder import QueryColumn, apply_selection, build_query, selected_viewport_cells
from src.query.frequencies import Frequencies
from src.query.engine import search
from src.query.reference import search as brute_force


def column(table, index, values):
    return {'table_id': table, 'column_id': f'mentor:{table}:{index}', 'values': values}


def frequencies(rows, queries):
    nonempty = [r for r in rows if r['values']]
    return Frequencies(len(nonempty), {v: sum(v in r['values'] for r in nonempty)
                                      for q in queries for v in q.values})


def normalized_tables(tables):
    return [(t.table_id, t.coverage, t.informative_coverage, t.best,
             sorted(t.matches, key=lambda m: (m.query_index, m.column_id))) for t in tables]


def test_manual_idf_breaks_overlap_tie_and_excludes_whole_source(memory_backend):
    rows = [column('source', 0, ['common']), column('source', 1, ['common']),
            column('a', 0, ['common']), column('b', 0, ['rare']), column('empty', 0, [])]
    queries = (QueryColumn('q', ('common', 'rare', 'absent')),)
    backend = memory_backend(rows, page_size=1)
    result = search(backend, queries, frequencies(rows, queries), source_table_id='source')
    assert [t.table_id for t in result.tables] == ['b', 'a']
    assert result.tables[0].coverage == 1/3
    assert result.tables[0].best[0].information == math.log(4)
    assert result.metrics.postings.postings_read == 4  # Source still read and in df/N.
    assert result.metrics.table_candidates == 2
    assert backend.opened == backend.closed == 1
    expected_denominator = math.log(4/3) + math.log(4) + math.log(4)
    assert result.tables[0].informative_coverage == math.log(4) / expected_denominator


def test_df_equal_N_keeps_positive_candidates_with_zero_information(memory_backend):
    rows = [column('b', 0, ['same']), column('a', 0, ['same'])]
    queries = (QueryColumn('q', ('same',)),)
    for mode in ('Standard', 'Informative'):
        result = search(memory_backend(rows), queries, frequencies(rows, queries), mode=mode)
        assert [t.table_id for t in result.tables] == ['a', 'b']
        assert all(t.informative_coverage == 1 and t.best[0].information == 0 for t in result.tables)


def test_no_per_query_truncation_before_table_aggregation(memory_backend):
    queries = (QueryColumn('q0', ('a', 'b', 'c', 'd')), QueryColumn('q1', ('e', 'f', 'g', 'h')))
    rows = [column('a', 0, ['a', 'b', 'c', 'd']), column('c', 0, ['e', 'f', 'g', 'h']),
            column('b', 0, ['a', 'b', 'c']), column('b', 1, ['e', 'f', 'g'])]
    result = search(memory_backend(rows), queries, frequencies(rows, queries), k=1)
    assert result.tables[0].table_id == 'b' and result.tables[0].coverage == 0.75
    assert result.metrics.table_candidates == 3


def test_multiple_candidates_preserved_and_best_can_serve_multiple_queries(memory_backend):
    rows = [column('a', 0, ['x']), column('a', 1, ['x']), column('b', 0, ['x'])]
    queries = (QueryColumn('q0', ('x',)), QueryColumn('q1', ('x',)))
    result = search(memory_backend(rows), queries, frequencies(rows, queries), k=None)
    assert len(result.tables[0].matches) == 4
    assert [m.column_id for m in result.tables[0].best] == ['mentor:a:0', 'mentor:a:0']
    assert len(result.column_ranking(0)) == 3


@pytest.mark.parametrize('mode', ['Standard', 'Informative'])
@pytest.mark.parametrize('page_size', [1, 1002])
def test_shared_terms_stream_once_and_match_independent_bf(mode, page_size, memory_backend):
    rows = [column(f't{i}', 0, ['shared'] + (['rare'] if i < 2 else [])) for i in range(10020)]
    queries = (QueryColumn('q0', ('shared', 'rare')), QueryColumn('q1', ('shared', 'absent')))
    class Observed(memory_backend):
        def __init__(self):
            super().__init__(rows, page_size=page_size)
            self.requested = []
        def posting_pages(self, value):
            self.requested.append(value)
            yield from super().posting_pages(value)
    backend = Observed()
    actual = search(backend, queries, frequencies(rows, queries), mode=mode, source_table_id='t0')
    expected, _ = brute_force(lambda: iter(rows), queries, mode=mode, source_table_id='t0')
    assert normalized_tables(actual.tables) == normalized_tables(expected)
    assert backend.requested == ['absent', 'rare', 'shared']
    assert actual.metrics.postings.postings_read == 10022
    assert backend.opened == backend.closed == 1


@pytest.mark.parametrize('mode', ['Standard', 'Informative'])
@pytest.mark.parametrize('k', [1, 5, 10, 20, 7, None])
def test_seeded_independent_brute_force(mode, k, memory_backend):
    for seed in range(8):
        rng = random.Random(seed)
        rows = [column(f't{i//3}', i % 3, rng.sample(['a', 'b', 'c', 'd', 'New York', 'New\nYork', '—', '0'], rng.randrange(9)))
                for i in range(24)]
        queries = (QueryColumn('q0', ('a', 'b', 'absent')), QueryColumn('q1', ('New\nYork', '0')))
        actual = search(memory_backend(rows, page_size=1 if seed % 2 else 3), queries,
                        frequencies(rows, queries), mode=mode, k=k, source_table_id='t0')
        expected, _ = brute_force(lambda: iter(rows), queries, mode=mode, k=k, source_table_id='t0')
        assert normalized_tables(actual.tables) == normalized_tables(expected)


def test_df_mismatch_or_backend_failure_never_returns_partial_results(memory_backend):
    rows = [column('a', 0, ['x'])]
    backend = memory_backend(rows)
    with pytest.raises(ValueError, match='Posting/df'):
        search(backend, (QueryColumn('q', ('x',)),), Frequencies(2, {'x': 2}))
    assert backend.closed == 1
    class Broken(type(backend)):
        def posting_pages(self, value):
            yield ['mentor:a:0']
            raise RuntimeError('partial')
    broken = Broken(rows)
    with pytest.raises(RuntimeError, match='partial'):
        search(broken, (QueryColumn('q', ('x',)),), Frequencies(1, {'x': 1}))
    assert broken.closed == 1


@pytest.mark.parametrize('k', [0, -1, True, 1.5])
def test_invalid_k(k, memory_backend):
    with pytest.raises(ValueError):
        search(memory_backend([]), (), Frequencies(0, {}), k=k)


def test_empty_scope_no_snapshot_and_unknown_ids_rejected(memory_backend):
    backend = memory_backend([])
    assert search(backend, (), Frequencies(0, {})).tables == []
    assert search(backend, (QueryColumn('q', ('missing',)),), Frequencies(0, {'missing': 0})).tables == []
    assert backend.opened == 0
    with pytest.raises(ValueError, match='ID colonna'):
        search(memory_backend([{'column_id': 'invalid', 'values': ['x']}]),
               (QueryColumn('q', ('x',)),), Frequencies(1, {'x': 1}))


def cell(row, text, header=False, status='present'):
    return {'row_index': row, 'text': text, 'is_header': header, 'text_status': status}


def test_coordinate_selection_preserves_newline_and_whole_column_beyond_viewport():
    table = {'table_id': 'source', 'row_count': 100, 'columns': [
        {'column_id': 'mentor:source:0', 'column_index': 0, 'header': 'City',
         'cells': [cell(0, 'Title', True), cell(1, ' Roma '), cell(2, 'Roma'),
                   cell(3, None, status='json_null'), cell(4, '  ', status='blank'), cell(99, 'New\nYork')]},
        {'column_id': 'mentor:source:1', 'column_index': 1, 'header': None, 'cells': []}]}
    first = apply_selection({}, cells=[(1, 0), (0, 0), (3, 0), (4, 0)])
    assert build_query(table, first).columns[0].values == ('Roma',)
    later = apply_selection(first, cells=[(99, 0)])
    assert first[0] != later[0]
    assert build_query(table, later).columns[0].values == ('New\nYork', 'Roma')
    whole = build_query(table, {0: None, 1: None})
    assert whole.columns[0].values == ('New\nYork', 'Roma') and whole.ignored_columns == (1,)
    mapped = selected_viewport_cells(table, table['columns'], 98, 25,
                                    [(0, 'column_0'), (0, 'Riga originale'), (1, 'column_0')])
    assert mapped == [(99, 0)]
    with pytest.raises(ValueError):
        build_query(table, {0: [-1]})


def test_modes_really_differ(memory_backend):
    # More common matches vs one rare match: Standard prefers overlap, Informative IDF.
    rows = [column('a', 0, ['x', 'y']), column('b', 0, ['rare'])]
    rows += [column(f'common{i}', 0, ['x', 'y']) for i in range(20)]
    queries = (QueryColumn('q', ('x', 'y', 'rare')),)
    df = frequencies(rows, queries)
    assert search(memory_backend(rows), queries, df, k=1).tables[0].table_id == 'a'
    assert search(memory_backend(rows), queries, df, mode='Informative', k=1).tables[0].table_id == 'b'


def test_preview_hides_only_header_rows_and_maps_mixed_row_selection():
    from src.tables.table_catalog import preview_rows, preview_row_indices
    table = {'table_id': 't', 'row_count': 4, 'columns': [
        {'column_id': 'mentor:t:0', 'column_index': 0, 'header': 'Title',
         'cells': [cell(0, 'Title', True), cell(1, 'Later', True), cell(2, 'Value')]},
        {'column_id': 'mentor:t:1', 'column_index': 1, 'header': 'Other',
         'cells': [cell(0, 'Other', True), cell(1, 'Mixed'), cell(2, 'End')]}]}
    summaries = [{'column_index': 0, 'distinct_count': 1}, {'column_index': 1, 'distinct_count': 2}]
    rows, _ = preview_rows(table, summaries, row_offset=0, row_limit=2)
    assert preview_row_indices(table, 0, 2) == [1, 2]
    assert rows == [{'column_0': '', 'column_1': 'Mixed'}, {'column_0': 'Value', 'column_1': 'End'}]
    assert selected_viewport_cells(table, table['columns'], 0, 2,
        [(0, 'column_0'), (0, 'column_1'), (1, 'column_0')]) == [(1, 1), (2, 0)]
    assert build_query(table, {1: {1}}).columns[0].values == ('Mixed',)
