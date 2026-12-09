"""Manual extraction expectations, lossless Parquet, global conflicts and run reuse."""

import copy
import json
from pathlib import Path
from unittest.mock import patch

import pyarrow.parquet as pq
import pytest

from src.data.column_extractor import extract_table
from src.data.dataset_reader import JsonLine, read_jsonl
from src.data.pipeline import COLUMN_SCHEMA, TABLE_SCHEMA, process_dataset

FIXTURE = Path(__file__).resolve().parents[1] / "data/synthetic/mentor_schema_cases.jsonl"


def _record():
    return json.loads(FIXTURE.read_text().splitlines()[0])


def _write(path, records):
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")


def test_fixture_columns_have_manual_values_and_categories(tmp_path):
    output = tmp_path / "run"
    result = process_dataset(FIXTURE, output, scope="synthetic", batch_size=1, batch_bytes=500)
    tables = pq.read_table(output / "tables.parquet")
    columns = pq.read_table(output / "columns.parquet")
    assert columns.schema.equals(COLUMN_SCHEMA)
    assert tables.schema.equals(TABLE_SCHEMA)
    assert result["totals"]["accepted_tables"] == 3
    assert result["totals"]["rejected_tables"] == 1
    assert result["totals"]["columns"] == 4
    assert result["totals"]["distinct_memberships"] == 6
    by_id = {row["column_id"]: row for row in columns.to_pylist()}
    names = by_id["mentor:000000000000000000000001:0"]
    assert names["values"] == ["0", "Alice Smith"]
    assert names["header"] == "Z names"  # headersCleaned is lexicographically sorted, not positional.
    assert (names["row_count"], names["header_count"], names["null_count"], names["non_null_count"]) == (5, 1, 1, 3)
    notes = by_id["mentor:000000000000000000000001:1"]
    assert notes["values"] == ["NA"]
    assert (notes["missing_cell_count"], notes["missing_text_count"], notes["json_null_count"], notes["blank_count"]) == (1, 1, 1, 0)
    no_headers = by_id["mentor:000000000000000000000002:0"]
    assert no_headers["values"] == ["-", "null"] and no_headers["is_key_column"] is None
    late = by_id["mentor:000000000000000000000003:0"]
    assert late["values"] == ["New York"] and late["header_count"] == 2
    assert late["header"] == "City | Repeated header"
    rejected = [json.loads(line) for line in (output / "rejections.jsonl").read_text().splitlines()]
    assert len(rejected) == 1 and "duplicate_coordinates" in rejected[0]["issues"]
    assert result["max_batch_rows"] == 1


def test_duplicate_ids_reject_every_conflicting_record(tmp_path):
    a = _record()
    b = copy.deepcopy(a)
    b["cells"][2]["cleanedText"] = "Different"
    c = copy.deepcopy(a)
    c["_id"]["$oid"] = "unrelated"
    source = tmp_path / "source"
    _write(source, [a, b, c])
    result = process_dataset(source, tmp_path / "out", scope="synthetic")
    assert result["totals"]["duplicate_table_ids"] == 1
    assert result["totals"]["accepted_tables"] == 1
    assert result["totals"]["columns"] == 2
    tables = pq.read_table(tmp_path / "out/tables.parquet").to_pylist()
    assert all(not row["accepted"] and "duplicate_table_id" in row["issues"] for row in tables[:2])
    assert {row["table_id"] for row in pq.read_table(tmp_path / "out/columns.parquet").to_pylist()} == {"unrelated"}


def test_duplicate_id_on_rejected_metadata_still_conflicts(tmp_path):
    a = _record()
    b = copy.deepcopy(a)
    b["id"] = {"unexpected": "type"}
    source = tmp_path / "source"
    _write(source, [a, b])
    result = process_dataset(source, tmp_path / "out", scope="synthetic")
    assert result["totals"]["duplicate_table_ids"] == 1
    assert result["totals"]["accepted_tables"] == result["totals"]["columns"] == 0


def test_empty_column_missing_metadata_and_long_value_are_retained(tmp_path):
    record = _record()
    record.pop("headersCleaned")
    record["cells"] = [cell for cell in record["cells"] if cell["Coordinates"]["column"] == 0]
    record["cells"][2]["cleanedText"] = "x" * 32767
    source = tmp_path / "source"
    _write(source, [record])
    result = process_dataset(source, tmp_path / "out", scope="synthetic")
    columns = pq.read_table(tmp_path / "out/columns.parquet").to_pylist()
    assert len(columns) == 2
    assert columns[1]["values"] == [] and columns[1]["null_count"] == 5
    assert "x" * 32767 in columns[0]["values"]
    assert result["totals"]["overlong_memberships"] == 1


def test_ids_and_values_ignore_cell_list_order():
    record = _record()
    _, first = extract_table(JsonLine(1, 0, "hash", record, None))
    record["cells"].reverse()
    _, second = extract_table(JsonLine(1, 0, "hash", record, None))
    assert first == second


def test_compatible_output_reused_without_reading_source(tmp_path):
    out = tmp_path / "out"
    expected = process_dataset(FIXTURE, out, scope="synthetic")
    with patch("src.data.pipeline.read_jsonl", side_effect=AssertionError("Unexpected reprocessing")):
        assert process_dataset(FIXTURE, out, scope="synthetic") == expected
    (out / "rejections.jsonl").write_text("tampered")
    with pytest.raises(FileExistsError):
        process_dataset(FIXTURE, out, scope="synthetic")


def test_wrong_hash_and_resource_limits_do_not_finalize(tmp_path):
    with pytest.raises(ValueError, match="SHA-256"):
        process_dataset(FIXTURE, tmp_path / "hash", scope="synthetic", expected_sha256="bad")
    assert not (tmp_path / "hash/manifest.json").exists()
    with pytest.raises(ValueError, match="max_columns"):
        process_dataset(FIXTURE, tmp_path / "budget", scope="synthetic", max_columns=1)
    assert not (tmp_path / "budget/manifest.json").exists()


def test_invalid_rows_stay_in_diagnostics_without_search_columns(tmp_path):
    record = _record()
    record["cells"][2]["cleanedText"] = 42
    source = tmp_path / "source"
    _write(source, [record, [], None])
    with source.open("ab") as stream:
        stream.write(b'{"bad":NaN}\n')
    result = process_dataset(source, tmp_path / "out", scope="synthetic")
    assert result["totals"]["input_lines"] == result["totals"]["rejected_tables"] == 4
    assert result["totals"]["columns"] == 0
    tables = pq.read_table(tmp_path / "out/tables.parquet").to_pylist()
    assert tables[0]["row_count"] == 5 and not tables[0]["accepted"]
    assert "non_string_text" in tables[0]["issues"]
