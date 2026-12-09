"""M6 complete rankings and bounded, lazy metadata reads from immutable indexes."""
from __future__ import annotations

from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import time
from urllib.parse import urlsplit

from elasticsearch import Elasticsearch

from src.search.mergelist import SearchRanking, rank_all
from src.data.pipeline import sha256_file
from src.index.postings import ElasticBackend
from src.search.contracts import prepare_query


def parse_values(text: str) -> tuple[str, ...]:
    """One line is one cell value; use exactly the M2 query normalization."""
    values = prepare_query(text.splitlines(), 1).values
    if any(len(value.encode('utf-8')) > 32766 for value in values):
        raise ValueError('Un valore supera 32.766 byte UTF-8: accorcialo esplicitamente; non viene troncato.')
    return values


def safe_url(value: str | None) -> str | None:
    try:
        if value and urlsplit(value).scheme.lower() in ('http', 'https') and urlsplit(value).netloc:
            return value
    except ValueError:
        pass
    return None


def table_id_from_column(column_id: str) -> str | None:
    """Decode the documented mentor:{table_id}:{column_index} identity only."""
    parts = column_id.split(':')
    return parts[1] if len(parts) == 3 and parts[0] == 'mentor' and parts[2].isdigit() else None


def client_for(url: str, timeout: float = 30) -> Elasticsearch:
    return Elasticsearch(url, max_retries=0, retry_on_timeout=False, request_timeout=timeout)


def assert_identity(client, identity: dict) -> None:
    settings = client.indices.get_settings(index=identity['index'])
    if set(settings) != {identity['index']}:
        raise ValueError('La demo richiede un solo indice fisico verificato.')
    current = settings[identity['index']]['settings']['index']
    if current['uuid'] != identity['uuid'] or current.get('blocks', {}).get('write') != 'true':
        raise ValueError('Indice modificato o non bloccato in scrittura. Avvia una nuova ricerca dopo verifica.')


def live_identity(client, manifest_path: Path) -> dict:
    saved = json.loads(manifest_path.read_text(encoding='utf-8'))
    provenance = saved['compatibility']['provenance']
    normalization = provenance.get('normalization', 'trim-case-sensitive-v1' if provenance.get('scope') == 'fixture' else None)
    if normalization != 'trim-case-sensitive-v1':
        raise ValueError('Normalizzazione indice incompatibile.')
    identity = {'index': saved['compatibility']['index'], 'uuid': saved['index_uuid'],
                'manifest_sha256': sha256_file(manifest_path)}
    assert_identity(client, identity)
    field = client.indices.get_mapping(index=identity['index'])[identity['index']]['mappings']['properties']['values']
    if field.get('type') != 'keyword' or field.get('normalizer') or int(field.get('ignore_above', 2147483647)) < 32766:
        raise ValueError('Il campo values non rispetta il matching esatto previsto.')
    return identity


class SyntheticBackend:
    """Explicit offline fixture, never a fallback silently mixed with real data."""
    def __init__(self, rows: list[dict], page_size: int = 2):
        self.rows, self.page_size = rows, page_size

    @contextmanager
    def snapshot(self, metrics):
        yield self

    def posting_pages(self, value):
        page = []
        for row in self.rows:
            if value in row['values']:
                page.append(row['column_id'])
                if len(page) == self.page_size:
                    yield page
                    page = []
        if page:
            yield page


def execute(values: tuple[str, ...], scope: str, settings: dict, demo: dict, *, synthetic: bool = False) -> dict:
    """Score all positives once; defer candidate metadata and exports to explicit UI actions."""
    if synthetic:
        path = Path(demo['fixture'])
        rows = json.loads(path.read_text(encoding='utf-8'))
        identity = {'index': 'fixture-sintetica-offline', 'uuid': sha256_file(path)}
        ranking = rank_all(SyntheticBackend(rows), values)
    else:
        with client_for(settings['elasticsearch']['url'], demo['request_timeout_seconds']) as client:
            identity = live_identity(client, Path(demo['manifests'][scope]))
            ranking = rank_all(ElasticBackend(client, identity['index'],
                page_size=settings['elasticsearch']['page_size']), values)
            assert_identity(client, identity)
        rows = None
    return {'ranking': ranking, 'identity': identity, 'scope': scope, 'synthetic': synthetic,
            'created_at_utc': datetime.now(timezone.utc).isoformat(), 'fixture_rows': rows,
            'excluded_ids': [], 'metadata_cache': {}, 'metadata_requests_ui': 0,
            'metadata_time_ms_ui': 0.0}


def fetch_documents(state: dict, ids: list[str], settings: dict, demo: dict, *, values: bool = False) -> dict:
    """Only displayed IDs, guarded by physical index UUID and write block.

    The PIT used for scoring is closed. Later reads are coherent because the M3
    physical index is immutable; UUID/write-block checks reject incompatible views.
    """
    if len(ids) != len(set(ids)) or len(ids) > demo['maximum_page_size']:
        raise ValueError('Richiesta metadati non limitata alla pagina visualizzata.')
    cache = state['metadata_cache']
    missing = [oid for oid in ids if oid not in cache or (values and 'values' not in cache[oid])]
    if not missing:
        return {oid: cache[oid] for oid in ids}
    started = time.perf_counter()
    if state['synthetic']:
        available = {r['column_id']: r for r in state['fixture_rows']}
        found = {oid: available[oid] for oid in missing}
    else:
        with client_for(settings['elasticsearch']['url'], demo['request_timeout_seconds']) as client:
            assert_identity(client, state['identity'])
            fields = ['column_id', 'table_id', 'column_index', 'header', 'source']
            if values:
                fields += ['values', 'distinct_count', 'non_null_count', 'null_count']
            response = client.mget(index=state['identity']['index'], ids=missing, source_includes=fields)
            state['metadata_requests_ui'] += 1
            docs = response['docs']
            if len(docs) != len(missing) or {d['_id'] for d in docs} != set(missing):
                raise ValueError('Risposta metadati incompleta o duplicata.')
            found = {}
            for doc in docs:
                if not doc.get('found') or doc.get('error') or doc['_source']['column_id'] != doc['_id']:
                    raise ValueError('Metadati mancanti o incoerenti: nessun dettaglio parziale mostrato.')
                found[doc['_id']] = doc['_source']
            assert_identity(client, state['identity'])
    cache.update(found)
    state['metadata_time_ms_ui'] += (time.perf_counter()-started)*1000
    return {oid: cache[oid] for oid in ids}


def page_rows(state: dict, page: int, size: int, settings: dict, demo: dict) -> list[dict]:
    ranking = state['ranking']
    if type(page) is not int or page < 1 or not 1 <= size <= demo['maximum_page_size']:
        raise ValueError('Pagina o dimensione non valida.')
    start = (page-1)*size
    selected = ranking.rows[start:start+size]
    docs = fetch_documents(state, [oid for oid, _ in selected], settings, demo)
    return [{'Posizione': start+i+1, 'Intestazione': docs[oid].get('header'),
             'Overlap': overlap, 'Coverage (%)': overlap/len(ranking.values)*100,
             'ID colonna': oid, 'ID tabella': docs[oid]['table_id'],
             'Fonte': safe_url(docs[oid].get('source'))} for i, (oid, overlap) in enumerate(selected)]


def export_metadata(state: dict) -> dict:
    return {'query_values': state['ranking'].values, 'excluded_ids': state['excluded_ids'],
            'scope': state['scope'], 'synthetic': state['synthetic'], 'identity': state['identity'],
            'created_at_utc': state['created_at_utc'], 'result_count': len(state['ranking'].rows),
            'search_metrics': state['ranking'].metrics.to_dict(),
            'note': 'Full positive ranking. Deferred UI metadata/exports excluded from search time; M5 evaluates only top-10.'}


def export_csv(state: dict) -> str:
    """Full ID/score ranking; no extra ES requests to enrich millions of rows."""
    out = io.StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(['rank', 'column_id', 'table_id', 'overlap', 'coverage', 'scope', 'index_uuid'])
    for rank, (oid, overlap) in enumerate(state['ranking'].rows, 1):
        writer.writerow([rank, oid, table_id_from_column(oid), overlap,
                         overlap/len(state['ranking'].values), state['scope'], state['identity']['uuid']])
    return out.getvalue()


def export_json(state: dict) -> str:
    out = io.StringIO()
    out.write(json.dumps(export_metadata(state), ensure_ascii=False)[:-1]+', "results": [')
    for i, (oid, overlap) in enumerate(state['ranking'].rows):
        if i:
            out.write(',')
        json.dump({'rank': i+1, 'column_id': oid, 'table_id': table_id_from_column(oid),
                   'overlap': overlap, 'coverage': overlap/len(state['ranking'].values)}, out, ensure_ascii=False)
    out.write(']}')
    return out.getvalue()
