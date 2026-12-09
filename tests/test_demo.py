"""M6 full ranking, lazy immutable metadata, exports and real Streamlit interactions."""
import csv
import io
import json
import os
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml
from streamlit.testing.v1 import AppTest

from src.search.brute_force import search as brute_force
from src.ui.demo_search import (assert_identity, client_for, execute, export_csv, export_json,
                            fetch_documents, page_rows, parse_values, safe_url)
from src.search.mergelist import rank_all, search

APP = Path(__file__).resolve().parents[1]/'demo/app.py'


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


def test_input_exact_values_and_keyword_byte_limit():
    assert parse_values(' Roma \nMilano\nRoma\nNew York\nnew york\n0\nnull\n ') == (
        '0', 'Milano', 'New York', 'Roma', 'new york', 'null')
    assert parse_values('Roma Milano Torino') == ('Roma Milano Torino',)
    assert parse_values(' \n ') == ()
    with pytest.raises(ValueError, match='32.766'):
        parse_values('\u20ac'*10923)


@pytest.mark.parametrize('url', ['javascript:alert(1)', 'file:///secret', 'urn:synthetic:a', 'http://[bad', None])
def test_unsafe_or_non_web_sources_are_not_links(url):
    assert safe_url(url) is None
    assert safe_url('https://en.wikipedia.org/wiki/Rome') == 'https://en.wikipedia.org/wiki/Rome'


def configs():
    return (yaml.safe_load(Path('config/settings.yaml').read_text()),
            yaml.safe_load(Path('config/demo.yaml').read_text()))


def test_fixture_pages_and_exports_include_every_result():
    settings, demo = configs()
    state = execute(parse_values('Roma\nMilano'), 'synthetic', settings, demo, synthetic=True)
    first = page_rows(state, 1, 1, settings, demo)
    last = page_rows(state, 3, 1, settings, demo)
    assert first[0]['Posizione'] == 1 and last[0]['Posizione'] == 3
    assert first[0]['Overlap'] == 2 and last[0]['Overlap'] == 1
    rows = list(csv.DictReader(io.StringIO(export_csv(state))))
    data = json.loads(export_json(state))
    assert len(rows) == len(data['results']) == data['result_count'] == 3
    assert data['query_values'] == ['Milano', 'Roma'] and data['synthetic'] is True
    assert rows[-1]['rank'] == '3' and rows[-1]['table_id'] == 'fixture-b'


def test_metadata_is_lazy_bounded_and_version_guarded(monkeypatch):
    settings, demo = configs()
    state = {'synthetic': False, 'identity': {'index': 'i', 'uuid': 'u'}, 'metadata_cache': {},
             'metadata_requests_ui': 0, 'metadata_time_ms_ui': 0.0}
    client = Mock()
    client.__enter__ = Mock(return_value=client)
    client.__exit__ = Mock(return_value=False)
    client.indices.get_settings.return_value = {'i': {'settings': {'index': {'uuid': 'u', 'blocks': {'write': 'true'}}}}}
    client.mget.side_effect = [
        {'docs': [{'_id': 'a', 'found': True, '_source': {'column_id': 'a', 'table_id': 't'}}]},
        {'docs': [{'_id': 'a', 'found': True, '_source': {'column_id': 'a', 'table_id': 't', 'values': ['Roma']}}]}]
    monkeypatch.setattr('src.ui.demo_search.client_for', lambda *a: client)
    assert 'values' not in fetch_documents(state, ['a'], settings, demo)['a']
    assert 'values' not in client.mget.call_args.kwargs['source_includes']
    fetch_documents(state, ['a'], settings, demo)
    assert client.mget.call_count == 1
    assert fetch_documents(state, ['a'], settings, demo, values=True)['a']['values'] == ['Roma']
    assert client.mget.call_count == 2
    with pytest.raises(ValueError, match='pagina'):
        fetch_documents(state, [str(i) for i in range(201)], settings, demo)
    client.indices.get_settings.return_value['i']['settings']['index']['uuid'] = 'replaced'
    with pytest.raises(ValueError, match='Indice modificato'):
        fetch_documents(state, ['new'], settings, demo)
    assert client.mget.call_count == 2


def test_app_search_details_and_reruns_do_not_restart_search(monkeypatch):
    from src.ui.demo_search import execute as original
    calls = []
    def wrapped(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)
    monkeypatch.setattr('src.ui.demo_search.execute', wrapped)
    app = AppTest.from_file(APP, default_timeout=10).run()
    assert not app.exception and not calls
    app.radio[0].set_value('Fixture sintetica (offline)').run()
    app.text_area[0].set_value('Roma\nMilano')
    next(b for b in app.button if b.label == 'Cerca').click().run()
    assert not app.exception and len(calls) == 1
    assert app.metric[0].value == '3'
    assert len(app.dataframe[0].value) == 3
    next(b for b in app.button if b.label == 'Mostra valori').click().run()
    assert not app.exception and len(calls) == 1
    assert len(app.tabs) == 2
    app.text_input[0].set_value('Roma').run()
    assert not app.exception and len(calls) == 1
    app.text_area[0].set_value('New York').run()
    assert app.metric[0].value == '3' and len(calls) == 1
    # AppTest form values are committed with submit, as in the browser payload.
    app.text_area[0].set_value('New York')
    next(b for b in app.button if b.label == 'Cerca').click().run()
    assert not app.exception and app.metric[0].value == '1' and len(calls) == 2


def test_app_connection_error_is_visible_no_silent_fallback(monkeypatch):
    def fail(*a, **kw):
        raise ConnectionError('Elasticsearch offline')
    monkeypatch.setattr('src.ui.demo_search.execute', fail)
    app = AppTest.from_file(APP).run()
    app.text_area[0].set_value('Roma')
    next(b for b in app.button if b.label == 'Cerca').click().run()
    assert not app.exception and any('Elasticsearch offline' in e.value for e in app.error)
    assert app.radio[0].value == 'Elasticsearch' and len(app.metric) == 0


def test_app_pages_all_sixty_results_without_rerunning_search(monkeypatch):
    from src.ui.demo_search import execute as original, SyntheticBackend
    columns = [{'column_id': f'mentor:demo:{i:03}', 'table_id': 'demo', 'header': f'City {i}',
                'source': None, 'values': ['Roma'], 'distinct_count': 1} for i in range(60)]
    calls = []
    def wrapped(values, scope, settings, demo, **kw):
        calls.append(True)
        state = original(values, scope, settings, demo, **kw)
        state['ranking'] = rank_all(SyntheticBackend(columns), values)
        state['fixture_rows'] = columns
        return state
    monkeypatch.setattr('src.ui.demo_search.execute', wrapped)
    app = AppTest.from_file(APP).run()
    app.radio[0].set_value('Fixture sintetica (offline)').run()
    app.text_area[0].set_value('Roma')
    next(b for b in app.button if b.label == 'Cerca').click().run()
    assert app.metric[0].value == '60' and len(app.dataframe[0].value) == 25
    next(w for w in app.number_input if w.label == 'Pagina risultati').set_value(2).run()
    assert not app.exception and app.dataframe[0].value.iloc[0]['Posizione'] == 26
    next(w for w in app.number_input if w.label == 'Pagina risultati').set_value(3).run()
    assert not app.exception and len(app.dataframe[0].value) == 10
    assert app.dataframe[0].value.iloc[-1]['Posizione'] == 60 and len(calls) == 1


@pytest.mark.parametrize('docs', [
    [{'_id': 'a', 'found': False}],
    [{'_id': 'a', 'found': True, '_source': {'column_id': 'wrong'}}],
])
def test_missing_or_changed_metadata_never_fills_cache(monkeypatch, docs):
    settings, demo = configs()
    state = {'synthetic': False, 'identity': {'index': 'i', 'uuid': 'u'}, 'metadata_cache': {},
             'metadata_requests_ui': 0, 'metadata_time_ms_ui': 0.0}
    client = Mock()
    client.__enter__ = Mock(return_value=client)
    client.__exit__ = Mock(return_value=False)
    client.indices.get_settings.return_value = {'i': {'settings': {'index': {'uuid': 'u', 'blocks': {'write': 'true'}}}}}
    client.mget.return_value = {'docs': docs}
    monkeypatch.setattr('src.ui.demo_search.client_for', lambda *a: client)
    with pytest.raises(ValueError, match='Metadati mancanti'):
        fetch_documents(state, ['a'], settings, demo)
    assert state['metadata_cache'] == {}


@pytest.mark.integration
def test_live_fixture_all_ranking_and_lazy_details():
    url = os.environ.get('M3_INTEGRATION_URL')
    if not url:
        pytest.skip('Set M3_INTEGRATION_URL for read-only M6 fixture integration')
    settings, demo = configs()
    settings['elasticsearch']['url'] = url
    state = execute(parse_values('Roma\nMilano'), 'fixture', settings, demo)
    fixture = json.loads(Path('data/synthetic/m3_search_columns.json').read_text())
    expected = brute_force(fixture, ['Roma', 'Milano'], 100)
    assert state['ranking'].rows == [(h.column_id, h.overlap) for h in expected]
    assert state['ranking'].metrics.metadata_requests == 0
    rows = page_rows(state, 1, 2, settings, demo)
    assert len(rows) == 2 and rows[0]['Overlap'] == 2
    oid = rows[0]['ID colonna']
    detail = fetch_documents(state, [oid], settings, demo, values=True)[oid]
    assert set(detail['values']) == {'Milano', 'Roma'}
