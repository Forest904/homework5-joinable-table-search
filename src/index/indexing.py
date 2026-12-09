"""Isolated M3 indexes, bounded idempotent bulk, explicit errors and reconciliation."""
from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from elasticsearch import Elasticsearch

from src.data.artifacts import sha256_file

META_FIELDS = ("column_id", "table_id", "column_index", "header", "source")
DOC_FIELDS = META_FIELDS + ("values", "row_count", "non_null_count", "distinct_count", "null_count", "is_key_column")


def index_document(column: dict) -> dict | None:
    """Keep exact M2 values; empty columns are omitted, invalid/long terms fail."""
    values = column["values"]
    if len(set(values)) != len(values) or len(values) != column["distinct_count"]:
        raise ValueError("Invalid distinct M2 values")
    if not values:
        return None
    if any(not isinstance(value, str) or not value or len(value.encode("utf-8")) > 32766 for value in values):
        raise ValueError("Invalid or oversized keyword; refusing silent data loss")
    if len(column["column_id"].encode("utf-8")) > 512:
        raise ValueError("Elasticsearch document ID exceeds byte limit")
    return {key: column[key] for key in DOC_FIELDS if key in column}


def bulk_chunks(columns: Iterable[dict], max_docs: int, max_bytes: int):
    """Yield NDJSON bodies limited by documents AND encoded bytes; never truncate."""
    if min(max_docs, max_bytes) <= 0:
        raise ValueError("Bulk limits must be positive")
    pending, size = [], 0
    for column in columns:
        document = index_document(column)
        if document is None:
            continue
        oid = column["column_id"]
        payload = (json.dumps({"index": {"_id": oid}}, ensure_ascii=True) + "\n" +
                   json.dumps(document, ensure_ascii=True, separators=(",", ":")) + "\n").encode("utf-8")
        if len(payload) > max_bytes:
            raise ValueError(f"Single document exceeds bulk byte budget: {oid}")
        if pending and (len(pending) >= max_docs or size + len(payload) > max_bytes):
            yield pending
            pending, size = [], 0
        pending.append((oid, payload))
        size += len(payload)
    if pending:
        yield pending


def send_bulk(client, index: str, items: list, errors, retries: int = 2) -> dict:
    """Retry only failed transient items, using stable index IDs; log every error."""
    pending = items
    attempts = retry_count = 0
    while pending:
        attempts += 1
        try:
            response = client.bulk(index=index, operations=b"".join(payload for _, payload in pending), refresh=False)
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            transient = status in (429, 502, 503, 504) or isinstance(exc, (ConnectionError, TimeoutError))
            # elastic_transport transport failures have no HTTP status; retries
            # are explicit and use idempotent IDs, never client-hidden retries.
            from elastic_transport import ConnectionError as ESConnectionError, ConnectionTimeout
            transient = transient or isinstance(exc, (ESConnectionError, ConnectionTimeout))
            errors.write(json.dumps({"attempt":attempts, "ids":[oid for oid,_ in pending],
                                     "transport_error":type(exc).__name__, "status":status}) + "\n")
            if not transient or attempts > retries:
                raise
            retry_count += 1
            time.sleep(min(2 ** (attempts - 1), 4))
            continue
        results = response.get("items", [])
        if len(results) != len(pending):
            raise RuntimeError("Bulk response has unexpected item count")
        failed, fatal = [], False
        for item, result in zip(pending, results):
            result = result["index"]
            if result.get("_id") != item[0]:
                raise RuntimeError("Bulk response ID mismatch")
            status = result["status"]
            if not (200 <= status < 300):
                errors.write(json.dumps({"id":item[0], "attempt":attempts, "status":status,
                                         "error":result.get("error")}) + "\n")
                failed.append(item)
                fatal |= status not in (429, 502, 503, 504)
        if not failed:
            break
        if fatal or attempts > retries:
            raise RuntimeError("Unresolved bulk item errors; scope cannot be promoted")
        pending = failed
        retry_count += 1
        time.sleep(min(2 ** (attempts - 1), 4))
    return {"bulk_calls":attempts, "retries":retry_count}


def reconcile_index(client, index: str, expected: dict) -> dict:
    """Counts alone are insufficient: check empties, ignored fields AND exact df."""
    def count(query):
        response = client.count(index=index, query=query)
        if response.get("_shards", {}).get("failed", 0):
            raise RuntimeError("Partial count response")
        return response["count"]
    actual = {"documents":count({"match_all":{}}),
              "empty_columns":count({"term":{"distinct_count":0}}),
              "ignored_fields":count({"exists":{"field":"_ignored"}}),
              "frequencies":{value:count({"term":{"values":value}}) for value in expected["frequencies"]}}
    if (actual["documents"] != expected["documents"] or actual["empty_columns"] or
            actual["ignored_fields"] or actual["frequencies"] != expected["frequencies"]):
        raise AssertionError(f"Index does not reconcile: actual={actual}; expected={expected}")
    return actual


def build_index(client, index: str, columns: Iterable[dict], expected: dict, manifest_path: Path,
                *, provenance: dict, mapping_path: Path = Path("config/mapping.json"),
                max_docs: int = 1000, max_bytes: int = 5 * 1024**2) -> dict:
    """Create an isolated immutable scope; never delete or overwrite an index."""
    if not index.startswith("mentor-m3-"):
        raise ValueError("M3 writes require an isolated mentor-m3-* index")
    mapping = json.loads(mapping_path.read_text())
    compatibility = {"index":index, "provenance":provenance,
                     "mapping_sha256":sha256_file(mapping_path), "code_sha256":sha256_file(Path(__file__)),
                     "max_docs":max_docs, "max_bytes":max_bytes, "expected":expected}
    exists = bool(client.indices.exists(index=index))
    if exists or manifest_path.exists():
        if exists and manifest_path.exists():
            saved = json.loads(manifest_path.read_text())
            settings = client.indices.get_settings(index=index)[index]["settings"]["index"]
            if (saved["compatibility"] == compatibility and saved["index_uuid"] == settings["uuid"]
                    and settings.get("blocks", {}).get("write") == "true"):
                reconcile_index(client, index, expected)
                return saved
        raise FileExistsError("Existing index/manifest not reusable; choose a fresh isolated name")
    version = client.info()["version"]["number"]
    if not version.startswith("8.19."):
        raise ValueError("Mapping/API verified for Elasticsearch 8.19 only")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    client.indices.create(index=index, **mapping)
    settings = client.indices.get_settings(index=index, include_defaults=True)[index]
    original_refresh = settings["settings"]["index"].get("refresh_interval")
    started = time.perf_counter()
    totals = {"bulk_calls":0, "retries":0, "documents_submitted":0}
    try:
        client.indices.put_settings(index=index, settings={"refresh_interval":"-1"})
        with manifest_path.with_suffix(".errors.jsonl").open("x", encoding="utf-8") as errors:
            for chunk in bulk_chunks(columns, max_docs, max_bytes):
                result = send_bulk(client, index, chunk, errors)
                totals["bulk_calls"] += result["bulk_calls"]
                totals["retries"] += result["retries"]
                totals["documents_submitted"] += len(chunk)
    finally:
        client.indices.put_settings(index=index, settings={"refresh_interval":original_refresh})
    client.indices.refresh(index=index)
    actual = reconcile_index(client, index, expected)
    if totals["documents_submitted"] != expected["documents"]:
        raise AssertionError("Submitted document count differs from scope")
    actual_mapping = client.indices.get_mapping(index=index)[index]["mappings"]
    if int(actual_mapping["properties"]["values"].get("ignore_above", 2147483647)) < 32766:
        raise AssertionError("Restrictive values.ignore_above")
    keyword_defaults = {"index":True, "doc_values":True, "norms":False, "index_options":"docs"}
    for key, value in mapping["mappings"]["properties"]["values"].items():
        # Elasticsearch omits some explicitly supplied default parameters in GET
        # mapping. Compare their documented effective values, not JSON spelling.
        if actual_mapping["properties"]["values"].get(key, keyword_defaults.get(key)) != value:
            raise AssertionError("Effective values mapping differs")
    effective = client.indices.get_settings(index=index, include_defaults=True)[index]
    for group in (effective["settings"]["index"], effective.get("defaults", {}).get("index", {})):
        # Standard-index default is nonrestrictive (2^31-1 characters). Reject
        # thresholds below the maximum accepted term bytes, not its mere presence.
        if int(group.get("mapping", {}).get("ignore_above", 2147483647)) < 32766:
            raise AssertionError("Restrictive index-level ignore_above")
    client.indices.put_settings(index=index, settings={"index.blocks.write":True})
    report = {"compatibility":compatibility, "created_at_utc":datetime.now(timezone.utc).isoformat(),
              "elasticsearch":version, "index_uuid":effective["settings"]["index"]["uuid"],
              "actual":actual, "totals":totals, "elapsed_seconds":time.perf_counter()-started,
              "unresolved_bulk_errors":0, "error_log_sha256":sha256_file(manifest_path.with_suffix(".errors.jsonl")),
              "refresh_interval_restored":original_refresh, "write_blocked":True,
              "scope_note":"Single progressive correctness run; not an M5 benchmark"}
    manifest_path.write_text(json.dumps(report,indent=2,ensure_ascii=True)+"\n")
    return report
