"""Catalog pagination, literal searches, immutable lookups and bounded UI previews."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.full_tables import BuildOptions, build_tables
from src.pipeline import process_dataset
from src.table_catalog import TableCatalog, preview_rows

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def catalog(tmp_path):
    source = ROOT / "data/synthetic/v2_tables.jsonl"
    process_dataset(source, tmp_path / "m2", scope="synthetic")
    build_tables(source, tmp_path / "m2", tmp_path / "out", options=BuildOptions(batch_size=1))
    return TableCatalog(tmp_path / "out")


def test_literal_case_insensitive_search_grouping_and_pagination(catalog):
    page = catalog.search_tables("wIKipedia", limit=1)
    assert page.total == 2 and page.items[0]["table_id"] == "v2-a"
    assert page.groups == ("Wikipedia cities",)
    second = catalog.search_tables("wIKipedia", limit=1, offset=1)
    assert second.items[0]["table_id"] == "v2-b"
    assert catalog.search_tables("rePEATED city").total == 1
    assert catalog.search_tables("%_").items[0]["table_id"] == "v2-b"
    assert catalog.search_tables("' OR true --").total == 0
    assert catalog.search_tables("urn:synthetic:v2-a").total == 1
    assert catalog.search_tables("").total == 3
    assert "Senza contesto" in catalog.search_tables("").groups
    assert catalog.search_tables("", offset=100).items == []


@pytest.mark.parametrize("kwargs", [{"limit": 0}, {"offset": -1}, {"limit": True}, {"offset": 0.5}])
def test_invalid_page_arguments(catalog, kwargs):
    with pytest.raises(ValueError):
        catalog.search_tables("", **kwargs)


def test_lookup_uses_stable_id_and_preview_keeps_original_coordinates(catalog):
    table = catalog.get_table("v2-a")
    summary = catalog.search_tables("urn:synthetic:v2-a").items[0]
    rows, count = preview_rows(table, summary["columns"], row_offset=1, row_limit=2, column_limit=1)
    assert count == 2 and len(rows) == 2
    assert rows[0] == {"Riga originale": 1, "[0] City | Repeated city": " Roma "}
    assert rows[1]["Riga originale"] == 2
    rows, count = preview_rows(table, summary["columns"], column_offset=2, show_empty=True)
    assert count == 3 and rows[0]["[2] (senza header)"] == "[cella assente]"
    assert catalog.get_table("not-present") is None
    assert catalog.last_read_ms >= 0


def test_mutated_artifacts_fail_closed(catalog):
    with (catalog.output / "catalog.parquet").open("ab") as stream:
        stream.write(b"tampered")
    with pytest.raises(ValueError, match="changed"):
        catalog.get_table("v2-a")
    with pytest.raises(ValueError, match="Changed V2 artifact"):
        TableCatalog(catalog.output)


def test_explorer_missing_full_is_visible_and_never_builds(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("UI must not run a builder")
    monkeypatch.setattr("src.full_tables.build_tables", forbidden)
    app = AppTest.from_file(ROOT / "demo/explorer.py").run()
    assert not app.exception
    assert app.selectbox[0].value == "full"
    assert any("assente" in w.value for w in app.warning)


def test_explorer_fixture_catalog_and_preview(monkeypatch, catalog):
    monkeypatch.setattr("src.table_catalog.TableCatalog", lambda path: catalog)
    app = AppTest.from_file(ROOT / "demo/explorer.py").run()
    # Supply a tiny config directory via the explicit fixture scope; no raw or services.
    import yaml
    original = yaml.safe_load
    def config(text):
        data = original(text)
        if isinstance(data, dict) and "output_root" in data:
            data["output_root"] = str(catalog.output.parent)
        return data
    monkeypatch.setattr("yaml.safe_load", config)
    # A fixture directory symlink is unnecessary: use the existing output name as scope.
    # The catalog opener is patched but the manifest presence check remains real.
    (catalog.output.parent / "fixture").mkdir()
    (catalog.output.parent / "fixture/manifest.json").write_text("{}", encoding="utf-8")
    app = AppTest.from_file(ROOT / "demo/explorer.py").run()
    app.selectbox[0].set_value("fixture").run()
    assert not app.exception and app.metric[0].value == "3"
    assert any("Fixture sintetica" in i.value for i in app.info)
    app.text_input[0].set_value("%_")
    next(b for b in app.button if b.label == "Cerca nel catalogo").click().run()
    assert not app.exception and app.metric[0].value == "1"
    assert any(s.value == "v2-b" for s in app.selectbox)


def test_invalid_catalog_locator_is_rejected_even_with_new_digest(catalog):
    import json
    import pyarrow as pa
    import pyarrow.parquet as pq
    from src.pipeline import sha256_file
    path = catalog.output / "catalog.parquet"
    table = pq.read_table(path)
    rows = table.to_pylist()
    rows[0]["row_group"] = 99999
    pq.write_table(pa.Table.from_pylist(rows, schema=table.schema), path)
    manifest_path = catalog.output / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["artifact_sha256"]["catalog.parquet"] = sha256_file(path)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    fresh = TableCatalog(catalog.output)
    with pytest.raises(ValueError, match="locator"):
        fresh.get_table("v2-a")
