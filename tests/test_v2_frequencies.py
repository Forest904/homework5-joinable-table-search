"""Scope-specific df provenance, corruption and read-only service bindings."""
import json
from pathlib import Path
from unittest.mock import Mock

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.data.artifacts import sha256_file
from src.query.frequencies import Frequencies, ParquetFrequencies, index_frequencies
from src.query.service import verify_provenance


def reference(tmp_path, rows=None):
    path = tmp_path / 'values.parquet'
    schema = pa.schema([('value', pa.string()), ('document_frequency', pa.int64())])
    pq.write_table(pa.Table.from_pylist(rows if rows is not None else [
        {'value': 'New\nYork', 'document_frequency': 2}, {'value': '0', 'document_frequency': 1}], schema=schema), path)
    summary = tmp_path / 'summary.json'
    summary.write_text(json.dumps({'scope': 'full', 'compatibility': {'processing_manifest_sha256': 'm2'},
        'totals': {'nonempty_columns': 3}, 'artifact_sha256': {str(path): sha256_file(path)}}), encoding='utf-8')
    return path, summary


def test_query_only_parquet_lookup_preserves_whole_values_and_missing_zero(tmp_path):
    path, summary = reference(tmp_path)
    provider = ParquetFrequencies(path, summary, 'm2')
    result = provider.lookup(('New\nYork', 'New York', 'absent'))
    assert result.documents == 3 and result.values == {'New\nYork': 2, 'New York': 0, 'absent': 0}
    with path.open('ab') as stream:
        stream.write(b'changed')
    with pytest.raises(ValueError, match='cambiato'):
        provider.lookup(('0',))


def test_frequency_fingerprint_and_m2_must_match(tmp_path):
    path, summary = reference(tmp_path)
    with pytest.raises(ValueError, match='baseline'):
        ParquetFrequencies(path, summary, 'other-m2')
    with path.open('ab') as stream:
        stream.write(b'changed')
    with pytest.raises(ValueError, match='incompatibile'):
        ParquetFrequencies(path, summary, 'm2')


def test_frequency_cache_is_bounded_and_guards_cached_reads(tmp_path, monkeypatch):
    import src.query.frequencies as module
    path, summary = reference(tmp_path)
    provider = ParquetFrequencies(path, summary, 'm2')
    original_connect = module.duckdb.connect
    calls = []
    def connect(*args, **kwargs):
        calls.append(True)
        return original_connect(*args, **kwargs)
    monkeypatch.setattr(module.duckdb, 'connect', connect)
    expected = provider.lookup(('New\nYork', 'absent'))
    assert provider.lookup(('New\nYork', 'absent')) == expected
    assert len(calls) == 1
    terms = tuple(f'absent-{i}' for i in range(4100))
    assert len(provider.lookup(terms).values) == 4100
    assert len(provider._cache) <= 4096
    assert provider._cache_bytes <= 1024**2
    summary.write_text(summary.read_text() + ' ', encoding='utf-8')
    with pytest.raises(ValueError, match='cambiato'):
        provider.lookup(('absent-4099',))


def test_verified_provider_reuses_only_unchanged_artifacts(tmp_path):
    from src.query.service import _frequency_provider, _verified_provider
    path, summary = reference(tmp_path)
    _verified_provider.cache_clear()
    try:
        first = _frequency_provider(path, summary, 'm2')
        assert _frequency_provider(path, summary, 'm2') is first
        with path.open('ab') as stream:
            stream.write(b'changed')
        with pytest.raises(ValueError, match='incompatibile'):
            _frequency_provider(path, summary, 'm2')
    finally:
        _verified_provider.cache_clear()


def test_duplicate_df_and_invalid_range_rejected(tmp_path):
    path, summary = reference(tmp_path, [{'value': 'x', 'document_frequency': 1}] * 2)
    with pytest.raises(ValueError, match='duplicati'):
        ParquetFrequencies(path, summary, 'm2').lookup(('x',))
    for data in [Frequencies(1, {'x': 2}), Frequencies(1, {'x': -1}), Frequencies(1, {}), Frequencies(-1, {'x': 0})]:
        with pytest.raises(ValueError):
            data.validate(('x',))


def test_subscope_counts_are_exact_and_partial_counts_rejected():
    client = Mock()
    client.count.side_effect = [{'count': 2}, {'count': 0}]
    assert index_frequencies(client, 'scope-index', ('x', 'absent'), 3).values == {'x': 2, 'absent': 0}
    assert client.count.call_args_list[0].kwargs == {'index': 'scope-index', 'query': {'term': {'values': 'x'}}}
    client.count.side_effect = None
    client.count.return_value = {'count': 1, '_shards': {'failed': 1}}
    with pytest.raises(RuntimeError):
        index_frequencies(client, 'scope-index', ('x',), 3)


def manifests():
    display = {'compatibility': {'scope': '10k', 'normalization': 'trim-case-sensitive-v1',
        'raw_sha256': 'raw', 'm2_manifest_sha256': 'm2', 'selection_sha256': 'ids',
        'm2_artifact_sha256': {'columns.parquet': 'columns'}},
        'validation': {'scope_totals': {'nonempty_columns': 12}}}
    index = {'compatibility': {'provenance': {'scope': '10k', 'normalization': 'trim-case-sensitive-v1',
        'corpus_sha256': 'raw', 'm2_manifest_sha256': 'm2', 'selected_ids_sha256': 'ids',
        'columns_sha256': 'columns'}, 'expected': {'documents': 12}}}
    return display, index


@pytest.mark.parametrize('field,value', [('scope', 'full'), ('normalization', 'other'),
    ('corpus_sha256', 'other'), ('m2_manifest_sha256', 'other'),
    ('selected_ids_sha256', 'other'), ('columns_sha256', 'other')])
def test_mixed_index_catalog_provenance_rejected(field, value):
    display, index = manifests()
    assert verify_provenance(display, index, '10k') == 12
    index['compatibility']['provenance'][field] = value
    with pytest.raises(ValueError):
        verify_provenance(display, index, '10k')


def test_service_binds_full_and_checks_identity_after_search(tmp_path, monkeypatch, memory_backend):
    from types import SimpleNamespace
    from src.query.query_builder import QueryColumn
    from src.query.service import execute
    display, index = manifests()
    display['compatibility']['scope'] = 'full'
    index['compatibility']['provenance']['scope'] = 'full'
    display['validation']['scope_totals']['nonempty_columns'] = 1
    index['compatibility']['expected']['documents'] = 1
    (tmp_path / 'index.json').write_text(json.dumps(index), encoding='utf-8')
    client = Mock()
    client.__enter__ = Mock(return_value=client)
    client.__exit__ = Mock(return_value=False)
    client.count.side_effect = [{'count': 1}, {'count': 1}]
    identity = {'index': 'physical-full', 'uuid': 'uuid'}
    monkeypatch.setattr('src.query.service.client_for', lambda *args: client)
    monkeypatch.setattr('src.query.service.live_identity', lambda *args: identity)
    checks = Mock()
    monkeypatch.setattr('src.query.service.assert_identity', checks)
    backend = memory_backend([{'table_id': 'a', 'column_id': 'mentor:a:0', 'values': ['x']}])
    monkeypatch.setattr('src.query.service.ElasticBackend', lambda *args, **kwargs: backend)
    config = {'search': {'request_timeout_seconds': 30, 'index_manifests': {'full': 'index.json'}, 'full_values': 'values.parquet', 'full_statistics': 'summary.json'}}
    settings = {'elasticsearch': {'url': 'http://localhost:9200', 'page_size': 1}}
    provider = Mock()
    provider.lookup.return_value = Frequencies(1, {'x': 1})
    monkeypatch.setattr('src.query.service._frequency_provider', lambda *args: provider)
    result = execute(SimpleNamespace(manifest=display), (QueryColumn('q', ('x',)),),
                     'full', config, settings, root=tmp_path)
    assert result.tables[0].table_id == 'a' and result.metrics.df_requests == 0
    checks.assert_called_once_with(client, identity)
    checks.side_effect = ValueError('identity changed')
    client.count.side_effect = [{'count': 1}, {'count': 1}]
    with pytest.raises(ValueError, match='identity changed'):
        execute(SimpleNamespace(manifest=display), (QueryColumn('q', ('x',)),),
                'full', config, settings, root=tmp_path)


@pytest.mark.parametrize('scope', ['sample', '10k', 'fixture'])
def test_unverified_scope_never_opens_service(tmp_path, monkeypatch, scope):
    from src.query.query_builder import QueryColumn
    from src.query.service import execute
    client = Mock(side_effect=AssertionError('No connection for unverified scope'))
    monkeypatch.setattr('src.query.service.client_for', client)
    with pytest.raises(ValueError, match='soltanto sul full'):
        execute(None, (QueryColumn('q', ('x',)),), scope,
                {'search': {'index_manifests': {}}}, {}, root=tmp_path)
    client.assert_not_called()
