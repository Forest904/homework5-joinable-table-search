# Protocollo sperimentale — bozza M5
Consultare PRD §5–6. Prima delle misure fissare query, campioni, seed, configurazione, hardware, commit, versioni, ripetizioni, warm-up e cache. Conservare misure grezze e aggregati.

- Correttezza: risultati manuali e confronto differenziale Brute Force; zero discrepanze secondo contratto.
- Efficacia: giudizi semantici indipendenti, Precision@k, coverage, eventuale NDCG con riferimento esplicito.
- Efficienza: E01–E05, latenza end-to-end, mediana, p95, speedup, W(Q), indicizzazione e spazio disco. Dichiarare condizioni I/O e timeout.

Da completare prima di eseguire i benchmark definitivi M5, ancora non raccolti. Gli smoke M3 su fixture, campione M1, 10k, 100k e full producono misure diagnostiche di correttezza e telemetria, non benchmark ripetuti. M3 completata il 6 dicembre: 40 confronti complessivi, zero discrepanze; nel full 8 query e 2.355.380 documenti riconciliati. Risultati e limiti in `docs/search.md`. Prima di confrontare le prestazioni, dichiarare e allineare le condizioni I/O: la baseline M3 attuale legge e decodifica il Parquet completo prima del filtro di sottoinsieme, mentre MergeList usa un indice già costruito. Nessuno speedup scientifico viene dedotto da questi smoke. Non cambiare la funzione obiettivo o la normalizzazione per migliorare i tempi.
