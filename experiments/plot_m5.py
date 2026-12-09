"""M5 plots from actual aggregate files only; no simulated final results."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from experiments.m5_common import load_json, save_json
from src.data.artifacts import sha256_file


def figures(aggregate_path: Path, output: Path, inventory: Path | None = None,
            effectiveness: Path | None = None) -> dict:
    if output.exists():
        raise FileExistsError('Use a new figure directory')
    report = load_json(aggregate_path)
    cells = [r for r in report['cells'] if r['successes']]
    if not cells:
        raise ValueError('No successful measured cells')
    output.mkdir(parents=True)
    metadata = {'source': str(aggregate_path), 'source_sha256': sha256_file(aggregate_path),
                'raw_sha256': report['raw_sha256'], 'figures': []}
    def finish(fig, name, n):
        fig.suptitle(f'{name} | N={n} celle misurate | M5, trim-case-sensitive-v1', fontsize=10)
        fig.tight_layout()
        for extension in ('svg', 'png'):
            path = output/f'{name}.{extension}'
            fig.savefig(path, dpi=160)
        plt.close(fig)
        metadata['figures'].append(name)
    sizes = {'10k': 10000, '100k': 100000, 'full': 550271}
    e02 = [r for r in cells if r['experiment'] == 'E02']
    if e02:
        fig, ax = plt.subplots(figsize=(8, 5))
        for qid in sorted({r['query_id'] for r in e02}):
            group = sorted([r for r in e02 if r['query_id'] == qid], key=lambda r: sizes[r['scope']])
            ax.plot([sizes[r['scope']] for r in group], [r['total_time_ms_median'] for r in group],
                    'o-', label=qid+' MergeList')
            bf = [r for r in group if 'brute_force_median_ms' in r]
            if bf:
                ax.plot([sizes[r['scope']] for r in bf], [r['brute_force_median_ms'] for r in bf],
                        'x--', label=qid+' BF con I/O')
        ax.set(xscale='log', yscale='log', xlabel='Tabelle nello scope', ylabel='Latenza mediana [ms]')
        ax.legend(fontsize=8)
        finish(fig, 'E02_corpus', len(e02))
    for experiment, field, title in [('E03', 'query_cardinality_median', 'Valori distinti della query'),
                                      ('E04', 'postings_read_median', 'W(Q): appartenenze lette')]:
        subset = [r for r in cells if r['experiment'] == experiment]
        if subset:
            fig, ax = plt.subplots(figsize=(8, 5))
            for qid in sorted({r['query_id'] for r in subset}):
                group = [r for r in subset if r['query_id'] == qid]
                ax.scatter([r[field] for r in group], [r['total_time_ms_median'] for r in group], label=qid)
            ax.set(xlabel=title, ylabel='Latenza mediana [ms]')
            ax.legend(fontsize=8)
            finish(fig, experiment+'_latency', len(subset))
    e05 = [r for r in cells if r['experiment'] == 'E05']
    if e05:
        fig, axes = plt.subplots(1, 2, figsize=(11, 5))
        for qid in sorted({r['query_id'] for r in e05}):
            group = sorted([r for r in e05 if r['query_id'] == qid], key=lambda r: r['k'])
            for ax, field in zip(axes, ['total_time_ms_median', 'ranking_time_ms_median']):
                ax.plot([r['k'] for r in group], [r[field] for r in group], 'o-', label=qid)
        for ax, title in zip(axes, ['Ricerca completa [ms]', 'Solo heap [ms]']):
            ax.set(xlabel='k', ylabel=title)
            ax.legend(fontsize=8)
        finish(fig, 'E05_k', len(e05))
    if inventory:
        data = load_json(inventory)['E01']
        metadata['inventory_sha256'] = sha256_file(inventory)
        fig, axes = plt.subplots(1, 2, figsize=(11, 5))
        axes[0].bar([r['scope'] for r in data], [r['historical_build_reconcile_seconds'] for r in data])
        axes[0].set(ylabel='Caricamento e riconciliazione M3 [s], un solo run')
        axes[1].bar([r['scope'] for r in data], [r['primary_store_bytes_now']/2**20 for r in data])
        axes[1].set(ylabel='Spazio primario osservato ora [MiB]')
        finish(fig, 'E01_historical_build_current_size', len(data))
    if effectiveness:
        data = load_json(effectiveness)
        if data['status'] != 'complete':
            raise ValueError('Human adjudication incomplete; do not plot semantic results')
        metadata['effectiveness_sha256'] = sha256_file(effectiveness)
        rows = sorted(data['per_query'].items())
        fig, ax = plt.subplots(figsize=(11, 5))
        lower = [r['precision_lower'] for _, r in rows]
        width = [r['precision_upper']-r['precision_lower'] for _, r in rows]
        ax.bar([q for q, _ in rows], lower, label='Compatibili certi / 10')
        ax.bar([q for q, _ in rows], width, bottom=lower, alpha=0.4, label='Quota non determinabile')
        ax.set(ylabel='Precision@10: limite inferiore e superiore', ylim=(0, 1))
        ax.tick_params(axis='x', rotation=90)
        ax.legend()
        finish(fig, 'semantic_precision_bounds', len(rows))
    metadata['files'] = {p.name: sha256_file(p) for p in output.iterdir()}
    save_json(output/'manifest.json', metadata)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--aggregate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--inventory', type=Path)
    parser.add_argument('--effectiveness', type=Path)
    args = parser.parse_args()
    figures(args.aggregate, args.output, args.inventory, args.effectiveness)


if __name__ == '__main__':
    main()
