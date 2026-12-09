"""M5 scientific contracts: eligibility, blinding, assignments, adjudication, timing."""
from collections import Counter
import csv
import json
from pathlib import Path
from unittest.mock import Mock

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml

from experiments.effectiveness import (USERS, diverse_order, export_tasks, finalize,
    make_assignments, precision_bounds, prepare, read_labels, reconcile_labels, source_pool)
from experiments.efficiency import aggregate, build_plan
from experiments.m5_common import save_json
from src.search.mergelist import SearchResult
from src.data.pipeline import sha256_file
from src.search.contracts import Metrics, SearchHit


def test_assignments_exact_loads_and_third_party():
    assignments = make_assignments([f'P{i}' for i in range(300)], 42)
    assert assignments == make_assignments([f'P{i}' for i in reversed(range(300))], 42)
    assert Counter(len(v) for v in assignments.values()) == {1: 200, 2: 100}
    assert Counter(u for us in assignments.values() for u in us) == dict(zip(USERS, [134, 133, 133]))
    assert all(len(us) == len(set(us)) for us in assignments.values())
    with pytest.raises(ValueError):
        make_assignments(['same']*300, 42)


def test_disagreement_goes_to_third_not_majority_or_automatic_rejection():
    assignments = {'p': USERS[:2], 'q': [USERS[0]]}
    labels = {'user': {'p': 'compatible', 'q': 'undetermined'},
              'annotator_2': {'p': 'incompatible'}, 'annotator_3': {}}
    final, conflicts = reconcile_labels(assignments, labels)
    assert final == {'q': 'undetermined'} and conflicts == {'p': 'annotator_3'}
    with pytest.raises(ValueError, match='third'):
        reconcile_labels(assignments, labels, {'p': ('user', 'compatible')})
    with pytest.raises(ValueError, match='exactly'):
        reconcile_labels(assignments, labels, {})
    final, _ = reconcile_labels(assignments, labels, {'p': ('annotator_3', 'undetermined')})
    assert final == {'p': 'undetermined', 'q': 'undetermined'}


def test_precision_bounds_keep_unknowns_in_fixed_denominator():
    pairs = {str(i): {'query_id': 'Q1'} for i in range(10)}
    labels = {str(i): 'compatible' if i < 3 else ('undetermined' if i < 5 else 'incompatible') for i in range(10)}
    result = precision_bounds(pairs, labels)
    assert result['macro_precision_lower'] == 0.3
    assert result['macro_precision_upper'] == 0.5
    with pytest.raises(ValueError):
        precision_bounds(pairs, {k: v for k, v in labels.items() if k != '0'})


@pytest.mark.parametrize('content', [
    'pair_id,label,notes\np,compatible,\np,compatible,\n',
    'pair_id,label,notes\np,,\n', 'pair_id,label,notes\np,yes,\n',
    'pair_id,label,notes\nwrong,compatible,\n', 'pair_id,label,notes\n'])
def test_incomplete_or_changed_annotation_assignments_fail(tmp_path, content):
    path = tmp_path/'response.csv'
    path.write_text(content, encoding='utf-8')
    with pytest.raises(ValueError):
        read_labels(path, {'p'})


def test_diverse_selection_is_stable_and_one_source_per_table():
    rows = [{'column_id': str(i), 'table_id': str(i//2), 'values': ['a']*(i+1)} for i in range(24)]
    selected = source_pool(rows, 10, 42)
    assert len(selected) == len({r['table_id'] for r in selected}) == 10
    assert selected == source_pool(list(reversed(rows)), 10, 42)
    assert diverse_order(rows, 42, lambda r: len(r['values'])//10) == diverse_order(
        list(reversed(rows)), 42, lambda r: len(r['values'])//10)


def test_frozen_plan_records_exclusions_exact_cardinality_and_budget():
    queries = [{'query_id': f'Q{i:02}', 'values': [str(n) for n in range(25)],
                'excluded_ids': [f'source:{i}:0', f'source:{i}:1'], 'W_full': i+1} for i in range(30)]
    plan = build_plan(queries)
    assert plan == build_plan(queries)
    assert Counter(t['experiment'] for t in plan['tasks']) == {'E02': 9, 'E03': 15, 'E04': 6, 'E05': 12}
    assert plan['search_runs'] == 252 and plan['bf_runs'] == 54
    assert all(len(t['values']) == 3 for t in plan['tasks'] if t['experiment'] == 'E04')
    for t in plan['tasks']:
        assert t['excluded_ids'] == next(q['excluded_ids'] for q in queries if q['query_id'] == t['query_id'])


def trial(phase='measured', status='ok', time=10):
    result = {'task_id': 'T1', 'experiment': 'E02', 'scope': '10k', 'query_id': 'Q1', 'k': 10,
            'phase': phase, 'status': status, 'brute_force_time_ms': time*2,
            'metrics': {k: time for k in ('total_time_ms', 'retrieval_time_ms', 'counting_time_ms',
                'ranking_time_ms', 'metadata_time_ms', 'postings_read', 'candidate_count', 'http_requests', 'query_cardinality')}}
    result['metrics'].update(postings_read=100, candidate_count=50, query_cardinality=3)
    return result


def test_aggregation_excludes_warmup_preserves_failures_and_guards_p95():
    summary = aggregate([trial(phase='warmup', time=1000), trial(time=10), trial(time=20), trial(status='error')])[0]
    assert summary['total_time_ms_median'] == 15
    assert summary['failures'] == 1 and summary['successes'] == 2
    assert summary['total_p95_ms'] is None
    assert summary['speedup_ratio_of_medians'] == 2
    assert aggregate([trial(time=n) for n in range(1, 21)])[0]['total_p95_ms'] == pytest.approx(19.05)
    changed = trial()
    changed['metrics']['postings_read'] += 1
    with pytest.raises(ValueError, match='changed'):
        aggregate([trial(), changed])


def write_labels(path, ids, value):
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['pair_id', 'label', 'notes'])
        writer.writerows((p, value(p), '') for p in ids)


def test_full_annotation_workflow_without_live_service(tmp_path, monkeypatch):
    config = yaml.safe_load(Path('config/m5.yaml').read_text())
    rows = [{'column_id': f's:{i}', 'table_id': f't:{i}', 'header': '<script>bad</script>',
             'source': None, 'values': ['common', str(i)], 'distinct_count': 2} for i in range(30)]
    sample = tmp_path/'sample.parquet'
    pq.write_table(pa.Table.from_pylist(rows), sample)
    saved = tmp_path/'sample.json'
    save_json(saved, {'compatibility': {'provenance': {'columns_sha256': sha256_file(sample)}}})
    config.update(source_sample=str(sample), source_sample_manifest=str(saved))
    monkeypatch.setattr('experiments.effectiveness.checked_index', lambda *a: {
        'compatibility': {'index': 'fake'}, 'index_uuid': 'fake-uuid'})
    monkeypatch.setattr('experiments.effectiveness.provenance', lambda *a: {'synthetic': True})
    def fake_search(backend, values, k, excluded_ids):
        assert excluded_ids == [f's:{values[1]}']  # Source table excluded, not value-based exclusion.
        return SearchResult([SearchHit(f'd:{i}', f'dt:{i}', 'City', None, 1, 0.5) for i in range(10)],
                            Metrics(candidate_count=20, postings_read=25))
    monkeypatch.setattr('experiments.effectiveness.search', fake_search)
    client = Mock()
    client.count.return_value = {'count': 20}
    def fake_mget(index, ids):
        if ids[0].startswith('s:'):
            return {'docs': [{'_id': oid, 'found': True, '_source': next(r for r in rows if r['column_id']==oid)} for oid in ids]}
        return {'docs': [{'_id': f'd:{i}', 'found': True,
            '_source': {'column_id': f'd:{i}', 'table_id': f'dt:{i}', 'header': 'City', 'source': None,
                        'values': ['common']}} for i in range(10)]}
    client.mget.side_effect = fake_mget
    root = tmp_path/'package'
    result = prepare(client, config, root, Path('config/m5.yaml'))
    assert result['pairs'] == 300 and result['status'] == 'awaiting_human_annotations'
    assert all(c.kwargs['query']['bool']['must_not'] for c in client.count.call_args_list)
    document = (root/'user.html').read_text(encoding='utf-8')
    assert '<script>' not in document and '&lt;script&gt;' in document
    assert 'overlap' not in document and 'rank' not in document
    assignments = json.loads((root/'assignments.json').read_text())
    conflict = next(p for p, us in assignments.items() if len(us) == 2)
    answers = tmp_path/'answers'
    answers.mkdir()
    for user in USERS:
        ids = [p for p, us in assignments.items() if user in us]
        write_labels(answers/f'{user}.csv', ids, lambda p: 'incompatible' if p == conflict and user == assignments[p][1] else 'compatible')
    review = tmp_path/'review'
    report = finalize(root, answers, review, None)
    assert report['status'] == 'awaiting_adjudication' and report['disagreements'] == 1
    third = (set(USERS)-set(assignments[conflict])).pop()
    for user in USERS:
        write_labels(review/f'{user}.csv', [conflict] if user == third else [], lambda p: 'undetermined')
    report = finalize(root, answers, tmp_path/'final', review)
    assert report['status'] == 'complete' and report['initial_agreement'] == 0.99
    assert report['macro_precision_lower'] == pytest.approx(299/300)
    assert report['macro_precision_upper'] == 1
    with pytest.raises(FileExistsError):
        prepare(client, config, root, Path('config/m5.yaml'))


def test_scoped_bf_cache_copies_exact_values_including_empties(tmp_path, monkeypatch):
    import hashlib
    from experiments.efficiency import prepare_baselines
    from src.data.pipeline import COLUMN_SCHEMA
    import experiments.efficiency as module
    full = tmp_path/'full'
    full.mkdir()
    rows = [{'column_id': f'c{i}', 'table_id': f't{i//2}', 'values': [' Roma ', str(i)] if i != 1 else [],
             'distinct_count': 2 if i != 1 else 0} for i in range(6)]
    pq.write_table(pa.Table.from_pylist(rows, schema=COLUMN_SCHEMA), full/'columns.parquet')
    source_hash = sha256_file(full/'columns.parquet')
    original_load = module.load_json
    save_json(full/'manifest.json', {'artifact_sha256': {'columns.parquet': source_hash}})
    selected = {'10k': {'t0'}, '100k': {'t0', 't2'}}
    monkeypatch.setattr(module, 'select_table_ids', lambda p, n, seed: selected['10k' if n==10000 else '100k'])
    def manifests(path):
        if str(path).startswith('results/benchmarks/mentor-m3-'):
            scope = '100k' if '100k' in str(path) else '10k'
            ids = selected[scope]
            return {'compatibility': {'provenance': {'selected_ids_sha256': hashlib.sha256('\n'.join(sorted(ids)).encode()).hexdigest()}},
                    'actual': {'documents': sum(bool(r['values']) for r in rows if r['table_id'] in ids)}}
        return original_load(path)
    monkeypatch.setattr(module, 'load_json', manifests)
    monkeypatch.setattr(module, 'provenance', lambda: {'synthetic': True})
    result = prepare_baselines(tmp_path/'cache', ['10k', '100k'], full)
    assert result['scope_totals']['10k'] == {'columns': 2, 'nonempty_columns': 1}
    assert pq.read_table(tmp_path/'cache/100k.parquet').to_pylist() == [
        r for r in pa.Table.from_pylist(rows, schema=COLUMN_SCHEMA).to_pylist() if r['table_id'] in selected['100k']]


@pytest.mark.parametrize('fail', [False, True])
def test_pilot_uses_scoped_bf_and_preserves_failed_trial(tmp_path, monkeypatch, memory_backend, fail):
    import experiments.efficiency as module
    from src.search.mergelist import search as actual_search
    rows = [{'column_id': 'a', 'table_id': 't', 'values': ['x'], 'source': None, 'header': None}]
    baseline = tmp_path/'cache'
    baseline.mkdir()
    save_json(baseline/'manifest.json', {'source_sha256': 'hash', 'files': {'10k': 'hash'},
                                        'scope_totals': {'10k': {'nonempty_columns': 1}}})
    monkeypatch.setattr(module, 'sha256_file', lambda p: 'hash')
    monkeypatch.setattr(module, 'provenance', lambda: {'synthetic': True})
    monkeypatch.setattr(module, 'checked_index', lambda *a: {'index_uuid': 'uuid', 'actual': {'documents': 1},
        'compatibility': {'index': 'fake', 'provenance': {'columns_sha256': 'hash'}}})
    paths_read = []
    def columns(path):
        paths_read.append(path)
        return iter(rows)
    monkeypatch.setattr(module, 'iter_columns', columns)
    monkeypatch.setattr(module, 'ElasticBackend', lambda *a: memory_backend(rows))
    def wrapped_search(*a, **kw):
        if fail:
            raise TimeoutError('synthetic timeout')
        return actual_search(*a, **kw)
    monkeypatch.setattr(module, 'search', wrapped_search)
    plan = {'tasks': [{'task_id': 'T1', 'experiment': 'E02', 'scope': '10k', 'query_id': 'Q1',
                      'values': ['x'], 'excluded_ids': [], 'k': 1, 'compare_bf': True}],
            'seed': 42, 'cache': 'uncontrolled', 'bf_mode': 'stream'}
    output = tmp_path/'pilot'
    if fail:
        with pytest.raises(RuntimeError, match='failed raw row'):
            module.run(Mock(), plan, output, baseline, pilot=True)
        assert not (output/'manifest.json').exists()
    else:
        assert module.run(Mock(), plan, output, baseline, pilot=True)['status'] == 'pilot_complete'
        assert paths_read == [baseline/'10k.parquet']
    record = json.loads((output/'measurements.jsonl').read_text())
    assert record['status'] == ('error' if fail else 'ok')


def test_cli_cost_gates_do_not_touch_inputs(tmp_path):
    import subprocess
    import sys
    commands = [['experiments.effectiveness', 'prepare'],
                ['experiments.efficiency', 'prepare-baselines', '--output', str(tmp_path/'no')],
                ['experiments.efficiency', 'run', '--plan', 'absent', '--output', str(tmp_path/'no'), '--baselines', 'absent']]
    for command in commands:
        result = subprocess.run([sys.executable, '-m', *command], capture_output=True, text=True)
        assert result.returncode == 2 and 'authorization' in result.stderr
        assert not (tmp_path/'no').exists()


def test_plot_exports_from_measured_cells_only(tmp_path):
    from experiments.plot_m5 import figures
    raw = [trial(), trial(time=20)]
    path = tmp_path/'aggregate.json'
    save_json(path, {'cells': aggregate(raw), 'raw_sha256': 'synthetic-only'})
    report = figures(path, tmp_path/'figures')
    assert report['figures'] == ['E02_corpus']
    assert (tmp_path/'figures/E02_corpus.svg').exists()
    assert (tmp_path/'figures/E02_corpus.png').exists()
