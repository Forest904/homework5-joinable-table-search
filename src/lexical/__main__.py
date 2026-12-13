"""Operator entry point for build, index, activation and rollback."""
import argparse
import json
from pathlib import Path
import re
import sqlite3

from elasticsearch import ApiError, TransportError

from src.data.pipeline import sha256_file
from src.index.identity import client_for
from src.lexical.archive import extract_archive
from src.lexical.generation import build, generation_path, Options, read_manifest, write_json
from src.lexical.indexes import INDEX_FILE, build_indexes, load_indexes, verify_role
from src.lexical.metadata_graph import FILE as GRAPH_FILE, IncompatibleGraph, build_graph, identity, open_graph
from src.lexical.progress import TerminalProgress
from src.lexical.sampling import sample


def latest_full(root, *, require_graph=False):
    candidates = []
    for path in root.glob("mentor-full-*"):
        match = re.fullmatch(r"mentor-full-([0-9]+)", path.name)
        if match and (path / "manifest.json").is_file() and (path / INDEX_FILE).is_file():
            if require_graph and not (path / GRAPH_FILE).is_file():
                continue
            candidates.append((int(match[1]), path.name))
    if not candidates:
        raise ValueError(f"Nessuna generazione full con manifest Parquet e indici in {root}")
    return max(candidates)[1]


def verify_indexes(client, path, manifest):
    for role, index in load_indexes(path, manifest).items():
        verify_role(client, manifest, role, index)


def verify_graph(path, manifest):
    with open_graph(path, identity(path, manifest)):
        pass


def activate(root, name, client, *, require_full=False, require_graph=False):
    path = generation_path(root, name)
    manifest = read_manifest(path, hashes=True)
    if require_full and manifest["input"]["scope"] != "full":
        raise ValueError(f"La generazione {name} non contiene il corpus full")
    verify_indexes(client, path, manifest)
    if require_graph:
        verify_graph(path, manifest)
    write_json(root / "active.json", {"generation": name})
    return {"active": name}


def reusable(args, client):
    try:
        active = json.loads((args.root / "active.json").read_text(encoding="utf-8"))["generation"]
        if args.generation and args.generation != active:
            return {"reusable": False}
        path = generation_path(args.root, active)
        manifest = read_manifest(path)
        source = manifest["input"]
        if source["scope"] != args.scope or (args.audit and not source["audit_requested"]):
            return {"reusable": False}
        selection = json.loads(args.selection.read_text(encoding="utf-8-sig")) if args.selection else None
        expected = args.sha256 or sha256_file(args.source)
        if manifest["raw_sha256"] != expected or source["selection"] != selection:
            return {"reusable": False}
        verify_indexes(client.options(request_timeout=2), path, manifest)
        verify_graph(path, manifest)
        return {"reusable": True, "generation": active}
    except (OSError, ValueError, KeyError, TypeError, ApiError, TransportError, IncompatibleGraph, sqlite3.Error):
        return {"reusable": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("data/processed/lexical"))
    parser.add_argument("--url", default="http://127.0.0.1:9200")
    parser.add_argument("--progress", action="store_true", help="show build and index progress on stderr")
    actions = parser.add_subparsers(dest="action", required=True)
    builder = actions.add_parser("build")
    builder.add_argument("generation")
    builder.add_argument("source", type=Path)
    builder.add_argument("--scope", choices=("fixture", "sample", "full"), default="fixture")
    builder.add_argument("--sha256")
    builder.add_argument("--selection", type=Path)
    builder.add_argument("--audit", action="store_true")
    builder.add_argument("--reserve-bytes", type=int, default=0)
    defaults = Options()
    builder.add_argument("--batch-rows", type=int, default=defaults.batch_rows)
    builder.add_argument("--batch-bytes", type=int, default=defaults.batch_bytes)
    builder.add_argument("--memory-limit", default=defaults.memory_limit)
    builder.add_argument("--threads", type=int, default=defaults.threads)
    extractor = actions.add_parser("extract")
    extractor.add_argument("archive", type=Path)
    extractor.add_argument("source", type=Path)
    extractor.add_argument("--archive-sha256", required=True)
    extractor.add_argument("--sha256", required=True)
    extractor.add_argument("--reserve-bytes", type=int, default=0)
    sampler = actions.add_parser("sample")
    sampler.add_argument("source", type=Path)
    sampler.add_argument("output", type=Path)
    sampler.add_argument("--seed", type=int, default=42)
    sampler.add_argument("--size", type=int, default=200)
    sampler.add_argument("--targets", type=Path)
    sampler.add_argument("--sha256")
    indexer = actions.add_parser("index")
    indexer.add_argument("generation")
    indexer.add_argument("--max-docs", type=int, default=1000)
    indexer.add_argument("--max-bytes", type=int, default=5 * 1024**2)
    indexer.add_argument("--page-size", type=int, default=1000)
    graph = actions.add_parser("build-kg")
    graph.add_argument("generation")
    graph.add_argument("--reuse", action="store_true")
    activation = actions.add_parser("activate")
    activation.add_argument("--require-graph", action="store_true")
    generation = activation.add_mutually_exclusive_group(required=True)
    generation.add_argument("generation", nargs="?")
    generation.add_argument("--latest-full", action="store_true")
    actions.add_parser("rollback").add_argument("generation")
    checker = actions.add_parser("reuse-active")
    checker.add_argument("source", type=Path)
    checker.add_argument("--generation")
    checker.add_argument("--scope", required=True, choices=("fixture", "sample", "full"))
    checker.add_argument("--sha256")
    checker.add_argument("--selection", type=Path)
    checker.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    progress = TerminalProgress() if args.progress else None
    try:
        result = run(args, progress)
    finally:
        if progress:
            progress.close()
    print(json.dumps(result, ensure_ascii=True, indent=2))


def run(args, progress):
    if args.action == "build":
        selection = json.loads(args.selection.read_text(encoding="utf-8-sig")) if args.selection else None
        options = Options(batch_rows=args.batch_rows, batch_bytes=args.batch_bytes,
                          memory_limit=args.memory_limit, threads=args.threads)
        result = build(args.source, args.root, args.generation, scope=args.scope,
                       expected_sha256=args.sha256, selection=selection, audit=args.audit,
                       options=options, reserve_bytes=args.reserve_bytes, progress=progress)
    elif args.action == "extract":
        raw = extract_archive(args.archive, args.source, args.archive_sha256, args.sha256, args.reserve_bytes)
        result = {"source": str(raw)}
    elif args.action == "sample":
        targets = json.loads(args.targets.read_text(encoding="utf-8-sig")) if args.targets else None
        result = sample(args.source, args.output, size=args.size, seed=args.seed, targets=targets,
                        expected_sha256=args.sha256)
    elif args.action == "build-kg":
        path = generation_path(args.root, args.generation)
        if args.reuse:
            try:
                verify_graph(path, read_manifest(path))
            except (FileNotFoundError, IncompatibleGraph, sqlite3.Error):
                pass
            else:
                return {"artifact": str(path / GRAPH_FILE), "reused": True}
        result = build_graph(path)
    else:
        with client_for(args.url) as client:
            if args.action == "index":
                result = build_indexes(client, generation_path(args.root, args.generation),
                                       max_docs=args.max_docs, max_bytes=args.max_bytes,
                                       page_size=args.page_size, progress=progress)
            elif args.action == "reuse-active":
                result = reusable(args, client)
            elif args.action == "activate" and args.latest_full:
                result = activate(args.root, latest_full(args.root, require_graph=args.require_graph),
                                  client, require_full=True,
                                  require_graph=args.require_graph)
            else:
                result = activate(args.root, args.generation, client,
                                  require_graph=getattr(args, "require_graph", False))
    return result


if __name__ == "__main__":
    main()
