import json
import argparse
import time

import pyarrow.parquet as pq
import pytest

from src.lexical.generation import build as build_snapshot
from src.semantic import description_inputs as prepared
from src.semantic import descriptions as worker


def test_prepared_input_end_to_end(tmp_path, monkeypatch):
    source = tmp_path / "source.jsonl"
    headers = ["  Place ", "Place", "Code", "Valid date", "Late topic " + "é" * 24, "Notes"]
    values = [
        headers,
        ["Rome", "Rome", "001", "2024-01-01", "First", "NA"],
        ["Rome", "Rome", "001", "2024-01-01", "First", "NA"],
        ["Oslo", None, "002", "2026-03-20", "Second", "null"],
        ["Lyon", "Lyon", "000", "2025-03-20", "Third", "0"],
    ]
    wide = {
        "_id": {"$oid": "wide"}, "id": "urn:wide", "referenceContext": "Geography " + "é" * 80,
        "maxDimensions": {"row": len(values) - 1, "column": len(headers) - 1}, "keyColumn": 2,
        "cells": [{"Coordinates": {"row": r, "column": c}, "cleanedText": text, "isHeader": r == 0}
                  for r, row in enumerate(values) for c, text in enumerate(row) if text is not None],
    }
    empty = wide | {"_id": {"$oid": "empty"}, "cells": wide["cells"][:len(headers)]}
    source.write_text("\n".join(map(json.dumps, [wide, empty])) + "\n", encoding="utf-8")
    build_snapshot(source, tmp_path, "snapshot")
    snapshot = tmp_path / "snapshot"
    output = snapshot / "description-inputs"
    manifest = prepared.build(snapshot, output)
    assert prepared.build(snapshot, output) == manifest
    assert manifest["totals"] == {"ready": 1, "skipped": 1}
    parquet = output / "description_inputs.parquet"
    rows = {row["table_id"]: row for row in pq.read_table(parquet).to_pylist()}
    table = rows["wide"]
    assert rows["empty"]["skip_reason"] == "no_data"
    assert table["representative_headers"].count("Place") == 1
    assert any("Late topic" in header for header in table["representative_headers"])
    assert table["columns"][2]["type"] == "text"
    assert table["columns"][2]["is_key_column"]
    assert table["columns"][3]["date_max"] == "2026-03-20"
    assert table["blocks"][0]["examples"][0]["row_index"] == 1
    assert 2 not in [row["row_index"] for row in table["blocks"][0]["examples"]]
    assert "null" in [value for row in table["blocks"][1]["examples"] for value in row["values"]]
    original = next(row for row in prepared.table_rows(snapshot) if row["table_id"] == "wide")
    baseline = list(worker.inputs(original, [worker.column_profile(c) for c in original["columns"]]))
    assert list(worker.prepared_blocks(table, "equivalent")) == baseline
    curated = list(worker.prepared_blocks(table, "curated"))
    assert [oid for _, ids in curated for oid in ids] == [col["column_id"] for col in table["columns"]]
    assert all(len(worker.canonical(payload).encode()) <= 650 for payload, _ in curated)
    assert any("Late topic" in header for header in curated[0][0]["table_headers"])
    assert list(worker.validated_prepared(snapshot, output)[0]) == ["empty", "wide"]
    build_snapshot(source, tmp_path, "different")
    with pytest.raises(ValueError, match="incompatible"):
        worker.validated_prepared(tmp_path / "different", output)

    class FakeOllama(worker.Ollama):
        def prepare(self):
            return "fixture-digest"

        def request(self, route, request=None, timeout=90):
            if route == "/api/version":
                return {"version": "fixture"}
            payload = json.loads(request["messages"][1]["content"])
            return {"message": {"content": json.dumps({
                "description": "Place details." if payload["describe_table"] else "",
                "columns": ["Meaning"] * len(payload["headers"]),
            })}}

    for mode in ("equivalent", "curated"):
        [row] = worker.prepared_rows(output, {"wide"}, mode)
        result, _, _, blocks = FakeOllama("local", "fixture").describe(row, time.time() + 10)
        assert blocks >= 2
        assert len(result["columns"]) == len(headers)
        assert "2026-03-20" in result["description"]
        assert result["columns"][2]["label"].endswith("(chiave dichiarata)")

    monkeypatch.setattr(worker, "Ollama", FakeOllama)
    selected = tmp_path / "fixed-ids.json"
    selected.write_text('["wide", "empty"]', encoding="utf-8")
    args = argparse.Namespace(
        input=snapshot, prepared_input=output, input_mode="curated", output=tmp_path / "profiles",
        url="http://fixture", cpu_url=None, model="fixture", model_digest=None, image="fixture",
        hours=1, pilot_size=2, calibration_seconds=10, parallel=[1], pilot_only=False,
        require_gpu=False, seed=42, required=None, fixed_selection=selected,
    )
    assert not worker.run(args)
    report = json.loads((args.output / "report.json").read_text(encoding="utf-8"))
    assert (report["valid"], report["skipped"]) == (1, 1)
    assert report["identity"]["prepared_sha256"] == manifest["parquet_sha256"]
    assert not worker.run(args)
    args.input_mode = "equivalent"
    with pytest.raises(ValueError, match="altra generazione"):
        worker.run(args)
