"""M5 scientific contracts: eligibility, blinding, assignments, adjudication, timing."""
from collections import Counter
import csv
import json
from pathlib import Path

import pytest

from experiments.effectiveness import (USERS, diverse_order, export_tasks, finalize,
    make_assignments, precision_bounds, read_labels, reconcile_labels, source_pool)
from experiments.efficiency import aggregate, build_plan
from experiments.m5_common import save_json
from src.data.artifacts import sha256_file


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










def test_plot_exports_from_measured_cells_only(tmp_path):
    from experiments.plot_m5 import figures
    raw = [trial(), trial(time=20)]
    path = tmp_path/'aggregate.json'
    save_json(path, {'cells': aggregate(raw), 'raw_sha256': 'synthetic-only'})
    report = figures(path, tmp_path/'figures')
    assert report['figures'] == ['E02_corpus']
    assert (tmp_path/'figures/E02_corpus.svg').exists()
    assert (tmp_path/'figures/E02_corpus.png').exists()


def test_frozen_annotation_workflow_without_preparation_or_parquet(tmp_path):
    root = tmp_path / 'package'
    root.mkdir()
    row = {'column_id': 'source', 'header': '<script>bad</script>', 'source': None, 'values': ['common']}
    pairs = {f'P{i:03}': {'query_id': f'Q{i//10:02}', 'source': row,
                          'candidate': {**row, 'column_id': f'destination-{i}'}} for i in range(300)}
    assignments = make_assignments(list(pairs), 42)
    save_json(root/'pairs.json', pairs)
    save_json(root/'queries.json', [{'query_id': f'Q{i:02}'} for i in range(30)])
    save_json(root/'assignments.json', assignments)
    save_json(root/'manifest.json', {'files': {name: sha256_file(root/name)
        for name in ('pairs.json', 'queries.json', 'assignments.json')}})
    for user in USERS:
        export_tasks(root, user, [p for p, us in assignments.items() if user in us], pairs)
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
        finalize(root, answers, tmp_path/'final', review)
