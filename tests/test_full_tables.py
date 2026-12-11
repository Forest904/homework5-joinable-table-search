"""Manual sparse-table expectations and differential reconciliation with frozen M2 fixtures."""

import copy
from dataclasses import replace
import json
from pathlib import Path
from unittest.mock import patch

import pyarrow.parquet as pq
import pytest

from src.data.dataset_reader import read_jsonl
from src.tables.full_table_schema import FULL_TABLE_SCHEMA, audit_raw, project_table
from src.tables.full_tables import BuildOptions, build_tables, load_manifest, main
from src.data.pipeline import process_dataset, sha256_file

FIXTURE = Path(__file__).resolve().parents[1] / "data/synthetic/v2_tables.jsonl"


@pytest.fixture
def reference(tmp_path):
    run = tmp_path / "m2"
    process_dataset(FIXTURE, run, scope="synthetic")
    return run


@pytest.fixture
def built(tmp_path, reference):
    output = tmp_path / "v2"
    manifest = build_tables(FIXTURE, reference, output, options=BuildOptions(batch_size=2))
    return output, manifest


def test_round_trip_manual_cells_metadata_and_all_physical_columns(built):
    output, manifest = built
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
    assert manifest["validation"]["raw_passes"] == 2
    assert manifest["resources"]["max_batch_rows"] == 2
    assert load_manifest(output) == manifest


def test_subset_uses_original_offsets_and_exact_raw_byte_hashes(tmp_path, reference):
    out = tmp_path / "subset"
    result = build_tables(FIXTURE, reference, out, selected_ids=frozenset({"v2-b", "v2-c"}))
    originals = {line.record["_id"]["$oid"]: line for line in read_jsonl(FIXTURE)}
    rows = pq.read_table(out / "full_tables.parquet").to_pylist()
    assert len(rows) == 2 and rows[0]["byte_offset"] > 0
    for row in rows:
        original = originals[row["table_id"]]
        assert row["byte_offset"] == original.byte_offset
        assert row["source_line_sha256"] == original.sha256
        assert row["line_number"] == original.line_number
    assert result["validation"]["scope_totals"]["tables"] == 2
    assert not list((out / "_tmp").glob("*-selected.jsonl"))


def test_reuse_never_redecodes_raw_and_tampering_is_not_overwritten(tmp_path, reference):
    out = tmp_path / "v2"
    first = build_tables(FIXTURE, reference, out)
    with patch("src.tables.full_tables.read_jsonl", side_effect=AssertionError("Unexpected raw decoding")):
        assert build_tables(FIXTURE, reference, out) == first
    (out / "validation.json").write_text("{}", encoding="utf-8")
    with pytest.raises(FileExistsError, match="not overwritten"):
        build_tables(FIXTURE, reference, out)
    assert (out / "validation.json").read_text() == "{}"


def test_changed_m2_reference_rejected_before_output(tmp_path, reference):
    (reference / "rejections.jsonl").write_text("tampered", encoding="utf-8")
    with pytest.raises(ValueError, match="Changed M2"):
        build_tables(FIXTURE, reference, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_independent_m2_values_mismatch_blocks_promotion(tmp_path, reference):
    path = reference / "columns.parquet"
    table = pq.read_table(path)
    rows = table.to_pylist()
    rows[0]["values"] = ["WRONG"]
    import pyarrow as pa
    pq.write_table(pa.Table.from_pylist(rows, schema=table.schema), path)
    manifest_path = reference / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["artifact_sha256"]["columns.parquet"] = sha256_file(path)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="M2 column mismatch"):
        build_tables(FIXTURE, reference, tmp_path / "out")
    assert not (tmp_path / "out/manifest.json").exists()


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


def test_duplicate_ids_all_quarantined_just_as_in_m2(tmp_path):
    raw = next(read_jsonl(FIXTURE)).record
    source = tmp_path / "duplicate.jsonl"
    source.write_text((json.dumps(raw) + "\n") * 2, encoding="utf-8")
    process_dataset(source, tmp_path / "m2", scope="synthetic")
    result = build_tables(source, tmp_path / "m2", tmp_path / "out")
    assert result["validation"]["scope_totals"]["tables"] == 0


def test_wide_sparse_table_has_only_present_cells(tmp_path):
    raw = {"_id": {"$oid": "wide"}, "maxDimensions": {"row": 21, "column": 28998},
           "cells": [{"Coordinates": {"row": 21, "column": i}, "isHeader": False,
                      "cleanedText": str(i)} for i in [0, 3, 50, 1000, 28998]]}
    source = tmp_path / "wide.jsonl"
    source.write_text(json.dumps(raw) + "\n", encoding="utf-8")
    process_dataset(source, tmp_path / "m2", scope="synthetic")
    result = build_tables(source, tmp_path / "m2", tmp_path / "out", options=BuildOptions(batch_bytes=1024))
    row = pq.read_table(tmp_path / "out/full_tables.parquet").to_pylist()[0]
    assert len(row["columns"]) == 28999
    assert sum(len(c["cells"]) for c in row["columns"]) == 5
    assert result["validation"]["scope_totals"]["nonempty_columns"] == 5
    assert result["resources"]["oversized_tables"] == 1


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


def test_budget_or_incomplete_directory_never_promoted(tmp_path, reference):
    out = tmp_path / "budget"
    with pytest.raises(ValueError, match="disk budget"):
        build_tables(FIXTURE, reference, out, options=BuildOptions(disk_budget_bytes=1))
    assert not (out / "manifest.json").exists()
    with pytest.raises(FileExistsError):
        build_tables(FIXTURE, reference, out)


def test_real_operations_and_full_are_gated_before_decoding(tmp_path, reference):
    for scope in ["sample", "10k", "full"]:
        with pytest.raises(PermissionError, match="separate approval"):
            build_tables(FIXTURE, reference, tmp_path / scope, scope=scope)
    with pytest.raises(PermissionError, match="10k pilot"):
        build_tables(FIXTURE, reference, tmp_path / "full", scope="full", authorize_costly=True)
    with pytest.raises(ValueError, match="protected"):
        build_tables(FIXTURE, reference, reference / "overwrite")


def test_inspect_is_read_only(built, capsys):
    output, _ = built
    before = {p.name: sha256_file(p) for p in output.iterdir() if p.is_file()}
    main(["inspect", "--scope", "fixture", "--output", str(output)])
    assert json.loads(capsys.readouterr().out)["hashes_verified"] is False
    assert before == {p.name: sha256_file(p) for p in output.iterdir() if p.is_file()}


def test_source_changed_during_build_does_not_promote(tmp_path):
    import os
    from src.tables.full_tables import project_table as original
    source = tmp_path / "source.jsonl"
    source.write_bytes(FIXTURE.read_bytes())
    process_dataset(source, tmp_path / "m2", scope="synthetic")
    def changed(*args, **kwargs):
        value = original(*args, **kwargs)
        stamp = source.stat()
        os.utime(source, ns=(stamp.st_atime_ns, stamp.st_mtime_ns + 1000000000))
        return value
    with patch("src.tables.full_tables.project_table", changed), pytest.raises(RuntimeError, match="Source changed"):
        build_tables(source, tmp_path / "m2", tmp_path / "out")
    assert not (tmp_path / "out/manifest.json").exists()


def test_cli_build_validate_and_inspect_explicit_fixture(tmp_path, capsys):
    import yaml
    config = tmp_path / "config.yaml"
    config.write_text(yaml.safe_dump({"output_root": str(tmp_path / "out"),
                                     "scopes": {"fixture": {"source": str(FIXTURE),
                                                            "m2_run": str(tmp_path / "m2")}}}), encoding="utf-8")
    args = ["--config", str(config), "--scope", "fixture"]
    main(["build", *args, "--prepare-fixture-reference"])
    assert json.loads(capsys.readouterr().out)["complete"] is True
    main(["validate", *args])
    validation = json.loads(capsys.readouterr().out)
    assert validation["discrepancies"] == 0 and validation["raw_passes"] == 1
    main(["inspect", *args])
    assert json.loads(capsys.readouterr().out)["scope"] == "fixture"


def test_git_blob_availability_is_provenance_not_reuse_identity(tmp_path, reference):
    from src.tables.full_tables import code_fingerprints
    out = tmp_path / "out"
    first = build_tables(FIXTURE, reference, out)
    fingerprints = code_fingerprints()
    for value in fingerprints.values():
        value["git_blob"] = "newly-committed-but-identical-runtime-bytes"
    with patch("src.tables.full_tables.code_fingerprints", return_value=fingerprints):
        assert build_tables(FIXTURE, reference, out) == first
