"""Verify the diagnostic projection without M2 artifacts or a saved catalog."""
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from analysis.diagnostics.catalog_source_probe import FullProjectionCatalog, signature
from src.data.dataset_reader import read_jsonl
from src.data.artifacts import sha256_file
from src.tables.full_table_schema import CATALOG_SCHEMA, FULL_TABLE_SCHEMA, catalog_row, project_table
from src.tables.full_tables import VERSION, schema_fingerprint
from src.tables.table_catalog import TableCatalog


def test_full_projection_preserves_queries_and_locators_without_catalog(tmp_path):
    tables, catalog_rows = [], []
    source = Path(__file__).resolve().parents[1] / 'data/synthetic/v2_tables.jsonl'
    for line in read_jsonl(source):
        try:
            table, metrics = project_table(line)
        except ValueError:
            continue  # The fixture includes one deliberately invalid record.
        catalog_rows.append(catalog_row(table, metrics, len(tables), 0))
        tables.append(table)
    assert len(tables) == 3
    pq.write_table(pa.Table.from_pylist(tables, schema=FULL_TABLE_SCHEMA),
                   tmp_path / 'full_tables.parquet', row_group_size=1)
    pq.write_table(pa.Table.from_pylist(catalog_rows, schema=CATALOG_SCHEMA),
                   tmp_path / 'catalog.parquet', row_group_size=1)
    (tmp_path / 'validation.json').write_text('{}')
    names = ('full_tables.parquet', 'catalog.parquet', 'validation.json')
    (tmp_path / 'manifest.json').write_text(json.dumps({
        'version': VERSION, 'complete': True,
        'compatibility': {'schema_sha256': schema_fingerprint()},
        'validation': {'status': 'ok', 'discrepancies': 0},
        'artifact_sha256': {name: sha256_file(tmp_path / name) for name in names}}))
    baseline = TableCatalog(tmp_path)
    queries = ('', 'Wikipedia', 'Repeated city', '%_', 'absent')
    expected = {q: signature(baseline.search_tables(q, limit=1, offset=0)) for q in queries}
    expected_tables = {t['table_id']: baseline.get_table(t['table_id']) for t in tables}
    baseline.close()
    (tmp_path / 'catalog.parquet').unlink()
    projected = FullProjectionCatalog(tmp_path)
    temporary = projected._catalog_path
    try:
        assert {q: signature(projected.search_tables(q, limit=1)) for q in queries} == expected
        for table_id, expected_table in expected_tables.items():
            assert projected.get_table(table_id) == expected_table
    finally:
        projected.close()
    assert not temporary.exists()
