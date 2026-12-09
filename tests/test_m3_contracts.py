"""M3.1 contracts and deterministic selection from existing Parquet fixtures."""
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.index.m3_data import select_table_ids, scope_expectations
from src.search.contracts import prepare_query


def test_query_contract_preserves_m2_normalization():
    q = prepare_query([" New York ", "New York", "new york", "0", "", None], 3, ["self"])
    assert q.values == ("0", "New York", "new york")
    assert q.excluded_ids == {"self"}
    assert prepare_query([], 1).values == ()


@pytest.mark.parametrize("k", [0, -1, True, 1.5, "2"])
def test_k_rejected(k):
    with pytest.raises(ValueError):
        prepare_query(["Roma"], k)


def test_scope_selection_is_invariant_to_parquet_order(tmp_path):
    # Multiple physical columns of one table must not duplicate selection IDs.
    rows = [{"table_id": str(i), "column_index": j} for i in range(20) for j in range(3)]
    first, second = tmp_path / "a", tmp_path / "b"
    pq.write_table(pa.Table.from_pylist(rows), first)
    pq.write_table(pa.Table.from_pylist(list(reversed(rows))), second)
    assert select_table_ids(first, 5) == select_table_ids(second, 5)
    assert len(select_table_ids(first, 5)) == 5
    with pytest.raises(ValueError):
        select_table_ids(first, 21)


def test_scope_expectations_count_columns_not_repeated_cells(tmp_path):
    rows = [{"table_id":"a", "distinct_count":2, "values":["Roma", "New York"]},
            {"table_id":"a", "distinct_count":0, "values":[]},
            {"table_id":"b", "distinct_count":1, "values":["Roma"]}]
    path = tmp_path / "columns"
    pq.write_table(pa.Table.from_pylist(rows), path)
    assert scope_expectations(path, frozenset({"a"}), ["Roma", "absent"]) == {
        "documents":1, "empty_columns":1, "memberships":2,
        "frequencies":{"Roma":1, "absent":0}}


def test_retained_columns_verify_without_deleted_table_diagnostics(tmp_path):
    from src.index.m3_data import COLUMN_SCHEMA, verify_columns
    from src.data.artifacts import sha256_file
    run = tmp_path / 'columns'
    run.mkdir()
    pq.write_table(pa.Table.from_pylist([{'table_id': 'a', 'column_id': 'mentor:a:0',
        'values': ['Roma'], 'distinct_count': 1}], schema=COLUMN_SCHEMA), run / 'columns.parquet')
    totals = {'columns': 1, 'nonempty_columns': 1, 'distinct_memberships': 1, 'input_lines': 1}
    manifest = {'complete_input': True, 'input_sha256': 'raw-proof', 'totals': totals,
        'compatibility': {'normalization': 'trim-case-sensitive-v1'},
        'artifact_sha256': {'columns.parquet': sha256_file(run / 'columns.parquet'),
                            'tables.parquet': 'historical-proof-only'}}
    (run / 'manifest.json').write_text(json.dumps(manifest))
    summary = tmp_path / 'summary.json'
    summary.write_text(json.dumps({'input_sha256': 'raw-proof', 'totals': totals,
        'compatibility': {'processing_manifest_sha256': sha256_file(run / 'manifest.json')}}))
    assert verify_columns(run, summary) == manifest
    with (run / 'columns.parquet').open('ab') as stream:
        stream.write(b'changed')
    with pytest.raises(ValueError, match='changed'):
        verify_columns(run, summary)
