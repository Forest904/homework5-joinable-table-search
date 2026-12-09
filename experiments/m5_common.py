"""M5 provenance and immutable inputs, independent of the search algorithm."""
from __future__ import annotations

from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess

from src.data.artifacts import resource_snapshot, sha256_file


def load_json(path: Path | str):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def save_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, indent=2, ensure_ascii=True)
        stream.write('\n')


def provenance(paths=()) -> dict:
    """Record actual working tree plus code hashes, not just its base commit."""
    code = sorted(Path('experiments').glob('*.py')) + [Path('src') / (name + '.py') for name in
        ('mergelist', 'brute_force', 'postings', 'search', 'preprocessing', 'm3_data')]
    return {'created_at_utc': datetime.now(timezone.utc).isoformat(),
            'git_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
            'working_tree_dirty': bool(subprocess.check_output(['git', 'status', '--porcelain'], text=True).strip()),
            'python': platform.python_version(), 'platform': platform.platform(),
            'software': {p: version(p) for p in ('elasticsearch', 'pyarrow', 'duckdb', 'matplotlib')},
            'resources': resource_snapshot(),
            'sha256': {str(p): sha256_file(p) for p in code + [Path(p) for p in paths]}}


def checked_index(client, manifest_path: Path | str) -> dict:
    """Read-only UUID/count/version gate; never create or update an index."""
    saved = load_json(manifest_path)
    index = saved['compatibility']['index']
    info = client.indices.get_settings(index=index)[index]['settings']['index']
    if info['uuid'] != saved['index_uuid'] or info.get('blocks', {}).get('write') != 'true':
        raise ValueError('Index UUID/write block differs from the verified M3 artifact')
    if client.count(index=index)['count'] != saved['actual']['documents']:
        raise ValueError('Index document count differs from M3')
    if saved['compatibility']['provenance']['normalization'] != 'trim-case-sensitive-v1':
        raise ValueError('Unexpected normalization')
    return saved
