"""Package the four retained Parquets and provenance; no builds or services."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DISPLAY = 'data/processed/v2/v1/full'
STATISTICS = 'results/statistics/m2/full'
COLUMNS = 'data/processed/m2/v1/full'
INDEX = 'results/benchmarks/mentor-m3-full-v1-index.json'
GUIDE = ROOT / 'docs/guides/share_data.md'


def package(root: Path, output: Path, *, compress: bool = False) -> dict:
    """Copy only the explicit app allowlist, checking saved hashes while streaming.

    Existing archives are never overwritten. On interruption or mismatch, remove
    only the new archive created by this invocation, leaving all sources intact.
    """
    root, output = root.resolve(), output.resolve()
    manifest_path = f'{DISPLAY}/manifest.json'
    summary_path = f'{STATISTICS}/summary.json'
    metadata_paths = (manifest_path, summary_path, INDEX)
    metadata = {p: (root / p).read_bytes() for p in metadata_paths}
    manifest, summary, index = (json.loads(metadata[p]) for p in metadata_paths)
    columns_manifest_path = f'{COLUMNS}/manifest.json'
    metadata[columns_manifest_path] = (root / columns_manifest_path).read_bytes()
    columns_manifest = json.loads(metadata[columns_manifest_path])
    comp = manifest['compatibility']
    provenance = index['compatibility']['provenance']
    if (not manifest['complete'] or comp['scope'] != 'full'
            or manifest['validation']['status'] != 'ok' or summary['scope'] != 'full'
            or provenance['scope'] != 'full'
            or comp['m2_manifest_sha256'] != summary['compatibility']['processing_manifest_sha256']
            or comp['m2_manifest_sha256'] != provenance['m2_manifest_sha256']
            or comp['m2_manifest_sha256'] != hashlib.sha256(metadata[columns_manifest_path]).hexdigest()):
        raise ValueError('Pacchetti V2/frequenze/indice non compatibili con il full.')
    names = ('full_tables.parquet', 'catalog.parquet', 'validation.json')
    expected = {f'{DISPLAY}/{name}': manifest['artifact_sha256'][name] for name in names}
    values = [digest for name, digest in summary['artifact_sha256'].items()
              if Path(name.replace('\\', '/')).name == 'values.parquet']
    if len(values) != 1:
        raise ValueError('Hash univoco di values.parquet assente.')
    expected[f'{STATISTICS}/values.parquet'] = values[0]
    expected[f'{COLUMNS}/columns.parquet'] = columns_manifest['artifact_sha256']['columns.parquet']
    expected.update({p: hashlib.sha256(data).hexdigest() for p, data in metadata.items()})
    for relative in expected:
        if not (root / relative).is_file():
            raise FileNotFoundError(root / relative)
    guide = GUIDE.read_bytes()
    output.parent.mkdir(parents=True, exist_ok=True)
    destination = output.open('xb')
    inventory = {}
    try:
        method = zipfile.ZIP_DEFLATED if compress else zipfile.ZIP_STORED
        with destination, zipfile.ZipFile(destination, 'w', compression=method,
                                        compresslevel=1 if compress else None, allowZip64=True) as archive:
            for relative, digest in expected.items():
                checksum, size = hashlib.sha256(), 0
                with (root / relative).open('rb') as source, archive.open(relative, 'w', force_zip64=True) as target:
                    while chunk := source.read(8 * 1024**2):
                        checksum.update(chunk)
                        size += len(chunk)
                        target.write(chunk)
                if checksum.hexdigest() != digest:
                    raise ValueError(f'Hash diverso dal manifest: {relative}')
                inventory[relative] = {'sha256': digest, 'bytes': size}
            archive.writestr('transfers/LEGGIMI.md', guide)
            archive.writestr('transfers/file-hashes.json', json.dumps(inventory, indent=2))
    except BaseException:
        destination.close()
        output.unlink()
        raise
    with output.open('rb') as source:
        archive_hash = hashlib.file_digest(source, 'sha256').hexdigest()
    return {'archive': str(output), 'bytes': output.stat().st_size,
            'sha256': archive_hash, 'source_bytes': sum(v['bytes'] for v in inventory.values()),
            'files': len(inventory), 'compression': 'deflate-1' if compress else 'stored',
            'elasticsearch_included': False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'transfers/mentor-v2-app.zip')
    parser.add_argument('--compress', action='store_true', help='Optional fast ZIP compression; Parquet is already ZSTD.')
    args = parser.parse_args()
    print(json.dumps(package(ROOT, args.output, compress=args.compress), indent=2))


if __name__ == '__main__':
    main()
