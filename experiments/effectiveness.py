"""M5 full-index selection and blinded human evaluation; never modify M2/M3."""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
import csv
from dataclasses import asdict
import hashlib
import html
import json
from pathlib import Path
import random


from experiments.m5_common import load_json, save_json
from src.data.artifacts import sha256_file

USERS = ['user', 'annotator_2', 'annotator_3']
LABELS = {'compatible', 'incompatible', 'undetermined'}


def cardinality_band(n):
    return '1-5' if n <= 5 else ('6-20' if n <= 20 else '21+')


def candidate_band(n):
    return '20-99' if n < 100 else ('100-999' if n < 1000 else '1000+')


def diverse_order(rows: list[dict], seed: int, key) -> list[dict]:
    """Round-robin nonempty strata, hash order within each stratum."""
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    queues = [deque(sorted(groups[g], key=lambda r: hashlib.sha256(
        f'{seed}:{r["column_id"]}'.encode()).digest())) for g in sorted(groups)]
    output = []
    while any(queues):
        for queue in queues:
            if queue:
                output.append(queue.popleft())
    return output


def source_pool(rows: list[dict], limit: int, seed: int) -> list[dict]:
    ordered = diverse_order([r for r in rows if r['values']], seed,
                            lambda r: cardinality_band(len(r['values'])))
    seen, output = set(), []
    for row in ordered:
        if row['table_id'] not in seen:
            output.append(row)
            seen.add(row['table_id'])
            if len(output) == limit:
                break
    return output


def make_assignments(pair_ids: list[str], seed: int) -> dict[str, list[str]]:
    """300 pairs: AB=33, AC=34, BC=33; single A=67, B=67, C=66."""
    if len(pair_ids) != 300 or len(set(pair_ids)) != 300:
        raise ValueError('Approved design requires 300 unique pairs')
    shuffled = sorted(pair_ids)
    random.Random(seed).shuffle(shuffled)
    result, start = {}, 0
    groups = [(USERS[:2], 33), ([USERS[0], USERS[2]], 34), (USERS[1:], 33),
              ([USERS[0]], 67), ([USERS[1]], 67), ([USERS[2]], 66)]
    for users, size in groups:
        for pid in shuffled[start:start+size]:
            result[pid] = users.copy()
        start += size
    return result


def export_tasks(root: Path, user: str, ids: list[str], pairs: dict) -> None:
    """CSV labels plus offline escaped full-value contexts; rank/score hidden."""
    with (root/f'{user}.csv').open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['pair_id', 'label', 'notes'])
        writer.writerows((pid, '', '') for pid in ids)
    sections = []
    for pid in ids:
        body = [f'<section><h2>{pid}</h2>']
        for title, row in [('A', pairs[pid]['source']), ('B', pairs[pid]['candidate'])]:
            metadata = f"{row['column_id']} | Header: {row.get('header')} | Fonte: {row.get('source')}"
            body.append(f'<h3>Colonna {title}</h3><p>{html.escape(metadata)}</p><details>'
                        f'<summary>Tutti i {len(row["values"])} valori distinti</summary>'
                        '<pre>'+html.escape('\n'.join(row['values']))+'</pre></details>')
        sections.append(''.join(body)+'</section>')
    document = ('<!doctype html><html lang="it"><meta charset="utf-8"><title>Annotazioni M5</title>'
                '<style>body{font-family:system-ui;max-width:1000px;margin:2em auto}section{border-top:1px solid #888;'
                'padding:1em 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>'
                '<h1>Compatibilita delle colonne</h1><p>Compila il CSV: compatible, incompatible, undetermined. '
                'Valuta stesso tipo di entita/attributo e plausibilita del collegamento; non richiedere uguaglianza '
                'di tutti i valori o arricchimento. In caso di contesto insufficiente usa undetermined e note. '
                'I valori sono distinti; ordine originale e duplicati non sono mostrati.</p>'+''.join(sections)+'</html>')
    with (root/f'{user}.html').open('x', encoding='utf-8') as stream:
        stream.write(document)




def read_labels(path: Path, expected: set[str]) -> dict[str, str]:
    labels = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            pid, label = row['pair_id'], row['label'].strip()
            if pid in labels or pid not in expected or label not in LABELS:
                raise ValueError(f'Invalid/duplicate/unassigned/incomplete annotation: {pid}')
            labels[pid] = label
    if labels.keys() != expected:
        raise ValueError('Missing assigned pairs; do not silently drop annotations')
    return labels


def reconcile_labels(assignments: dict, labels: dict, adjudications: dict | None = None):
    """Disagreements, including undetermined, go to the unused third annotator."""
    final, conflicts = {}, {}
    for pid, users in assignments.items():
        votes = [labels[u][pid] for u in users]
        if len(set(votes)) == 1:
            final[pid] = votes[0]
        else:
            conflicts[pid] = (set(USERS)-set(users)).pop()
    if adjudications is not None:
        if set(adjudications) != set(conflicts):
            raise ValueError('Adjudication set must exactly match disagreements')
        for pid, (user, label) in adjudications.items():
            if user != conflicts[pid] or label not in LABELS:
                raise ValueError('Adjudication must be completed by the third annotator')
            final[pid] = label
    return final, conflicts


def precision_bounds(pairs: dict, final: dict, k: int = 10) -> dict:
    if set(final) != set(pairs) or any(v not in LABELS for v in final.values()):
        raise ValueError('Final judgments incomplete')
    groups = defaultdict(list)
    for pid, pair in pairs.items():
        groups[pair['query_id']].append(final[pid])
    per_query = {}
    for qid, labels in groups.items():
        if len(labels) != k:
            raise ValueError('Unexpected number of pairs per query')
        c, u = labels.count('compatible'), labels.count('undetermined')
        per_query[qid] = {'compatible': c, 'undetermined': u, 'incompatible': k-c-u,
                          'precision_lower': c/k, 'precision_upper': (c+u)/k}
    return {'per_query': per_query,
            'macro_precision_lower': sum(r['precision_lower'] for r in per_query.values())/len(per_query),
            'macro_precision_upper': sum(r['precision_upper'] for r in per_query.values())/len(per_query)}


def finalize(root: Path, responses: Path, output: Path, adjudication_dir: Path | None) -> dict:
    manifest = load_json(root/'manifest.json')
    for name in ('pairs.json', 'queries.json', 'assignments.json'):
        if sha256_file(root/name) != manifest['files'][name]:
            raise ValueError(f'Frozen artifact changed: {name}')
    assignments, pairs = load_json(root/'assignments.json'), load_json(root/'pairs.json')
    labels = {u: read_labels(responses/f'{u}.csv', {p for p, us in assignments.items() if u in us}) for u in USERS}
    final, conflicts = reconcile_labels(assignments, labels)
    if output.exists():
        raise FileExistsError('Use a new review/result directory')
    output.mkdir(parents=True)
    if conflicts and adjudication_dir is None:
        save_json(output/'conflicts.json', conflicts)
        for user in USERS:
            export_tasks(output, user, sorted(p for p, u in conflicts.items() if u == user), pairs)
        report = {'status': 'awaiting_adjudication', 'disagreements': len(conflicts)}
    else:
        adjudications = {}
        if conflicts:
            for user in USERS:
                ids = {p for p, third in conflicts.items() if third == user}
                adjudications.update({p: (user, label) for p, label in
                    read_labels(adjudication_dir/f'{user}.csv', ids).items()})
        final, _ = reconcile_labels(assignments, labels, adjudications)
        report = {'status': 'complete', **precision_bounds(pairs, final), 'final_labels': final}
    report.update(initial_judgments=400, double_annotated_pairs=100,
                  initial_agreement=(100-len(conflicts))/100,
                  input_sha256={str(responses/f'{u}.csv'): sha256_file(responses/f'{u}.csv') for u in USERS})
    if adjudication_dir is not None:
        report['adjudication_sha256'] = {str(p): sha256_file(p) for p in adjudication_dir.glob('*.csv')}
    save_json(output/'results.json', report)
    return report





def main():
    parser = argparse.ArgumentParser(description="Finalize existing frozen annotations; no screening or preparation.")
    parser.add_argument("action", choices=["finalize"])
    for name in ("root", "responses", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--adjudications", type=Path)
    args=parser.parse_args()
    report=finalize(args.root,args.responses,args.output,args.adjudications)
    print(json.dumps({k:v for k,v in report.items() if k not in ("files","final_labels","per_query")},indent=2))


if __name__ == "__main__":
    main()
