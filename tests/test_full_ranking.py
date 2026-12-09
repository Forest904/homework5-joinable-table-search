"""Keep the scientific full-ranking/BF equivalence after retiring the V1 UI."""
from unittest.mock import Mock

import pytest

from src.search.brute_force import search as brute_force
from src.search.mergelist import rank_all, search


@pytest.mark.parametrize('values', [[' Roma ', 'Milano', 'Roma', None], ['New York'], [], ['absent']])
def test_full_ranking_same_as_bf_and_topk(m4_manual, memory_backend, values):
    columns = m4_manual['columns']
    backend = memory_backend(columns, 1)
    backend.metadata = Mock(side_effect=AssertionError('Full ranking must not fetch metadata'))
    ranking = rank_all(backend, values, excluded_ids=['mentor:m4-a:0'])
    expected = brute_force(columns, values, 100, excluded_ids=['mentor:m4-a:0'])
    assert ranking.rows == [(h.column_id, h.overlap) for h in expected]
    backend.metadata.assert_not_called()
    for k in (1, 2, 100):
        result = search(memory_backend(columns), values, k, excluded_ids=['mentor:m4-a:0'])
        assert [(h.column_id, h.overlap) for h in result.hits] == ranking.rows[:k]
    assert backend.opened == backend.closed
    assert ranking.metrics.metadata_requests == 0
    assert ranking.metrics.overhead_time_ms >= 0


def test_full_ranking_does_not_stop_at_ten_or_10k(m4_large_columns, memory_backend):
    ranking = rank_all(memory_backend(m4_large_columns, 1002), ['common', 'New York'])
    assert len(ranking.rows) == 10020
    assert ranking.metrics.postings_read == 10022
    assert ranking.rows == [(h.column_id, h.overlap) for h in brute_force(m4_large_columns, ['common', 'New York'], 10020)]
