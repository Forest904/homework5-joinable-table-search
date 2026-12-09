# V2.1 — Full reale

L’8 dicembre 2026 l’utente ha eseguito il full con `--output data/processed/v2/v1/full-retry` dopo un primo tentativo interrotto durante l’audit. Il manifest riporta commit `03647099d3bac184c4fb0c93d32539fcbd283511` e working tree non pulita; i fingerprint dei sorgenti coincidono con quelli del pilot. Il primo tentativo, senza manifest e non validato, è ora conservato in `full-interrupted/`.

Il manifest del retry riporta audit **ok**, due passate raw e **zero discrepanze** nei confronti raw/Parquet e M2: 550.271 tabelle, 2.469.387 colonne, 2.355.380 non vuote, 25.174.440 appartenenze distinte e 43.452.478 celle. I conteggi attesi corrispondono alla baseline M2. La review ha letto il manifest e ricalcolato gli hash degli output, non ha rieseguito un secondo audit indipendente.

Entrambi i Parquet hanno 550.271 righe e 4.476 row group. `full_tables.parquet` occupa 740.751.135 byte, `catalog.parquet` 50.781.875 byte; gli SHA-256 di entrambi e di `validation.json` coincidono col manifest. I temporanei risultano rimossi. I dati sono locali e ignorati da Git; [evidenza sintetica](../../results/validation/v2-1-full-summary.json).

Tempo complessivo 2.787,91 s (circa 46 min 28 s): ingestione 1.116,04 s, audit 1.669,68 s. Picco working set del processo 1.463.668.736 byte; picco disco campionato 1.553.389.010 byte. Sette tabelle oltre il budget stimato batch sono state elaborate separatamente; nessuno scarto è riportato. Si tratta di una singola esecuzione con cache non controllata, non di un benchmark; il picco disco è campionato e il budget batch non garantisce un limite assoluto di memoria.

Il risultato valido è stato spostato in `data/processed/v2/v1/full/`, percorso predefinito dell’Explorer; il tentativo interrotto è conservato in `full-interrupted/`. Il confronto esplorativo lookup è nel [rapporto](LOOKUP_V2_1.md); l’utente ha confermato la prova visuale il 9 dicembre dopo la correzione catalogo. La misura numerica del rendering browser resta aperta; non è stata dedotta dal timer Python. Non sono stati rigenerati M2 o ricostruiti indici Elasticsearch.

La verifica automatica Streamlit AppTest sul full ha riportato 550.271 tabelle, 25 dataframe, zero errori e zero eccezioni. Non sostituisce la prova visuale né misura il rendering del browser.
