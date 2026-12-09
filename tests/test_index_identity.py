"""V2 must reject another physical index, mutable data or inexact mappings."""
import json
from unittest.mock import Mock

import pytest

from src.index.identity import assert_identity, client_for, live_identity


def index_client():
    client = Mock()
    client.indices.get_settings.return_value = {
        'full': {'settings': {'index': {'uuid': 'u', 'blocks': {'write': 'true'}}}}}
    client.indices.get_mapping.return_value = {
        'full': {'mappings': {'properties': {'values': {'type': 'keyword'}}}}}
    return client


def test_physical_immutable_identity_is_required():
    client = index_client()
    identity = {'index': 'full', 'uuid': 'u'}
    assert_identity(client, identity)
    for settings in [
        {'alias': {'settings': {'index': {'uuid': 'u'}}}},
        {'full': {'settings': {'index': {'uuid': 'replaced', 'blocks': {'write': 'true'}}}}},
        {'full': {'settings': {'index': {'uuid': 'u', 'blocks': {'write': 'false'}}}}},
    ]:
        client.indices.get_settings.return_value = settings
        with pytest.raises(ValueError):
            assert_identity(client, identity)


@pytest.mark.parametrize('field', [
    {'type': 'keyword'}, {'type': 'text'},
    {'type': 'keyword', 'normalizer': 'lowercase'},
    {'type': 'keyword', 'ignore_above': 256},
])
def test_manifest_and_exact_keyword_contract(tmp_path, field):
    from src.data.artifacts import sha256_file
    path = tmp_path / 'index.json'
    path.write_text(json.dumps({'index_uuid': 'u', 'compatibility': {
        'index': 'full', 'provenance': {'scope': 'full', 'normalization': 'trim-case-sensitive-v1'}}}))
    client = index_client()
    client.indices.get_mapping.return_value['full']['mappings']['properties']['values'] = field
    if field == {'type': 'keyword'}:
        assert live_identity(client, path) == {
            'index': 'full', 'uuid': 'u', 'manifest_sha256': sha256_file(path)}
    else:
        with pytest.raises(ValueError, match='matching esatto'):
            live_identity(client, path)
    data = json.loads(path.read_text())
    data['compatibility']['provenance']['normalization'] = 'another-version'
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='Normalizzazione'):
        live_identity(client, path)


def test_client_never_retries_timeout_implicitly(monkeypatch):
    constructor = Mock()
    monkeypatch.setattr('src.index.identity.Elasticsearch', constructor)
    assert client_for('http://127.0.0.1:9200', 12) is constructor.return_value
    constructor.assert_called_once_with('http://127.0.0.1:9200', max_retries=0,
                                       retry_on_timeout=False, request_timeout=12)
