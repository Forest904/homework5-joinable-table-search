"""Check exact frequencies, denominators, non-overlapping bins and saved figures."""

import json
from pathlib import Path

import duckdb
import pytest

from analysis.statistics.generate_statistics import generate_statistics
from src.data.pipeline import process_dataset

FIXTURE = Path(__file__).resolve().parents[1] / "data/synthetic/mentor_schema_cases.jsonl"


def test_exact_statistics_and_figures_from_manual_fixture(tmp_path):
    run, stats, figures = (tmp_path / name for name in ("run", "stats", "figures"))
    process_dataset(FIXTURE, run, scope="synthetic")
    summary = generate_statistics(run, stats, figures, memory_limit="128MB", threads=1)
    assert summary["totals"]["vocabulary_size"] == 6
    assert summary["totals"]["max_document_frequency"] == 1
    assert summary["distributions"]["rows_per_table"]["mean"] == pytest.approx(11/3)
    assert summary["distributions"]["nulls_per_table"]["mean"] == pytest.approx(5/3)
    raw = json.loads((stats / "aggregates.json").read_text())
    for name, rows in raw["histograms"].items():
        assert sum(row["count"] for row in rows) == summary["distributions"][name]["n"]
        assert all(a["upper"] == b["lower"] for a, b in zip(rows, rows[1:]))
    with duckdb.connect() as con:
        frequencies = dict(con.execute("SELECT value, document_frequency FROM read_parquet(?)", [str(stats / "values.parquet")]).fetchall())
    assert frequencies == {"0":1, "Alice Smith":1, "NA":1, "-":1, "null":1, "New York":1}
    assert len(list(figures.glob("*.png"))) == len(list(figures.glob("*.svg"))) == 7
    assert all(path.stat().st_size > 100 for path in figures.iterdir())
    assert generate_statistics(run, stats, figures, memory_limit="128MB", threads=1) == summary


def test_frequency_counts_columns_and_empty_denominators(tmp_path):
    records = [json.loads(line) for line in FIXTURE.read_text().splitlines()[:1]]
    second = json.loads(json.dumps(records[0]))
    second["_id"]["$oid"] = "second"
    second["cells"] = []  # Both empty columns remain; null fraction = 1.
    records.append(second)
    third = json.loads(json.dumps(records[0]))
    third["_id"]["$oid"] = "third"
    third["cells"] = [cell for cell in third["cells"] if cell["isHeader"]]
    third["maxDimensions"]["row"] = 0  # Header-only columns have undefined null fraction.
    records.append(third)
    fourth = json.loads(json.dumps(records[0]))
    fourth["_id"]["$oid"] = "fourth"
    records.append(fourth)
    source = tmp_path / "source"
    source.write_text("".join(json.dumps(row)+"\n" for row in records))
    process_dataset(source, tmp_path / "run", scope="synthetic")
    result = generate_statistics(tmp_path / "run", tmp_path / "stats", tmp_path / "figs")
    assert result["totals"]["max_document_frequency"] == 2  # Alice Smith duplicates within a column count once.
    assert result["totals"]["undefined_null_fraction_tables"] == 1
    assert result["totals"]["undefined_uniqueness_columns"] == 4
    assert result["distributions"]["distinct_per_column"]["n"] == 8
