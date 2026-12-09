"""Catalog pagination, literal searches, immutable lookups and bounded UI previews."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.tables.full_tables import BuildOptions, build_tables
from src.data.pipeline import process_dataset
from src.tables.table_catalog import TableCatalog, preview_rows

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def catalog(tmp_path):
    source = ROOT / "data/synthetic/v2_tables.jsonl"
    process_dataset(source, tmp_path / "m2", scope="synthetic")
    build_tables(source, tmp_path / "m2", tmp_path / "out", options=BuildOptions(batch_size=1))
    return TableCatalog(tmp_path / "out")


def test_literal_case_insensitive_search_grouping_and_pagination(catalog):
    page = catalog.search_tables("wIKipedia", limit=1)
    assert page.total == 2 and page.items[0]["table_id"] == "v2-a"
    assert page.groups == ("Wikipedia cities",)
    second = catalog.search_tables("wIKipedia", limit=1, offset=1)
    assert second.items[0]["table_id"] == "v2-b"
    assert catalog.search_tables("rePEATED city").total == 1
    assert catalog.search_tables("%_").items[0]["table_id"] == "v2-b"
    assert catalog.search_tables("' OR true --").total == 0
    assert catalog.search_tables("urn:synthetic:v2-a").total == 1
    assert catalog.search_tables("").total == 3
    assert "Senza contesto" in catalog.search_tables("").groups
    assert catalog.search_tables("", offset=100).items == []


@pytest.mark.parametrize("kwargs", [{"limit": 0}, {"offset": -1}, {"limit": True}, {"offset": 0.5}])
def test_invalid_page_arguments(catalog, kwargs):
    with pytest.raises(ValueError):
        catalog.search_tables("", **kwargs)


def test_lookup_uses_stable_id_and_preview_keeps_original_coordinates(catalog):
    table = catalog.get_table("v2-a")
    summary = catalog.search_tables("urn:synthetic:v2-a").items[0]
    rows, count = preview_rows(table, summary["columns"], row_offset=1, row_limit=2, column_limit=1)
    assert count == 2 and len(rows) == 2
    assert rows == [{"column_0": " Roma "}, {"column_0": "Roma"}]
    rows, count = preview_rows(table, summary["columns"], column_offset=2, show_empty=True)
    assert count == 3 and rows[0]["column_2"] == "[cella assente]"
    assert catalog.get_table("not-present") is None
    assert catalog.last_read_ms >= 0


def test_mutated_artifacts_fail_closed(catalog):
    with (catalog.output / "catalog.parquet").open("ab") as stream:
        stream.write(b"tampered")
    with pytest.raises(ValueError, match="changed"):
        catalog.get_table("v2-a")
    with pytest.raises(ValueError, match="Changed V2 artifact"):
        TableCatalog(catalog.output)


def test_explorer_missing_full_is_visible_and_never_builds(monkeypatch, tmp_path):
    import yaml
    original = yaml.safe_load
    def isolated_config(text):
        data = original(text)
        if isinstance(data, dict) and "output_root" in data:
            data["output_root"] = str(tmp_path)
        return data
    monkeypatch.setattr("yaml.safe_load", isolated_config)
    def forbidden(*args, **kwargs):
        raise AssertionError("UI must not run a builder")
    monkeypatch.setattr("src.tables.full_tables.build_tables", forbidden)
    app = AppTest.from_file(ROOT / "demo/explorer.py").run()
    assert not app.exception
    assert all(widget.label != "Scope" for widget in app.selectbox)
    assert any("assente" in w.value for w in app.warning)
    assert not app.error and not app.dataframe and not app.radio
    message = app.warning[0].value
    for name in ('full_tables.parquet', 'catalog.parquet', 'manifest.json', 'validation.json'):
        assert name in message
    assert 'M2 non bastano' in message


def test_explorer_fixture_catalog_and_preview(monkeypatch, catalog):
    monkeypatch.setattr("src.tables.table_catalog.TableCatalog", lambda path: catalog)
    app = AppTest.from_file(ROOT / "demo/explorer.py").run()
    # Supply a tiny config directory via the explicit fixture scope; no raw or services.
    import yaml
    original = yaml.safe_load
    def config(text):
        data = original(text)
        if isinstance(data, dict) and "output_root" in data:
            data["output_root"] = str(catalog.output.parent)
        return data
    monkeypatch.setattr("yaml.safe_load", config)
    # A fixture directory symlink is unnecessary: use the existing output name as scope.
    # The catalog opener is patched but the manifest presence check remains real.
    (catalog.output.parent / "full").mkdir()
    (catalog.output.parent / "full/manifest.json").write_text("{}", encoding="utf-8")
    app = AppTest.from_file(ROOT / "demo/explorer.py").run()
    assert not app.exception and app.metric[0].value == "3"
    app.text_input[0].set_value("%_")
    next(b for b in app.button if b.label == "Cerca nel catalogo").click().run()
    assert not app.exception and app.metric[0].value == "1"
    assert any(b.key == 'open_catalog:v2-b' for b in app.button)


def test_invalid_catalog_locator_is_rejected_even_with_new_digest(catalog):
    import json
    import pyarrow as pa
    import pyarrow.parquet as pq
    from src.data.pipeline import sha256_file
    path = catalog.output / "catalog.parquet"
    table = pq.read_table(path)
    rows = table.to_pylist()
    rows[0]["row_group"] = 99999
    pq.write_table(pa.Table.from_pylist(rows, schema=table.schema), path)
    manifest_path = catalog.output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["artifact_sha256"]["catalog.parquet"] = sha256_file(path)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    fresh = TableCatalog(catalog.output)
    with pytest.raises(ValueError, match="locator"):
        fresh.get_table("v2-a")


def test_query_editor_selects_all_rows_preserves_newline_and_searches_only_on_click(monkeypatch, catalog, memory_backend):
    import yaml
    from src.query.engine import search
    from src.query.frequencies import Frequencies
    from src.index.m3_data import iter_columns
    from src.query.query_builder import QueryColumn
    original = yaml.safe_load
    def config(text):
        data = original(text)
        if isinstance(data, dict) and 'output_root' in data:
            data['output_root'] = str(catalog.output.parent)
            data['search']['fixture_columns'] = str(catalog.output.parent / 'm2/columns.parquet')
        return data
    monkeypatch.setattr('yaml.safe_load', config)
    monkeypatch.setattr('src.tables.table_catalog.TableCatalog', lambda path: catalog)
    (catalog.output.parent / 'full').mkdir()
    (catalog.output.parent / 'full/manifest.json').write_text('{}', encoding='utf-8')
    calls = []
    def execute(*args, **kwargs):
        calls.append((args, kwargs))
        rows = list(iter_columns(catalog.output.parent / 'm2/columns.parquet'))
        queries = args[1]
        nonempty = [r for r in rows if r['values']]
        df = Frequencies(len(nonempty), {v: sum(v in r['values'] for r in nonempty) for q in queries for v in q.values})
        return search(memory_backend(rows), queries, df, mode=kwargs['mode'], k=kwargs['k'], source_table_id=kwargs['source_table_id'])
    monkeypatch.setattr('src.query.service.execute', execute)
    app = AppTest.from_file(ROOT / 'demo/explorer.py').run()
    next(b for b in app.button if b.key == 'open_catalog:v2-a').click().run()
    next(b for b in app.button if b.label == 'Seleziona tutta la tabella').click().run()
    assert not calls and not app.exception
    built = app.session_state['query_selections']['full:v2-a']
    assert built == {0: None, 1: None}
    # Page changes must not clear original-coordinate selections or launch a search.
    next(n for n in app.number_input if n.label == 'Pagina righe').set_value(2).run()
    assert app.session_state['query_selections']['full:v2-a'] == {0: None, 1: None}
    assert not calls
    next(b for b in app.button if b.label == 'Avvia ricerca').click().run()
    assert not app.exception and not app.error and len(calls) == 1
    assert calls[0][0][1] == (QueryColumn('mentor:v2-a:0', ('New\nYork', 'Roma')), QueryColumn('mentor:v2-a:1', ('0',)))
    assert calls[0][1]['source_table_id'] == 'v2-a'
    next(w for w in app.selectbox if w.label == 'Risultati candidati').set_value('Top 20').run()
    assert len(calls) == 1
    next(b for b in app.button if b.label == 'Avvia ricerca').click().run()
    assert calls[-1][1]['k'] == 20
    next(w for w in app.selectbox if w.label == 'Risultati candidati').set_value('Personalizzato').run()
    next(w for w in app.number_input if w.label == 'Numero risultati').set_value(7).run()
    next(b for b in app.button if b.label == 'Avvia ricerca').click().run()
    assert calls[-1][1]['k'] == 7
    next(w for w in app.selectbox if w.label == 'Risultati candidati').set_value('Tutti').run()
    next(b for b in app.button if b.label == 'Avvia ricerca').click().run()
    assert calls[-1][1]['k'] is None
    assert not app.exception and not app.error
    assert any('Nessuna tabella' in item.value for item in app.info)


def test_result_details_and_join_ui(monkeypatch, catalog):
    import yaml
    from src.query.engine import ColumnMatch, TableMatch, V2Metrics, V2Result
    original = yaml.safe_load
    def config(text):
        data = original(text)
        if isinstance(data, dict) and 'output_root' in data:
            data['output_root'] = str(catalog.output.parent)
        return data
    monkeypatch.setattr('yaml.safe_load', config)
    monkeypatch.setattr('src.tables.table_catalog.TableCatalog', lambda path: catalog)
    (catalog.output.parent / 'full').mkdir()
    (catalog.output.parent / 'full/manifest.json').write_text('{}', encoding='utf-8')
    def fake_execute(catalog, queries, scope, config, settings, **kwargs):
        match = ColumnMatch(0, 'mentor:v2-b:0', 'v2-b', 1, 0.0, 0.5, 0.5)
        table = TableMatch('v2-b', 0.5, 0.5, (match,), (match,))
        return V2Result(queries, kwargs['mode'], [table], [match], V2Metrics(table_candidates=1))
    monkeypatch.setattr('src.query.service.execute', fake_execute)
    app = AppTest.from_file(ROOT / 'demo/explorer.py', default_timeout=10).run()
    next(b for b in app.button if b.key == 'open_catalog:v2-a').click().run()
    next(b for b in app.button if b.label == 'Seleziona tutta la tabella').click().run()
    next(b for b in app.button if b.label == 'Avvia ricerca').click().run()
    assert not app.exception and not app.error
    next(b for b in app.button if b.key == 'candidate-open:full:v2-a:v2-b').click().run()
    assert not app.exception and not app.error
    assert len(app.columns) >= 2
    next(w for w in app.multiselect if w.label == 'Attributi da aggiungere').set_value([0]).run()
    assert not app.exception and not app.error
    assert any('Righe previste' in w.value for w in app.markdown)
    next(b for b in app.button if b.label == 'Usa questa tabella come nuova query').click().run()
    assert not app.exception and not app.error
    assert app.session_state['selected_source_table'] == 'v2-b'


def test_every_catalog_entry_opens_and_native_column_selection_enables_search(monkeypatch, catalog):
    import yaml
    import streamlit as st
    from types import SimpleNamespace
    original_config = yaml.safe_load
    def config(text):
        data = original_config(text)
        if isinstance(data, dict) and 'output_root' in data:
            data['output_root'] = str(catalog.output.parent)
        return data
    monkeypatch.setattr('yaml.safe_load', config)
    monkeypatch.setattr('src.tables.table_catalog.TableCatalog', lambda path: catalog)
    (catalog.output.parent / 'full').mkdir()
    (catalog.output.parent / 'full/manifest.json').write_text('{}', encoding='utf-8')
    original_frame = st.dataframe
    selected_columns = []
    selected_cells = []
    def dataframe(*args, **kwargs):
        result = original_frame(*args, **kwargs)
        if kwargs.get('key', '').startswith('viewport:'):
            return SimpleNamespace(selection=SimpleNamespace(columns=selected_columns, cells=selected_cells))
        return result
    monkeypatch.setattr('streamlit.dataframe', dataframe)
    app = AppTest.from_file(ROOT / 'demo/explorer.py', default_timeout=10).run()
    for table_id in ('v2-b', 'v2-c', 'v2-a'):
        next(b for b in app.button if b.key == f'open_catalog:{table_id}').click().run()
        assert not app.exception and not app.error
        assert app.session_state['selected_source_table'] == table_id
    selected_cells.append((1, 'column_0'))
    app.run()
    assert app.session_state['query_selections']['full:v2-a'] == {0: {1}}
    selected_columns.append('column_0')
    app.run()
    assert app.session_state['query_selections']['full:v2-a'] == {0: None}
    assert not next(b for b in app.button if b.label == 'Avvia ricerca').disabled
    assert any('valori selezionati' in message.value for message in app.caption)


def test_candidate_metadata_is_scalar_and_bounded(catalog):
    info = catalog.describe_tables(['v2-b', 'v2-a'])
    assert set(info) == {'v2-a', 'v2-b'}
    assert info['v2-a']['row_count'] == catalog.get_table('v2-a')['row_count']
    assert 'columns' not in info['v2-a']
    assert catalog.describe_tables([]) == {}
    with pytest.raises(ValueError, match='limited'):
        catalog.describe_tables(['v2-a'] * 26)
    with pytest.raises(ValueError, match='missing'):
        catalog.describe_tables(['unknown'])


def test_compact_metadata_cache_is_lossless_and_detects_changes(monkeypatch, catalog):
    import pyarrow.parquet as pq
    import src.tables.table_catalog as module
    monkeypatch.setattr(module, 'COMPACT_GROUP_THRESHOLD', 0)
    original = pq.read_table(catalog.output / 'catalog.parquet')
    compact = module.TableCatalog(catalog.output)
    cache_path = compact._catalog_path
    try:
        assert compact.cache_info['compacted']
        assert pq.read_table(cache_path).equals(original)
        assert pq.read_table(catalog.output / 'catalog.parquet').equals(original)
        assert compact.search_tables('wIKipedia', limit=1, offset=1) == catalog.search_tables('wIKipedia', limit=1, offset=1)
        assert compact.get_table('v2-a') == catalog.get_table('v2-a')
        assert compact.get_table('v2-a') == catalog.get_table('v2-a')
        with cache_path.open('ab') as stream:
            stream.write(b'changed')
        with pytest.raises(ValueError, match='Temporary catalog changed'):
            compact.search_tables('')
    finally:
        compact.close()
    assert not cache_path.exists()


def test_catalog_limits_and_copy_control(monkeypatch, catalog):
    import yaml
    original = yaml.safe_load
    def config(text):
        data = original(text)
        if isinstance(data, dict) and 'output_root' in data:
            data['output_root'] = str(catalog.output.parent)
        return data
    monkeypatch.setattr('yaml.safe_load', config)
    monkeypatch.setattr('src.tables.table_catalog.TableCatalog', lambda path: catalog)
    (catalog.output.parent / 'full').mkdir()
    (catalog.output.parent / 'full/manifest.json').write_text('{}', encoding='utf-8')
    calls = []
    original_search = catalog.search_tables
    def search(text, **kwargs):
        calls.append(kwargs)
        return original_search(text, **kwargs)
    monkeypatch.setattr(catalog, 'search_tables', search)
    app = AppTest.from_file(ROOT / 'demo/explorer.py', default_timeout=10).run()
    assert not app.exception
    assert calls[-1]['limit'] == 10
    control = next(w for w in app.selectbox if w.label == 'Risultati catalogo')
    assert control.options == ['Top 10', 'Top 20', 'Personalizzato', 'Tutti']
    control.set_value('Top 20').run()
    assert calls[-1]['limit'] == 20
    next(w for w in app.selectbox if w.label == 'Risultati catalogo').set_value('Personalizzato').run()
    next(w for w in app.number_input if w.label == 'Numero risultati').set_value(1).run()
    assert len([b for b in app.button if b.label == 'Apri tabella']) == 1
    assert app.metric[0].label == 'Risultati' and app.metric[0].value == '1'
    next(w for w in app.selectbox if w.label == 'Risultati catalogo').set_value('Tutti').run()
    assert calls[-1]['limit'] == 25
    assert len([b for b in app.button if b.label == 'Apri tabella']) == 3
    assert any('Tempo di ricerca' in c.value for c in app.caption)
    assert all('v2-a' not in c.value for c in app.caption)
    frames = app.get('iframe')
    assert frames and 'navigator.clipboard.writeText' in frames[0].proto.srcdoc
    assert '>id</button>' in frames[0].proto.srcdoc


def test_catalog_cache_rejects_legacy_resources_and_tracks_reader_revision(monkeypatch, catalog):
    from demo.explorer import open_catalog
    from types import SimpleNamespace
    calls = []
    def factory(path):
        calls.append(path)
        return SimpleNamespace() if len(calls) == 1 else catalog
    monkeypatch.setattr('src.tables.table_catalog.TableCatalog', factory)
    open_catalog.clear()
    try:
        legacy = open_catalog(str(catalog.output), 1, b'reader-v1')
        assert not hasattr(legacy, 'describe_tables')
        assert open_catalog(str(catalog.output), 1, b'reader-v1') is catalog
        assert len(calls) == 2
        assert open_catalog(str(catalog.output), 1, b'reader-v1') is catalog
        assert len(calls) == 2
        assert open_catalog(str(catalog.output), 1, b'reader-v2') is catalog
        assert len(calls) == 3
    finally:
        open_catalog.clear()


def test_catalog_opener_reloads_legacy_import(monkeypatch, catalog):
    from demo.explorer import open_catalog
    import src.tables.table_catalog as reader
    import importlib
    class LegacyCatalog:
        pass
    reloaded = []
    def reload(module):
        reloaded.append(module)
        monkeypatch.setattr(module, 'TableCatalog', lambda path: catalog)
        return module
    monkeypatch.setattr(reader, 'TableCatalog', LegacyCatalog)
    monkeypatch.setattr(importlib, 'reload', reload)
    open_catalog.clear()
    try:
        assert open_catalog(str(catalog.output), 1, b'new-reader') is catalog
        assert reloaded == [reader]
    finally:
        open_catalog.clear()
