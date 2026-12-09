"""Bounded real-service validation; all writes use fresh isolated synthetic indexes."""
from copy import deepcopy
import json
import os
from pathlib import Path
import random
import uuid

from elasticsearch import Elasticsearch
import pytest

from src.search.brute_force import search as brute_force
from src.index.indexing import build_index, reconcile_index
from src.index.m3_data import iter_columns
from src.search.mergelist import search
from src.data.pipeline import sha256_file
from src.index.postings import ElasticBackend
from src.search.contracts import Metrics

pytestmark = pytest.mark.integration


@pytest.fixture
def live_client(record_testsuite_property):
    url = os.environ.get('M3_INTEGRATION_URL')
    if not url:
        pytest.skip('Set M3_INTEGRATION_URL for isolated M4 integration tests')
    with Elasticsearch(url, max_retries=0, retry_on_timeout=False, request_timeout=30) as client:
        health = client.options(request_timeout=35).cluster.health(wait_for_status='green', timeout='30s')
        assert not health['timed_out'] and health['status'] == 'green', 'Wait for shard recovery before validation'
        record_testsuite_property('elasticsearch_version', client.info()['version']['number'])
        yield client


def fresh_index(label):
    # Keep the existing indexer's isolation contract; these are M4-only fixtures.
    return 'mentor-m3-m4-' + label + '-' + uuid.uuid4().hex[:12]


def test_real_10020_hits_complete_pages_long_term_and_heap(
        live_client, tmp_path, m4_large_columns, record_testsuite_property):
    index = fresh_index('large')
    expected = {'documents': 10020, 'frequencies': {
        'common': 10020, 'New York': 2, '\u20ac' * 10922: 1, 'New': 0, 'absent': 0}}
    report = build_index(live_client, index, iter(m4_large_columns), expected, tmp_path / 'large.json',
                         provenance={'scope': 'synthetic-m4', 'documents': 10020})
    record_testsuite_property('m4_large_index', index)
    record_testsuite_property('m4_large_uuid', report['index_uuid'])
    assert report['actual'] == reconcile_index(live_client, index, expected)
    for page_size in (1, 1002, 10000):
        # Size 1 exercises a true network cursor on a two-hit exact multiple.
        # Large posting uses 1002/10000, avoiding 10,020 unnecessary HTTP calls.
        values = ['New York'] if page_size == 1 else ['common', 'New York']
        for excluded in ([], ['mentor:m4-large:00000']):
            result = search(ElasticBackend(live_client, index, page_size=page_size), values, 1,
                            excluded_ids=excluded)
            assert result.hits == brute_force(m4_large_columns, values, 1, excluded_ids=excluded)
            assert result.metrics.postings_read == (2 if page_size == 1 else 10022)
            assert result.metrics.candidate_count == (2 if page_size == 1 else 10020) - len(excluded)
            expected_pages = 2 if page_size == 1 else (11 if page_size == 1002 else 3)
            assert result.metrics.posting_pages == expected_pages
            assert result.metrics.posting_requests == expected_pages + len(values)
            assert result.metrics.pit_requests == 2
    result = search(ElasticBackend(live_client, index), ['\u20ac' * 10922], 5)
    assert result.hits == brute_force(m4_large_columns, ['\u20ac' * 10922], 5)
    assert result.metrics.postings_read == 1
    for value in ('New', 'absent'):
        assert search(ElasticBackend(live_client, index), [value], 5).hits == []


def test_real_manual_ground_truth(live_client, tmp_path, m4_manual, record_testsuite_property):
    index = fresh_index('manual')
    expected = {'documents': 5, 'frequencies': {'Roma': 3, 'Milano': 2, 'New York': 2}}
    build_index(live_client, index, iter(m4_manual['columns']), expected, tmp_path / 'manual.json',
                provenance={'scope': 'synthetic-m4-manual'}, max_docs=2)
    record_testsuite_property('m4_manual_index', index)
    for case in m4_manual['cases']:
        result = search(ElasticBackend(live_client, index, page_size=1), case['query'], case['k'],
                        excluded_ids=case['excluded_ids'])
        assert [[h.column_id, h.overlap, h.coverage] for h in result.hits] == case['expected']
        assert result.hits == brute_force(m4_manual['columns'], case['query'], case['k'],
                                         excluded_ids=case['excluded_ids'])
        assert result.metrics.postings_read == case['postings']


def test_real_pit_keeps_ids_and_metadata_across_mutation(live_client, m4_manual, record_testsuite_property):
    index = fresh_index('snapshot')
    mapping = json.loads(Path('config/mapping.json').read_text(encoding='utf-8'))
    live_client.indices.create(index=index, **mapping)
    original = deepcopy(m4_manual['columns'][0])
    live_client.index(index=index, id=original['column_id'], document=original, refresh='wait_for')
    record_testsuite_property('m4_snapshot_index', index)
    metrics = Metrics()
    with ElasticBackend(live_client, index, page_size=1).snapshot(metrics) as session:
        assert list(session.all_matching_columns('Roma')) == [original['column_id']]
        changed = {**original, 'values': ['changed'], 'distinct_count': 1, 'header': 'changed'}
        added = {**original, 'column_id': 'mentor:m4-added:0', 'table_id': 'm4-added'}
        live_client.index(index=index, id=original['column_id'], document=changed, refresh='wait_for')
        live_client.index(index=index, id=added['column_id'], document=added, refresh='wait_for')
        assert list(session.all_matching_columns('Roma')) == [original['column_id']]
        assert session.metadata([original['column_id']])[original['column_id']]['header'] == original['header']
    with ElasticBackend(live_client, index, page_size=1).snapshot(Metrics()) as session:
        assert list(session.all_matching_columns('Roma')) == [added['column_id']]
        assert session.metadata([original['column_id']])[original['column_id']]['header'] == 'changed'
    live_client.indices.put_settings(index=index, settings={'index.blocks.write': True})
    # Preserve this deliberately mutated isolated index; never touch M3 indexes.


def test_real_m1_sample_seeded_differential(live_client, record_testsuite_property):
    path = Path('data/processed/m2/v1/sample/columns.parquet')
    if not path.exists():
        pytest.skip('Local immutable M2 sample Parquet required; do not regenerate it')
    manifest = json.loads(Path('results/benchmarks/mentor-m3-sample-v1-index.json').read_text())
    index = manifest['compatibility']['index']
    assert sha256_file(path) == manifest['compatibility']['provenance']['columns_sha256']
    settings = live_client.indices.get_settings(index=index)[index]['settings']['index']
    assert settings['uuid'] == manifest['index_uuid']
    assert settings['blocks']['write'] == 'true'
    reconcile_index(live_client, index, manifest['compatibility']['expected'])
    columns = list(iter_columns(path))  # Only 934 sample columns, not full corpus.
    nonempty = [row for row in columns if row['values']]
    rng = random.Random(42)
    record_testsuite_property('m4_real_sample_uuid', settings['uuid'])
    record_testsuite_property('m4_real_sample_columns_sha256', sha256_file(path))
    for number in range(20):
        source = rng.choice(nonempty)
        values = rng.sample(source['values'], min(len(source['values']), 4))
        if number % 5 == 0:
            values.append('__m4_absent_control__')
        excluded = [source['column_id']] if number % 2 else []
        k = (1, 5, 25)[number % 3]
        result = search(ElasticBackend(live_client, index, page_size=17), values, k, excluded_ids=excluded)
        assert result.hits == brute_force(columns, values, k, excluded_ids=excluded)
        assert result.metrics.postings_read == sum(len(set(values).intersection(r['values'])) for r in columns)
