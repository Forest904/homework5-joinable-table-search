"""Bounded synthetic test data; no corpus reads or service startup at import time."""
from contextlib import contextmanager
import json
from pathlib import Path
import platform
import subprocess
from importlib.metadata import version

import pytest


@pytest.fixture(scope='session', autouse=True)
def validation_environment(record_testsuite_property):
    """Record provenance when Pytest writes JUnit; tests also work without XML."""
    record_testsuite_property('python', platform.python_version())
    record_testsuite_property('platform', platform.platform())
    for package in ('pytest', 'elasticsearch', 'pyarrow'):
        record_testsuite_property(package, version(package))
    record_testsuite_property('base_commit', subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], text=True).strip())
    record_testsuite_property('working_tree_modified', bool(subprocess.check_output(
        ['git', 'status', '--porcelain'], text=True).strip()))


class MemoryBackend:
    """Independent value-to-ID enumeration for testing the MergeList counter."""

    def __init__(self, columns: list[dict], page_size: int = 2):
        self.columns = columns
        self.page_size = page_size
        self.opened = self.closed = 0

    @contextmanager
    def snapshot(self, metrics):
        self.opened += 1
        try:
            yield self
        finally:
            self.closed += 1

    def posting_pages(self, value):
        page = []
        for row in self.columns:
            if value in row['values']:
                page.append(row['column_id'])
                if len(page) == self.page_size:
                    yield page
                    page = []
        if page:
            yield page

    def metadata(self, ids):
        wanted = set(ids)
        return {r['column_id']: r for r in self.columns if r['column_id'] in wanted}


@pytest.fixture
def memory_backend():
    return MemoryBackend


@pytest.fixture
def m4_manual():
    path = Path(__file__).resolve().parents[1] / 'data/synthetic/m4_ground_truth.json'
    return json.loads(path.read_text(encoding='utf-8'))


@pytest.fixture
def m4_large_columns():
    """10,020 matching columns: exact multiple of 1,002 and above 10k hits."""
    rows = []
    for i in range(10020):
        values = ['common'] + (['New York'] if i < 2 else [])
        if i == 0:
            values.append('\u20ac' * 10922)  # Exactly 32,766 UTF-8 bytes.
        rows.append({'column_id': f'mentor:m4-large:{i:05}', 'table_id': 'm4-large',
                     'column_index': i, 'header': None, 'source': 'urn:synthetic:m4',
                     'values': values, 'distinct_count': len(values)})
    return rows


@pytest.fixture
def sparse_package(tmp_path):
    """Write only retained V2 formats from three manual synthetic records.

    This fixture is not a replacement corpus builder or an M2 audit. It keeps
    UI/schema tests independent of retired tables/statistics/scope Parquets.
    """
    import pyarrow as pa
    import pyarrow.parquet as pq
    from src.data.dataset_reader import read_jsonl
    from src.data.artifacts import sha256_file
    from src.tables.full_table_schema import (FULL_TABLE_SCHEMA, CATALOG_SCHEMA,
        project_table, catalog_row)
    from src.tables.full_tables import VERSION, schema_fingerprint
    source = Path(__file__).resolve().parents[1] / 'data/synthetic/v2_tables.jsonl'
    tables, summaries, metrics = [], [], []
    for line in read_jsonl(source):
        if line.record['_id']['$oid'] == 'v2-invalid':
            continue
        try:
            table, columns = project_table(line)
        except ValueError:
            # The fourth record intentionally contains duplicate coordinates.
            assert len(tables) == 3
            continue
        summaries.append(catalog_row(table, columns, len(tables), 0))
        tables.append(table)
        metrics.extend(columns)
    assert len(tables) == 3
    output = tmp_path / 'out'
    output.mkdir()
    pq.write_table(pa.Table.from_pylist(tables, schema=FULL_TABLE_SCHEMA),
                   output / 'full_tables.parquet', row_group_size=1)
    pq.write_table(pa.Table.from_pylist(summaries, schema=CATALOG_SCHEMA),
                   output / 'catalog.parquet', row_group_size=1)
    totals = {'tables': 3, 'columns': len(metrics),
              'nonempty_columns': sum(bool(c['values']) for c in metrics),
              'memberships': sum(c['distinct_count'] for c in metrics),
              'cells': sum(len(c['cells']) for t in tables for c in t['columns'])}
    validation = {'status': 'ok', 'discrepancies': 0, 'scope_totals': totals,
                  'note': 'Synthetic fixture only; no full corpus or M2 audit.'}
    (output / 'validation.json').write_text(json.dumps(validation), encoding='utf-8')
    manifest = {'version': VERSION, 'complete': True,
        'compatibility': {'schema_sha256': schema_fingerprint(), 'scope': 'fixture'},
        'validation': validation,
        'artifact_sha256': {name: sha256_file(output / name) for name in (
            'full_tables.parquet', 'catalog.parquet', 'validation.json')}}
    (output / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    return output
