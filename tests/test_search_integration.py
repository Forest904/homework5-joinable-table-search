"""Small isolated Elasticsearch smoke test; larger systematic cases remain M4."""
import json
import os
from pathlib import Path
import uuid

from elasticsearch import Elasticsearch
import pytest

from src.index.indexing import build_index
from src.search.brute_force import search as brute_force
from src.search.mergelist import search
from src.index.postings import ElasticBackend

pytestmark=pytest.mark.integration


def test_real_fixture_bulk_pit_and_multipage(tmp_path):
    url=os.environ.get('M3_INTEGRATION_URL')
    if not url:
        pytest.skip('Set M3_INTEGRATION_URL for a live isolated smoke test')
    rows=json.loads(Path('data/synthetic/m3_search_columns.json').read_text(encoding='utf-8'))
    expected={'documents':4,'frequencies':{'Roma':3,'Milano':2,'New York':1,'absent':0,'—':1}}
    index='mentor-m3-fixture-'+uuid.uuid4().hex[:12]
    report_path=tmp_path/'index.json'
    with Elasticsearch(url,max_retries=0,retry_on_timeout=False,request_timeout=30) as client:
        report=build_index(client,index,iter(rows),expected,report_path,provenance={'scope':'synthetic'},max_docs=2)
        assert report['actual']['documents']==4
        assert build_index(client,index,iter(rows),expected,report_path,provenance={'scope':'synthetic'},max_docs=2)==report
        for page_size in (1,2):
            result=search(ElasticBackend(client,index,page_size=page_size),['Roma','Milano','Roma'],10)
            assert result.hits==brute_force(rows,['Roma','Milano'],10)
            assert result.metrics.postings_read==5
            assert result.metrics.pit_requests==2
            assert result.metrics.overhead_time_ms>=0
        # Intentionally preserve isolated container data/index; no automatic deletion.
