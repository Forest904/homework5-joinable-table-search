"""Package migration preserves resolvable sources and historical provenance."""
import hashlib
from pathlib import Path

import pytest

from src.layout import SOURCE_PATHS, source_path, verify_baseline_sources


def test_logical_fingerprint_names_resolve_to_feature_packages():
    assert SOURCE_PATHS
    for name in SOURCE_PATHS:
        path = source_path(name)
        assert path.is_file() and path.parent != Path(__file__).resolve().parents[1] / 'src'


def test_historical_verification_does_not_claim_current_source_identity(monkeypatch):
    payload = b'historical immutable source'
    monkeypatch.setattr('src.layout.subprocess.check_output', lambda *args, **kwargs: payload)
    digest = hashlib.sha256(payload).hexdigest()
    assert verify_baseline_sources({'preprocessing': digest})
    with pytest.raises(ValueError, match='mismatch'):
        verify_baseline_sources({'preprocessing': 'wrong'})
    with pytest.raises(ValueError, match='Unknown'):
        verify_baseline_sources({'../../unexpected': digest})
