"""Failure propagation and snapshot isolation guards needed for M3 smoke safety."""
from unittest.mock import Mock

import pytest

from src.index.postings import ElasticBackend
from src.search.contracts import Metrics
from src.search.mergelist import search


def client_stub():
    client=Mock();client.options.return_value=client
    client.open_point_in_time.return_value={'id':'pit'}
    client.close_point_in_time.return_value={'succeeded':True}
    return client


def test_expired_pit_cannot_return_partial_top_k():
    client=client_stub()
    client.search.side_effect=[{'hits':{'hits':[{'_id':'a','sort':[1]}]}},RuntimeError('expired PIT')]
    with pytest.raises(RuntimeError,match='expired PIT'):
        search(ElasticBackend(client,'mentor-m3-test',page_size=1),['Roma'],5)
    client.close_point_in_time.assert_called_once()


def test_cleanup_failure_does_not_hide_primary_failure():
    client=client_stub()
    client.search.side_effect=RuntimeError('primary failure')
    client.close_point_in_time.side_effect=RuntimeError('cleanup failure')
    with pytest.raises(RuntimeError,match='primary failure') as error:
        search(ElasticBackend(client,'mentor-m3-test'),['Roma'],5)
    assert any('cleanup failure' in note for note in error.value.__notes__)


def test_different_physical_indexes_rejected_before_duplicate_counting():
    client=client_stub()
    client.search.return_value={'hits':{'hits':[{'_index':'one','_id':'a','sort':[1]},
                                                {'_index':'two','_id':'a','sort':[2]}]}}
    with pytest.raises(RuntimeError,match='multiple indexes'):
        with ElasticBackend(client,'mentor-m3-test').snapshot(Metrics()) as session:
            list(session.all_matching_columns('Roma'))


def test_metadata_must_match_winners_in_same_snapshot():
    client=client_stub()
    client.search.return_value={'hits':{'hits':[]}}
    with pytest.raises(RuntimeError,match='metadata missing'):
        with ElasticBackend(client,'mentor-m3-test').snapshot(Metrics()) as session:
            session.metadata(['missing'])
