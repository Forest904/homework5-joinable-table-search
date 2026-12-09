"""Elasticsearch 8.19 exact ID-only pages under one PIT per logical query."""
from __future__ import annotations

from contextlib import contextmanager
import time

from src.index.indexing import META_FIELDS
from src.search.contracts import Metrics


def require_complete(response: dict) -> None:
    if response.get("timed_out", False) or response.get("terminated_early", False):
        raise RuntimeError("Partial/timed-out search; no partial top-k is valid")
    shards = response.get("_shards", {})
    if shards.get("failed", 0) or shards.get("successful", 0) + shards.get("skipped", 0) < shards.get("total", 0):
        raise RuntimeError("Shard failure/incomplete snapshot")


class ElasticSession:
    def __init__(self, client, pit: str, metrics: Metrics, page_size: int, keep_alive: str):
        self.client, self.pit, self.metrics = client, pit, metrics
        self.page_size, self.keep_alive = page_size, keep_alive
        self.physical_index = None

    def _search(self, *, posting: bool, **kwargs):
        self.metrics.http_requests += 1
        if posting:
            self.metrics.posting_requests += 1
        else:
            self.metrics.metadata_requests += 1
        started = time.perf_counter()
        try:
            response = self.client.search(pit={"id":self.pit,"keep_alive":self.keep_alive},
                allow_partial_search_results=False, track_total_hits=False, **kwargs)
            self.pit = response.get("pit_id", self.pit)
            require_complete(response)
            for hit in response.get("hits", {}).get("hits", []):
                physical = hit.get("_index")
                if physical is not None:
                    if self.physical_index is not None and physical != self.physical_index:
                        raise RuntimeError("Snapshot spans multiple indexes: IDs would not be globally unique")
                    self.physical_index = physical
            return response
        finally:
            if posting:
                self.metrics.retrieval_time_ms += (time.perf_counter()-started)*1000

    def posting_pages(self, value: str):
        cursor = None
        while True:
            arguments = {} if cursor is None else {"search_after":cursor}
            response = self._search(posting=True, query={"bool":{"filter":[{"term":{"values":value}}]}},
                source=False, stored_fields=[], sort=["_shard_doc"], size=self.page_size, **arguments)
            hits = response["hits"]["hits"]
            if not hits:
                return
            ids, previous = [], cursor
            for hit in hits:
                current = hit.get("sort")
                if not current or (previous is not None and tuple(current) <= tuple(previous)):
                    raise RuntimeError("Non-advancing PIT cursor; refusing duplicate pagination")
                if "_source" in hit or hit.get("_ignored"):
                    raise RuntimeError("Unexpected source/ignored values in ID-only response")
                previous = current
                ids.append(hit["_id"])
            if len(set(ids)) != len(ids):
                raise RuntimeError("Duplicate IDs in one posting page")
            cursor = hits[-1]["sort"]
            self.metrics.posting_pages += 1
            yield ids
            # Always request the next page, including exact multiples, until EOF.

    def all_matching_columns(self, value: str):
        for page in self.posting_pages(value):
            yield from page

    def metadata(self, column_ids: list[str]) -> dict[str, dict]:
        result = {}
        for start in range(0, len(column_ids), self.page_size):
            chunk = column_ids[start:start+self.page_size]
            response = self._search(posting=False, query={"ids":{"values":chunk}}, size=len(chunk),
                                    source_includes=list(META_FIELDS))
            hits = response["hits"]["hits"]
            if {hit["_id"] for hit in hits} != set(chunk) or len(hits) != len(chunk):
                raise RuntimeError("Winner metadata missing/duplicated in the same PIT")
            for hit in hits:
                if hit["_source"]["column_id"] != hit["_id"]:
                    raise RuntimeError("Winner metadata ID mismatch")
                result[hit["_id"]] = hit["_source"]
        return result


class ElasticBackend:
    def __init__(self, client, index: str, *, page_size: int = 1000, keep_alive: str = "2m"):
        if type(page_size) is not int or not 1 <= page_size <= 10000:
            raise ValueError("page_size must be 1..10000, independent of k")
        self.client = client.options(max_retries=0, retry_on_timeout=False)
        self.index, self.page_size, self.keep_alive = index, page_size, keep_alive

    @contextmanager
    def snapshot(self, metrics: Metrics):
        metrics.http_requests += 1
        metrics.pit_requests += 1
        response = self.client.open_point_in_time(index=self.index, keep_alive=self.keep_alive,
                                                  allow_partial_search_results=False)
        session = ElasticSession(self.client, response["id"], metrics, self.page_size, self.keep_alive)
        def close():
            metrics.http_requests += 1
            metrics.pit_requests += 1
            closed = self.client.close_point_in_time(id=session.pit)
            if not closed.get("succeeded", False):
                raise RuntimeError("PIT cleanup failed")
        try:
            require_complete(response)
            yield session
        except BaseException as exc:
            try:
                close()
            except Exception as cleanup:
                exc.add_note(f"PIT cleanup also failed: {cleanup}")
            raise
        else:
            close()
