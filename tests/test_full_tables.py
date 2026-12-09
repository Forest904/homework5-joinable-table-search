"""Manual sparse-table expectations, typed round-trip and independent raw checks."""

import copy
from dataclasses import replace
import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from src.data.dataset_reader import read_jsonl
from src.tables.full_table_schema import FULL_TABLE_SCHEMA, audit_raw, project_table
from src.tables.full_tables import load_manifest

FIXTURE = Path(__file__).resolve().parents[1] / "data/synthetic/v2_tables.jsonl"






def test_round_trip_manual_cells_metadata_and_all_physical_columns(sparse_package):
    output = sparse_package
    manifest = load_manifest(output)
    stored = pq.read_table(output / "full_tables.parquet")
    assert stored.schema.equals(FULL_TABLE_SCHEMA)
    assert stored.schema.field("columns").nullable is False
    assert stored.schema.field("columns").type.value_field.nullable is False
    tables = stored.to_pylist()
    assert [r["table_id"] for r in tables] == ["v2-a", "v2-b", "v2-c"]
    a = tables[0]
    assert a["table_metadata"] == {"class_name": "Table", "type": "table-type", "classe": "wikitable",
                                   "begin_index": "0012", "end_index": "0099", "headers_cleaned": ["Notes", "City"]}
    assert len(a["columns"]) == 3 and a["columns"][2]["cells"] == []
    names = a["columns"][0]
    assert names["header"] == "City | Repeated city"
    assert [c["row_index"] for c in names["cells"]] == [0, 1, 2, 3, 4]
    assert [c["text"] for c in names["cells"]] == ["City", " Roma ", "Roma", "Repeated city", "New\nYork"]
    links = names["cells"][2]["cell_metadata"]["rows"]
    assert links == [{"href": "Rome", "title": "Roma", "link_blue": True}] * 2
    assert names["cells"][2]["cell_metadata"]["class_name"] == "Cell"
    assert "innerHTML" not in names["cells"][2]
    assert [c["text_status"] for c in a["columns"][1]["cells"]] == ["present", "missing_field", "json_null", "blank"]
    assert [c["text"] for c in a["columns"][1]["cells"]] == ["0", None, None, "  "]
    assert tables[1]["key_column"] == 7 and tables[1]["columns"][0]["is_key_column"] is None
    assert manifest["validation"]["scope_totals"] == {
        "tables": 3, "columns": 5, "nonempty_columns": 4, "memberships": 5, "cells": 13}
    assert load_manifest(output) == manifest










@pytest.mark.parametrize("change", [
    lambda r: r.update(beginIndex=12),
    lambda r: r.update(headersCleaned=[None]),
    lambda r: r.update(keyColumn=True),
    lambda r: r.update(new_field="not silently discarded"),
    lambda r: r["cells"][0]["Rows"][0].update(LinkBlue="true"),
    lambda r: r["cells"][0]["Rows"][0].update(Type="new link field"),
])
def test_unexpected_metadata_never_coerced_or_dropped(change):
    line = next(read_jsonl(FIXTURE))
    raw = copy.deepcopy(line.record)
    change(raw)
    with pytest.raises(ValueError, match="metadata"):
        project_table(replace(line, record=raw))


@pytest.mark.parametrize("position", [{"row": -1, "column": 0}, {"row": True, "column": 0},
                                      {"row": 99, "column": 0}, {"row": 1.5, "column": 0}])
def test_invalid_coordinates_remain_v1_quarantine(position):
    line = next(read_jsonl(FIXTURE))
    raw = copy.deepcopy(line.record)
    raw["cells"][0]["Coordinates"] = position
    with pytest.raises(ValueError, match="Invalid V1"):
        project_table(replace(line, record=raw))






def test_raw_audit_detects_metadata_and_cell_corruption():
    line = next(read_jsonl(FIXTURE))
    table, _ = project_table(line)
    corrupt = copy.deepcopy(table)
    corrupt["columns"][0]["cells"][1]["text"] = "Roma"
    with pytest.raises(ValueError, match="Raw cell mismatch"):
        audit_raw(corrupt, line)
    corrupt = copy.deepcopy(table)
    corrupt["columns"][0]["cells"].pop()
    with pytest.raises(ValueError, match="Lost raw cells"):
        audit_raw(corrupt, line)


def test_wide_sparse_projection_needs_no_retired_intermediate(tmp_path):
    raw = {'_id': {'$oid': 'wide'}, 'maxDimensions': {'row': 21, 'column': 28998},
           'cells': [{'Coordinates': {'row': 21, 'column': i}, 'isHeader': False,
                      'cleanedText': str(i)} for i in (0, 3, 50, 1000, 28998)]}
    source = tmp_path / 'wide.jsonl'
    source.write_text(json.dumps(raw) + '\n', encoding='utf-8')
    line = next(read_jsonl(source))
    table, _ = project_table(line)
    assert len(table['columns']) == 28999
    assert sum(len(c['cells']) for c in table['columns']) == 5
    audit_raw(table, line)
