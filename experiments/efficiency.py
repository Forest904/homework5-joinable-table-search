"""M5 explicit benchmark plans, exact-scope streaming BF and raw measurements."""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import random
import statistics
import time

from elasticsearch import Elasticsearch
import pyarrow as pa
import pyarrow.parquet as pq

from experiments.m5_common import checked_index, load_json, provenance, save_json
from src.search.brute_force import search as brute_force
from src.index.m3_data import iter_columns, select_table_ids
from src.search.mergelist import search
from src.data.pipeline import COLUMN_SCHEMA, sha256_file
from src.index.postings import ElasticBackend
from src.search.contracts import Metrics


def build_plan(queries: list[dict], repetitions: int = 5, warmups: int = 1, seed: int = 42) -> dict:
    """Freeze E02-E05 cells before timing. E01 uses existing build manifests."""
    if len(queries) != 30 or repetitions < 1 or warmups < 0:
        raise ValueError('Expected 30 frozen queries and valid repetition counts')
    ordered = sorted(queries, key=lambda q: (q['W_full'], q['query_id']))
    anchors = [ordered[0], ordered[len(ordered)//2], ordered[-1]]
    tasks = []
    def add(experiment, query, scope, values, k, bf=False):
        tasks.append({'task_id': f'T{len(tasks)+1:03}', 'experiment': experiment,
                      'query_id': query['query_id'], 'values': values, 'excluded_ids': query['excluded_ids'],
                      'scope': scope, 'k': k, 'compare_bf': bf})
    for query in anchors:
        for scope in ('10k', '100k', 'full'):
            add('E02', query, scope, query['values'], 10, True)
    for query in sorted(queries, key=lambda q: (-len(q['values']), q['query_id']))[:3]:
        values = sorted(query['values'], key=lambda v: hashlib.sha256(f'{seed}:{v}'.encode()).digest())
        for size in (1, 3, 5, 10, 20):
            if size <= len(values):
                add('E03', query, 'full', values[:size], 10)
    comparable = [q for q in ordered if len(q['values']) >= 3]
    chosen = comparable[:3] + comparable[-3:]
    seen = set()
    for query in chosen:
        if query['query_id'] not in seen:
            seen.add(query['query_id'])
            values = sorted(query['values'], key=lambda v: hashlib.sha256(f'{seed}:{v}'.encode()).digest())[:3]
            add('E04', query, 'full', values, 10)
    for query in anchors:
        for k in (1, 5, 10, 50):
            add('E05', query, 'full', query['values'], k)
    return {'seed': seed, 'repetitions': repetitions, 'warmups': warmups, 'tasks': tasks,
            'search_runs': len(tasks)*(repetitions+warmups),
            'bf_runs': sum(t['compare_bf'] for t in tasks)*(repetitions+warmups),
            'cache': 'uncontrolled OS/ES caches; explicit warmups, no cold-cache claim',
            'bf_mode': 'stream exact-scope Parquet; IO and decoding included; preparation separate',
            'E04_note': 'All queries have cardinality 3; actual measured W is the x variable. Source W is only a selection proxy.',
            'p95_rule': 'Report per-cell p95 only with at least 20 measured repetitions'}


def prepare_baselines(output: Path, scopes: list[str], full_run: Path) -> dict:
    """One streaming pass copies exact 10k/100k subsets; never reprocess raw/M2."""
    if output.exists() or not scopes or any(s not in ('10k', '100k') for s in scopes) or len(set(scopes)) != len(scopes):
        raise ValueError('Fresh directory and distinct 10k/100k scopes required')
    source_manifest = load_json(full_run/'manifest.json')
    source_hash = source_manifest['artifact_sha256']['columns.parquet']
    # Verify a full read once here, not during every query.
    if sha256_file(full_run/'columns.parquet') != source_hash:
        raise ValueError('M2 full Parquet hash differs')
    chosen = {s: select_table_ids(full_run/'tables.parquet', int(s[:-1])*1000, 42) for s in scopes}
    output.mkdir(parents=True)
    started = time.perf_counter()
    writers = {s: pq.ParquetWriter(output/f'{s}.parquet', COLUMN_SCHEMA, compression='zstd') for s in scopes}
    totals = {s: {'columns': 0, 'nonempty_columns': 0} for s in scopes}
    try:
        for batch in pq.ParquetFile(full_run/'columns.parquet').iter_batches(batch_size=256):
            rows = batch.to_pylist()
            for scope in scopes:
                selected = [r for r in rows if r['table_id'] in chosen[scope]]
                if selected:
                    writers[scope].write_table(pa.Table.from_pylist(selected, schema=COLUMN_SCHEMA))
                    totals[scope]['columns'] += len(selected)
                    totals[scope]['nonempty_columns'] += sum(bool(r['values']) for r in selected)
    finally:
        for writer in writers.values():
            writer.close()
    for scope in scopes:
        m3 = load_json(f'results/benchmarks/mentor-m3-{scope}-v1-index.json')
        selection_hash = hashlib.sha256('\n'.join(sorted(chosen[scope])).encode()).hexdigest()
        if (selection_hash != m3['compatibility']['provenance']['selected_ids_sha256'] or
                totals[scope]['nonempty_columns'] != m3['actual']['documents']):
            raise ValueError('Scoped BF cache does not match the existing index')
    report = {'source_sha256': source_hash, 'seed': 42, 'scope_totals': totals,
              'elapsed_seconds': time.perf_counter()-started,
              'files': {s: sha256_file(output/f'{s}.parquet') for s in scopes}, 'provenance': provenance()}
    save_json(output/'manifest.json', report)
    return report


def run(client, plan: dict, output: Path, baseline_dir: Path, *, pilot: bool = False) -> dict:
    """Raw rows include warmups/errors; API timeout, no invented hard BF timeout."""
    if output.exists():
        raise FileExistsError('Use a new run directory')
    tasks = plan['tasks']
    if pilot:
        tasks = [t for t in tasks if t['experiment'] == 'E02' and t['scope'] == '10k'][:1]
        if not tasks:
            raise ValueError('No 10k E02 cell for pilot')
    used_scopes = sorted({t['scope'] for t in tasks})
    manifests = {s: checked_index(client, f'results/benchmarks/mentor-m3-{s}-v1-index.json') for s in used_scopes}
    paths = {}
    input_hashes = {}
    for scope in used_scopes:
        if any(t['scope'] == scope and t['compare_bf'] for t in tasks):
            path = Path('data/processed/m2/v1/full/columns.parquet') if scope == 'full' else baseline_dir/f'{scope}.parquet'
            if scope == 'full':
                expected_hash = manifests[scope]['compatibility']['provenance']['columns_sha256']
            else:
                cache = load_json(baseline_dir/'manifest.json')
                if (cache['source_sha256'] != manifests[scope]['compatibility']['provenance']['columns_sha256'] or
                        cache['scope_totals'][scope]['nonempty_columns'] != manifests[scope]['actual']['documents']):
                    raise ValueError('Scoped BF provenance differs from index')
                expected_hash = cache['files'][scope]
            if sha256_file(path) != expected_hash:
                raise ValueError('BF input hash changed')
            paths[scope] = path
            input_hashes[str(path)] = expected_hash
    output.mkdir(parents=True)
    save_json(output/'plan.json', plan)
    save_json(output/'started.json', {**provenance(), 'bf_input_sha256': input_hashes})
    warmups, repeats = (0, 1) if pilot else (plan['warmups'], plan['repetitions'])
    rng = random.Random(plan['seed'])
    with (output/'measurements.jsonl').open('x', encoding='utf-8') as raw:
        for phase, count in [('warmup', warmups), ('measured', repeats)]:
            for repetition in range(count):
                order = tasks.copy()
                rng.shuffle(order)
                for task in order:
                    row = {**task, 'phase': phase, 'repetition': repetition, 'status': 'error'}
                    metrics = Metrics()
                    try:
                        methods = ['mergelist', 'brute_force'] if task['compare_bf'] else ['mergelist']
                        rng.shuffle(methods)
                        row['method_order'] = methods
                        answers = {}
                        for method in methods:
                            if method == 'mergelist':
                                answer = search(ElasticBackend(client, manifests[task['scope']]['compatibility']['index']),
                                                task['values'], task['k'], excluded_ids=task['excluded_ids'], metrics=metrics)
                                answers[method] = answer.hits
                            else:
                                started = time.perf_counter()
                                answers[method] = brute_force(iter_columns(paths[task['scope']]), task['values'],
                                                             task['k'], excluded_ids=task['excluded_ids'])
                                row['brute_force_time_ms'] = (time.perf_counter()-started)*1000
                        if task['compare_bf'] and answers['mergelist'] != answers['brute_force']:
                            raise AssertionError('Benchmark BF/MergeList discrepancy')
                        row['status'] = 'ok'
                        row['hits'] = [asdict(h) for h in answers['mergelist']]
                    except Exception as exc:
                        row['error'] = type(exc).__name__+': '+str(exc)
                    finally:
                        row['metrics'] = metrics.to_dict()
                        raw.write(json.dumps(row, ensure_ascii=True)+'\n')
                        raw.flush()
                    if row['status'] != 'ok':
                        raise RuntimeError('Run stopped; failed raw row preserved, no successful manifest')
    report = {'status': 'pilot_complete' if pilot else 'complete', 'warmups': warmups, 'repetitions': repeats,
              'cells': len(tasks), 'index_uuids': {s: m['index_uuid'] for s, m in manifests.items()},
              'cache_condition': plan['cache'], 'bf_mode': plan['bf_mode'],
              'raw_sha256': sha256_file(output/'measurements.jsonl')}
    save_json(output/'manifest.json', report)
    return report


def aggregate(rows: list[dict]) -> list[dict]:
    """No silent error/warmup mixing, no unstable p95 from five repetitions."""
    groups = defaultdict(list)
    for row in rows:
        if row['phase'] == 'measured':
            groups[row['task_id']].append(row)
    output = []
    for tid, trials in sorted(groups.items()):
        ok = [r for r in trials if r['status'] == 'ok']
        item = {k: trials[0][k] for k in ('experiment', 'scope', 'query_id', 'k')}
        item.update(task_id=tid, successes=len(ok), failures=len(trials)-len(ok))
        if ok:
            for field in ('postings_read', 'candidate_count', 'query_cardinality'):
                if len({r['metrics'][field] for r in ok}) != 1:
                    raise ValueError(f'Immutable benchmark cell changed its {field}')
            for field in ('total_time_ms', 'retrieval_time_ms', 'counting_time_ms', 'ranking_time_ms',
                          'metadata_time_ms', 'postings_read', 'candidate_count', 'http_requests', 'query_cardinality'):
                values = [r['metrics'][field] for r in ok]
                item[field+'_median'] = statistics.median(values)
            times = [r['metrics']['total_time_ms'] for r in ok]
            item.update(total_min_ms=min(times), total_max_ms=max(times),
                        total_p95_ms=statistics.quantiles(times, n=100, method='inclusive')[94] if len(times)>=20 else None)
            if all('brute_force_time_ms' in r for r in ok):
                item['brute_force_median_ms'] = statistics.median(r['brute_force_time_ms'] for r in ok)
                item['speedup_ratio_of_medians'] = item['brute_force_median_ms']/item['total_time_ms_median']
        output.append(item)
    return output


def index_inventory(client, output: Path) -> dict:
    rows = []
    for scope in ('10k', '100k', 'full'):
        m = checked_index(client, f'results/benchmarks/mentor-m3-{scope}-v1-index.json')
        idx = m['compatibility']['index']
        store = client.indices.stats(index=idx, metric='store')['_all']
        rows.append({'scope': scope, 'documents': m['actual']['documents'], 'index_uuid': m['index_uuid'],
                     'primary_store_bytes_now': store['primaries']['store']['size_in_bytes'],
                     'total_store_bytes_now': store['total']['store']['size_in_bytes'],
                     'historical_build_reconcile_seconds': m['elapsed_seconds'], 'build_repetitions': 1})
    report = {'E01': rows, 'provenance': provenance(),
              'limitations': ['Historical M3 single builds; current store size after natural merges, not repeated E01 builds.',
                              'No force merge or index recreation; M2 preprocessing times remain separate.']}
    save_json(output, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    p = sub.add_parser('plan')
    p.add_argument('--queries', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--repetitions', type=int, default=5)
    p.add_argument('--warmups', type=int, default=1)
    p = sub.add_parser('prepare-baselines')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--scopes', nargs='+', choices=['10k', '100k'], default=['10k', '100k'])
    p.add_argument('--authorize-costly', action='store_true')
    p = sub.add_parser('run')
    p.add_argument('--plan', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--baselines', type=Path, required=True)
    p.add_argument('--pilot', action='store_true')
    p.add_argument('--authorize-costly', action='store_true')
    p.add_argument('--url', default='http://localhost:9200')
    p = sub.add_parser('aggregate')
    p.add_argument('--raw', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p = sub.add_parser('inventory')
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--url', default='http://localhost:9200')
    args = parser.parse_args()
    if args.action == 'plan':
        save_json(args.output, build_plan(load_json(args.queries), args.repetitions, args.warmups))
    elif args.action == 'prepare-baselines':
        if not args.authorize_costly:
            parser.error('One full Parquet pass plus scoped copies require authorization')
        prepare_baselines(args.output, args.scopes, Path('data/processed/m2/v1/full'))
    elif args.action == 'aggregate':
        rows = [json.loads(line) for line in args.raw.read_text(encoding='utf-8').splitlines()]
        save_json(args.output, {'cells': aggregate(rows), 'raw_sha256': sha256_file(args.raw)})
    else:
        if args.action == 'run' and not args.authorize_costly:
            parser.error('Benchmark run requires authorization, including pilot BF input reads')
        with Elasticsearch(args.url, max_retries=0, retry_on_timeout=False, request_timeout=60) as client:
            if args.action == 'inventory':
                index_inventory(client, args.output)
            else:
                run(client, load_json(args.plan), args.output, args.baselines, pilot=args.pilot)


if __name__ == '__main__':
    main()
