"""Pure historical M5 plan/aggregation contracts; no Parquet caches or runner."""
from collections import defaultdict
import hashlib
import statistics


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


if __name__ == '__main__':
    raise SystemExit('Runner M5 legacy ritirato: nessuna cache Parquet viene creata o eseguita. '
                     'Questo modulo conserva soltanto contratti e aggregazione storici.')
