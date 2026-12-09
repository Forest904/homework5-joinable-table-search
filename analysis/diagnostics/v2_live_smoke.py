"""Explicit read-only full search check; bounded winner reads, no full Brute Force."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess

import yaml

from src.query.query_builder import QueryColumn, build_query
from src.tables.table_catalog import TableCatalog
from src.query.service import execute


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorize-costly', action='store_true')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not args.authorize_costly:
        parser.error('Explicit approval required: --authorize-costly')
    root = Path(__file__).resolve().parents[2]
    if args.output.exists():
        raise FileExistsError('Report già presente; non ripetere una verifica conclusa.')
    config = yaml.safe_load((root / 'config/v2.yaml').read_text(encoding='utf-8'))
    settings = yaml.safe_load((root / 'config/settings.yaml').read_text(encoding='utf-8'))
    catalog = TableCatalog(root / config['output_root'] / 'full')
    queries = (QueryColumn('manual:0', ('Turnout', 'Majority', '__v2_absent_7cab75eee7a298e18fd__')),)
    reports = []
    for mode in ('Standard', 'Informative'):
        print(f'{mode}: ricerca full e verifica celle delle candidate top-10', flush=True)
        result = execute(catalog, queries, 'full', config, settings, root=root, mode=mode)
        if not result.tables:
            raise ValueError('Il controllo positivo non ha prodotto candidate.')
        for hit in result.tables:
            table = catalog.get_table(hit.table_id)
            if table is None:
                raise ValueError('Tabella risultante assente dal Parquet.')
            selected = build_query(table, {c['column_index']: None for c in table['columns']})
            values = {q.column_id: set(q.values) for q in selected.columns}
            for match in hit.matches:
                overlap = len(values[match.column_id].intersection(queries[match.query_index].values))
                if overlap != match.overlap:
                    raise ValueError('Overlap della candidata diverso dalle celle persistite.')
        reports.append({'mode': mode, 'tables': [asdict(t) for t in result.tables],
                        'metrics': asdict(result.metrics)})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = {'status': 'ok', 'scope': 'full', 'created_at_utc': datetime.now(timezone.utc).isoformat(),
              'git_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
              'discrepancies': 0, 'runs': reports,
              'note': 'Two read-only full searches; exact posting/df checks and winner cell overlaps. '
                      'Not a global Brute Force comparison or a performance campaign.'}
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(f'OK: {args.output}', flush=True)


if __name__ == '__main__':
    main()
