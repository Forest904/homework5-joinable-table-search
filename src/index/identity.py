"""Verify physical, immutable Elasticsearch indexes before V2 searches."""
import json
from pathlib import Path

from elasticsearch import Elasticsearch

from src.data.artifacts import sha256_file


def client_for(url: str, timeout: float = 30) -> Elasticsearch:
    return Elasticsearch(url, max_retries=0, retry_on_timeout=False, request_timeout=timeout)


def assert_identity(client, identity: dict) -> None:
    settings = client.indices.get_settings(index=identity['index'])
    if set(settings) != {identity['index']}:
        raise ValueError('La ricerca richiede un solo indice fisico verificato.')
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
