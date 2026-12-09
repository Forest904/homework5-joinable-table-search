"""Offline discovery checks; expected counts are hand-computed on synthetic cells."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from src.data.discovery import inspect_table, run_discovery, sample_jsonl, summarize

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def records():
    path = ROOT / "data/synthetic/mentor_schema_cases.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_real_coordinate_shape_and_manual_null_counts(records):
    profile = inspect_table(records[0])
    assert profile["valid_structure"]
    assert (profile["rows"], profile["width"]) == (5, 2)
    left, right = profile["columns"]
    assert (left["header_count"], left["non_null_count"], left["distinct_count"], left["null_count"]) == (1, 3, 2, 1)
    assert (right["header_count"], right["non_null_count"], right["distinct_count"], right["null_count"]) == (1, 1, 1, 3)
    assert right["missing_cell_count"] == 1
    assert profile["counts"]["missing_text_field"] == 1
    assert profile["counts"]["json_null_text"] == 1
    assert profile["counts"]["literal_0"] == 1
    assert profile["counts"]["literal_NA"] == 1
    assert left["distinct_value_utf8_bytes"] == len(b"Alice Smith") + len(b"0")
    for column in profile["columns"]:
        assert column["row_count"] == column["header_count"] + column["non_null_count"] + column["null_count"]


def test_headers_use_cell_flags_and_preserve_missing_like_literals(records):
    no_headers = inspect_table(records[1])
    assert no_headers["valid_structure"]
    assert no_headers["columns"][0]["distinct_count"] == 2
    assert no_headers["counts"]["literal_-"] == 1
    assert no_headers["counts"]["literal_null"] == 1
    late_headers = inspect_table(records[2])
    assert late_headers["valid_structure"]
    assert late_headers["columns"][0]["header_count"] == 2
    assert late_headers["columns"][0]["distinct_count"] == 1
    assert late_headers["columns"][0]["distinct_value_utf8_bytes"] == len(b"New York")
    assert "multiple_header_rows" in late_headers["issues"]


def test_missing_headers_cleaned_does_not_remove_real_cells(records):
    record = deepcopy(records[0])
    del record["headersCleaned"]
    profile = inspect_table(record)
    assert profile["valid_structure"]
    assert profile["columns"][0]["distinct_count"] == 2
    assert profile["columns"][1]["distinct_count"] == 1
    assert profile["counts"]["header_cells"] == 2


def test_conflicting_coordinates_are_reported_without_selecting_a_value(records):
    profile = inspect_table(records[3])
    assert not profile["valid_structure"]
    assert profile["counts"]["duplicate_coordinates"] == 1
    assert "duplicate_coordinates" in profile["issues"]
    assert profile["columns"] == []


def test_case_sensitive_whole_cell_cardinality():
    record = {"_id": {"$oid": "case-test"}, "maxDimensions": {"row": 2, "column": 0},
              "cells": [{"Coordinates": {"row": row, "column": 0}, "isHeader": False, "cleanedText": text}
                        for row, text in enumerate(["New York", "new york", " New York "])]}
    profile = inspect_table(record)
    assert profile["valid_structure"]
    assert profile["columns"][0]["non_null_count"] == 3
    assert profile["columns"][0]["distinct_count"] == 2
    assert profile["columns"][0]["distinct_value_utf8_bytes"] == len(b"New York") + len(b"new york")


@pytest.mark.parametrize("change,issue", [
    ("bounds", "out_of_bounds"), ("bool_coordinate", "invalid_coordinates"),
    ("negative_dimensions", "invalid_dimensions"), ("header_flag", "invalid_header_flag"),
    ("number_text", "non_string_text"), ("bad_id", "missing_stable_id"),
    ("surrogate", "invalid_unicode_text"),
])
def test_invalid_schema_is_not_silently_repaired(records, change, issue):
    record = deepcopy(records[0])
    if change == "bounds":
        record["cells"][2]["Coordinates"]["row"] = 99
    elif change == "bool_coordinate":
        record["cells"][2]["Coordinates"]["row"] = True
    elif change == "negative_dimensions":
        record["maxDimensions"]["row"] = -1
    elif change == "header_flag":
        del record["cells"][2]["isHeader"]
    elif change == "number_text":
        record["cells"][2]["cleanedText"] = 0
    elif change == "bad_id":
        record["_id"]["$oid"] = []
    elif change == "surrogate":
        record["cells"][2]["cleanedText"] = "\ud800"
    profile = inspect_table(record)
    assert not profile["valid_structure"]
    assert issue in profile["issues"]
    assert not profile["columns"]


def test_empty_column_is_retained():
    profile = inspect_table({"_id": {"$oid": "empty"}, "maxDimensions": {"row": 1, "column": 1}, "cells": []})
    assert profile["valid_structure"]
    assert len(profile["columns"]) == 2
    assert all(column["distinct_count"] == 0 and column["null_count"] == 2 for column in profile["columns"])


def test_reservoir_seed_hash_and_last_line_without_newline(tmp_path):
    source = tmp_path / "tables.json"
    raw = b"\n".join(json.dumps({"n": number}).encode() for number in range(1, 11))
    source.write_bytes(raw)
    manifest, sample = sample_jsonl(source, sample_size=3, seed=42, max_lines=None)
    assert [number for number, _ in sample] == [2, 5, 10]
    assert manifest["complete_scan"]
    assert manifest["scanned_lines"] == 10
    assert manifest["source_sha256"] == hashlib.sha256(raw).hexdigest()
    assert sample == sample_jsonl(source, sample_size=3, seed=42, max_lines=None)[1]
    assert source.read_bytes() == raw


def test_prefix_is_not_labeled_as_a_complete_corpus(tmp_path):
    source = tmp_path / "tables.json"
    source.write_bytes(b'{}\n{}\n{}\n')
    manifest, sample = sample_jsonl(source, sample_size=5, seed=42, max_lines=2)
    assert len(sample) == 2
    assert manifest["scanned_bytes"] == 6
    assert not manifest["complete_scan"]
    assert manifest["source_sha256"] is None
    assert manifest["sampling_frame"] == "prefix_only"


def test_invalid_lines_stay_in_sampling_population(tmp_path):
    source = tmp_path / "tables.json"
    source.write_bytes(b'[]\ninvalid\n\n{}\n')
    manifest, sample = sample_jsonl(source, sample_size=10, seed=42, max_lines=None)
    result = summarize(sample, manifest)
    assert result["sampled_line_count"] == 4
    assert result["counts"]["malformed_sampled_lines"] == 2
    assert result["counts"]["decoded_sampled_records"] == 2


@pytest.mark.parametrize("raw", [b'\xff\n', b'{"x": NaN}\n', b'{"x": 1, "x": 2}\n'])
def test_invalid_utf8_and_ambiguous_json_are_reported(tmp_path, raw):
    source = tmp_path / "tables.json"
    source.write_bytes(raw)
    manifest, sample = sample_jsonl(source, sample_size=1, seed=42, max_lines=None)
    result = summarize(sample, manifest)
    assert result["counts"]["malformed_sampled_lines"] == 1


@pytest.mark.parametrize("kwargs", [{"max_line_bytes": 1}, {"max_sample_bytes": 1}, {"sample_size": 0}])
def test_memory_limits_fail_explicitly(tmp_path, kwargs):
    source = tmp_path / "tables.json"
    source.write_bytes(b'{}\n')
    settings = {"sample_size": 1, "seed": 42, "max_lines": None, **kwargs}
    with pytest.raises(ValueError):
        sample_jsonl(source, **settings)


def test_compatible_artifacts_are_reused_without_rescanning(tmp_path, monkeypatch, records):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    source = raw_dir / "tables.json"
    source.write_text(json.dumps(records[0]) + "\n", encoding="utf-8")
    config = {"dataset": {"raw_path": str(source), "processed_path": str(tmp_path / "processed/columns.parquet"), "seed": 42},
              "discovery": {"scan_lines": 1000, "sample_size": 2, "max_line_bytes": 10000, "max_sample_bytes": 20000},
              "results": {"statistics": str(tmp_path / "statistics")}}
    config_path = tmp_path / "settings.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    first = run_discovery(config_path)
    def reject_scan(*args, **kwargs):
        raise AssertionError("Compatible artifacts should be reused")
    monkeypatch.setattr("src.data.discovery.sample_jsonl", reject_scan)
    assert run_discovery(config_path) == first


def test_full_scan_artifacts_and_raw_directory_protection(tmp_path, records):
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    source = raw_dir / "tables.json"
    raw = b"\n".join(json.dumps(record).encode() for record in records)
    source.write_bytes(raw)
    config = {"dataset": {"raw_path": str(source), "processed_path": str(tmp_path / "processed/columns.parquet"), "seed": 42},
              "discovery": {"scan_lines": 1, "sample_size": 10, "max_line_bytes": 10000, "max_sample_bytes": 20000},
              "results": {"statistics": str(tmp_path / "statistics")}}
    config_path = tmp_path / "settings.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    report = run_discovery(config_path, full_scan=True)
    assert report["scan"]["complete_scan"]
    assert report["scan"]["source_sha256"] == hashlib.sha256(raw).hexdigest()
    assert report["source_line_numbers"] == [1, 2, 3, 4]
    assert Path(report["sample_path"]).read_bytes() == raw
    assert (tmp_path / "statistics/discovery-full.json").is_file()
    config["dataset"]["processed_path"] = str(raw_dir / "columns.parquet")
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    with pytest.raises(ValueError, match="raw directory"):
        run_discovery(config_path, full_scan=True)
    assert source.read_bytes() == raw
