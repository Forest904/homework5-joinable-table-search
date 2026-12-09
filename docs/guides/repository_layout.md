# Struttura corrente e pulizia autorizzata

L'app è solo V2. [Avvio](quickstart.md), [dati da trasferire](share_data.md), [struttura del codice](../../src/README.md).

- `src/data/`: lettura, normalizzazione, estrazione e utilità di hash/risorse. Nessun builder M2.
- `src/tables/`: schema/proiezione, verifica degli artefatti esistenti e catalogo. Nessun builder dipendente da output ritirati.
- `src/index/`: lettura delle colonne conservate, indicizzazione autorizzata e posting. La selezione delle tabelle deriva dagli ID distinti in columns, senza diagnostica tabelle separata.
- `src/search/`, `query/`, `join/`: contratti scientifici, motore attuale e arricchimento.
- `analysis/diagnostics/`: controlli mirati; `analysis/notebooks/`: esplorazioni ancora utilizzabili.
- `experiments/`: contratti M5, aggregazione di risultati già misurati e finalizzazione dei giudizi esistenti. Runner di copie 10k/100k e nuova preparazione da sample ritirati.
- `scripts/`: check offline, setup, pacchetto di trasferimento e strumenti ancora supportati.

Eliminati i Parquet diversi dai quattro canonici elencati nella [guida persistenza](explorer.md), comprese copie di sviluppo, vecchi sample/pilot e cache M5. Query, pacchetti annotatori, giudizi e metadati dei run restano conservati. Sono eliminati anche builder, generatori, test e runner che richiedevano quei file; non vengono sostituiti con fallback o rigenerazioni.

`results/figures/overview/` è **immutabile**, inclusi PNG, SVG, HTML e manifest. Rimossi i vecchi grafici full/sample e il renderer per rigenerare overview. Aggregati JSON e riepiloghi sorgente restano conservati come provenienza.

Storia e step V1 restano in `docs/v1/`; i manifest originali non vengono riscritti per fingere che i run passati producessero solo i file odierni. Codice ritirato e primo riordino sono recuperabili in Git (commit `b6d4f5a` e precedenti). [Mappa di migrazione storica](module-migration.json).

L'inventario delle rimozioni e gli hash overview sono in [audit cleanup](../../results/validation/parquet-cleanup.json). Lo stato e gli esiti correnti stanno soltanto in [STATE](../v2/STATE.md).
