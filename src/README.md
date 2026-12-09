# Codice per funzionalità

| Package | Contenuto |
|---|---|
| `data` | Reader JSONL, normalizzazione, estrazione colonne e pipeline M2 |
| `index` | Caricamento Elasticsearch, scope e posting paginate |
| `search` | Contratti, MergeList e Brute Force V1 |
| `tables` | Schema, builder/audit delle tabelle complete e catalogo |
| `query` | Selezioni grafiche, frequenze, motore V2 e servizio applicativo |
| `join` | Left join, anteprima ed export |
| `ui` | Servizio della demo V1; le pagine Streamlit sono in `demo/` |

`layout.py` risolve i nomi logici storici dei fingerprint nei nuovi percorsi. I manifest scientifici non sono riscritti. Non esistono copie o wrapper dei vecchi moduli piatti: import e comandi correnti sono aggiornati. [Mappa di migrazione](../docs/guides/module-migration.json); il commit `7f9e230` conserva la struttura precedente.

Partire dalla [guida breve](../docs/TEAM_BRIEF.md), poi leggere soltanto il package su cui si lavora. Nessun package avvia elaborazioni o servizi all'importazione.
