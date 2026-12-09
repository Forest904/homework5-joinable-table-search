"""Bulk byte budgets, explicit failures and idempotent partial-item retry."""
from io import StringIO
import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from src.index.indexing import bulk_chunks, index_document, send_bulk, reconcile_index

FIXTURE = Path(__file__).resolve().parents[1] / "data/synthetic/m3_search_columns.json"


def test_lightweight_mapping_preserves_exact_keyword():
    mapping = json.loads((FIXTURE.parents[2]/'config/mapping.json').read_text())
    field = mapping['mappings']['properties']['values']
    assert field == {'type':'keyword','index':True,'doc_values':False,'norms':False,'index_options':'docs'}
    assert mapping['settings'] == {'number_of_shards':1,'number_of_replicas':0}


def test_bulk_budgets_and_empty_columns():
    rows = json.loads(FIXTURE.read_text(encoding='utf-8'))
    chunks = list(bulk_chunks(rows,max_docs=2,max_bytes=2000))
    assert [len(chunk) for chunk in chunks] == [2,2]
    assert all(sum(len(payload) for _,payload in chunk)<=2000 for chunk in chunks)
    assert b'New York' in b''.join(payload for chunk in chunks for _,payload in chunk)
    with pytest.raises(ValueError,match='Single document'):
        list(bulk_chunks(rows,1,1))


def test_terms_are_never_truncated_or_renormalized():
    row=json.loads(FIXTURE.read_text(encoding='utf-8'))[0]
    row['values']=['x'*32767];row['distinct_count']=1
    with pytest.raises(ValueError,match='oversized'):
        index_document(row)
    row['values']=[' Roma ']
    assert index_document(row)['values']==[' Roma ']  # Indexer never silently normalizes M2.


def test_partial_bulk_retries_only_failed_ids():
    client=Mock()
    client.bulk.side_effect=[{'items':[{'index':{'_id':'a','status':201}}, {'index':{'_id':'b','status':429,'error':'busy'}}]},
                            {'items':[{'index':{'_id':'b','status':201}}]}]
    log=StringIO()
    with patch('src.index.indexing.time.sleep'):
        totals=send_bulk(client,'mentor-m3-test',[('a',b'a\n'),('b',b'b\n')],log)
    assert totals == {'bulk_calls':2,'retries':1}
    assert client.bulk.call_args_list[1].kwargs['operations']==b'b\n'
    assert json.loads(log.getvalue())['id']=='b'


def test_fatal_bulk_error_blocks_promotion():
    client=Mock()
    client.bulk.return_value={'items':[{'index':{'_id':'a','status':400,'error':'mapping'}}]}
    with pytest.raises(RuntimeError,match='Unresolved'):
        send_bulk(client,'mentor-m3-test',[('a',b'a\n')],StringIO())
    assert client.bulk.call_count==1


def test_matching_count_but_wrong_frequency_is_rejected():
    client=Mock()
    client.count.side_effect=[{'count':4},{'count':0},{'count':0},{'count':2}]
    with pytest.raises(AssertionError):
        reconcile_index(client,'mentor-m3-test',{'documents':4,'frequencies':{'Roma':3}})
