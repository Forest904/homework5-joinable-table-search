# V2.1 — Pilot reale 10k

L’8 dicembre 2026 l’utente ha eseguito `python -m src.full_tables build --scope 10k --authorize-costly` sul commit `03647099d3bac184c4fb0c93d32539fcbd283511`, con working tree pulita. Il manifest locale dichiara completamento e audit `ok`; la selezione M3 è identificata dall’hash `6766280e61d0b20e29d8ffbe295419875bf789a903c9e684ee4a9ee1752327df`.

L’audit del builder riporta **10.000 tabelle, 44.870 colonne, 42.704 colonne non vuote, 462.984 appartenenze distinte e 808.623 celle**, con **zero discrepanze** nel confronto raw/Parquet e M2; due passate sullo scope raw. I conteggi tabella/colonne coincidono con quelli attesi M3. Questa è l’evidenza prodotta dal builder, non un secondo audit indipendente rieseguito durante la review.

La review ha ricalcolato gli SHA-256 dei tre output: tutti coincidono con il manifest. Entrambi i Parquet hanno 10.000 righe e 81 row group; `full_tables.parquet` occupa 15.594.887 byte e `catalog.parquet` 1.230.098 byte. I temporanei del run risultano rimossi. Output e manifest sono locali, in `data/processed/v2/v1/10k/`, ignorati da Git; [riepilogo versionato](../../results/validation/v2-1-pilot-summary.json).

Il manifest riporta 132,12 s complessivi, di cui 55,98 s ingestione e 74,50 s audit; picco working set del processo 928.731.136 byte e picco disco campionato 577.936.478 byte. È una sola esecuzione con cache non controllata; il picco disco è campionato e il budget batch non garantisce un limite assoluto di memoria. Non sono benchmark comparativi.

Restano aperte le misure lookup Parquet contro offset e rendering, la prova visuale sul corpus e la revisione del pilot rispetto al piano. Al momento della review del pilot il full richiedeva autorizzazione separata; è stato successivamente eseguito, come descritto nel [rapporto full](FULL_V2_1.md). l’outlier reale da 28.999 colonne non è nel pilot. La V2.1 non è conclusa. Non sono stati rigenerati M2 o ricostruiti indici Elasticsearch.
