"""Extract and verify a single Mentor JSONL member without changing existing raw data."""
from pathlib import Path, PurePosixPath
import shutil
import tarfile
from uuid import uuid4

from src.data.pipeline import sha256_file


def extract_archive(archive: Path, raw: Path, archive_sha256: str, raw_sha256: str, reserve_bytes=0):
    if reserve_bytes < 0:
        raise ValueError("Disk reserve cannot be negative")
    if not archive.is_file() or sha256_file(archive) != archive_sha256:
        raise ValueError("Archive is absent, unmaterialized or has an unexpected SHA-256")
    if raw.exists():
        if sha256_file(raw) != raw_sha256:
            raise ValueError("Existing raw data has different provenance")
        return raw
    raw.parent.mkdir(parents=True, exist_ok=True)
    temporary = raw.with_name(f".{raw.name}.{uuid4().hex}")
    found = False
    try:
        with tarfile.open(archive, mode="r|gz") as stream:
            for member in stream:
                if PurePosixPath(member.name).name != "tables.json":
                    continue
                if found or not member.isfile() or member.name not in {"tables.json", "./tables.json"}:
                    raise ValueError("Ambiguous or unsupported tables.json member")
                found = True
                if shutil.disk_usage(raw.parent).free < member.size + reserve_bytes:
                    raise OSError("Insufficient free disk for raw extraction and reserve")
                with stream.extractfile(member) as source, temporary.open("xb") as target:
                    shutil.copyfileobj(source, target, length=1024**2)
        if not found or sha256_file(temporary) != raw_sha256:
            raise ValueError("Archive lacks the expected verified tables.json")
        # Hard linking publishes atomically and refuses to replace an existing raw.
        raw.hardlink_to(temporary)
        return raw
    finally:
        temporary.unlink(missing_ok=True)
