"""Re-render verified aggregates without changing source counts or legacy plots."""
import hashlib
import json

import pytest

from analysis.statistics.render_overview import render


def test_overview_reconciles_aggregates_and_refreshes_only_same_source(tmp_path):
    # Manually specified aggregate fixture; 'full' is the mocked manifest scope.
    names = ['rows_per_table', 'columns_per_table', 'nulls_per_table', 'null_fraction',
             'distinct_per_column', 'uniqueness', 'posting_length']
    raw = {'histograms': {n: [{'lower': 0, 'upper': 1, 'count': 0},
                            {'lower': 1, 'upper': 2, 'count': 2}] for n in names},
           'distributions': {n: {'n': 2, 'median': 1, 'p95': 1, 'max': 1} for n in names},
           'top_values': [{'value': 'a', 'document_frequency': 1}]}
    aggregates = tmp_path / 'aggregates.json'
    aggregates.write_text(json.dumps(raw), encoding='utf-8')
    original = aggregates.read_bytes()
    summary = tmp_path / 'summary.json'
    meta = {'scope': 'full', 'totals': {'accepted_tables': 2, 'columns': 2},
            'artifact_sha256': {str(aggregates): hashlib.sha256(original).hexdigest()}}
    summary.write_text(json.dumps(meta), encoding='utf-8')
    output = tmp_path / 'overview'
    result = render(aggregates, summary, output)
    assert len(result['charts']) == 7
    assert len(list(output.glob('*.png'))) == len(list(output.glob('*.svg'))) == 7
    assert aggregates.read_bytes() == original
    assert (output / 'index.html').is_file()
    with pytest.raises(FileExistsError):
        render(aggregates, summary, output)
    record = json.loads((output / 'manifest.json').read_text(encoding='utf-8'))
    record['aggregates_sha256'] = 'another-source'
    (output / 'manifest.json').write_text(json.dumps(record), encoding='utf-8')
    with pytest.raises(ValueError, match='identical'):
        render(aggregates, summary, output, refresh=True)
    aggregates.write_text(json.dumps({}), encoding='utf-8')
    with pytest.raises(ValueError, match='hash'):
        render(aggregates, summary, tmp_path / 'other')
