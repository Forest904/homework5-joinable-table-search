"""Bounded, strict JSONL reading with physical-line and original-byte provenance."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Any


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_field")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError("non_standard_json_constant: " + value)


@dataclass
class ReadState:
    """Updated during consumption; EOF is required before claiming a complete hash."""
    lines: int = 0
    bytes_read: int = 0
    max_line_bytes: int = 0
    complete: bool = False
    digest: Any = field(default_factory=hashlib.sha256, repr=False)


@dataclass(frozen=True)
class JsonLine:
    line_number: int
    byte_offset: int
    sha256: str
    record: Any
    error: str | None


def read_jsonl(
    source: Path, *, state: ReadState | None = None,
    max_line_bytes: int = 64 * 1024**2,
    source_line_numbers: Sequence[int] | None = None,
) -> Iterator[JsonLine]:
    """Yield every physical line, including malformed ones, without editing the source.

    A byte limit fails the run rather than introducing data-dependent exclusions.
    Offsets refer to this input file; supplied line numbers refer to the parent corpus.
    """
    if max_line_bytes <= 0:
        raise ValueError("max_line_bytes must be positive")
    state = state if state is not None else ReadState()
    if state.lines or state.complete:
        raise ValueError("Use a fresh ReadState")
    before = source.stat()
    with source.open("rb") as stream:
        if stream.read(4).startswith((b"\x1f\x8b", b"PK\x03\x04", b"BZh", b"\xfd7zX")):
            raise ValueError("Expected uncompressed JSONL")
        stream.seek(0)
        while raw := stream.readline(max_line_bytes + 1):
            if len(raw) > max_line_bytes:
                raise ValueError(f"Line {state.lines + 1} exceeds max_line_bytes; not skipped")
            offset = state.bytes_read
            state.lines += 1
            state.bytes_read += len(raw)
            state.max_line_bytes = max(state.max_line_bytes, len(raw))
            state.digest.update(raw)
            if source_line_numbers is not None and state.lines > len(source_line_numbers):
                raise ValueError("Input has more lines than its sample manifest")
            number = state.lines if source_line_numbers is None else source_line_numbers[state.lines - 1]
            record, error = None, None
            try:
                record = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields,
                                    parse_constant=_reject_constant)
            except (ValueError, UnicodeDecodeError, RecursionError) as exc:
                error = type(exc).__name__ + ": " + str(exc)[:160]
            yield JsonLine(number, offset, hashlib.sha256(raw).hexdigest(), record, error)
    if source_line_numbers is not None and state.lines != len(source_line_numbers):
        raise ValueError("Input has fewer lines than its sample manifest")
    after = source.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError("Source changed during processing")
    state.complete = True
