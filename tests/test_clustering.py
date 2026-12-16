import json

import numpy as np
from starlette.testclient import TestClient
from threadpoolctl import threadpool_limits

from src.clustering.algorithms import semantic_partition, unit
from src.clustering.build import build_view, column_rows, graph_inputs
from src.lexical.api import Explorer, create_app
from src.lexical.generation import build, read_manifest, write_json
from src.lexical.metadata_graph import build_graph
from test_lexical_pipeline import raw_table
from test_semantic_embeddings import points, prepare_fixture


def test_kg_build_resolves_duplicates_and_preserves_communities(tmp_path):
    root = tmp_path / "lexical"
    source = tmp_path / "source.jsonl"
    input_rows = []
    for topic in ("River", "Airport"):
        for index in range(4):
            row = raw_table(f"{topic.lower()}{index}", [[f"{topic} label"], ["Test"]])
            row["id"] = f"https://dbpedia.org/resource/{topic}"
            input_rows.append(row)
    input_rows[0]["cells"][-1]["Rows"] = [
        {"Href": "/wiki/Airport"}, {"Href": "Airport"}, {"Href": "/wiki/Unresolved"},
    ]
    input_rows.append(raw_table("isolated", [["Unique"], ["Test"]]))
    source.write_text("".join(json.dumps(row) + "\n" for row in input_rows), encoding="utf-8")
    build(source, root, "fixture")
    write_json(root / "active.json", {"generation": "fixture"})
    path = root / "fixture"
    build_graph(path)
    manifest = read_manifest(path)
    seeds = [f"{topic}{index}" for topic in ("river", "airport") for index in range(4)] + ["isolated"]
    _, _, relations = graph_inputs(path, manifest, seeds)
    assert [edge[:3] for edge in relations if edge[2] == "link"] == [
        ("river0", ("article", "Airport"), "link")]
    first = build_view(path, manifest, seeds, "kg")
    assert build_view(path, manifest, seeds, "kg")["build"] == first["build"]
    with TestClient(create_app(root, client=object())) as client:
        params = {"snapshot": "fixture", "view": "kg"}
        clustering = client.get("/status").json()["clustering"]
        assert clustering["kg"] == {"state": "ready", "coverage": {
            "scope": "sample", "seeds": 9, "catalog_tables": 9, "considered": 9,
            "assigned": 8, "isolated": 1, "missing_vectors": 0, "total": 2}}
        assert clustering["embedding"] == {"state": "missing"}
        overview = client.get("/clusters", params=params).json()
        assert overview["scope"] == "sample"
        assert overview["page_size"] == 30
        assert (overview["considered"], overview["assigned"], overview["isolated"], overview["total"]) == (9, 8, 1, 2)
        assert len(overview["edges"]) == 1
        page = client.get("/clusters", params=params | {"limit": 1}).json()
        assert page["page_size"] == 1 and page["items"] == overview["items"][:1]
        assert page["map"] == overview["map"]
        second = client.get("/clusters", params=params | {
            "limit": 1, "offset": 1, "build": page["build"]}).json()
        assert second["items"] == overview["items"][1:]
        assert client.get("/clusters", params=params | {"limit": 31}).status_code == 422
        assert client.get("/clusters", params=params | {"build": "outdated"}).json()["code"] == "stale_clusters"
        memberships = set()
        for island in overview["map"]:
            detail = client.get("/clusters/detail", params=params | {
                "build": overview["build"], "cluster": island["id"]}).json()
            memberships.add(frozenset(item["id"] for item in detail["items"]))
        # The deduplicated outbound link outweighs river0's source membership.
        assert memberships == {frozenset(("river1", "river2", "river3")),
                               frozenset(("airport0", "airport1", "airport2", "airport3", "river0"))}
        assert client.get("/clusters", params=params | {"view": "embedding"}).status_code == 503
        assert client.get("/clusters", params=params | {"snapshot": "old"}).json()["code"] == "stale_snapshot"
        assert client.get("/clusters/detail", params=params | {
            "build": "outdated", "cluster": overview["map"][0]["id"]}).json()["code"] == "stale_clusters"


def test_semantic_partition_and_local_column_projection(tmp_path, monkeypatch):
    vectors = unit([[1., i / 100] for i in range(4)] + [[-1., i / 100] for i in range(4)])
    with threadpool_limits(limits=1):
        labels, similarities, positions, scores = semantic_partition(vectors)
        assert np.array_equal(semantic_partition(vectors)[0], labels)
    assert (labels[:4] == labels[0]).all() and (labels[4:] != labels[0]).all()
    assert min(similarities) > .99 and len(positions) == 2 and scores["2"] > .99

    root = tmp_path / "lexical"
    name = "semantic-fixture"
    work, plan = prepare_fixture(root, name)
    path = root / name
    publication = work.parent / "embeddings.json"
    write_json(publication, {key: plan[key] for key in ("run", "identity", "counts")})
    seeds = ["join-demo-source", "join-demo-target", "join-demo-reference"]
    first = build_view(path, read_manifest(path), seeds, "embedding")
    assert build_view(path, read_manifest(path), seeds, "embedding")["build"] == first["build"]
    monkeypatch.setattr(Explorer, "semantic_state", lambda *args, **kwargs: ("unavailable", None))
    with TestClient(create_app(root, client=object())) as client:
        params = {"snapshot": name, "view": "embedding"}
        clustering = client.get("/status").json()["clustering"]
        assert clustering["embedding"] == {"state": "ready", "coverage": {
            "scope": "sample", "seeds": 3, "catalog_tables": 3, "considered": 2,
            "assigned": 2, "isolated": 0, "missing_vectors": 1, "total": 1}}
        overview = client.get("/clusters", params=params).json()
        assert (overview["considered"], overview["missing_vectors"]) == (2, 1)
        fields = params | {"build": overview["build"], "cluster": overview["map"][0]["id"]}
        result = client.get("/clusters/table", params=fields | {"table_id": "join-demo-target"}).json()
        assert [(column["index"], column["title"]) for column in result["items"]] == [
            (0, "City"), (1, "Province"), (2, "Service")]
        assert len({tuple(column["position"]) for column in result["items"]}) == 2
        write_json(publication, {"run": "replacement"})
        assert client.get("/clusters", params=params).json()["code"] == "incompatible"
        assert client.get("/status").json()["clustering"]["embedding"] == {"state": "incompatible"}

    target = "join-demo-target"
    _, columns = next(column_rows(path, [target], {
        target: {"mentor:join-demo-target:0": {"vector": points(0), "label": "City"}}}))
    assert [row["position"] for row in columns] == [(0., 0.), None, None]
