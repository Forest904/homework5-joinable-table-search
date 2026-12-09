# Stato operativo — 9 dicembre 2026

## Incarico corrente

**Milestone in pausa.** Pulizia autorizzata conclusa: mantenuti soltanto i quattro Parquet canonici (columns full, full_tables full, catalog full, values full). Catalogo confermato dall'utente; `results/figures/overview/` immutabile. [Avvio V2](../guides/quickstart.md), [inventario](../artifacts.md), [struttura corrente](../guides/repository_layout.md).

Baseline precedente: `b6d4f5a`. Commit e push su `main` di pulizia, confronto catalogo e pacchetto di trasferimento autorizzati esplicitamente dall'utente; le milestone restano in pausa.

## Stato verificato

- Eliminati 22 Parquet obsoleti (diagnostica tabelle, aggregati ausiliari, copie sample/pilot/fixture e baseline M5 10k/100k) e 28 figure full/sample. Rimossi circa 205,67 MB di questi payload. I 16 file overview sono byte-identici agli hash iniziali; quattro Parquet canonici invariati. [Audit](../../results/validation/parquet-cleanup.json).
- Ritirati builder M2 e V2 dipendenti dagli intermedi rimossi, generatori statistici e renderer overview, runner di preparazione/copie M5, vecchio lookup su pilot, notebook statistico e notebook indice vuoto/TODO. Gli step e i contratti V1, manifest e risultati storici restano conservati; il codice ritirato si recupera in Git.
- `src/data/artifacts.py` conserva hash/telemetria. `src/tables/full_tables.py` è read-only; non ha più CLI build/audit. L'indicizzazione autorizzata usa solo columns conservato: selezione seed 42 derivata dagli ID distinti, hash 10k identico al manifest M3 originale. Nessuna indicizzazione eseguita.
- Test UI e schema scrivono soltanto fixture temporanee full/catalogo. Test algoritmici indipendenti e finalizzazione dei giudizi M5 conservati; ritirati test dei builder, copie e sample eliminati. **227 offline superati, 4 integrazioni deselezionate, zero errori/fallimenti/saltati, 29,45 s; pip check riuscito.**
- Explorer reale full verificato in un processo nuovo: 10 risultati iniziali, zero errori. Nessun servizio riavviato, ricerca candidati live, raw scan, modifica dell'indice o pulizia semantica dei dati.
- Il confronto già concluso misura prima pagina lato server: mediana 8,50 s con catalogo, 10,26 s proiettando il full (+20,6%). Due processi per modalità, cache OS non controllata; il prototipo non ricostruisce distinct_count globale. [Evidenza](../../results/validation/catalog-source-comparison.json). Non ripeterlo automaticamente.
- [Guida trasferimento](../guides/share_data.md) e `scripts/package_app_data.py` aggiornati: ZIP dei quattro Parquet e provenienza (9 file, circa 1,27 GB), guida e checksum inclusi. Archivio reale non creato: comando lungo affidato all'utente. Snapshot Elasticsearch separato ancora da predisporre; indice misurato 866.183.791 byte, non dimensione di uno snapshot esportato.
- Unico `requirements.txt`, Python 3.12; installazione Linux non verificata. V1 M5 e presentazione restano aperte; i runner legacy sono ritirati, quindi una nuova campagna richiederà comandi ripianificati. Giudizi, query e pacchetti originali restano conservati. Workflow V2.2/V2.3 ancora con prove manuali aperte.

## Prossima azione

Aggiornare i checkout dei colleghi da `main` e seguire la guida di trasferimento. Per condividere i dati, l'utente esegue il comando ZIP nella guida e ne comunica dimensione/hash; predisporre poi snapshot/restore separatamente. Non ricreare Parquet o figure ritirati per soddisfare riferimenti nei manifest storici. Attendere richiesta esplicita per riprendere le milestone.
