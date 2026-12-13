from contextlib import contextmanager
import json

from starlette.testclient import TestClient

from src.lexical.api import create_app, Explorer
from src.lexical.generation import build, write_json
from src.search.brute_force import search as brute_force
from test_lexical_pipeline import raw_table


def test_table_ranking_matches_independent_column_oracle(tmp_path, monkeypatch):
    raw = {
        "left": [["Country", "GDP", "Empty"], ["a", "a", None], ["b", None, None], ["c", None, None]],
        "other": [["Code"], ["x"], ["y"], ["z"]],
        "reuse": [["Names", "GDP"], ["a", "1"], ["b", "2"], ["c", "3"], ["x", "4"]],
        "tie": [["Names"], ["a"], ["b"], ["c"], ["x"]],
        "partial": [["Names", "GDP"], ["a", "6"], ["z", "7"]],
        "broad": [["Name" for _ in range(33)], ["q" for _ in range(33)]],
    }
    source = tmp_path / "tables.jsonl"
    source.write_text("\n".join(json.dumps(raw_table(oid, rows)) for oid, rows in raw.items()), encoding="utf-8")
    build(source, tmp_path, "fixture")
    write_json(tmp_path / "active.json", {"generation": "fixture"})

    all_columns = [{"table_id": oid, "column_id": f"mentor:{oid}:{i}", "header": name,
                    "values": [row[i] for row in rows[1:] if row[i] is not None]}
                   for oid, rows in raw.items() for i, name in enumerate(rows[0])]
    target_columns = [column for column in all_columns if column["table_id"] not in {"left", "other"}]

    class Backend:
        def __init__(self, *args, **kwargs):
            pass

        @contextmanager
        def snapshot(self, metrics):
            yield self

        def posting_pages(self, value):
            for col in all_columns:
                if value in col["values"]:
                    yield [col["column_id"]]

        def check_deadline(self):
            pass

    monkeypatch.setattr("src.lexical.api.VerifiedBackend", Backend)
    monkeypatch.setattr(Explorer, "identity", lambda *args: {})
    monkeypatch.setattr(Explorer, "assert_current", lambda *args: None)
    query = [column for column in all_columns if column["table_id"] in {"left", "other"} and column["values"]]
    expected = {}
    for column in query:
        best = {}
        for hit in brute_force(target_columns, column["values"], len(target_columns)):
            best.setdefault(hit.table_id, hit)
        for table_id, hit in best.items():
            expected.setdefault(table_id, []).append(hit)
    order = sorted(expected, key=lambda oid: (-sum(hit.coverage for hit in expected[oid]), -len(expected[oid]),
                                              -sum(hit.overlap for hit in expected[oid]), oid))

    with TestClient(create_app(tmp_path, client=object())) as client:
        response = client.post("/matches", json={"snapshot": "fixture", "limit": 2, "selections": [
            {"table_id": "left", "all": True}, {"table_id": "other", "columns": ["mentor:other:0"]},
        ]})
        assert response.status_code == 200
        result = response.json()
        assert result["total"] == 3 and result["query_columns"] == 3 and result["skipped_columns"] == 1
        assert [item["table_id"] for item in result["items"]] == order[:2] == ["reuse", "tie"]
        for item in result["items"]:
            assert item["coverage"] == sum(hit.coverage for hit in expected[item["table_id"]]) / 3
            assert {match["target"]["column_id"] for match in item["matches"]} == {f"mentor:{item['table_id']}:0"}
        assert result["items"][0]["header_hints"] == [{"column_index": 1, "header": "GDP"}]

        response = client.post("/matches", json={"snapshot": "fixture", "selections": [{"table_id": "broad", "all": True}]})
        assert response.status_code == 422 and response.json()["code"] == "selection_limit"
        response = client.post("/matches", json={"snapshot": "fixture", "selections": [{
            "table_id": "broad", "all": True, "exclude": ["mentor:broad:0"],
        }]})
        assert response.status_code == 200 and response.json()["query_columns"] == 32
        assert response.json()["total"] == 0
        response = client.post("/matches", json={"snapshot": "fixture", "selections": [{
            "table_id": "left", "columns": ["mentor:left:2"],
        }]})
        assert response.status_code == 422 and response.json()["code"] == "empty_column"
        response = client.get("/viewport", params={"snapshot": "fixture", "table_id": "left", "column_indexes": "2,0"})
        assert [column["column_index"] for column in response.json()["columns"]] == [2, 0]
        assert {cell["column_index"] for cell in response.json()["cells"]} == {0, 2}
