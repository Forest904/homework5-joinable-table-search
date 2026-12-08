# Fixture sintetiche

`v2_tables.jsonl` è la fixture V2.1: tre tabelle accettate e una con coordinate duplicate da escludere secondo V1. Copre celle disordinate, testo originale con spazi/newline, righe miste, header tardivi, testo assente/null/blank, colonna fisica completamente assente, contesto mancante, chiave euristica fuori intervallo e metadati/link duplicati. Gli attesi manuali sono in `tests/test_full_tables.py`; una fixture generata nel test copre 22 righe e 28.999 colonne senza densificare la griglia. Il riferimento M2 sintetico viene creato soltanto in cartelle temporanee/V2, senza rigenerare gli artefatti M2 reali. Comandi e limiti nella [guida Explorer](../../docs/guides/explorer.md).

`mentor_schema_cases.jsonl` contiene quattro tabelle costruite manualmente dopo l'ispezione M1 delle coordinate reali `row`/`column`. Sono dati sintetici, non estratti del corpus.

1. Due colonne con header non posizionali in `headersCleaned`, duplicati, valore multi-parola, `0`, `NA`, JSON null, campo testo assente, stringa vuota e coordinata mancante. Conteggi attesi: prima colonna 3 non nulli, 2 distinti, 1 nullo; seconda 1 non nullo, 1 distinto, 3 nulli; un header per colonna.
2. Colonna senza header con `-`, `null` letterale e stringa vuota: 2 distinti e 1 nullo.
3. Header alla prima e alla terza riga: l'unico valore di ricerca è `New York`.
4. Coordinate duplicate con valori in conflitto: diagnostica esplicita, senza scegliere arbitrariamente un valore.

I risultati sono verificati in `tests/test_discovery.py`, `tests/test_pipeline.py` e, attraverso Parquet e ricerca, `tests/test_m4_correctness.py`.

`m3_search_columns.json` contiene cinque colonne manuali per gli smoke M3: quattro non vuote, una vuota, 11 appartenenze valore-colonna. Non contiene osservazioni reali.

`m4_ground_truth.json` separa sei colonne sintetiche da 11 query con risultati e numero di posting attesi scritti a mano. Copre pareggi al confine k, esclusione della sola colonna sorgente o esplicita dell'intera tabella, matching multi-parola esatto, maiuscole, letterali `0`/`2026`/`NA`/`null`/`—`, header escluso, query vuota e assente. I risultati attesi non vengono generati da MergeList o Brute Force.

La fixture `m4_large_columns` in `tests/conftest.py` genera in modo deterministico 10.020 colonne sintetiche senza salvare un corpus voluminoso: tutte contengono `common`, le prime due anche `New York`, la prima un valore di 10.922 simboli euro (32.766 byte UTF-8). Le posting sono verificate sia offline sia su un nuovo indice Elasticsearch isolato. Dettagli e limiti in `docs/v1/validation.md`.
