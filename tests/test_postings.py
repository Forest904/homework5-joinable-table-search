"""PIT lifecycle, cursors, ID-only reads and failure paths without a live service."""
from unittest.mock import Mock

import pytest

from src.index.postings import ElasticBackend
from src.search.contracts import Metrics


def test_one_snapshot_rotates_ids_and_paginates_to_empty():
    client=Mock();client.options.return_value=client
    client.open_point_in_time.return_value={'id':'pit0'}
    client.search.side_effect=[
        {'pit_id':'pit1','hits':{'hits':[{'_id':'a','sort':[1]},{'_id':'b','sort':[2]}]}},
        {'pit_id':'pit2','hits':{'hits':[]}},
        {'pit_id':'pit3','hits':{'hits':[]}}]
    client.close_point_in_time.return_value={'succeeded':True}
    metrics=Metrics()
    with ElasticBackend(client,'mentor-m3-test',page_size=2).snapshot(metrics) as session:
        assert list(session.all_matching_columns('Roma'))==['a','b']
        assert list(session.all_matching_columns('absent'))==[]
    calls=client.search.call_args_list
    assert calls[0].kwargs['source'] is False
    assert calls[0].kwargs['sort']==['_shard_doc']
    assert calls[1].kwargs['search_after']==[2]
    assert calls[2].kwargs['pit']['id']=='pit2'
    assert client.close_point_in_time.call_args.kwargs['id']=='pit3'
    assert metrics.http_requests==5 and metrics.posting_requests==3
    assert metrics.posting_pages==1 and metrics.pit_requests==2


@pytest.mark.parametrize('bad',[{'timed_out':True},{'_shards':{'failed':1}},
                              {'terminated_early':True}])
def test_partial_response_fails_and_pit_closes(bad):
    client=Mock();client.options.return_value=client
    client.open_point_in_time.return_value={'id':'pit'}
    client.search.return_value={**bad,'hits':{'hits':[]}}
    client.close_point_in_time.return_value={'succeeded':True}
    with pytest.raises(RuntimeError):
        with ElasticBackend(client,'mentor-m3-test').snapshot(Metrics()) as session:
            list(session.all_matching_columns('Roma'))
    client.close_point_in_time.assert_called_once()


def test_repeated_cursor_rejected_without_recounting():
    client=Mock();client.options.return_value=client
    client.open_point_in_time.return_value={'id':'pit'}
    client.search.return_value={'hits':{'hits':[{'_id':'a','sort':[1]}]}}
    client.close_point_in_time.return_value={'succeeded':True}
    with ElasticBackend(client,'mentor-m3-test',page_size=1).snapshot(Metrics()) as session:
        pages=session.posting_pages('Roma')
        assert next(pages)==['a']
        with pytest.raises(RuntimeError,match='cursor'):
            next(pages)
