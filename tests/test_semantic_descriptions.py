import argparse
import json
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pyarrow as pa
import pyarrow.parquet as pq

from src.semantic import descriptions as batch


def fixture_catalog(directory):
    directory.mkdir()
    def column(name, values, *, key=False, header_row=False):
        cells = [{"row_index": i, "text": value, "is_header": header_row and i == 0,
                  "text_status": "json_null" if value is None else "blank" if not value.strip() else "present"}
                 for i, value in enumerate(values)]
        return {"column_id": name, "header": name, "is_key_column": key, "cells": cells}

    def table(name, rows, columns):
        return {"table_id": name, "row_count": rows, "column_count": len(columns),
                "reference_context": name, "columns": columns}

    dates = ["2025-01-01"] * 10
    dates[1], dates[8] = "2021-01-01", "2029-12-31"
    tables = [
        table("towns", 10, [column("towns_name", ["Name"] + [str(i) for i in range(1, 10)], header_row=True)]),
        table("rivers", 8, [column("rivers_name", ["Tiber", "Seine", "Rhine", "Po", None, " "])]),
        table("sparse", 8, [column("code", ["001", None, " ", "002"])]),
        table("empty", 1, [column("header", ["Header"], header_row=True)]),
        table("wide", 10, [
            column("code", [f"{i:03d}" for i in range(10)], key=True),
            column("ambiguous", ["01/02/2025"] * 10),
            column("quantity", [str(i) for i in range(10)]),
            column("published", ["2025-01-01"] * 10),
            column("observed", dates),
        ]),
    ]
    pq.write_table(pa.Table.from_pylist([
        {key: value for key, value in row.items() if key != "columns"} for row in tables
    ]), directory / "catalog.parquet")
    pq.write_table(pa.Table.from_pylist(tables), directory / "full_tables.parquet")
    validation = {"status": "ok", "discrepancies": 0, "scope_totals": {"tables": len(tables)}}
    batch.atomic_json(directory / "validation.json", validation)
    batch.atomic_json(directory / "manifest.json", {
        "version": "mentor-full-tables-v1", "complete": True, "validation": validation,
        "artifact_sha256": {file.name: batch.file_digest(file) for file in directory.iterdir()},
    })


def test_batch_resume_preserves_scope_and_finished_profiles(tmp_path):
    fixture_catalog(tmp_path / "input")
    failure = {"rivers"}
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, value):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(value).encode())

        def do_GET(self):
            if self.path == "/api/tags":
                self.send_json({"models": [{
                    "name": "fixture", "digest": "fixture-hash",
                    "details": {"quantization_level": "Q4_K_M"},
                }]})
            else:
                self.send_json({"version": "fixture"})

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            payload = json.loads(request["messages"][1]["content"])
            table = payload["context"]
            calls.append(table)
            assert table not in {"sparse", "empty"}
            if table == "towns":
                assert payload["rows"] == [["1"], ["3"], ["5"], ["7"], ["9"]]
            if payload["headers"] == ["observed"]:
                assert payload["column_metadata"] == [["date", False, "2021-01-01", "2029-12-31"]]
                assert all(row == ["2025-01-01"] for row in payload["rows"])
            body = {} if table in failure else {
                "description": f"Contains {table}.", "columns": ["Meaning"] * len(payload["headers"]),
            }
            self.send_json({"message": {"content": json.dumps(body)}, "eval_count": 6})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever)
    thread.start()
    args = argparse.Namespace(
        input=tmp_path / "input", output=tmp_path / "output",
        url=f"http://127.0.0.1:{server.server_port}", cpu_url=None,
        model="fixture", model_digest=None, image="fixture", hours=1, pilot_size=5,
        calibration_seconds=10, parallel=[1], pilot_only=False, require_gpu=False, seed=42, required=None,
    )
    try:
        assert batch.run(args)
        report = json.loads((args.output / "report.json").read_text(encoding="utf-8"))
        assert report["missing_ids"] == ["rivers"]
        assert report["skipped_tables"] == {
            "empty": {"reason": "no_data", "data_positions": 0, "present": 0, "missing": 0,
                      "missing_percent": None},
            "sparse": {"reason": "missing_majority", "data_positions": 8, "present": 2, "missing": 6,
                       "missing_percent": 75.0},
        }
        calls.clear()
        failure.clear()
        assert not batch.run(args)
        assert calls == ["rivers"]
        profiles = pq.read_table(args.output / "profiles.parquet").to_pylist()
        assert [profile["table_id"] for profile in profiles] == ["rivers", "towns", "wide"]
        assert all(profile["origin"] == "ollama" for profile in profiles)
        assert profiles[0]["columns"][0]["type"] == "text"
        wide = profiles[-1]
        assert [col["type"] for col in wide["columns"]] == ["text", "text", "number", "date", "date"]
        assert wide["columns"][0]["label"] == "Meaning (chiave dichiarata)"
        assert "published (2025-01-01)" in wide["description"]
        assert "observed (2021-01-01 – 2029-12-31)" in wide["description"]
        calls.clear()
        assert not batch.run(args)
        assert not calls
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_sample_limits_and_required_ids():
    catalog = {str(i): (i + 1, i % 8 + 1, i % 3 == 0) for i in range(1000)}
    chosen = batch.select(catalog, 73, 42, ["998", "999"])
    assert len(chosen) == 73
    assert {"998", "999"} <= chosen
    assert chosen == batch.select(dict(reversed(list(catalog.items()))), 73, 42, ["998", "999"])


def test_column_profiles_distinguish_mixed_unknown_and_utc():
    def profile(values):
        return batch.column_profile({"column_id": "c", "is_key_column": None, "cells": [
            {"text": value, "is_header": False, "text_status": status} for value, status in values
        ]})

    assert profile([(None, "missing_field"), (" ", "blank")])["type"] == "unknown"
    assert profile([("10", "present"), ("ten", "present")])["type"] == "mixed"
    assert profile([("2025-02-31", "present")])["type"] == "text"
    timestamps = profile([
        ("2025-01-01T04:30:00+05:00", "present"),
        ("2025-01-01T01:00:00Z", "present"),
    ])
    assert timestamps["type"] == "timestamp"
    assert timestamps["date_min"] == "2024-12-31T23:30:00+00:00"
    assert timestamps["date_max"] == "2025-01-01T01:00:00+00:00"
