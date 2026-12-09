"""Strict streaming, provenance and explicit failures for input resource limits."""
import hashlib

import pytest

from src.data.dataset_reader import ReadState, read_jsonl


def test_physical_lines_offsets_hash_and_invalid_lines(tmp_path):
    source = tmp_path / "input.jsonl"
    original = b'{"a":1}\r\n\n{"a":2,"a":3}\n{"x":NaN}\n\xff\n{"last":true}'
    source.write_bytes(original)
    state = ReadState()
    rows = list(read_jsonl(source, state=state))
    assert len(rows) == state.lines == 6
    assert rows[0].record == {"a": 1}
    assert rows[1].byte_offset == len(b'{"a":1}\r\n')
    assert all(row.error is not None for row in rows[1:5])
    assert rows[-1].record == {"last": True}
    assert state.complete and state.digest.hexdigest() == hashlib.sha256(original).hexdigest()
    assert state.bytes_read == len(original)
    assert source.read_bytes() == original


def test_parent_line_numbers_and_size_mismatch(tmp_path):
    source = tmp_path / "sample"
    source.write_bytes(b'{}\n{}\n')
    assert [row.line_number for row in read_jsonl(source, source_line_numbers=[20, 90])] == [20, 90]
    for numbers in ([20], [20, 90, 100]):
        with pytest.raises(ValueError, match="manifest"):
            list(read_jsonl(source, source_line_numbers=numbers))


def test_oversized_line_stops_instead_of_skipping(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b'{"long": "abcdef"}\n{}\n')
    state = ReadState()
    with pytest.raises(ValueError, match="not skipped"):
        list(read_jsonl(source, state=state, max_line_bytes=8))
    assert not state.complete


def test_compressed_source_is_rejected(tmp_path):
    source = tmp_path / "compressed"
    source.write_bytes(b'\x1f\x8b00')
    with pytest.raises(ValueError, match="uncompressed"):
        list(read_jsonl(source))
