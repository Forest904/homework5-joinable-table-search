# Homework 5 — Joinable Table Search

MergeList esplicito sul dataset Mentor Tables, con Elasticsearch come backend Lucene. Consegna: **13 dicembre 2026, ore 18:00**.

La V1 resta la baseline scientifica: matching esatto su distinti normalizzati e ranking overlap/ID. La V2 aggiunge catalogo Parquet, selezione grafica, ranking per tabella e anteprima left join. Raw, M2, indici e risultati V1 sono conservati.

**L'unica interfaccia attuale è il Table Explorer V2:** `demo/explorer.py`, porta **8502**, scope **full**. Seguire [Avvio V2](docs/guides/quickstart.md), anche quando il setup è affidato a un agente AI. La vecchia UI V1 è stata eliminata.

**Il clone Git non basta per visualizzare il dataset.** Occorre trasferire dal gruppo l'intero pacchetto `data/processed/v2/v1/full/`: `full_tables.parquet`, `catalog.parquet`, `manifest.json`, `validation.json`. Le sole colonne M2 non abilitano la visualizzazione. Per i candidati occorrono inoltre frequenze full e indice Elasticsearch esistente compatibile; dettagli nella guida. Non rigenerare dati o indici come passo di setup.

## Da dove iniziare

- **Per i colleghi:** [il progetto in tre minuti](docs/TEAM_BRIEF.md) e [grafici spiegati](results/figures/overview/index.html).
- [Stato operativo V2](docs/v2/STATE.md): incarico corrente, verifiche e prossima azione.
- [AGENTS](AGENTS.md): regole essenziali e percorso di lettura mirato per gli agenti.
- [Indice](docs/README.md): specifiche, evidenze e documentazione V1 completa.
- [Avvio locale](docs/guides/quickstart.md): ambiente e servizio Elasticsearch.
- [Query e ricerca](docs/guides/query_builder.md), [risultati e join](docs/guides/results_join.md): uso dell’app V2 e comandi di verifica.

L’Explorer è in `demo/explorer.py`, su porta 8502; usa direttamente il full. I comandi sono mantenuti nelle guide, senza copie operative in questo indice. L’app non avvia Docker o costruzioni automaticamente. Per risultati scientifici e limiti consultare i rapporti pertinenti, senza confondere correttezza, efficacia semantica e prestazioni.

## Dati e struttura

M2 conserva 550.271 tabelle e 2.469.387 colonne, di cui 2.355.380 non vuote. Un clone Git non include raw, Parquet, indici o pacchetti privati; l’[inventario](docs/artifacts.md) ne documenta i percorsi. Non rigenerarli per aprire il progetto.

Sono mantenuti soltanto i quattro Parquet canonici: **columns full, full_tables full, catalog full e values full**. Altri Parquet, copie sample/pilot e relativi builder/runner sono ritirati. La [galleria overview](results/figures/overview/index.html) è immutabile; vecchi grafici full/sample rimossi. Gli step e i contratti scientifici V1 restano consultabili.

Logica in [`src/`](src/README.md), suddivisa per funzionalità; UI in `demo/`, test in `tests/`, configurazioni in `config/`, notebook/statistiche/diagnosi in [`analysis/`](analysis/README.md), comandi in [`scripts/`](scripts/README.md) ed esperimenti in `experiments/`. [Dati](data/README.md) e [risultati](results/README.md) hanno mappe dedicate. Specifiche correnti in `docs/v2/`, baseline in `docs/v1/`, guide in `docs/guides/`, materiale storico in `docs/archive/`.

Repository: [lucese001/homework5-joinable-table-search](https://github.com/lucese001/homework5-joinable-table-search). Stato e autorizzazioni Git sono registrati in STATE; PRD e roadmap nella root sono semplici rimandi alle versioni.
