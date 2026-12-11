"""Compare exact retrieval configurations on the same immutable lexical generation."""
from __future__ import annotations

import argparse
from contextlib import closing
import json
import math
from pathlib import Path
import platform
import statistics
import time

from src.index.identity import client_for
from src.lexical.generation import read_manifest
from src.lexical.indexes import load_indexes, parquet_rows, VerifiedBackend, verify_role
from src.lexical.store import Store
from src.search.brute_force import search as oracle
from src.search.mergelist import search


def run(path, url, columns, repeats, k):
    manifest = read_manifest(path)
    identity = load_indexes(path, manifest)["exact"]
    configs = [(1000, 1), (4000, 1), (1000, 4), (4000, 4)]
    results = []
    with client_for(url) as client, closing(Store(path)) as store:
        verify_role(client, manifest, "exact", identity)
        for column in columns:
            query = store.distinct(store.column(column))
            if not query:
                raise ValueError(f"No valid values in {column}")
            expected = oracle(parquet_rows(path / "columns.parquet"), query, k, excluded_ids=(column,))
            expected_order = [(hit.column_id, hit.overlap) for hit in expected]
            volume = sum(store.frequency(value) for value in query)
            for page_size, batch_size in configs:
                backend = VerifiedBackend(client, identity, store, page_size=page_size, batch_size=batch_size)
                runs = []
                for iteration in range(repeats + 1):
                    started = time.perf_counter()
                    found = search(backend, query, k, excluded_ids=(column,))
                    elapsed = (time.perf_counter() - started) * 1000
                    if [(hit.column_id, hit.overlap) for hit in found.hits] != expected_order:
                        raise ValueError(f"Exact parity failed for {column}, {page_size=}, {batch_size=}")
                    if found.metrics.postings_read != volume:
                        raise ValueError(f"Incomplete postings for {column}")
                    if iteration:
                        runs.append(found.metrics.to_dict() | {"elapsed_ms": elapsed})
                latency = sorted(row["elapsed_ms"] for row in runs)
                results.append({"column_id": column, "query_distinct": len(query), "posting_volume": volume,
                                "page_size": page_size, "batch_size": batch_size, "p50_ms": statistics.median(latency),
                                "p95_ms": latency[math.ceil(0.95 * len(latency)) - 1], "repetitions": runs})
    return {"generation": manifest["generation"], "scope": manifest["input"]["scope"],
            "index_uuid": identity["uuid"], "raw_sha256": manifest["raw_sha256"], "k": k,
            "python": platform.python_version(), "platform": platform.platform(),
            "conditions": "Serial single client, one warm-up per configuration, cache not reset. Backend only.",
            "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generation", type=Path)
    parser.add_argument("columns", nargs="+")
    parser.add_argument("--url", default="http://127.0.0.1:9200")
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--k", type=int, default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("repeats must be positive")
    result = run(args.generation, args.url, args.columns, args.repeats, args.k)
    payload = json.dumps(result, indent=2)
    if args.output is None:
        print(payload)
    else:
        with args.output.open("x", encoding="utf-8") as report:
            report.write(payload + "\n")


if __name__ == "__main__":
    main()
