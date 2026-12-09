"""Bind V2 search to verified V1 indexes and compatible V2 display artifacts."""
from __future__ import annotations

import json
from pathlib import Path
import time
from functools import lru_cache

from src.ui.demo_search import assert_identity, client_for, live_identity
from src.index.postings import ElasticBackend, require_complete
from src.query.frequencies import ParquetFrequencies
from src.query.engine import V2Metrics, prepare_columns, search


@lru_cache(maxsize=2)
def _verified_provider(path: Path, summary: Path, m2_sha256: str, identity: tuple):
    return ParquetFrequencies(path, summary, m2_sha256)


def _frequency_provider(path: Path, summary: Path, m2_sha256: str):
    """Hash each immutable version once; provider guards both files on every lookup."""
    path, summary = path.resolve(), summary.resolve()
    identity = tuple((p.stat().st_size, p.stat().st_mtime_ns) for p in (path, summary))
    return _verified_provider(path, summary, m2_sha256, identity)


def verify_provenance(catalog_manifest: dict, index_manifest: dict, scope: str) -> int:
    """Never combine a display selection with another index or normalization."""
    comp = catalog_manifest['compatibility']
    saved = index_manifest['compatibility']
    provenance = saved['provenance']
    if comp['scope'] != scope or provenance['scope'] != scope:
        raise ValueError('Scope catalogo/indice incoerente.')
    for left, right in [('normalization', 'normalization'), ('m2_manifest_sha256', 'm2_manifest_sha256'),
                        ('raw_sha256', 'corpus_sha256')]:
        if comp[left] != provenance[right]:
            raise ValueError(f'Provenienza catalogo/indice incompatibile: {left}.')
    if comp['m2_artifact_sha256']['columns.parquet'] != provenance['columns_sha256']:
        raise ValueError('Indice basato su columns.parquet diverso.')
    if scope != 'full' and comp['selection_sha256'] != provenance['selected_ids_sha256']:
        raise ValueError('Selezione tabelle diversa dall’indice.')
    documents = catalog_manifest['validation']['scope_totals']['nonempty_columns']
    if documents != saved['expected']['documents']:
        raise ValueError('Numero di colonne non vuote incoerente.')
    return documents


def execute(catalog, queries, scope: str, config: dict, settings: dict, *,
            root: Path, mode: str = 'Standard', k: int | None = 10,
            source_table_id: str | None = None):
    """Explicit UI action only. No service startup, builder, retry or reindex."""
    queries = prepare_columns(queries, mode, k)
    if not queries:
        raise ValueError('Seleziona almeno una cella dati valida.')
    terms = tuple(sorted({v for q in queries for v in q.values}))
    telemetry = V2Metrics()
    started = time.perf_counter()
    search_config = config['search']
    if scope != 'full':
        raise ValueError('Ricerca disponibile soltanto sul full; gli altri scope sono solo consultabili.')
    manifest_path = root / search_config['index_manifests'][scope]
    saved = json.loads(manifest_path.read_text(encoding='utf-8'))
    documents = verify_provenance(catalog.manifest, saved, scope)
    telemetry.preparation_time_ms = (time.perf_counter() - started) * 1000
    phase = time.perf_counter()
    with client_for(search_config.get('url', settings['elasticsearch']['url']), search_config['request_timeout_seconds']) as client:
        identity = live_identity(client, manifest_path)
        count = client.count(index=identity['index'])
        require_complete(count)
        if count['count'] != documents:
            raise ValueError('Conteggio live dell’indice diverso dal manifest.')
        telemetry.identity_time_ms = (time.perf_counter() - phase) * 1000
        phase = time.perf_counter()
        provider = _frequency_provider(root / search_config['full_values'],
            root / search_config['full_statistics'], catalog.manifest['compatibility']['m2_manifest_sha256'])
        telemetry.df_verification_time_ms = (time.perf_counter() - phase) * 1000
        phase = time.perf_counter()
        frequencies = provider.lookup(terms)
        if frequencies.documents != documents:
            raise ValueError('N delle frequenze diverso dallo scope indicizzato.')
        telemetry.df_lookup_time_ms = (time.perf_counter() - phase) * 1000
        telemetry.df_time_ms = telemetry.df_verification_time_ms + telemetry.df_lookup_time_ms
        result = search(ElasticBackend(client, identity['index'], page_size=settings['elasticsearch']['page_size']),
                        queries, frequencies, mode=mode, k=k, source_table_id=source_table_id, metrics=telemetry)
        phase = time.perf_counter()
        assert_identity(client, identity)
        telemetry.identity_time_ms += (time.perf_counter() - phase) * 1000
    # Include df, identity checks and immutable-artifact verification in wall-clock.
    telemetry.total_time_ms = (time.perf_counter() - started) * 1000
    return result
