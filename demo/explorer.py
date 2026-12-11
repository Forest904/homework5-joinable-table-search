"""V2 table explorer and graphical query builder; source data stay immutable."""

from pathlib import Path
import sys
import time
import json
import hashlib

import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
import yaml
import duckdb
from elasticsearch import ApiError
from elastic_transport import TransportError

from src.tables.table_catalog import TableCatalog, group_label, preview_rows
from src.query.query_builder import apply_selection, build_query, selected_viewport_cells, viewport_columns
from src.query.service import execute
from src.join.left_join import plan_join, preview as join_preview, export_csv
from src.data.preprocessing import normalize_values
from src.tables.table_catalog import preview_row_indices


@st.cache_resource(max_entries=4,
                   on_release=lambda catalog: catalog.close() if callable(getattr(catalog, 'close', None)) else None,
                   validate=lambda catalog: callable(getattr(catalog, 'describe_tables', None)))
def open_catalog(path: str, manifest_mtime: int, reader_revision: bytes) -> TableCatalog:
    """Invalidate resources when reader code changes, including during hot reload."""
    import src.tables.table_catalog as reader
    # Streamlit reruns the entrypoint but may retain imported modules as well as
    # resources. Reload a legacy class before constructing the replacement.
    if isinstance(reader.TableCatalog, type) and (
            not hasattr(reader.TableCatalog, 'describe_tables')
            or getattr(reader, 'SOURCE_DIGEST', None) != hashlib.sha256(reader_revision).digest()):
        import importlib
        importlib.reload(reader)
    return reader.TableCatalog(Path(path))


def id_control(table_id: str) -> None:
    """Reveal and copy an escaped corpus ID only on a user gesture."""
    literal = json.dumps(table_id).replace('<', '\\u003c')
    components.html(f"""<button id="copy" style="background:transparent;color:gray;border:0;cursor:pointer">id</button>
    <script>const b=document.getElementById('copy'), value={literal};
    b.onclick=async()=>{{b.textContent=value;
      try{{await navigator.clipboard.writeText(value);b.title='Copiato';}}
      catch(e){{const t=document.createElement('textarea');t.value=value;document.body.appendChild(t);
      t.select();const ok=document.execCommand('copy');t.remove();
      b.title=ok?'Copiato':'Copia non consentita dal browser';}}
    }};</script>""", height=30)


def result_limit(label: str, key: str) -> int | None:
    choice = st.selectbox(label, ['Top 10', 'Top 20', 'Personalizzato', 'Tutti'], key=key)
    if choice == 'Tutti':
        return None
    if choice == 'Personalizzato':
        return int(st.number_input('Numero risultati', min_value=1, value=10, step=1, key=f'{key}:custom'))
    return int(choice.split()[1])


def query_editor(table: dict, summary: dict, scope: str, config: dict, catalog,
                 row_page: int, column_page: int, show_empty: bool) -> None:
    """Store cumulative original coordinates, never the temporary viewport positions."""
    identity = f"{scope}:{table['table_id']}"
    selections = st.session_state.setdefault('query_selections', {})
    selection = selections.setdefault(identity, {})
    epoch = st.session_state.get(f'epoch:{identity}', 0)
    row_offset, column_offset = (row_page - 1) * 25, (column_page - 1) * 10
    rows, _ = preview_rows(table, summary['columns'], row_offset=row_offset,
                              column_offset=column_offset, show_empty=show_empty)
    visible = viewport_columns(table, summary['columns'], column_offset, 10, show_empty)
    event = st.dataframe(rows, hide_index=True, on_select='rerun',
        selection_mode=['multi-cell', 'multi-column'],
        column_config={f"column_{c['column_index']}": st.column_config.TextColumn(c['header'] or '(senza header)') for c in visible},
        key=f'viewport:{identity}:{row_page}:{column_page}:{show_empty}:{epoch}')
    cells = selected_viewport_cells(table, visible, row_offset, 25, event.selection.cells)
    if len(cells) < len(event.selection.cells):
        st.info('Header, celle assenti o senza testo valido non sono stati aggiunti alla query.')
    names = {f"column_{c['column_index']}": c['column_index'] for c in visible}
    whole_columns = [names[name] for name in event.selection.columns if name in names]
    selection = apply_selection(selection, whole_columns, cells)
    selections[identity] = selection
    by_index = {c['column_index']: c for c in summary['columns']}
    if st.button('Seleziona tutta la tabella', key=f'all:{identity}'):
        selections[identity] = {i: None for i, c in by_index.items() if c['distinct_count'] > 0}
        st.rerun()
    if st.button('Svuota selezione', key=f'clear:{identity}'):
        selections[identity] = {}
        st.session_state[f'epoch:{identity}'] = epoch + 1
        st.rerun()
    built = build_query(table, selections[identity])
    if built.ignored_columns:
        st.warning(f'Colonne senza valori validi ignorate: {list(built.ignored_columns)}')
    if built.columns:
        st.caption(f'{len(built.columns)} colonne / {sum(len(q.values) for q in built.columns)} valori selezionati')
    mode = st.selectbox('Ranking', ['Standard', 'Informative'], key=f'mode:{identity}')
    k = result_limit('Risultati candidati', f'top:{identity}')
    signature = (scope, built.source_table_id, built.columns, mode, k)
    supported = scope == 'full'
    if not supported:
        st.info('La ricerca è disponibile soltanto sul full. Questo scope è solo consultabile.')
    if st.button('Avvia ricerca', disabled=not built.columns or not supported, key=f'search:{identity}'):
        settings = yaml.safe_load((ROOT / 'config/settings.yaml').read_text(encoding='utf-8'))
        try:
            with st.spinner('Ricerca…'):
                result = execute(catalog, built.columns, scope, config, settings, root=ROOT,
                                 mode=mode, k=k, source_table_id=built.source_table_id)
        except (OSError, ValueError, KeyError, RuntimeError, duckdb.Error, ApiError, TransportError) as exc:
            st.error(f'Ricerca non completata: {exc}')
            return
        st.session_state[f'result:{identity}'] = (signature, result)
        st.session_state[f'resultpage:{identity}'] = 1
        st.session_state.pop(f'candidate:{identity}', None)
    saved = st.session_state.get(f'result:{identity}')
    if saved is not None:
        if saved[0] != signature:
            st.info('Selezione modificata: premi Avvia ricerca.')
        else:
            result = saved[1]
            st.subheader('Risultati')
            st.caption(f'Tempo di ricerca: {result.metrics.total_time_ms / 1000:.2f} s')
            result_page = int(st.number_input('Pagina risultati', min_value=1, step=1, key=f'resultpage:{identity}'))
            displayed = result.tables[(result_page-1)*25:result_page*25]
            metadata = catalog.describe_tables([t.table_id for t in displayed])
            for item in displayed:
                info = metadata[item.table_id]
                st.write(group_label(info))
                st.caption(f"{info['row_count']} righe / {info['column_count']} colonne")
                id_control(item.table_id)
                if st.button('Apri', key=f'candidate-open:{identity}:{item.table_id}'):
                    st.session_state[f'candidate:{identity}'] = item.table_id
            if not result.tables:
                st.info('Nessuna tabella con corrispondenze positive.')
            if displayed:
                chosen = st.session_state.get(f'candidate:{identity}')
                candidate = next((t for t in result.tables if t.table_id == chosen), None)
                if candidate is None:
                    return
                target = catalog.get_table(candidate.table_id)
                if target is None:
                    raise ValueError('Tabella risultato assente dal catalogo.')
                st.subheader('Confronto')
                left, right = st.columns(2)
                with left:
                    st.write(group_label(table))
                    st.caption(f"{table['row_count']} righe / {table['column_count']} colonne")
                    id_control(table['table_id'])
                    import pandas as pd
                    frame = pd.DataFrame(rows)
                    selected_names = {f'column_{i}' for i in selection}
                    styled = frame.style.set_properties(subset=[c for c in frame.columns if c in selected_names],
                        **{'background-color': '#244b66', 'color': '#ffffff'})
                    st.dataframe(styled, hide_index=True,
                        column_config={f"column_{c['column_index']}": st.column_config.TextColumn(c['header'] or '(senza header)') for c in visible})
                target_summary = [{'column_index': col['column_index'],
                    'distinct_count': len(normalize_values(c['text'] for c in col['cells']
                        if not c['is_header'] and c['text_status'] in {'present', 'blank'}))}
                    for col in target['columns']]
                with right:
                    st.write(group_label(target))
                    st.caption(f"{target['row_count']} righe / {target['column_count']} colonne")
                    id_control(target["table_id"])
                    target_row = int(st.number_input('Pagina righe risultato', min_value=1, step=1,
                        key=f'targetrow:{identity}:{target["table_id"]}'))
                    target_col = int(st.number_input('Pagina colonne risultato', min_value=1, step=1,
                        key=f'targetcol:{identity}:{target["table_id"]}'))
                    display_rows, _ = preview_rows(target, target_summary, row_offset=(target_row-1)*25,
                                                   column_offset=(target_col-1)*10)
                    visible_cols = viewport_columns(target, target_summary, (target_col-1)*10, 10, False)
                    row_ids = preview_row_indices(target, (target_row-1)*25, 25)
                    terms = {m.column_id: set() for m in candidate.matches}
                    for match in candidate.matches:
                        terms[match.column_id].update(result.queries[match.query_index].values)
                    for col in visible_cols:
                        cells_by_row = {c['row_index']: c for c in col['cells']}
                        for row_index, physical in enumerate(row_ids):
                            cell = cells_by_row.get(physical)
                            if cell and not cell['is_header'] and cell['text_status'] in {'present', 'blank'}:
                                from src.data.preprocessing import normalize_value
                                if normalize_value(cell['text']) in terms.get(col['column_id'], set()):
                                    display_rows[row_index][f"column_{col['column_index']}"] = '✓ ' + (cell['text'] or '')
                    st.dataframe(display_rows, hide_index=True,
                        column_config={f"column_{c['column_index']}": st.column_config.TextColumn(c['header'] or '(senza header)') for c in visible_cols})
                with st.expander('Corrispondenze'):
                    st.caption('✓ valore condiviso · blu: colonne sorgenti selezionate')
                    st.dataframe([{'Query': result.queries[m.query_index].column_id,
                        'Candidata': m.column_id, 'Overlap': m.overlap, 'Coverage': m.coverage}
                        for m in candidate.matches], hide_index=True)
                if st.button('Usa questa tabella come nuova query', key=f'requery:{identity}:{target["table_id"]}'):
                    st.session_state['pending_result_table'] = target['table_id']
                    st.rerun()
                with st.expander('Anteprima left join ed export'):
                    source_options = {c['column_index']: c for c in table['columns']}
                    dest_options = {c['column_index']: c for c in target['columns']}
                    label = lambda c: f"{c['header'] or '(senza header)'} (colonna {c['column_index']})"
                    source_key = st.selectbox('Chiave tabella sorgente', list(source_options),
                        format_func=lambda i: label(source_options[i]), key=f'join-src:{identity}:{target["table_id"]}')
                    dest_key = st.selectbox('Chiave tabella risultato', list(dest_options),
                        format_func=lambda i: label(dest_options[i]), key=f'join-dst:{identity}:{target["table_id"]}')
                    attributes = st.multiselect('Attributi da aggiungere', list(dest_options),
                        format_func=lambda i: label(dest_options[i]), key=f'join-attrs:{identity}:{target["table_id"]}')
                    if attributes:
                        plan = plan_join(table, target, source_key, dest_key, attributes)
                        st.write(f'Righe previste: {plan.estimated_rows}')
                        st.dataframe(join_preview(plan), hide_index=True)
                        try:
                            csv_data = export_csv(plan)
                        except ValueError as exc:
                            st.warning(str(exc))
                        else:
                            st.download_button('Scarica CSV', data=csv_data, file_name='join.csv', mime='text/csv',
                                               key=f'join-csv:{identity}:{target["table_id"]}')
            with st.expander('Dettagli della ricerca'):
                from dataclasses import asdict
                st.json(asdict(result.metrics))


def main() -> None:
    st.set_page_config(page_title='Table Explorer', layout='wide')
    st.title('Table Explorer')
    config = yaml.safe_load((ROOT / 'config/v2.yaml').read_text(encoding='utf-8'))
    scope = 'full'
    path = ROOT / config['output_root'] / scope
    manifest = path / 'manifest.json'
    if not manifest.exists():
        st.warning('Pacchetto full V2 assente in data/processed/v2/v1/full/: '
                   'full_tables.parquet, catalog.parquet, manifest.json e validation.json. '
                   'columns.parquet e tables.parquet M2 non bastano. '
                   'Trasferisci gli artefatti esistenti: docs/README.md. '
                   'Non rigenerare il dataset per avviare l’app.')
        return
    try:
        catalog = open_catalog(str(path), manifest.stat().st_mtime_ns,
                               (ROOT / 'src/tables/table_catalog.py').read_bytes())
        with st.form('catalog_search'):
            text = st.text_input('Cerca tabelle', placeholder='Titolo, source o header')
            submitted = st.form_submit_button('Cerca nel catalogo')
        catalog_k = result_limit('Risultati catalogo', 'catalog_limit')
        if submitted:
            st.session_state['catalog_text'] = text
            st.session_state['catalog_page'] = 1
        if st.session_state.get('catalog_previous_limit', catalog_k) != catalog_k:
            st.session_state['catalog_page'] = 1
        st.session_state['catalog_previous_limit'] = catalog_k
        page_number = int(st.number_input('Pagina catalogo', min_value=1, step=1, key='catalog_page'))
        offset = (page_number - 1) * 25
        limit = 25 if catalog_k is None else min(25, max(0, catalog_k - offset))
        started = time.perf_counter()
        page = catalog.search_tables(st.session_state.get('catalog_text', ''), limit=max(1, limit), offset=offset)
        items = page.items if limit else []
        st.metric('Risultati', page.total if catalog_k is None else min(catalog_k, page.total))
        st.caption(f'Tempo di ricerca: {time.perf_counter() - started:.2f} s')
        with st.expander('Risultati', expanded=not bool(st.session_state.get('selected_source_table'))):
            for item in items:
                st.write(group_label(item))
                st.caption(f"{item['row_count']} righe / {item['column_count']} colonne")
                id_control(item['table_id'])
                if st.button('Apri tabella', key=f"open_catalog:{item['table_id']}"):
                    st.session_state['selected_source_table'] = item['table_id']
                    st.rerun()
        pending = st.session_state.pop('pending_result_table', None)
        if pending:
            st.session_state['selected_source_table'] = pending
        selected = st.session_state.get('selected_source_table')
        if not selected:
            return
        table = catalog.get_table(selected)
        if table is None:
            raise ValueError('Tabella selezionata assente')
        st.subheader('Tabella')
        st.write(group_label(table))
        st.caption(f"{table['row_count']} righe / {table['column_count']} colonne")
        id_control(table['table_id'])
        summary = {'columns': [{'column_index': c['column_index'], 'header': c['header'],
            'distinct_count': len(normalize_values(x['text'] for x in c['cells'] if not x['is_header']
                and x['text_status'] in {'present', 'blank'}))} for c in table['columns']]}
        with st.expander('Vista'):
            show_empty = st.checkbox('Mostra colonne vuote')
            row_page = int(st.number_input('Pagina righe', min_value=1, step=1, key=f'rows:{selected}'))
            column_page = int(st.number_input('Pagina colonne', min_value=1, step=1, key=f'cols:{selected}'))
        query_editor(table, summary, scope, config, catalog, row_page, column_page, show_empty)
    except (OSError, ValueError, KeyError, RuntimeError, duckdb.Error, ApiError, TransportError) as exc:
        st.error(f'Catalogo non disponibile: {exc}')


if __name__ == '__main__':
    import os

    if os.environ.get("MENTOR_EXPLORER_API"):
        from demo.lexical_explorer import main as lexical_main
        lexical_main()
    else:
        main()
