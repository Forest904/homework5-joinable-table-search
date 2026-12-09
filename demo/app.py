"""Local M6 search app; launch from repository root with Streamlit."""
from __future__ import annotations

import math
from pathlib import Path
import sys

# Streamlit executes this file by path. Keep reusable logic in src, not in UI.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st
import yaml

from src.ui.demo_search import execute, export_csv, export_json, fetch_documents, page_rows, parse_values, safe_url


def load_config() -> tuple[dict, dict]:
    if Path.cwd().resolve() != ROOT:
        raise ValueError('Avvia Streamlit dalla root del progetto, come indicato nel README.')
    return (yaml.safe_load((ROOT/'config/settings.yaml').read_text(encoding='utf-8')),
            yaml.safe_load((ROOT/'config/demo.yaml').read_text(encoding='utf-8')))


def show_details(state: dict, rows: list[dict], settings: dict, demo: dict) -> None:
    st.subheader('Esplora una colonna')
    ids = [r['ID colonna'] for r in rows]
    labels = {r['ID colonna']: f"{r['Posizione']}. {r['Intestazione'] or 'Senza intestazione'} — {r['ID colonna']}" for r in rows}
    if st.session_state.get('detail_column') not in ids:
        st.session_state['detail_column'] = ids[0]
    selected = st.selectbox('Colonna della pagina', ids, format_func=lambda oid: labels[oid], key='detail_column')
    load = st.button('Mostra valori', key='load_detail')
    cached = state['metadata_cache'].get(selected, {})
    if load:
        with st.spinner('Caricamento della colonna selezionata…'):
            try:
                cached = fetch_documents(state, [selected], settings, demo, values=True)[selected]
            except Exception as exc:
                st.error(f'Impossibile caricare i dettagli: {exc}')
                return
    if 'values' not in cached:
        st.caption('Seleziona una candidata e premi Mostra valori per confrontarla con la query.')
        return
    st.text('Intestazione: '+(cached.get('header') or 'Non disponibile'))
    st.caption(f"Tabella: {cached['table_id']} · Colonna: {cached['column_id']}")
    url = safe_url(cached.get('source'))
    if url:
        st.link_button('Apri la fonte', url)
    elif cached.get('source'):
        st.text(cached['source'])
    shared = sorted(set(state['ranking'].values).intersection(cached['values']))
    common_tab, values_tab = st.tabs([f'Valori condivisi ({len(shared)})', f"Valori distinti ({len(cached['values'])})"])
    with common_tab:
        st.dataframe({'Valore': shared}, hide_index=True, width='stretch')
    with values_tab:
        text = st.text_input('Filtra i valori visualizzati (non modifica la ricerca)', key=f'filter_{selected}')
        visible = [v for v in cached['values'] if text in v]
        pages = max(1, math.ceil(len(visible)/100))
        key = f'values_page_{selected}'
        if st.session_state.get(key, 1) > pages:
            st.session_state[key] = 1
        page = st.number_input('Pagina dei valori', min_value=1, max_value=pages, value=1, step=1, key=key)
        st.caption(f'{len(visible):,} valori corrispondenti al filtro; 100 per pagina.')
        st.dataframe({'Valore': visible[(page-1)*100:page*100]}, hide_index=True, width='stretch')


def main() -> None:
    st.set_page_config(page_title='Joinable Table Search', page_icon='🔎', layout='wide')
    st.title('Joinable Table Search')
    st.caption('Trova colonne che condividono valori esatti. Consulta tutti i risultati e le relative fonti.')
    try:
        settings, demo = load_config()
    except Exception as exc:
        st.error(str(exc))
        return
    with st.sidebar:
        st.header('Ricerca')
        mode = st.radio('Modalità', ['Elasticsearch', 'Fixture sintetica (offline)'], key='mode')
        with st.expander('Impostazioni avanzate'):
            scopes = list(demo['manifests'])
            scope = st.selectbox('Indice', scopes, index=scopes.index(demo['default_scope']),
                                 disabled=mode != 'Elasticsearch', key='scope')
            st.caption('Il full è il corpus completo. Gli altri scope sono sottoinsiemi verificati.')
        st.caption('Tutti i match positivi sono disponibili. La dimensione della pagina non limita la ricerca.')
    synthetic = mode != 'Elasticsearch'
    if synthetic:
        st.info('Modalità sintetica offline: questi dati sono una fixture, non il dataset Mentor. Puoi provare Roma e Milano.')
    with st.form('query_form'):
        text = st.text_area('Valori da cercare — uno per riga', placeholder='Roma\nMilano\nTorino', height=150, key='query_text')
        st.caption('New York su una riga è un solo valore. Maiuscole conservate; spazi esterni e duplicati rimossi. '
                   'Input manuale: nessuna tabella sorgente identificata o esclusa automaticamente.')
        submitted = st.form_submit_button('Cerca', type='primary')
    if submitted:
        st.session_state.pop('result', None)
        try:
            values = parse_values(text)
            if not values:
                st.info('Inserisci almeno un valore non vuoto.')
                return
            with st.spinner('Recupero di tutte le corrispondenze e ordinamento dei risultati…'):
                state = execute(values, 'synthetic' if synthetic else scope, settings, demo, synthetic=synthetic)
            st.session_state['result'] = state
            st.session_state['result_page'] = 1
            st.session_state.pop('detail_column', None)
            st.session_state['search_number'] = st.session_state.get('search_number', 0)+1
        except Exception as exc:
            st.error(f'Ricerca non completata: {exc}')
            if not synthetic:
                st.caption('Verifica Docker/Elasticsearch e l’indice configurato, oppure seleziona esplicitamente la fixture offline.')
            return
    state = st.session_state.get('result')
    if state is None:
        st.info('Inserisci i valori e premi Cerca. Nessuna ricerca viene avviata automaticamente.')
        return
    ranking = state['ranking']
    st.subheader('Risultati dell’ultima ricerca')
    st.caption(f"Origine: {'fixture sintetica' if state['synthetic'] else 'Mentor'} · Scope: {state['scope']} · "
               f"Indice: {state['identity']['index']} · La valutazione M5 usa soltanto le prime 10 posizioni.")
    if state['synthetic'] != synthetic or (not synthetic and state['scope'] != scope):
        st.info('Le impostazioni sono cambiate: premi Cerca per una nuova ricerca. Qui restano i risultati precedenti.')
    a, b, c = st.columns(3)
    a.metric('Colonne trovate', f'{len(ranking.rows):,}')
    b.metric('Valori distinti della query', len(ranking.values))
    c.metric('Tempo di ricerca', f'{ranking.metrics.total_time_ms/1000:.3f} s')
    if ranking.rows:
        left, right = st.columns(2)
        size = left.selectbox('Risultati per pagina', demo['page_sizes'], key='page_size')
        pages = math.ceil(len(ranking.rows)/size)
        st.session_state['result_page'] = min(st.session_state.get('result_page') or 1, pages)
        page = right.number_input('Pagina risultati', min_value=1, max_value=pages, value=None, step=1, key='result_page') or 1
        st.caption(f'Pagina {page} di {pages}. Tutte le {len(ranking.rows):,} colonne sono consultabili.')
        try:
            rows = page_rows(state, page, size, settings, demo)
        except Exception as exc:
            st.error(f'Impossibile visualizzare questa pagina: {exc}')
            rows = []
        if rows:
            st.dataframe(rows, hide_index=True, width='stretch', column_config={
                'Fonte': st.column_config.LinkColumn('Fonte'),
                'Coverage (%)': st.column_config.NumberColumn('Coverage (%)', format='%.2f')})
            show_details(state, rows, settings, demo)
    else:
        st.info('Nessuna colonna contiene i valori esatti cercati.')
    with st.expander('Query e metriche della ricerca'):
        st.write('Valori normalizzati:', list(ranking.values))
        st.json(ranking.metrics.to_dict())
        st.caption('Il tempo misura recupero completo, conteggio, ordinamento e chiusura PIT. '
                   'Il caricamento successivo dei metadati delle pagine e dei valori è separato.')
        st.write('Caricamento successivo dei dettagli [ms]:', round(state['metadata_time_ms_ui'], 2))
        st.write('Richieste di documenti per la visualizzazione:', state['metadata_requests_ui'])
    st.subheader('Esporta la ricerca')
    st.caption('I file contengono tutto il ranking, anche oltre la pagina visibile. Il JSON include query, indice e metriche. '
               'Header e testi delle candidate vengono consultati nei dettagli, senza caricarli in massa per l’esportazione.')
    a, b = st.columns(2)
    number = st.session_state.get('search_number', 0)
    a.download_button('Scarica tutti i risultati (CSV)', lambda: export_csv(state),
                      file_name='joinable-results.csv', mime='text/csv', on_click='ignore', key=f'csv_{number}')
    b.download_button('Scarica ricerca e risultati (JSON)', lambda: export_json(state),
                      file_name='joinable-results.json', mime='application/json', on_click='ignore', key=f'json_{number}')


if __name__ == '__main__':
    main()
