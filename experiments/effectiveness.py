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

from elasticsearch import Elasticsearch
import yaml

from experiments.m5_common import checked_index, load_json, provenance, save_json
from src.index.m3_data import iter_columns
from src.search.mergelist import search
from src.data.pipeline import sha256_file
from src.index.postings import ElasticBackend, require_complete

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


def prepare(client, config: dict, output: Path, config_path: Path) -> dict:
    """Costly full-index reads; CLI must require explicit authorization."""
    if output.exists():
        raise FileExistsError('Use a new output directory; preserve previous packages')
    if (config['query_count'], config['k'], config['double_annotated_pairs']) != (30, 10, 100):
        raise ValueError('Expected approved 30 x 10 design')
    if config['minimum_candidates'] < 20 or not config['exclude_source_table']:
        raise ValueError('Approved eligibility/exclusion contract changed')
    if (config['annotators'] != USERS or config['assignment_loads'] != [134, 133, 133] or
            set(config['labels']) != LABELS):
        raise ValueError('Approved annotation scheme changed')
    sample = Path(config['source_sample'])
    saved = load_json(config['source_sample_manifest'])
    if sha256_file(sample) != saved['compatibility']['provenance']['columns_sha256']:
        raise ValueError('M2 source sample changed')
    full = checked_index(client, config['full_index_manifest'])
    index = full['compatibility']['index']
    rows = list(iter_columns(sample))  # Only 934 sample rows, never full corpus.
    by_table = defaultdict(list)
    for row in rows:
        by_table[row['table_id']].append(row['column_id'])
    output.mkdir(parents=True)
    save_json(output/'started.json', provenance([config_path, sample, config['full_index_manifest']]))
    eligible = []
    with (output/'screening.jsonl').open('x', encoding='utf-8') as log:
        for source in source_pool(rows, config['screening_limit'], config['seed']):
            response = client.count(index=index, query={'bool': {
                'filter': [{'terms': {'values': source['values']}}],
                'must_not': [{'term': {'table_id': source['table_id']}}]}})
            require_complete(response)
            n = response['count']
            log.write(json.dumps({'column_id': source['column_id'], 'candidate_count': n,
                                  'query_cardinality': len(source['values'])})+'\n')
            log.flush()
            print(json.dumps({'screened_column': source['column_id'], 'candidates': n}), flush=True)
            if n >= config['minimum_candidates']:
                eligible.append({**source, 'eligible_candidates': n})
    selected = diverse_order(eligible, config['seed'], lambda r: (
        cardinality_band(len(r['values'])), candidate_band(r['eligible_candidates'])))[:30]
    if len(selected) != 30:
        raise ValueError(f'Only {len(selected)} eligible sources; do not silently relax criteria')
    source_docs = client.mget(index=index, ids=[r['column_id'] for r in selected])['docs']
    actual_sources = {d['_id']: d.get('_source') for d in source_docs if d.get('found')}
    for source in selected:
        actual = actual_sources.get(source['column_id'])
        if actual is None or actual['table_id'] != source['table_id'] or actual['values'] != source['values']:
            raise ValueError('Selected source differs between M2 sample and full index')
    pairs, queries = {}, []
    backend = ElasticBackend(client, index, page_size=config['page_size'])
    with (output/'searches.jsonl').open('x', encoding='utf-8') as log:
        for i, source in enumerate(selected, 1):
            result = search(backend, source['values'], 10, excluded_ids=by_table[source['table_id']])
            if result.metrics.candidate_count != source['eligible_candidates'] or len(result.hits) != 10:
                raise ValueError('Eligibility and complete MergeList candidate count disagree')
            qid = f'Q{i:02}'
            query = {'query_id': qid, 'source_column_id': source['column_id'],
                     'source_table_id': source['table_id'], 'values': source['values'],
                     'excluded_ids': by_table[source['table_id']], 'k': 10,
                     'candidate_count': result.metrics.candidate_count,
                     'cardinality_band': cardinality_band(len(source['values'])),
                     'candidate_band': candidate_band(result.metrics.candidate_count),
                     'W_full': result.metrics.postings_read}
            log.write(json.dumps({'query': query, 'hits': [asdict(h) for h in result.hits],
                                  'metrics': result.metrics.to_dict()}, ensure_ascii=True)+'\n')
            log.flush()
            docs = client.mget(index=index, ids=[h.column_id for h in result.hits])['docs']
            if len(docs) != 10 or any(not d.get('found') or d.get('error') for d in docs):
                raise ValueError('Incomplete candidate contexts')
            documents = {d['_id']: d['_source'] for d in docs}
            for rank, hit in enumerate(result.hits, 1):
                pid = hashlib.sha256(f'{config["seed"]}:{qid}:{hit.column_id}'.encode()).hexdigest()[:20]
                pairs[pid] = {'query_id': qid, 'rank': rank, 'overlap': hit.overlap, 'coverage': hit.coverage,
                              'source': source, 'candidate': documents[hit.column_id]}
            queries.append(query)
            print(json.dumps({'query_completed': qid, 'postings_read': result.metrics.postings_read,
                              'candidates': result.metrics.candidate_count}), flush=True)
    assignments = make_assignments(list(pairs), config['seed'])
    for name, value in [('queries', queries), ('pairs', pairs), ('assignments', assignments)]:
        save_json(output/f'{name}.json', value)
    for user in USERS:
        ids = sorted(pid for pid, users in assignments.items() if user in users)
        random.Random(f'{config["seed"]}:{user}').shuffle(ids)
        export_tasks(output, user, ids, pairs)
    manifest = {'status': 'awaiting_human_annotations', 'query_count': 30, 'pairs': 300,
                'initial_judgments': 400, 'double_annotated': 100, 'index_uuid': full['index_uuid'],
                'protocol_sha256': sha256_file(config_path), 'exclusion': 'entire source table',
                'minimum_candidates': config['minimum_candidates'],
                'source_pool': 'M1 uniform 200-table sample; one source column per table',
                'strata': 'cardinality 1-5/6-20/21+ x candidates 20-99/100-999/1000+',
                'files': {p.name: sha256_file(p) for p in output.iterdir() if p.is_file()}}
    save_json(output/'manifest.json', manifest)
    return manifest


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('--config', type=Path, default=Path('config/m5.yaml'))
    prep.add_argument('--output', type=Path)
    prep.add_argument('--url', default='http://localhost:9200')
    prep.add_argument('--authorize-costly', action='store_true')
    finish = sub.add_parser('finalize')
    for name in ('root', 'responses', 'output'):
        finish.add_argument('--'+name, type=Path, required=True)
    finish.add_argument('--adjudications', type=Path)
    args = parser.parse_args()
    if args.action == 'prepare':
        if not args.authorize_costly:
            parser.error('Full-index screening and 30 complete searches require explicit authorization')
        config = yaml.safe_load(args.config.read_text(encoding='utf-8'))
        with Elasticsearch(args.url, max_retries=0, retry_on_timeout=False, request_timeout=60) as client:
            report = prepare(client, config, args.output or Path(config['output']), args.config)
    else:
        report = finalize(args.root, args.responses, args.output, args.adjudications)
    print(json.dumps({k: v for k, v in report.items() if k not in ('files', 'final_labels', 'per_query')}, indent=2))


if __name__ == '__main__':
    main()
