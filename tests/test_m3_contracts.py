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
    rows = [{"table_id": str(i), "accepted": True} for i in range(20)]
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
