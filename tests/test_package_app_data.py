"""Transfer archive integrity and privacy, using only tiny artificial payloads."""
import hashlib
import json
from pathlib import Path
import zipfile

import pytest

from scripts.package_app_data import COLUMNS, DISPLAY, INDEX, STATISTICS, package


@pytest.fixture
def source(tmp_path):
    root = tmp_path / 'repo'
    display = root / DISPLAY
    statistics = root / STATISTICS
    display.mkdir(parents=True)
    statistics.mkdir(parents=True)
    columns = root / COLUMNS
    columns.mkdir(parents=True)
    (columns / 'columns.parquet').write_bytes(b'frozen original normalized columns')
    column_manifest = json.dumps({'artifact_sha256': {
        'columns.parquet': hashlib.sha256((columns / 'columns.parquet').read_bytes()).hexdigest(),
        'tables.parquet': 'historical-retired-output'}}).encode()
    (columns / 'manifest.json').write_bytes(column_manifest)
    m2_digest = hashlib.sha256(column_manifest).hexdigest()
    (root / INDEX).parent.mkdir(parents=True)
    hashes = {}
    for name in ('full_tables.parquet', 'catalog.parquet', 'validation.json'):
        data = (name + '\n').encode() * 4
        (display / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    (display / 'manifest.json').write_text(json.dumps({
        'complete': True, 'validation': {'status': 'ok'}, 'artifact_sha256': hashes,
        'compatibility': {'scope': 'full', 'm2_manifest_sha256': m2_digest}}))
    values = b'exact-value frequencies\n' * 8
    (statistics / 'values.parquet').write_bytes(values)
    (statistics / 'summary.json').write_text(json.dumps({
        'scope': 'full', 'compatibility': {'processing_manifest_sha256': m2_digest},
        'artifact_sha256': {r'C:\old-pc\values.parquet': hashlib.sha256(values).hexdigest()}}))
    (root / INDEX).write_text(json.dumps({'compatibility': {'provenance': {
        'scope': 'full', 'm2_manifest_sha256': m2_digest}}}))
    (root / '.env').write_text('private configuration; must not be copied')
    (display / 'columns.parquet').write_bytes(b'unneeded M2; must not be copied')
    return root


@pytest.mark.parametrize('compress', [False, True])
def test_archive_has_exact_paths_valid_hashes_and_no_private_extras(source, tmp_path, compress):
    output = tmp_path / 'transfer.zip'
    result = package(source, output, compress=compress)
    assert result['files'] == 9 and not result['elasticsearch_included']
    assert result['sha256'] == hashlib.sha256(output.read_bytes()).hexdigest()
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        expected = {f'{DISPLAY}/{name}' for name in (
            'full_tables.parquet', 'catalog.parquet', 'manifest.json', 'validation.json')}
        expected |= {f'{STATISTICS}/values.parquet', f'{STATISTICS}/summary.json', INDEX}
        expected |= {f'{COLUMNS}/columns.parquet', f'{COLUMNS}/manifest.json'}
        assert set(archive.namelist()) == expected | {'transfers/LEGGIMI.md', 'transfers/file-hashes.json'}
        inventory = json.loads(archive.read('transfers/file-hashes.json'))
        assert set(inventory) == expected
        for name in expected:
            payload = archive.read(name)
            assert payload == (source / name).read_bytes()
            assert inventory[name] == {'sha256': hashlib.sha256(payload).hexdigest(), 'bytes': len(payload)}


def test_changed_input_removes_only_new_incomplete_archive(source, tmp_path):
    (source / DISPLAY / 'catalog.parquet').write_bytes(b'changed source')
    output = tmp_path / 'transfer.zip'
    with pytest.raises(ValueError, match='catalog.parquet'):
        package(source, output)
    assert not output.exists()
    assert (source / DISPLAY / 'catalog.parquet').read_bytes() == b'changed source'


def test_existing_archive_and_incompatible_sources_are_not_replaced(source, tmp_path):
    output = tmp_path / 'transfer.zip'
    output.write_bytes(b'keep existing archive')
    with pytest.raises(FileExistsError):
        package(source, output)
    assert output.read_bytes() == b'keep existing archive'
    path = source / STATISTICS / 'summary.json'
    summary = json.loads(path.read_text())
    summary['compatibility']['processing_manifest_sha256'] = 'another-run'
    path.write_text(json.dumps(summary))
    with pytest.raises(ValueError, match='compatibili'):
        package(source, tmp_path / 'not-created.zip')
    assert not (tmp_path / 'not-created.zip').exists()
