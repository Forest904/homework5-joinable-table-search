"""Small read-only comparison: saved catalog vs metadata projected from full.

The full-only prototype deliberately omits global per-column distinct counts.
It compares startup, catalog queries and a lookup, not a production replacement.
Temporary metadata are removed; no raw/M2/index reads or artifact rewrites.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import RLock
import time

import pyarrow as pa
import pyarrow.parquet as pq

from src.data.artifacts import resource_snapshot, sha256_file
from src.tables.table_catalog import TableCatalog

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / 'data/processed/v2/v1/full'
PROJECTION = ['table_id', 'source', 'reference_context', 'row_count', 'column_count',
              'issues', 'columns.list.element.column_index',
              'columns.list.element.column_id', 'columns.list.element.header']


class FullProjectionCatalog(TableCatalog):
    """Diagnostic-only header projection, with original row-group locators."""

    def _stats(self):
        return {name: ((self.output / name).stat().st_size, (self.output / name).stat().st_mtime_ns)
                for name in ('full_tables.parquet', 'validation.json', 'manifest.json')}

    def __init__(self, output: Path):
        self.output = output.resolve()
        self._identity = self._stats()
        self.manifest = json.loads((output / 'manifest.json').read_text(encoding='utf-8'))
        if not self.manifest['complete'] or self.manifest['validation']['status'] != 'ok':
            raise ValueError('Unvalidated source')
        for name in ('full_tables.parquet', 'validation.json'):
            if sha256_file(output / name) != self.manifest['artifact_sha256'][name]:
                raise ValueError('Changed source')
        self.last_read_ms = 0.0
        self._lock, self._full_reader = RLock(), None
        self._temporary = TemporaryDirectory(prefix='mentor-full-probe-')
        self._catalog_path = Path(self._temporary.name) / 'projection.parquet'
        self.cache_info = {}
        pending, count, writer = [], 0, None
        try:
            with pq.ParquetFile(output / 'full_tables.parquet') as source:
                for group in range(source.num_row_groups):
                    batch = source.read_row_group(group, columns=PROJECTION)
                    batch = batch.append_column('row_group', pa.array([group] * batch.num_rows, type=pa.int64()))
                    batch = batch.append_column('row_in_group', pa.array(range(batch.num_rows), type=pa.int64()))
                    if writer is None:
                        writer = pq.ParquetWriter(self._catalog_path, batch.schema, compression='zstd')
                    pending.append(batch)
                    count += batch.num_rows
                    if count >= 8192:
                        writer.write_table(pa.concat_tables(pending), row_group_size=8192)
                        pending, count = [], 0
                if pending:
                    writer.write_table(pa.concat_tables(pending), row_group_size=8192)
        except BaseException:
            if writer:
                writer.close()
            self.close()
            raise
        if writer:
            writer.close()
        info = self._catalog_path.stat()
        self._cache_identity = (info.st_size, info.st_mtime_ns)
        self.cache_info['bytes'] = info.st_size
        self._guard()


def signature(page):
    return {'total': page.total, 'groups': page.groups, 'items': [
        {**{k: row[k] for k in ('table_id', 'source', 'reference_context', 'row_count',
                              'column_count', 'issues', 'row_group', 'row_in_group')},
         'columns': [{k: c[k] for k in ('column_index', 'column_id', 'header')}
                     for c in row['columns']]} for row in page.items]}


def worker(mode):
    started = time.perf_counter()
    catalog = (TableCatalog if mode == 'catalog' else FullProjectionCatalog)(OUTPUT)
    opened = time.perf_counter()
    try:
        samples = []
        for text in ('', 'Wikipedia', 'zz_no_such_mentor_table_zz'):
            phase = time.perf_counter()
            page = catalog.search_tables(text, limit=25)
            payload = json.dumps(signature(page), sort_keys=True, ensure_ascii=False).encode()
            samples.append({'query': text, 'seconds': time.perf_counter() - phase,
                            'digest': hashlib.sha256(payload).hexdigest(), 'total': page.total})
        first = catalog.search_tables('', limit=1).items[0]['table_id']
        phase = time.perf_counter()
        table = catalog.get_table(first)
        lookup = time.perf_counter() - phase
        return {'mode': mode, 'open_seconds': opened - started, 'queries': samples,
                'first_page_ready_seconds': opened - started + samples[0]['seconds'],
                'lookup_seconds': lookup, 'lookup_id': first,
                'lookup_digest': hashlib.sha256(json.dumps(table, sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
                'cache': catalog.cache_info, 'resources': resource_snapshot()}
    finally:
        catalog.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', choices=['catalog', 'full'])
    parser.add_argument('--output', type=Path, default=ROOT / 'results/benchmarks/raw/catalog-source-probe.json')
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker)))
        return
    if args.output.exists():
        raise FileExistsError('Keep previous reports; choose another output')
    samples = []
    for mode in ('catalog', 'full', 'full', 'catalog'):
        result = subprocess.run([sys.executable, '-m', 'analysis.diagnostics.catalog_source_probe',
                                 '--worker', mode], cwd=ROOT, capture_output=True, text=True,
                                encoding='utf-8', timeout=60, check=True)
        samples.append(json.loads(result.stdout))
        print(json.dumps({k: samples[-1][k] for k in ('mode', 'open_seconds', 'first_page_ready_seconds')}), flush=True)
    expected = samples[0]
    equivalent = all(s['lookup_digest'] == expected['lookup_digest']
                     and [q['digest'] for q in s['queries']] == [q['digest'] for q in expected['queries']]
                     for s in samples)
    report = {'samples': samples, 'equivalent_measured_results': equivalent,
              'medians_first_page_seconds': {m: statistics.median(s['first_page_ready_seconds']
                  for s in samples if s['mode'] == m) for m in ('catalog', 'full')},
              'limitations': 'Two fresh processes per mode, ABBA order, OS cache uncontrolled. '
              'Server-side only; no browser timing. Full projection omits per-column distinct_count; '
              'startup is a lower bound for reconstructing the complete existing catalog contract.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as target:
        json.dump(report, target, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != 'samples'}))
    if not equivalent:
        raise ValueError('Measured catalog queries or lookup differ')


if __name__ == '__main__':
    main()
