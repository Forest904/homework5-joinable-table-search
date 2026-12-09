"""Read-only validation of retained V2 packages; legacy build/audit CLI retired."""
import argparse
import hashlib
import json
from pathlib import Path

import pyarrow.parquet as pq

from src.data.artifacts import sha256_file
from src.tables.full_table_schema import FULL_TABLE_SCHEMA, CATALOG_SCHEMA

VERSION = "mentor-full-tables-v1"
ARTIFACTS = ("full_tables.parquet", "catalog.parquet", "validation.json")


def schema_fingerprint() -> str:
    return hashlib.sha256(FULL_TABLE_SCHEMA.serialize().to_pybytes()
                          + CATALOG_SCHEMA.serialize().to_pybytes()).hexdigest()


def load_manifest(output: Path, *, verify_hashes: bool = True) -> dict:
    """Never rebuild missing data; verify the complete artifact identity on open."""
    result = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    if (result.get("version") != VERSION or not result.get("complete")
            or result["compatibility"]["schema_sha256"] != schema_fingerprint()
            or set(result["artifact_sha256"]) != set(ARTIFACTS)):
        raise ValueError("Incomplete/incompatible V2 manifest")
    for name in ARTIFACTS:
        if verify_hashes and sha256_file(output / name) != result["artifact_sha256"][name]:
            raise ValueError(f"Changed V2 artifact: {name}")
    for name, schema in (("full_tables", FULL_TABLE_SCHEMA), ("catalog", CATALOG_SCHEMA)):
        if not pq.read_schema(output / f"{name}.parquet").equals(schema):
            raise ValueError(f"V2 schema mismatch: {name}")
    if result["validation"]["status"] != "ok" or result["validation"]["discrepancies"] != 0:
        raise ValueError("V2 validation not successful")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/processed/v2/v1/full"))
    parser.add_argument("--verify-hashes", action="store_true")
    args = parser.parse_args()
    manifest = load_manifest(args.output, verify_hashes=args.verify_hashes)
    print(json.dumps({"scope": manifest["compatibility"]["scope"],
                      "totals": manifest["validation"]["scope_totals"],
                      "hashes_verified": args.verify_hashes}, indent=2))


if __name__ == "__main__":
    main()
