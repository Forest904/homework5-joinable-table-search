"""Freeze reproducible uniform or targeted Mentor JSONL samples with raw offsets."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random

from src.data.pipeline import sha256_file
from src.lexical.generation import write_json


def sample(source: Path, output: Path, *, size=200, seed=42, targets=None,
           expected_sha256=None, max_line_bytes=64 * 1024**2):
    if min(size, max_line_bytes) < 1:
        raise ValueError("Sample and line limits must be positive")
    if targets is not None and (not targets or any(
        type(row.get("line_number")) is not int or row["line_number"] < 1 or not row.get("reason")
        for row in targets
    )):
        raise ValueError("Each targeted line needs a positive line number and a reason")
    selected = {row["line_number"]: row for row in targets or ()}
    if targets is not None and len(selected) != len(targets):
        raise ValueError("Targeted line numbers must be unique")
    output = output.resolve()
    if output == source.resolve().parent or source.resolve().parent in output.parents:
        raise ValueError("Sample output must be outside the raw directory")
    output.mkdir(parents=True, exist_ok=False)
    before = source.stat()
    rng = random.Random(seed)
    positions = []
    digest = hashlib.sha256()
    with source.open("rb") as stream:
        if stream.read(4).startswith((b"\x1f\x8b", b"PK\x03\x04", b"BZh", b"\xfd7zX")):
            raise ValueError("Expected uncompressed JSONL")
        stream.seek(0)
        line_number, offset = 0, 0
        while raw := stream.readline(max_line_bytes + 1):
            line_number += 1
            if len(raw) > max_line_bytes:
                raise ValueError(f"Line {line_number} exceeds the byte limit")
            position = (line_number, offset, len(raw))
            digest.update(raw)
            offset += len(raw)
            if targets is not None:
                if line_number in selected:
                    positions.append(position)
            elif len(positions) < size:
                positions.append(position)
            else:
                index = rng.randrange(line_number)
                if index < size:
                    positions[index] = position
        if not positions or (selected and len(positions) != len(selected)):
            raise ValueError("Requested lines do not exist in the input")
        raw_sha = digest.hexdigest()
        if expected_sha256 is not None and raw_sha != expected_sha256:
            raise ValueError("Parent raw SHA-256 does not match")
        positions.sort()
        destination = output / "sample.jsonl"
        with destination.open("xb") as target:
            for number, offset, length in positions:
                stream.seek(offset)
                raw = stream.read(length)
                if len(raw) != length:
                    raise ValueError("Source changed during sample extraction")
                wanted = selected.get(number, {}).get("table_id")
                if wanted is not None and json.loads(raw)["_id"]["$oid"] != wanted:
                    raise ValueError(f"Unexpected table identity for targeted line {number}")
                target.write(raw)
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("Parent raw changed during sample extraction")
    manifest = {
        "method": "targeted-lines-v1" if selected else "reservoir-entire-file-v1",
        "seed": None if selected else seed, "requested_size": len(selected) if selected else size,
        "targets": targets, "parent_raw_sha256": raw_sha, "sample_sha256": sha256_file(destination),
        "population_lines": line_number, "source_line_numbers": [entry[0] for entry in positions],
        "source_byte_offsets": [entry[1] for entry in positions],
    }
    write_json(output / "selection.json", manifest)
    return manifest
