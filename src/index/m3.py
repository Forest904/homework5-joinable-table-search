"""Progressive M3 indexing and correctness smoke CLI; never regenerate M2."""
from __future__ import annotations

from src.layout import source_path

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import subprocess
import time

from elasticsearch import Elasticsearch
from importlib.metadata import version
import yaml

from src.search.brute_force import search as brute_force
from src.index.indexing import build_index
from src.index.m3_data import iter_columns, select_table_ids, scope_expectations, verify_m2
from src.search.mergelist import search
from src.data.pipeline import resource_snapshot, sha256_file
from src.index.postings import ElasticBackend
from src.search.contracts import Metrics

SCOPES = ("fixture", "sample", "10k", "100k", "full")
PROBES = ["Turnout", "Majority", "Swing", "\u2014", "__m3_absent_7cab75eee7a298e18fd9c64cd6f8f041d__"]


def prepare_scope(config: dict, scope: str):
    """Return a repeatable iterator factory, exact expected counts and provenance."""
    if scope == "fixture":
        path = Path("data/synthetic/m3_search_columns.json")
        rows = json.loads(path.read_text(encoding="utf-8"))
        frequencies = Counter(value for row in rows for value in set(row["values"]))
        probes = ["Roma", "Milano", "New York", "new york", "0", "null", "\u2014", PROBES[-1]]
        expected = {"documents":sum(bool(row["values"]) for row in rows),
                    "empty_columns":sum(not row["values"] for row in rows),
                    "memberships":sum(len(row["values"]) for row in rows),
                    "frequencies":{value:frequencies[value] for value in probes}}
        return lambda:iter(rows), expected, {"scope":scope, "fixture_sha256":sha256_file(path)}, ["Roma","Milano"]
    mode = "sample" if scope == "sample" else "full"
    run = Path(config["processing"]["output_root"]) / mode
    summary = Path(config["results"]["statistics"]) / "m2" / mode / "summary.json"
    manifest = verify_m2(run, summary)
    limit = {"10k":10000, "100k":100000}.get(scope)
    selected = select_table_ids(run / "tables.parquet", limit, config["dataset"]["seed"])
    factory = lambda:iter_columns(run / "columns.parquet", selected)
    probes = list(PROBES)
    # A few actual column values add positive and multi-word probes. They are
    # selected from this scope, never guessed to be rare from their appearance.
    for row in factory():
        if row["values"]:
            probes.extend(row["values"][:3])
            break
    probes = list(dict.fromkeys(probes))
    expected = scope_expectations(run / "columns.parquet", selected, probes)
    if scope == "full":
        known = {"Turnout":341216,"Majority":233152,"Swing":111242,"\u2014":60516}
        if expected["documents"] != 2355380 or any(expected["frequencies"][v] != n for v,n in known.items()):
            raise AssertionError("Full scope differs from verified M2")
    provenance = {"scope":scope,"normalization":manifest["compatibility"]["normalization"],
                  "m2_manifest_sha256":sha256_file(run / "manifest.json"),
                  "columns_sha256":manifest["artifact_sha256"]["columns.parquet"],
                  "corpus_sha256":manifest["input_sha256"],"seed":config["dataset"]["seed"],
                  "table_selection":"sha256(seed:table_id) ascending" if selected is not None else "all accepted",
                  "table_count":len(selected) if selected is not None else manifest["totals"]["accepted_tables"]}
    if selected is not None:
        import hashlib
        provenance["selected_ids_sha256"] = hashlib.sha256("\n".join(sorted(selected)).encode()).hexdigest()
    positive = [value for value in probes if expected["frequencies"][value] > 0]
    return factory, expected, provenance, positive[:2]


def smoke(client, index: str, factory, expected: dict, page_size: int, output: Path, provenance: dict) -> dict:
    """One small correctness run, exact paginated df, independent BF and raw timings."""
    code = {n:sha256_file(source_path(n)) for n in
            ("m3","m3_data","search","indexing","postings","mergelist","brute_force","preprocessing")}
    destination = output / f"{index}-smoke.json"
    index_uuid = client.indices.get_settings(index=index)[index]["settings"]["index"]["uuid"]
    if destination.exists():
        saved = json.loads(destination.read_text(encoding="utf-8"))
        if (saved["code_sha256"] == code and saved["expected"] == expected and saved["provenance"] == provenance
                and saved["page_size"] == page_size and saved["index_uuid"] == index_uuid
                and saved["raw_queries_sha256"] == sha256_file(Path(saved["raw_queries"]))):
            return saved
        raise FileExistsError("Incompatible smoke measurements; preserve them and choose a new report directory")
    backend = ElasticBackend(client,index,page_size=page_size)
    metrics = Metrics()
    paginated = {}
    with backend.snapshot(metrics) as session:
        for value in expected["frequencies"]:
            paginated[value] = sum(len(page) for page in session.posting_pages(value))
    if paginated != expected["frequencies"]:
        raise AssertionError("Paginated IDs do not equal exact scope frequencies")
    positive = [value for value in expected["frequencies"] if expected["frequencies"][value] > 0]
    queries = [positive[:2], positive[-2:], [PROBES[-1]], []]
    raw_path = output / "raw" / f"{index}-queries.jsonl"
    raw_path.parent.mkdir(parents=True,exist_ok=True)
    if raw_path.exists():
        raise FileExistsError("Existing raw query measurements; choose a fresh index/run name")
    records = []
    with raw_path.open("x",encoding="utf-8") as raw:
        for query in queries:
            for exclusions in ([], [next((r["column_id"] for r in factory() if r["values"]), "")]):
                metric = Metrics()
                row = {"query":query,"k":5,"excluded_ids":exclusions,"status":"error"}
                try:
                    result = search(backend,query,5,excluded_ids=exclusions,metrics=metric)
                    phase = time.perf_counter()
                    reference = brute_force(factory(),query,5,excluded_ids=exclusions)
                    row["brute_force_time_ms"] = (time.perf_counter()-phase)*1000
                    if result.hits != reference:
                        raise AssertionError("MergeList / independent Brute Force discrepancy")
                    if metric.postings_read != sum(expected["frequencies"][v] for v in set(query)):
                        raise AssertionError("postings_read != W(Q) before exclusions")
                    row.update(status="ok",hits=[asdict(hit) for hit in result.hits])
                except Exception as exc:
                    row["error"] = type(exc).__name__+": "+str(exc)
                    raise
                finally:
                    row["metrics"] = metric.to_dict()
                    raw.write(json.dumps(row,ensure_ascii=True)+"\n")
                    raw.flush()
                records.append(row)
    report = {"index":index,"index_uuid":index_uuid,"created_at_utc":datetime.now(timezone.utc).isoformat(),
              "provenance":provenance,"page_size":page_size,"queries_checked":len(records),
              "discrepancies":0,"expected":expected,"paginated_frequencies":paginated,
              "paging_api_metrics":metrics.to_dict(),"raw_queries":str(raw_path),
              "raw_queries_sha256":sha256_file(raw_path),
              "software":{"python":platform.python_version(),"elasticsearch_client":version("elasticsearch"),
                          "elasticsearch_server":client.info()["version"]["number"]},
              "code_sha256":code,
              "git_commit":subprocess.run(["git","rev-parse","HEAD"],capture_output=True,text=True).stdout.strip(),
              "working_tree_dirty":bool(subprocess.run(["git","status","--porcelain"],capture_output=True,text=True).stdout.strip()),
              "resources":resource_snapshot(),
              "limitations":["One correctness smoke run, not repeated M5 benchmarks.",
                             "http_requests counts explicit attempted API calls, including open/close PIT and metadata; transport retries disabled.",
                             "retrieval_time_ms includes posting API wall time and decoding; counting is timed per page; ranking and metadata disjoint.",
                             "overhead_time_ms = total minus retrieval/counting/ranking/metadata; includes normalization, PIT lifecycle, validation and output assembly.",
                             "PIT shard cursors strictly increase; one physical index ensures _id uniqueness without retaining whole posting lists."]}
    destination.write_text(json.dumps(report,indent=2,ensure_ascii=True)+"\n",encoding="utf-8")
    return report


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",type=Path,default=Path("config/settings.yaml"))
    parser.add_argument("--scope",choices=SCOPES,default="fixture")
    parser.add_argument("--action",choices=("index","smoke","run"),default="run")
    parser.add_argument("--index",help="Fresh isolated mentor-m3-* name; never overwritten")
    parser.add_argument("--page-size",type=int,help="Posting page size independent of k")
    parser.add_argument("--previous-smoke",type=Path,help="Verified preceding scope report for progressive promotion")
    parser.add_argument("--reports",type=Path,help="New directory for measurements, independent of immutable index artifacts")
    parser.add_argument("--authorize-costly",action="store_true",help="Explicit user authorization for 10k/100k/full scope")
    args=parser.parse_args()
    if args.scope in ("10k","100k","full") and not args.authorize_costly:
        parser.error("10k/100k/full need explicit authorization; pass --authorize-costly only after approval")
    config=yaml.safe_load(args.config.read_text(encoding="utf-8"))
    predecessor={"10k":"fixture", "100k":"10k", "full":"100k"}.get(args.scope)
    if predecessor:
        prior=args.previous_smoke or Path(config["results"]["benchmarks"])/f"mentor-m3-{predecessor}-v1-smoke.json"
        saved=json.loads(prior.read_text(encoding="utf-8"))
        if saved["provenance"]["scope"] != predecessor or saved["discrepancies"] != 0:
            raise ValueError("Preceding scope has not passed correctness checks")
        if sha256_file(Path(saved["raw_queries"])) != saved["raw_queries_sha256"]:
            raise ValueError("Preceding smoke measurements changed")
    index=args.index or f"mentor-m3-{args.scope}-v1"
    if not re.fullmatch(r"mentor-m3-[a-z0-9_-]+",index):
        parser.error("Expected one isolated mentor-m3-* physical index")
    factory, expected, provenance, _ = prepare_scope(config,args.scope)
    output=Path(config["results"]["benchmarks"])
    output.mkdir(parents=True,exist_ok=True)
    options=config["elasticsearch"]
    with Elasticsearch(options["url"],max_retries=0,retry_on_timeout=False,request_timeout=30) as client:
        path=output/f"{index}-index.json"
        if args.action in ("index","run"):
            report=build_index(client,index,factory(),expected,path,provenance=provenance,
                               max_docs=options["bulk_size"],max_bytes=options["bulk_max_bytes"])
            print(json.dumps({"index":index,"actual":report["actual"]},ensure_ascii=True),flush=True)
        else:
            if not path.exists():
                raise FileNotFoundError("Index manifest required before smoke")
            build_index(client,index,factory(),expected,path,provenance=provenance,
                        max_docs=options["bulk_size"],max_bytes=options["bulk_max_bytes"])
        if args.action in ("smoke","run"):
            report=smoke(client,index,factory,expected,args.page_size or options["page_size"],args.reports or output,provenance)
            print(json.dumps({"queries_checked":report["queries_checked"],"discrepancies":report["discrepancies"]}),flush=True)


if __name__ == "__main__":
    main()
