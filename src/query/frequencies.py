"""Query-only document frequencies: full Parquet or the exact immutable index."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from src.data.artifacts import sha256_file
from src.index.postings import require_complete


@dataclass(frozen=True)
class Frequencies:
    documents: int
    values: dict[str, int]

    def validate(self, terms: tuple[str, ...]) -> None:
        if type(self.documents) is not int or self.documents < 0 or set(self.values) != set(terms):
            raise ValueError('Frequenze incomplete o numero documenti non valido.')
        if any(type(df) is not int or not 0 <= df <= self.documents for df in self.values.values()):
            raise ValueError('Document frequency fuori intervallo.')


class ParquetFrequencies:
    """Verify once, retain only the query frequencies, guard file identity per read."""
    def __init__(self, path: Path, summary: Path, m2_sha256: str):
        self.path, self.summary = path.resolve(), summary.resolve()
        self._identity = self._stats()
        meta = json.loads(summary.read_text(encoding='utf-8'))
        if meta['scope'] != 'full' or meta['compatibility']['processing_manifest_sha256'] != m2_sha256:
            raise ValueError('Le frequenze non appartengono alla baseline M2 full.')
        digests = [digest for name, digest in meta['artifact_sha256'].items()
                   if Path(name.replace('\\', '/')).name == 'values.parquet']
        schema = pa.schema([('value', pa.string()), ('document_frequency', pa.int64())])
        if (len(digests) != 1 or sha256_file(path) != digests[0]
                or not pq.read_schema(path).equals(schema)):
            raise ValueError('Parquet delle frequenze modificato o incompatibile.')
        self.documents = meta['totals']['nonempty_columns']
        from collections import OrderedDict
        from threading import RLock
        self._cache = OrderedDict()
        self._cache_bytes = 0
        self._lock = RLock()
        self._guard()

    def _stats(self):
        return tuple((p.stat().st_size, p.stat().st_mtime_ns) for p in (self.path, self.summary))

    def _guard(self):
        if self._stats() != self._identity:
            raise ValueError('Artefatto frequenze cambiato: riaprire la versione verificata.')

    def lookup(self, terms: tuple[str, ...]) -> Frequencies:
        with self._lock:
            return self._lookup(terms)

    def _lookup(self, terms: tuple[str, ...]) -> Frequencies:
        """Keep at most 4096 query frequencies / 1 MiB of UTF-8 keys, no postings."""
        self._guard()
        missing = tuple(sorted(set(terms) - self._cache.keys()))
        rows = []
        if missing:
            with duckdb.connect(config={'memory_limit': '128MB', 'threads': '1'}) as connection:
                connection.register('query_terms', pa.table({'value': list(missing)}, schema=pa.schema([('value', pa.string())])))
                rows = connection.execute('SELECT v.value, v.document_frequency FROM read_parquet(?) v '
                                          'JOIN query_terms q ON q.value = v.value', [str(self.path)]).fetchall()
        frequencies = dict.fromkeys(terms, 0)
        frequencies.update((term, self._cache[term]) for term in terms if term in self._cache)
        if len({v for v, _ in rows}) != len(rows):
            raise ValueError('Valori duplicati nel Parquet delle frequenze.')
        frequencies.update(rows)
        result = Frequencies(self.documents, frequencies)
        result.validate(terms)
        self._guard()
        for term, df in frequencies.items():
            if term in self._cache:
                self._cache.move_to_end(term)
            else:
                self._cache[term] = df
                self._cache_bytes += len(term.encode('utf-8'))
            while len(self._cache) > 4096 or self._cache_bytes > 1024**2:
                removed, _ = self._cache.popitem(last=False)
                self._cache_bytes -= len(removed.encode('utf-8'))
        return result


def index_frequencies(client, index: str, terms: tuple[str, ...], documents: int) -> Frequencies:
    """Only on an index whose UUID/write block is checked by the caller before/after.

    Counts are exact document frequencies, never aggregations used for scoring.
    Full uses the existing values.parquet instead; subscope counts prevent full-df leakage.
    """
    values = {}
    for term in terms:
        response = client.count(index=index, query={'term': {'values': term}})
        require_complete(response)
        values[term] = response['count']
    result = Frequencies(documents, values)
    result.validate(terms)
    return result
