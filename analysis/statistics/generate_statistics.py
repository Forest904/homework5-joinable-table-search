"""M2 exact DuckDB profiling and Matplotlib G01-G07 for one declared corpus/scope."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import time

import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import yaml

from src.data.pipeline import connect_analytics, reconcile, resource_snapshot, sha256_file


def _power_edges(maximum: int) -> list[int]:
    edges = [0, 1]
    while edges[-1] <= maximum:
        edges.append(edges[-1] * 2)
    return edges


def _distribution(connection, query: str, column: str) -> dict:
    row = connection.execute(f'''SELECT count({column}), min({column}), avg({column}),
        quantile_cont({column}, 0.5), quantile_cont({column}, 0.95), max({column})
        FROM ({query})''').fetchone()
    return dict(zip(("n", "min", "mean", "median", "p95", "max"), row))


def _histogram(connection, query: str, edges: list[float]) -> list[dict]:
    """Count [lower, upper) classes exactly; final upper is strictly above max."""
    connection.execute("CREATE OR REPLACE TEMP TABLE bins (lower DOUBLE, upper DOUBLE)")
    connection.executemany("INSERT INTO bins VALUES (?, ?)", list(zip(edges, edges[1:])))
    rows = connection.execute(f'''SELECT b.lower, b.upper, count(x.value)
        FROM bins b LEFT JOIN ({query}) x ON x.value >= b.lower AND x.value < b.upper
        GROUP BY b.lower, b.upper ORDER BY b.lower''').fetchall()
    result = [dict(lower=lo, upper=hi, count=n) for lo, hi, n in rows]
    expected = connection.execute(f"SELECT count(value) FROM ({query})").fetchone()[0]
    if sum(row["count"] for row in result) != expected:
        raise AssertionError("Histogram classes lost data")
    return result


def _plot_histogram(ax, rows: list[dict], xlabel: str, *, log_y: bool = False) -> None:
    labels = ["1 (100%)" if r["lower"] == 1 and r["upper"] == math.nextafter(1.0, math.inf)
              else f"[{r['lower']:g}, {r['upper']:g})" for r in rows]
    ax.bar(range(len(rows)), [r["count"] for r in rows], width=0.85)
    ax.set_xticks(range(len(rows)), labels, rotation=55, ha="right", fontsize=8)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Numero di osservazioni")
    if log_y and any(r["count"] for r in rows):
        ax.set_yscale("log")
    ax.grid(axis="y", alpha=0.2)


def generate_statistics(
    run: Path, statistics: Path, figures: Path, *, memory_limit: str = "512MB", threads: int = 2,
) -> dict:
    """Verify processing artifacts, aggregate on disk and save raw bins + SVG/PNG.

    The logical posting lengths here are document frequencies in the Parquet
    corpus under analysis; no Elasticsearch index or ranking is used.
    """
    run, statistics, figures = run.resolve(), statistics.resolve(), figures.resolve()
    manifest_path = run / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name, digest in manifest["artifact_sha256"].items():
        if sha256_file(run / name) != digest:
            raise ValueError(f"Processing artifact changed: {name}")
    compatibility = {"processing_manifest_sha256": sha256_file(manifest_path),
        "script_sha256": sha256_file(Path(__file__)), "matplotlib": matplotlib.__version__,
        "duckdb": duckdb.__version__, "memory_limit": memory_limit, "threads": threads,
        "figures": str(figures)}
    summary_path = statistics / "summary.json"
    if statistics.exists() or figures.exists():
        if summary_path.exists():
            old = json.loads(summary_path.read_text(encoding="utf-8"))
            if old["compatibility"] == compatibility and all(
                sha256_file(Path(path)) == digest for path, digest in old["artifact_sha256"].items()
            ):
                print(f"Reused statistics: {statistics}", flush=True)
                return old
        raise FileExistsError("Existing incompatible/incomplete statistics or figures; choose new directories")
    raw_root = Path("data/raw").resolve()
    for destination in (statistics, figures):
        if destination == raw_root or raw_root in destination.parents or destination == run:
            raise ValueError("Statistics cannot replace raw or processing artifacts")
    statistics.mkdir(parents=True)
    figures.mkdir(parents=True)
    started = time.perf_counter()
    resources_before = resource_snapshot()
    distributions, histograms, outputs = {}, {}, []
    scope = manifest["compatibility"]["scope"]
    label = "Campione reale M1, seed 42" if scope == "sample" else "Corpus completo" if scope == "full" else scope
    with connect_analytics(statistics / "duckdb-temp", memory_limit, threads) as connection:
        totals = reconcile(connection, run / "columns.parquet", run / "tables.parquet")
        if any(totals[key] != manifest["totals"][key] for key in totals):
            raise AssertionError("Processing totals changed")
        connection.execute('''CREATE VIEW table_metrics AS
            SELECT t.line_number, t.table_id, t.row_count, t.column_count,
                   sum(c.header_count)::BIGINT AS header_count,
                   sum(c.null_count)::BIGINT AS null_count,
                   sum(c.non_null_count)::BIGINT AS non_null_count,
                   sum(c.distinct_count)::BIGINT AS distinct_memberships,
                   sum(c.null_count)::DOUBLE / nullif(sum(c.null_count + c.non_null_count), 0) AS null_fraction
            FROM checked_tables t JOIN checked_columns c USING (table_id)
            WHERE t.accepted GROUP BY t.line_number, t.table_id, t.row_count, t.column_count''')
        for name, query in (
            ("table_metrics", "SELECT * FROM table_metrics"),
            ("values", '''SELECT value, count(*)::BIGINT AS document_frequency
                           FROM (SELECT unnest(values) AS value FROM checked_columns)
                           GROUP BY value'''),
            ("issues", '''SELECT issue, count(*)::BIGINT AS tables
                          FROM (SELECT unnest(issues) issue FROM checked_tables) GROUP BY issue'''),
            ("column_count_distribution", '''SELECT column_count, count(*)::BIGINT AS tables
                           FROM table_metrics GROUP BY column_count ORDER BY column_count'''),
        ):
            path = statistics / (name + ".parquet")
            connection.execute(f"COPY ({query}) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)", [str(path)])
            outputs.append(path)
        connection.read_parquet(str(statistics / "values.parquet")).create_view("value_frequencies")
        vocabulary, memberships, max_df = connection.execute('''SELECT count(*), coalesce(sum(document_frequency),0),
            coalesce(max(document_frequency),0) FROM value_frequencies''').fetchone()
        if memberships != totals["distinct_memberships"] or max_df > totals["nonempty_columns"]:
            raise AssertionError("Document frequencies fail membership reconciliation")
        totals.update(vocabulary_size=vocabulary, max_document_frequency=max_df,
                      empty_columns=totals["columns"] - totals["nonempty_columns"])
        specifications = {
            "rows_per_table": ("SELECT row_count AS value FROM table_metrics", "Righe fisiche / tabella"),
            "columns_per_table": ("SELECT column_count AS value FROM table_metrics", "Colonne / tabella"),
            "nulls_per_table": ("SELECT null_count AS value FROM table_metrics", "Nulli non header / tabella"),
            "distinct_per_column": ("SELECT distinct_count AS value FROM checked_columns", "Valori distinti / colonna (incluse vuote)"),
            "posting_length": ("SELECT document_frequency AS value FROM value_frequencies", "Colonne / valore distinto (document frequency)"),
            "null_fraction": ("SELECT null_fraction AS value FROM table_metrics WHERE null_fraction IS NOT NULL", "Quota nulli sulle posizioni non header"),
            "uniqueness": ("SELECT distinct_count::DOUBLE / non_null_count AS value FROM checked_columns WHERE non_null_count > 0", "Distinti / valori non nulli (colonne non vuote)"),
        }
        for name, (query, _) in specifications.items():
            distributions[name] = _distribution(connection, query, "value")
            maximum = distributions[name]["max"] or 0
            edges = ([i / 10 for i in range(11)] + [math.nextafter(1.0, math.inf)]
                     if name in {"null_fraction", "uniqueness"} else _power_edges(math.ceil(maximum)))
            histograms[name] = _histogram(connection, query, edges)
        top_values = [dict(value=value, document_frequency=count) for value, count in connection.execute('''
            SELECT value, document_frequency FROM value_frequencies
            ORDER BY document_frequency DESC, value ASC LIMIT 20''').fetchall()]
        totals["undefined_null_fraction_tables"] = totals["accepted_tables"] - distributions["null_fraction"]["n"]
        totals["undefined_uniqueness_columns"] = totals["empty_columns"]
        issues = dict(connection.execute("SELECT issue, tables FROM read_parquet(?) ORDER BY issue",
                                         [str(statistics / "issues.parquet")]).fetchall())
        width_counts = connection.execute('''SELECT column_count, count(*) FROM table_metrics
            GROUP BY column_count ORDER BY column_count LIMIT 51''').fetchall()
    # Plot aggregated data only: never load all column values into Python/Pandas.
    footer = (f"{label}; tabelle valide N={totals['accepted_tables']:,}; colonne N={totals['columns']:,}\n"
              f"trim-case-sensitive-v1; input SHA-256 {manifest['input_sha256'][:12]}; "
              "statistiche limitate ai record accettati")

    def save(fig, name: str, title: str) -> None:
        fig.suptitle(title, fontsize=13)
        fig.text(0.01, 0.01, footer, fontsize=7)
        fig.tight_layout(rect=(0, 0.08, 1, 0.94))
        for extension in ("svg", "png"):
            path = figures / f"{name}.{extension}"
            fig.savefig(path, dpi=150)
            outputs.append(path)
        plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    rows = histograms["rows_per_table"]
    _plot_histogram(axes[0], rows, specifications["rows_per_table"][1])
    n = distributions["rows_per_table"]["n"]
    cumulative = 0
    xs, ys = [], []
    for row in rows:
        cumulative += row["count"]
        xs.append(row["upper"])
        ys.append(cumulative / n if n else 0)
    axes[1].plot(xs, ys, marker="o")
    axes[1].set(xlabel="Limite superiore esclusivo delle classi (righe)", ylabel="Frazione cumulata", ylim=(0, 1.02),
                title="ECDF valutata ai limiti delle classi")
    save(fig, "G01_rows", "G01 — Righe fisiche per tabella")
    for name, identifier, title in (
        ("columns_per_table", "G02_columns", "G02 — Colonne per tabella (classi disgiunte)"),
        ("distinct_per_column", "G04_cardinality", "G04 — Cardinalità delle colonne, incluse vuote"),
        ("uniqueness", "G05_uniqueness", "G05 — Unicità nelle colonne non vuote"),
        ("posting_length", "G06_postings", "G06 — Lunghezza delle posting list logiche nel corpus analizzato"),
    ):
        fig, ax = plt.subplots(figsize=(9, 5))
        if name == "columns_per_table" and len(width_counts) <= 50:
            ax.bar(range(len(width_counts)), [row[1] for row in width_counts])
            ax.set_xticks(range(len(width_counts)), [str(row[0]) for row in width_counts], rotation=55)
            ax.set(xlabel="Numero di colonne per tabella", ylabel="Numero di tabelle")
        else:
            _plot_histogram(ax, histograms[name], specifications[name][1], log_y=name == "posting_length")
        save(fig, identifier, title)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, name in zip(axes, ("nulls_per_table", "null_fraction")):
        _plot_histogram(ax, histograms[name], specifications[name][1])
    save(fig, "G03_nulls", f"G03 — Nulli: esclusi {totals['undefined_null_fraction_tables']} denominatori nulli dalla quota")
    fig, ax = plt.subplots(figsize=(10, 7))
    ordered = list(reversed(top_values))
    ax.barh(range(len(ordered)), [row["document_frequency"] for row in ordered])
    labels = [row["value"].replace("\n", " ")[:60] for row in ordered]
    ax.set_yticks(range(len(ordered)), labels, fontsize=8)
    ax.set_xlabel("Numero di colonne distinte contenenti il valore")
    save(fig, "G07_frequent_values", "G07 — I 20 valori più frequenti (etichette abbreviate a 60 caratteri)")
    raw = statistics / "aggregates.json"
    raw.write_text(json.dumps({"distributions": distributions, "histograms": histograms,
                               "top_values": top_values}, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    outputs.append(raw)
    summary = {"compatibility": compatibility, "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": scope, "provenance": manifest["compatibility"]["provenance"],
        "input_sha256": manifest["input_sha256"], "totals": totals, "issues": issues,
        "distributions": distributions, "top_values": top_values,
        "elapsed_seconds": time.perf_counter() - started,
        "resources_before": resources_before, "resources_after": resource_snapshot(),
        "processing_manifest": str(manifest_path), "processing_elapsed_seconds": manifest["elapsed_seconds"],
        "limitations": ["Only accepted records contribute to distributions; rejected records remain in tables.parquet and rejections.jsonl.",
                        "Sample document frequencies are not full-corpus posting lengths.",
                        "No Elasticsearch index was created. Long keyword values are retained and explicitly reported.",
                        "Uncontrolled single-run elapsed times are not experimental benchmarks.",
                        "G08 optional hexbin deferred; G01 ECDF shown only at histogram boundaries.",
                        "Histogram intervals are left-closed, right-open; exact 100% has a separate final interval."],
        "artifact_sha256": {str(path): sha256_file(path) for path in outputs}}
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    print(f"Statistics and 7 SVG/PNG figure pairs saved: {statistics}, {figures}", flush=True)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/settings.yaml"))
    parser.add_argument("--mode", choices=("sample", "full"), default="sample")
    parser.add_argument("--run", type=Path)
    parser.add_argument("--statistics", type=Path)
    parser.add_argument("--figures", type=Path)
    args = parser.parse_args()
    config = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    result = generate_statistics(
        args.run or Path(config["processing"]["output_root"]) / args.mode,
        args.statistics or Path(config["results"]["statistics"]) / "m2" / args.mode,
        args.figures or Path(config["results"]["figures"]) / "m2" / args.mode,
        memory_limit=config["processing"]["duckdb_memory_limit"],
        threads=config["processing"]["duckdb_threads"])
    print(json.dumps({"scope": result["scope"], "totals": result["totals"]}, indent=2))


if __name__ == "__main__":
    main()
