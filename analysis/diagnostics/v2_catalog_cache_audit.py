"""Streaming equality audit of the temporary catalog cache, without raw reads."""
from __future__ import annotations

import argparse
from itertools import zip_longest
import json
from pathlib import Path
import time

import pyarrow.parquet as pq
import yaml

from src.tables.table_catalog import TableCatalog


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError('Keep previous audits')
    root = Path(__file__).resolve().parents[2]
    config = yaml.safe_load((root / 'config/v2.yaml').read_text(encoding='utf-8'))
    started = time.perf_counter()
    catalog = TableCatalog(root / config['output_root'] / 'full')
    try:
        with pq.ParquetFile(catalog.output / 'catalog.parquet') as original, pq.ParquetFile(catalog._catalog_path) as cached:
            if not original.schema_arrow.equals(cached.schema_arrow):
                raise ValueError('Different schemas')
            count, batches = 0, 0
            for left, right in zip_longest(original.iter_batches(batch_size=8192), cached.iter_batches(batch_size=8192)):
                if left is None or right is None or not left.equals(right):
                    raise ValueError('Cache differs from original metadata')
                count += left.num_rows
                batches += 1
        catalog._guard()
        report = {'status': 'ok', 'rows_compared': count, 'batches_compared': batches,
                  'discrepancies': 0, 'scope': 'full', 'cache': catalog.cache_info,
                  'source_sha256': catalog.manifest['artifact_sha256']['catalog.parquet'],
                  'elapsed_seconds': time.perf_counter() - started,
                  'note': 'Every catalog field/row compared by Arrow equality; raw/M2/full tables not rebuilt.'}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(report, stream, indent=2)
        print(json.dumps(report, indent=2))
    finally:
        catalog.close()


if __name__ == '__main__':
    main()
