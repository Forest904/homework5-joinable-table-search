"""Manual ground truth, seeded differential tests and end-to-end extraction."""
from pathlib import Path
import random

import pytest

from src.search.brute_force import search as brute_force
from src.index.m3_data import iter_columns
from src.search.mergelist import search
from src.data.pipeline import process_dataset


@pytest.mark.parametrize('page_size', [1, 2, 7])
def test_manual_ground_truth(m4_manual, memory_backend, page_size):
    for case in m4_manual['cases']:
        kwargs = {'excluded_ids': case['excluded_ids']}
        backend = memory_backend(m4_manual['columns'], page_size)
        result = search(backend, case['query'], case['k'], **kwargs)
        actual = [[h.column_id, h.overlap, h.coverage] for h in result.hits]
        assert actual == case['expected'], case['name']
        reference = brute_force(m4_manual['columns'], case['query'], case['k'], **kwargs)
        assert [[h.column_id, h.overlap, h.coverage] for h in reference] == case['expected']
        assert result.hits == reference
        assert result.metrics.postings_read == case['postings']
        assert backend.opened == backend.closed


@pytest.mark.parametrize('seed', [0, 42, 2026])
def test_seeded_differential_and_order_invariance(seed, memory_backend):
    rng = random.Random(seed)
    vocabulary = ['0', '2026', 'NA', 'null', 'New York', 'new york', '\u2014'] + [str(i) for i in range(30)]
    rows = [{'column_id': f'mentor:random:{i:03}', 'table_id': str(i // 3),
             'header': None, 'source': None,
             'values': rng.sample(vocabulary, rng.randrange(15))} for i in range(75)]
    for _ in range(30):
        values = rng.sample(vocabulary, rng.randrange(12))
        excluded = rng.sample([r['column_id'] for r in rows], rng.randrange(5))
        for k in (1, 5, 75, 100):
            reference = brute_force(rows, values, k, excluded_ids=excluded)
            result = search(memory_backend(rows, rng.choice([1, 3, 17])), values, k,
                            excluded_ids=excluded)
            assert result.hits == reference
            expected_work = sum(len(set(values).intersection(r['values'])) for r in rows)
            assert result.metrics.postings_read == expected_work
            reordered = list(reversed(rows))
            duplicate_query = list(reversed(values)) + values + [None, ' ']
            assert search(memory_backend(reordered), duplicate_query, k,
                          excluded_ids=excluded).hits == reference


@pytest.mark.parametrize('page_size', [1, 1002, 10000])
def test_large_posting_has_no_k_or_10k_truncation(m4_large_columns, memory_backend, page_size):
    result = search(memory_backend(m4_large_columns, page_size), ['common', 'New York'], 1)
    assert result.hits == brute_force(m4_large_columns, ['common', 'New York'], 1)
    assert result.hits[0].column_id == 'mentor:m4-large:00000'
    assert result.hits[0].overlap == 2
    assert result.metrics.postings_read == 10022
    assert result.metrics.candidate_count == 10020


def test_raw_fixture_to_parquet_to_search_manual_expectations(tmp_path, memory_backend):
    # This processes only the tiny synthetic fixture, never the M2 corpus.
    fixture = Path('data/synthetic/mentor_schema_cases.jsonl')
    out = tmp_path / 'synthetic'
    process_dataset(fixture, out, scope='synthetic-m4')
    columns = list(iter_columns(out / 'columns.parquet'))
    cases = [(['Alice Smith', '0'], [('mentor:000000000000000000000001:0', 2)]),
             (['NA'], [('mentor:000000000000000000000001:1', 1)]),
             (['-', 'null'], [('mentor:000000000000000000000002:0', 2)]),
             (['New York'], [('mentor:000000000000000000000003:0', 1)]),
             (['Z names', 'City', 'Repeated header', 'New', 'York'], [])]
    for values, expected in cases:
        result = search(memory_backend(columns, 1), values, 10)
        assert [(h.column_id, h.overlap) for h in result.hits] == expected
        assert result.hits == brute_force(columns, values, 10)


@pytest.mark.parametrize('bad_k', [None, 0, -5, True, False, 2.0, '5'])
def test_invalid_k_same_contract_without_backend_io(bad_k, memory_backend):
    backend = memory_backend([])
    for function, source in ((search, backend), (brute_force, [])):
        with pytest.raises(ValueError, match='positive integer'):
            function(source, ['Roma'], bad_k)
    assert backend.opened == 0
