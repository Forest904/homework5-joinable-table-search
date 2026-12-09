# Codice per funzionalità

| Package | Contenuto |
|---|---|
| `data` | Reader JSONL, normalizzazione, estrazione, hash e risorse; builder M2 ritirato |
| `index` | Caricamento Elasticsearch, scope, posting paginate e verifica identità dell'indice |
| `search` | Contratti, MergeList e Brute Force V1 |
| `tables` | Schema/proiezione, verifica read-only del full e catalogo; vecchio builder ritirato |
| `query` | Selezioni grafiche, frequenze, motore V2 e servizio applicativo |
| `join` | Left join, anteprima ed export |

L'unica UI è `demo/explorer.py`. La demo V1 e il package `src/ui` sono ritirati; i controlli dell'indice condivisi dalla V2 sono in `src/index/identity.py`. Gli algoritmi V1 in `search` restano il riferimento scientifico, non un'alternativa di avvio.

`layout.py` risolve i nomi logici storici dei fingerprint nei nuovi percorsi. I manifest scientifici non sono riscritti. Non esistono copie o wrapper dei vecchi moduli piatti: import e comandi correnti sono aggiornati. [Mappa di migrazione](../docs/guides/module-migration.json); il commit `7f9e230` conserva la struttura precedente.

Partire dalla [guida breve](../docs/TEAM_BRIEF.md), poi leggere soltanto il package su cui si lavora. Nessun package avvia elaborazioni o servizi all'importazione.
