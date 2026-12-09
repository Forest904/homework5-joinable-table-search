"""Fail closed on corrupt/partial responses; bulk limits and refresh restoration."""
from copy import deepcopy
from io import StringIO
import json
from unittest.mock import Mock, patch

import pytest

from src.index.indexing import build_index, bulk_chunks, index_document, reconcile_index, send_bulk
from src.search.mergelist import search
from src.index.postings import ElasticBackend
from src.search.contracts import Metrics


def client_stub():
    client = Mock()
    client.options.return_value = client
    client.open_point_in_time.return_value = {'id': 'pit0'}
    client.close_point_in_time.return_value = {'succeeded': True}
    return client


@pytest.mark.parametrize('bad', [
    {'timed_out': True}, {'terminated_early': True},
    {'_shards': {'total': 2, 'successful': 1, 'failed': 0}},
    {'_shards': {'total': 1, 'successful': 0, 'failed': 1}},
])
def test_failure_after_valid_page_never_returns_partial_ranking(bad):
    client = client_stub()
    client.search.side_effect = [
        {'pit_id': 'pit1', 'hits': {'hits': [{'_id': 'a', 'sort': [1]}]}},
        {**bad, 'pit_id': 'pit2', 'hits': {'hits': []}},
    ]
    metrics = Metrics()
    with pytest.raises(RuntimeError):
        search(ElasticBackend(client, 'mentor-m3-m4-test', page_size=1), ['common'], 1, metrics=metrics)
    assert metrics.postings_read == 1
    assert metrics.metadata_requests == 0
    client.close_point_in_time.assert_called_once_with(id='pit2')


@pytest.mark.parametrize('hits', [
    [{'_id': 'a', 'sort': [2]}, {'_id': 'b', 'sort': [1]}],
    [{'_id': 'a', 'sort': [1]}, {'_id': 'a', 'sort': [2]}],
    [{'_id': 'a'}],
    [{'_id': 'a', 'sort': [1], '_source': {}}],
    [{'_id': 'a', 'sort': [1], '_ignored': ['values']}],
])
def test_invalid_page_is_not_counted(hits):
    client = client_stub()
    client.search.return_value = {'hits': {'hits': hits}}
    metrics = Metrics()
    with pytest.raises(RuntimeError):
        search(ElasticBackend(client, 'mentor-m3-m4-test'), ['common'], 1, metrics=metrics)
    assert metrics.postings_read == metrics.metadata_requests == 0
    client.close_point_in_time.assert_called_once()


def test_incomplete_pit_open_closes_without_search():
    client = client_stub()
    client.open_point_in_time.return_value = {'id': 'pit0', '_shards': {'failed': 1}}
    with pytest.raises(RuntimeError, match='Shard'):
        search(ElasticBackend(client, 'mentor-m3-m4-test'), ['common'], 1)
    client.search.assert_not_called()
    client.close_point_in_time.assert_called_once_with(id='pit0')


def test_cleanup_failure_prevents_successful_result():
    client = client_stub()
    client.search.return_value = {'hits': {'hits': []}}
    client.close_point_in_time.return_value = {'succeeded': False}
    with pytest.raises(RuntimeError, match='cleanup'):
        search(ElasticBackend(client, 'mentor-m3-m4-test'), ['absent'], 1)


@pytest.mark.parametrize('response', [
    {'hits': {'hits': [{'_id': 'a', '_source': {'column_id': 'wrong'}}]}},
    {'hits': {'hits': [{'_id': 'a', '_source': {'column_id': 'a'}},
                       {'_id': 'a', '_source': {'column_id': 'a'}}]}},
    {'timed_out': True, 'hits': {'hits': []}},
])
def test_invalid_winner_metadata_fails(response):
    client = client_stub()
    client.search.return_value = response
    with ElasticBackend(client, 'mentor-m3-m4-test').snapshot(Metrics()) as session:
        with pytest.raises(RuntimeError):
            session.metadata(['a'])


@pytest.mark.parametrize('size', [0, -1, 10001, True, 1.5])
def test_invalid_page_size_rejected_before_io(size):
    client = client_stub()
    with pytest.raises(ValueError):
        ElasticBackend(client, 'mentor-m3-m4-test', page_size=size)
    client.open_point_in_time.assert_not_called()


@pytest.mark.parametrize('value,accepted', [
    ('x' * 32766, True), ('x' * 32767, False),
    ('\u20ac' * 10922, True), ('\u20ac' * 10923, False),
])
def test_keyword_limit_uses_utf8_bytes(m4_manual, value, accepted):
    row = deepcopy(m4_manual['columns'][0])
    row.update(values=[value], distinct_count=1)
    if accepted:
        assert index_document(row)['values'] == [value]
    else:
        with pytest.raises(ValueError, match='oversized'):
            index_document(row)


def test_document_id_byte_limit_and_duplicate_values(m4_manual):
    row = deepcopy(m4_manual['columns'][0])
    row['column_id'] = '\u00e9' * 256
    assert index_document(row)['column_id'] == row['column_id']
    row['column_id'] += 'x'
    with pytest.raises(ValueError, match='ID exceeds'):
        index_document(row)
    row['column_id'] = 'valid'
    row.update(values=['Roma', 'Roma'], distinct_count=2)
    with pytest.raises(ValueError, match='distinct'):
        index_document(row)


def test_bulk_byte_boundary_is_inclusive(m4_manual):
    row = m4_manual['columns'][0]
    encoded = list(bulk_chunks([row], 1, 10000))[0][0][1]
    assert len(list(bulk_chunks([row], 1, len(encoded)))) == 1
    with pytest.raises(ValueError, match='Single document'):
        list(bulk_chunks([row], 1, len(encoded) - 1))


@pytest.mark.parametrize('items', [[], [{'index': {'_id': 'wrong', 'status': 201}}]])
def test_corrupt_bulk_acknowledgement_rejected(items):
    client = Mock()
    client.bulk.return_value = {'items': items}
    with pytest.raises(RuntimeError, match='Bulk response'):
        send_bulk(client, 'mentor-m3-m4-test', [('a', b'a\n')], StringIO())


def test_transient_bulk_exhaustion_and_transport_retry_are_bounded():
    client = Mock()
    client.bulk.return_value = {'items': [{'index': {'_id': 'a', 'status': 429}}]}
    log = StringIO()
    with patch('src.index.indexing.time.sleep'), pytest.raises(RuntimeError, match='Unresolved'):
        send_bulk(client, 'mentor-m3-m4-test', [('a', b'a\n')], log, retries=2)
    assert client.bulk.call_count == len(log.getvalue().splitlines()) == 3
    client = Mock()
    client.bulk.side_effect = [ConnectionError('lost acknowledgement'),
                               {'items': [{'index': {'_id': 'a', 'status': 200}}]}]
    with patch('src.index.indexing.time.sleep'):
        assert send_bulk(client, 'mentor-m3-m4-test', [('a', b'a\n')], StringIO()) == {
            'bulk_calls': 2, 'retries': 1}
    assert client.bulk.call_args_list[0] == client.bulk.call_args_list[1]


@pytest.mark.parametrize('original_refresh', [None, '5s'])
def test_failed_build_restores_refresh_without_success_manifest(tmp_path, m4_manual, original_refresh):
    client = Mock()
    index = 'mentor-m3-m4-test'
    client.indices.exists.return_value = False
    client.info.return_value = {'version': {'number': '8.19.0'}}
    settings = {'uuid': 'synthetic'}
    if original_refresh is not None:
        settings['refresh_interval'] = original_refresh
    client.indices.get_settings.return_value = {index: {'settings': {'index': settings}}}
    client.bulk.return_value = {'items': [{'index': {'_id': 'mentor:m4-a:0', 'status': 400}}]}
    manifest = tmp_path / 'failed.json'
    with pytest.raises(RuntimeError, match='Unresolved'):
        build_index(client, index, [m4_manual['columns'][0]],
                    {'documents': 1, 'frequencies': {}}, manifest, provenance={'scope': 'synthetic-m4'})
    assert client.indices.put_settings.call_args.kwargs['settings'] == {'refresh_interval': original_refresh}
    assert not manifest.exists()
    assert json.loads(manifest.with_suffix('.errors.jsonl').read_text())['status'] == 400
    client.indices.delete.assert_not_called()


@pytest.mark.parametrize('counts', [
    [{'count': 3}, {'count': 0}, {'count': 0}],
    [{'count': 4}, {'count': 1}, {'count': 0}],
    [{'count': 4}, {'count': 0}, {'count': 1}],
    [{'count': 4, '_shards': {'failed': 1}}],
])
def test_bad_reconciliation_blocks_promotion(counts):
    client = Mock()
    client.count.side_effect = counts
    with pytest.raises((AssertionError, RuntimeError)):
        reconcile_index(client, 'mentor-m3-m4-test', {'documents': 4, 'frequencies': {}})
