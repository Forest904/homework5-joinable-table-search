# Fixture sintetiche
`mentor_schema_cases.jsonl` contiene quattro tabelle costruite manualmente dopo l'ispezione M1 delle coordinate reali `row`/`column`. Sono dati sintetici, non estratti del corpus.

1. Due colonne con header non posizionali in `headersCleaned`, duplicati, valore multi-parola, `0`, `NA`, JSON null, campo testo assente, stringa vuota e coordinata mancante. Conteggi attesi: prima colonna 3 non nulli, 2 distinti, 1 nullo; seconda 1 non nullo, 1 distinto, 3 nulli; un header per colonna.
2. Colonna senza header con `-`, `null` letterale e stringa vuota: 2 distinti e 1 nullo.
3. Header alla prima e alla terza riga: l'unico valore di ricerca è `New York`.
4. Coordinate duplicate con valori in conflitto: diagnostica esplicita, senza scegliere arbitrariamente un valore.

I risultati sono verificati in `tests/test_discovery.py`. Ground truth di MergeList, pareggi, query vuota e paginazione appartengono alle milestone successive.
