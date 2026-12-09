"""Source locations for provenance after the package reorganization."""
from pathlib import Path
import hashlib
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATHS = {'dataset_reader': 'src/data/dataset_reader.py',
 'preprocessing': 'src/data/preprocessing.py',
 'column_extractor': 'src/data/column_extractor.py',
 'discovery': 'src/data/discovery.py',
 'pipeline': 'src/data/pipeline.py',
 'indexing': 'src/index/indexing.py',
 'm3': 'src/index/m3.py',
 'm3_data': 'src/index/m3_data.py',
 'postings': 'src/index/postings.py',
 'search': 'src/search/contracts.py',
 'mergelist': 'src/search/mergelist.py',
 'brute_force': 'src/search/brute_force.py',
 'full_tables': 'src/tables/full_tables.py',
 'full_table_schema': 'src/tables/full_table_schema.py',
 'table_catalog': 'src/tables/table_catalog.py',
 'query_builder': 'src/query/query_builder.py',
 'v2_frequencies': 'src/query/frequencies.py',
 'v2_search': 'src/query/engine.py',
 'v2_brute_force': 'src/query/reference.py',
 'v2_service': 'src/query/service.py',
 'v2_join': 'src/join/left_join.py',
 'demo_search': 'src/ui/demo_search.py'}

def source_path(name: str) -> Path:
    """Resolve a historical logical module name without changing manifest keys."""
    return ROOT / SOURCE_PATHS[name]


SCIENTIFIC_BASELINE = '7f9e230d0a599817cb027806a028fab31b58eeaf'


def verify_baseline_sources(expected: dict[str, str]) -> str:
    """Verify historical M2 hashes in Git, independently of the current runtime."""
    for name, fingerprint in expected.items():
        if name not in SOURCE_PATHS:
            raise ValueError(f'Unknown historical source: {name}')
        try:
            blob = subprocess.check_output(['git', 'show', f'{SCIENTIFIC_BASELINE}:src/{name}.py'],
                                           cwd=ROOT, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as exc:
            raise ValueError('Historical source unavailable in this Git checkout') from exc
        if hashlib.sha256(blob).hexdigest() != fingerprint:
            raise ValueError(f'Historical source hash mismatch: {name}')
    return SCIENTIFIC_BASELINE
