# Homework 5 — Joinable Table Search

MergeList esplicito sul dataset Mentor Tables, con Elasticsearch come backend Lucene. Consegna: **13 dicembre 2026, ore 18:00**.

La V1 resta la baseline scientifica: matching esatto su distinti normalizzati e ranking overlap/ID. La V2 aggiunge catalogo Parquet, selezione grafica, ranking per tabella e anteprima left join. Raw, M2, indici e risultati V1 sono conservati.

## Da dove iniziare

- **Per i colleghi:** [il progetto in tre minuti](docs/TEAM_BRIEF.md) e [grafici spiegati](results/figures/overview/index.html).
- [Stato operativo V2](docs/v2/STATE.md): incarico corrente, verifiche e prossima azione.
- [AGENTS](AGENTS.md): regole essenziali e percorso di lettura mirato per gli agenti.
- [Indice](docs/README.md): specifiche, evidenze e documentazione V1 completa.
- [Avvio locale](docs/guides/quickstart.md): ambiente e servizio Elasticsearch.
- [Query e ricerca](docs/guides/query_builder.md), [risultati e join](docs/guides/results_join.md): uso dell’app V2 e comandi di verifica.
- [Demo V1](docs/guides/demo.md): applicazione originale su porta 8501.

L’Explorer è in `demo/explorer.py`, su porta 8502; usa direttamente il full. I comandi sono mantenuti nelle guide, senza copie operative in questo indice. L’app non avvia Docker o costruzioni automaticamente. Per risultati scientifici e limiti consultare i rapporti pertinenti, senza confondere correttezza, efficacia semantica e prestazioni.

## Dati e struttura

M2 conserva 550.271 tabelle e 2.469.387 colonne, di cui 2.355.380 non vuote. Un clone Git non include raw, Parquet, indici o pacchetti privati; l’[inventario](docs/artifacts.md) ne documenta i percorsi. Non rigenerarli per aprire il progetto.

Logica in [`src/`](src/README.md), suddivisa per funzionalità; UI in `demo/`, test in `tests/`, configurazioni in `config/`, notebook/statistiche/diagnosi in [`analysis/`](analysis/README.md), comandi in [`scripts/`](scripts/README.md) ed esperimenti in `experiments/`. [Dati](data/README.md) e [risultati](results/README.md) hanno mappe dedicate. Specifiche correnti in `docs/v2/`, baseline in `docs/v1/`, guide in `docs/guides/`, materiale storico in `docs/archive/`.

Repository: [lucese001/homework5-joinable-table-search](https://github.com/lucese001/homework5-joinable-table-search). Stato e autorizzazioni Git sono registrati in STATE; PRD e roadmap nella root sono semplici rimandi alle versioni.
