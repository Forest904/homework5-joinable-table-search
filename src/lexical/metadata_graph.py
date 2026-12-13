"""Build and query the catalog's observed metadata graph."""

from contextlib import closing, contextmanager
from hashlib import sha256
from math import log2
import re
import sqlite3
import unicodedata
from urllib.parse import parse_qs, unquote, urlsplit
from uuid import uuid4

from src.lexical.generation import read_manifest
from src.lexical.indexes import parquet_rows

FILE = "metadata-kg.sqlite"
VERSION = "1"
WEIGHTS = {"article_link": 1.0, "shared_article": 0.5, "shared_header": 0.25}

SCHEMA = """
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE articles (article TEXT PRIMARY KEY, degree INTEGER NOT NULL);
CREATE TABLE tables (table_id TEXT PRIMARY KEY, article TEXT REFERENCES articles, source TEXT);
CREATE INDEX tables_article ON tables(article);
CREATE TABLE headers (header TEXT PRIMARY KEY, degree INTEGER NOT NULL);
CREATE TABLE table_headers (
    table_id TEXT REFERENCES tables, column_index INTEGER, header TEXT REFERENCES headers,
    original TEXT NOT NULL, PRIMARY KEY (table_id, column_index)
) WITHOUT ROWID;
CREATE TABLE links (
    table_id TEXT REFERENCES tables, column_index INTEGER, row_index INTEGER,
    position INTEGER, href TEXT, title TEXT, link_blue INTEGER, article TEXT REFERENCES articles,
    PRIMARY KEY (table_id, column_index, row_index, position)
) WITHOUT ROWID;
CREATE INDEX links_pair ON links(table_id, article) WHERE article IS NOT NULL;
"""


class IncompatibleGraph(ValueError):
    pass


def identity(path, manifest):
    return {
        "version": VERSION,
        "manifest_sha256": sha256((path / "manifest.json").read_bytes()).hexdigest(),
        "scope": manifest["input"]["scope"],
    }


def article_key(value, *, source=False):
    if not value or not value.strip():
        return None
    try:
        url = urlsplit(value.strip())
    except ValueError:
        return None
    if url.netloc.casefold() == "dbpedia.org" and url.scheme in ("http", "https"):
        if not url.path.startswith("/resource/"):
            return None
        title = url.path.removeprefix("/resource/")
    elif source or url.scheme not in ("", "http", "https"):
        return None
    elif url.netloc and url.netloc.casefold() not in ("en.wikipedia.org", "en.m.wikipedia.org"):
        return None
    elif url.path.startswith("/wiki/"):
        title = url.path.removeprefix("/wiki/")
    elif url.path in ("/mediawiki/index.php", "/w/index.php", "index.php"):
        title = parse_qs(url.query).get("title", [""])[0]
        return clean_title(title)
    elif url.netloc or url.path.startswith("/") or "/" in url.path:
        return None
    else:
        title = url.path
    return clean_title(unquote(title))


def clean_title(title):
    # Preserve case to avoid merging distinct article identities.
    return re.sub(r"[\s_]+", "_", unicodedata.normalize("NFC", title)).strip("_") or None


def table_rows(path):
    for row in parquet_rows(path / "catalog.parquet", ["table_id", "source"]):
        yield row["table_id"], article_key(row["source"], source=True), row["source"]


def header_rows(path):
    for row in parquet_rows(path / "columns.parquet", ["table_id", "column_index", "header"]):
        original = row["header"]
        if original:
            header = " ".join(unicodedata.normalize("NFKC", original).casefold().split())
            if header:
                yield row["table_id"], row["column_index"], header, original


def link_rows(path):
    fields = ["table_id", "column_index", "row_index", "cell_metadata"]
    for row in parquet_rows(path / "cells.parquet", fields):
        for position, link in enumerate(row["cell_metadata"]["rows"] or ()):
            yield (row["table_id"], row["column_index"], row["row_index"], position,
                   link["href"], link["title"], link["link_blue"], article_key(link["href"]))


def build_graph(path):
    manifest = read_manifest(path, hashes=True)
    metadata = identity(path, manifest)
    target = path / FILE
    temporary = path / f".{FILE}.{uuid4().hex}"
    try:
        with closing(sqlite3.connect(temporary)) as db:
            db.executescript(SCHEMA)
            with db:
                db.executemany("INSERT INTO tables VALUES (?, ?, ?)", table_rows(path))
                db.execute("INSERT INTO articles SELECT article, count(*) FROM tables "
                           "WHERE article IS NOT NULL GROUP BY article")
                db.executemany("INSERT INTO table_headers VALUES (?, ?, ?, ?)", header_rows(path))
                db.execute("INSERT INTO headers SELECT header, count(DISTINCT table_id) "
                           "FROM table_headers GROUP BY header")
                db.executemany("INSERT INTO links VALUES (?, ?, ?, ?, ?, ?, ?, ?)", link_rows(path))
                db.execute("INSERT OR IGNORE INTO articles SELECT DISTINCT article, 0 FROM links "
                           "WHERE article IS NOT NULL")
                counts = dict(db.execute("""
                    SELECT 'tables', count(*) FROM tables
                    UNION ALL SELECT 'articles', count(*) FROM articles
                    UNION ALL SELECT 'article_memberships', count(article) FROM tables
                    UNION ALL SELECT 'headers', count(*) FROM headers
                    UNION ALL SELECT 'header_memberships', count(*) FROM
                        (SELECT DISTINCT table_id, header FROM table_headers)
                    UNION ALL SELECT 'links', count(*) FROM links
                    UNION ALL SELECT 'unresolved_links', count(*) FROM links LEFT JOIN articles
                        USING (article) WHERE articles.degree IS NULL OR articles.degree = 0
                """))
                metadata.update({key: str(value) for key, value in counts.items()})
                db.executemany("INSERT INTO metadata VALUES (?, ?)", metadata.items())
            if (db.execute("PRAGMA integrity_check").fetchone() != ("ok",)
                    or db.execute("PRAGMA foreign_key_check").fetchone() is not None):
                raise ValueError("Invalid metadata graph")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return {"artifact": str(target), "identity": identity(path, manifest), "counts": counts}


@contextmanager
def open_graph(path, expected):
    artifact = path / FILE
    if not artifact.is_file():
        raise FileNotFoundError(artifact)
    with closing(sqlite3.connect(artifact.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        metadata = dict(db.execute("SELECT key, value FROM metadata"))
        if any(metadata.get(key) != value for key, value in expected.items()):
            raise IncompatibleGraph("Metadata graph belongs to a different snapshot or version")
        yield db


def relations(db, ids):
    marks = ",".join("?" for _ in ids)
    articles = {table: (article, degree) for table, article, degree in db.execute(f"""
        SELECT table_id, article, degree FROM tables JOIN articles USING (article)
        WHERE table_id IN ({marks})
    """, ids)}
    headers = {table: {} for table in ids}
    for table, header, degree, original in db.execute(f"""
        SELECT table_id, header, degree, min(original) FROM table_headers JOIN headers USING (header)
        WHERE table_id IN ({marks}) AND degree BETWEEN 2 AND 50
        GROUP BY table_id, header
    """, ids):
        headers[table][header] = degree, original
    links = {}
    targets = sorted({article for article, _ in articles.values()})
    if targets:
        target_marks = ",".join("?" for _ in targets)
        for table, article, href, row, column in db.execute(f"""
            SELECT table_id, article, href, row_index, column_index FROM links
            WHERE table_id IN ({marks}) AND article IN ({target_marks})
            ORDER BY table_id, article, row_index, column_index, position
        """, [*ids, *targets]):
            links.setdefault((table, article), {"href": href, "row": row, "column": column})
    return articles, headers, links


def pair_evidence(table, reference, articles, headers, links):
    left = articles.get(table)
    right = articles.get(reference)
    for origin, target in ((table, right), (reference, left)):
        if target and (link := links.get((origin, target[0]))):
            yield "article_link", target[0], target[1], {"link_from": origin, **link}
    if left and left == right:
        yield "shared_article", left[0], left[1], {}
    for header in sorted(headers[table].keys() & headers[reference].keys()):
        degree, original = headers[table][header]
        yield "shared_header", header, degree, {"header": original}


def neighborhood(db, table_id, *, include_headers=False):
    row = db.execute("""SELECT tables.article, articles.degree FROM tables
                        LEFT JOIN articles USING (article) WHERE table_id = ?""", (table_id,)).fetchone()
    if row is None:
        raise KeyError(table_id)
    article, degree = row
    peers = article_tables(db, article, 0, 8, exclude=table_id) if article else {"items": [], "more": False}
    links = db.execute("""SELECT links.article, articles.degree, count(*) FROM links
                          JOIN articles ON articles.article = links.article
                          WHERE links.table_id = ? AND links.article IS NOT NULL AND articles.degree > 0
                          GROUP BY links.article ORDER BY count(*) DESC, links.article LIMIT 11""",
                       (table_id,)).fetchall()
    headers = db.execute("""SELECT header, degree, min(original) FROM table_headers JOIN headers USING (header)
                            WHERE table_id = ? AND degree BETWEEN 2 AND 50
                            GROUP BY header ORDER BY degree, header LIMIT 9""",
                         (table_id,)).fetchall() if include_headers else []
    return {
        "article": {"id": article, "degree": degree} if article else None,
        "peers": peers["items"], "more_peers": peers["more"],
        "links": [{"id": name, "degree": tables, "count": count} for name, tables, count in links[:10]],
        "more_links": len(links) > 10,
        "headers": [{"id": name, "degree": tables, "label": original} for name, tables, original in headers[:8]],
        "more_headers": len(headers) > 8,
    }


def article_tables(db, article, offset, limit, *, exclude=""):
    ids = db.execute("""SELECT table_id FROM tables WHERE article = ? AND table_id != ?
                        ORDER BY table_id LIMIT ? OFFSET ?""", (article, exclude, limit + 1, offset)).fetchall()
    return {"items": [oid for (oid,) in ids[:limit]], "more": len(ids) > limit}


def rerank(db, candidates):
    """Return (table ID, explanation) from ordered (table ID, base score) pairs."""
    if not candidates:
        return []
    ids = [table for table, _ in candidates]
    graph = relations(db, ids)
    maximum = max(score for _, score in candidates)
    ranked = []
    for rank, (table, score) in enumerate(candidates, 1):
        evidence = {}
        for reference in ids[:5]:
            if table == reference:
                continue
            for kind, node, degree, detail in pair_evidence(table, reference, *graph):
                weight = WEIGHTS[kind] / max(1.0, log2(degree))
                evidence.setdefault((kind, node), {
                    "type": kind, "node": node, "degree": degree,
                    "reference_table_id": reference, "weight": weight, **detail,
                })
        bonus = 0.15 * min(1.0, sum(item["weight"] for item in evidence.values()))
        ranked.append((table, {
            "lexical_rank": rank, "bonus": bonus,
            "score": (score / maximum if maximum else 0.0) + bonus,
            "relations": list(evidence.values()),
        }))
    return sorted(ranked, key=lambda item: (-item[1]["score"], item[1]["lexical_rank"]))
