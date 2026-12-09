> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# Architettura — baseline da validare

Stato corrente dell'8 dicembre 2026: motore validato in M3/M4, preparazione/pilot M5 revisionati e app M6 implementata. Le descrizioni temporali successive documentano le rispettive fasi storiche. Annotazioni e campagna estesa M5 rimangono aperte. Percorso di passaggio e ambiente di discussione V2 in `docs/archive/HANDOFF.md` e `docs/guides/codex_browser.md`; stato V2 successivo in `docs/v2/BASELINE_V1.md`.
Fonte dei requisiti: PRD.md. Utilizzo di Elasticsearch confermato dal gruppo il 5 dicembre 2026 (vedere `docs/decisions.md`).

App M6 implementata: `demo/app.py` chiama `src/demo_search.py` e `src.mergelist.rank_all`. Top-k e ranking completo condividono il ciclo di conteggio esatto, senza algoritmo duplicato nella UI; Brute Force resta indipendente. Il PIT della ricerca viene chiuso prima della consultazione, poi ogni lettura differita verifica UUID/blocco scrittura dell'indice fisico immutabile. Il server ascolta solo 127.0.0.1. Dettagli, metriche separate e test in `docs/guides/demo.md`; nessuna modifica ai dati o al mapping.

Preparazione M5 (7 dicembre): `experiments/effectiveness.py` seleziona query e prepara/importa annotazioni senza cambiare il motore; `efficiency.py` prepara copie sperimentali esatte degli scope BF e orchestra le misure; `plot_m5.py` legge aggregati reali per SVG/PNG. Costi di preparazione, indicizzazione storica e ricerca rimangono separati. Protocollo in `docs/v1/experimental_protocol.md`; run costosi e giudizi ancora attesi, nessun arricchimento V2 implementato.

Aggiornamento M4 del 6 dicembre: validazione prevista completata con 132 test superati, incluse cinque integrazioni. Posting reali oltre 10k, snapshot stabile durante modifiche e confronti manuali/casuali/reali verificati senza cambiare architettura o codice applicativo. Matrice di copertura e limiti in [validation.md](validation.md); le descrizioni M3 sotto mantengono il contesto della progressione.

```mermaid
flowchart TD
  A[Mentor JSONL] --> B[Python streaming e preprocessing]
  B --> C[Parquet]
  C --> D[DuckDB]
  D --> E[Matplotlib / Jupyter]
  C --> F[Elasticsearch]
  F --> G[MergeList Python]
  C --> H[Brute Force Python]
  G --> I[Pytest / esperimenti]
  H --> I
  G --> J[Streamlit]
```

Un documento = una colonna non vuota; `values` è keyword. Recuperare tutti i match per ciascun valore distinto; contare in Python, senza BM25. L'interfaccia backend per le posting list è indipendente dall'algoritmo. Motore e indice M3 sono implementati e verificati su fixture, campione M1, 10k, 100k e full: 2.355.380 documenti e 25.174.440 appartenenze riconciliati con M2 il 6 dicembre 2026. Mapping alleggerito, limiti dei termini e ID, paginazione PIT e riconciliazione sono verificati sugli scope eseguiti; 8 query full senza discrepanze con Brute Force. M3 completata; validazione sistematica ulteriore in M4.

`src/postings.py` mantiene un PIT unico per query e recupera solo ID con term filter e `search_after`; `src/mergelist.py` conta in Python e seleziona con heap, poi richiede i metadati finali. `src/brute_force.py` calcola intersezioni indipendenti sui Parquet. Le fasi della ricerca hanno timer disgiunti e log JSONL; caricamenti e test progressivi sono orchestrati da `src/m3.py`. Contratti, evidenze e limiti in `docs/v1/search.md`.

## Pipeline M2 (corpus completo verificato il 6 dicembre 2026)

`src.dataset_reader` legge JSONL rigoroso in streaming, con provenienza per riga. `src.column_extractor` riusa la validazione strutturale di M1 e applica `src.preprocessing` alle celle non header. `src.pipeline` scrive colonne e diagnostici in Parquet con schemi Arrow espliciti e batch limitati; DuckDB individua gli ID globalmente duplicati, esclude tutte le occorrenze in conflitto e riconcilia gli artefatti finali. Le colonne vuote rimangono nel Parquet, mentre record invalidi restano in `tables.parquet` e `rejections.jsonl`.

`analysis.generate_statistics` calcola aggregati e document frequency direttamente dai Parquet con DuckDB, scrivendo su disco; Matplotlib riceve solo dati aggregati per G01–G07. I notebook leggono artefatti prodotti dalle CLI. Il campione e il corpus completo hanno directory distinte. I run compatibili sono riusati dopo verifica degli hash, quelli incompleti o incompatibili non vengono sovrascritti. Schemi, comandi, risorse e limiti in `docs/v1/processing.md`; run completo revisionato: 550.271 tabelle, 2.469.387 colonne, 9.357.185 valori distinti, zero esclusioni. La posting massima `Turnout`, 341.216 colonne, è stata recuperata integralmente nello smoke full M3; dettagli in `docs/v1/search.md`.
