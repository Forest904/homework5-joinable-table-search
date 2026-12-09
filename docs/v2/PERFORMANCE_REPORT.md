# Prestazioni V2 — diagnosi e interventi conservativi B

9 dicembre 2026. Opzione B scelta dall'utente, eseguita autonomamente. [Protocollo](PERFORMANCE_PLAN.md), [evidenza compatta](../../results/validation/v2-4-summary.json). Baseline e confronto conclusi, senza discrepanze. Il pilot posting con page size/concorrenza (C) rimane aperto, così come la valutazione M5; pulizia dati rinviata.

## Misure

Tre esecuzioni per caso sul full, nello stesso processo per ciascuna versione. Mediane wall clock; cache OS/Elasticsearch e carico concorrente non controllati. Tempi descrittivi del workload scelto, non garanzie di accelerazione generale. Prima lettura e ripetizioni sono conservate separatamente nei report grezzi. Nessun percentile stimato da tre osservazioni.

| Operazione | Prima | Dopo |
|---|---:|---:|
| Catalogo vuoto, prima pagina | 3,341 s | 0,267 s |
| Catalogo, testo `City` | 11,623 s | 0,872 s |
| Catalogo, testo `Romain Maes` | 11,401 s | 0,801 s |
| Apertura tabella di dimensioni mediane | 574 ms | 22 ms |
| Apertura tabella larga | 1.344 ms | 790 ms |
| Candidati, query rara | 3,270 s | 0,052 s |
| Candidati, `Majority` + `Turnout`, Standard | 13,741 s | 8,663 s |
| Stessa query, Informative | 12,948 s | 8,550 s |
| Multicolonna con `Turnout` condiviso | 17,379 s | 9,886 s |

Le query rare beneficiano del riuso delle frequenze: la prima ricerca di quel termine dopo l'apertura del provider costa ancora circa **1,09 s**; le successive 52 e 28 ms. Il lookup df su un provider appena creato rimane circa 1,1 s. Non attribuire a una prima query il tempo della query già memorizzata.

AppTest misura soltanto il server Python: i due rerun successivi passano da 1,782/1,808 s a 0,312/0,298 s. **La prima esecuzione AppTest peggiora da 3,379 a 3,911 s**: preparare la cache introduce lavoro iniziale. Il rendering completo del browser, l'avvio del processo Streamlit e il tempo percepito dall'utente non sono cronometrati da queste misure.

## Cause e modifiche

1. **Catalogo:** 4.476 row group e due valutazioni del filtro sulle intestazioni. Il probe originale separato ha misurato circa 2,3–3,0 s per count, 2,6–2,8 s per ID ordinati e 0,65–0,70 s per la pagina; il carico differisce dal primo giro, quindi non sommare quei valori alle mediane della tabella. Ora il filtro viene valutato una volta e solo gli ID scalari vengono materializzati per count/ordinamento. Una copia temporanea dei soli metadati mantiene ogni campo/riga e usa 68 row group: 30.422.622 byte, sotto il limite di 64 MiB per risorsa. Preparazione streaming in batch da 8.192 righe, circa 2 s; cancellazione all'evizione/chiusura. Originali immutabili.
2. **Connessione locale:** sei verifiche hanno identificato lo stesso UUID: `localhost` circa 2.051–2.069 ms, `127.0.0.1` circa 10–13 ms. La V2 usa l'URL IPv4 esplicito in configurazione. Il costo del percorso localhost è osservato; la sua causa esatta a livello resolver/TCP non è dimostrata. Tutti i controlli UUID, write block, mapping e conteggio restano attivi.
3. **Frequenze:** hash e scansione venivano ripetuti. Due provider immutabili al massimo sono riusati per path/provenienza/identità dei file; verifica hash a ogni nuova versione, guardia size/mtime su ogni lookup. Ogni provider conserva al massimo 4.096 frequenze e 1 MiB di testo UTF-8 delle chiavi, inclusi gli assenti. Nessuna cache di posting. Una mutazione invalida il riuso e viene rifiutata se incompatibile.
4. **Parquet tabelle:** il footer veniva riaperto a ogni clic. Ora è riusato con lock; sono lette solo le righe del row group richiesto, senza caricare tutto il corpus. La tabella larga rimane più costosa da decodificare; il viewport da solo richiede circa 12–14 ms.
5. **Query multicolonna:** una posting condivisa veniva letta per ogni colonna query. Ora viene letta una sola volta nello stesso PIT e distribuita ai contatori interessati, senza conservarla. Nel caso scelto: **915.589 → 574.373 ID fisicamente letti**, richieste PIT/posting **925 → 582**, stessi score e risultati. La cardinalità query resta logica; `postings_read` conta il lavoro fisico effettivo.

Il collo residuo della query frequente Standard è il retrieval: nell'ultima ripetizione circa **6,22 s**, contro circa 0,60 s di conteggio, 0,83 s di costruzione match, 0,54 s di aggregazione e 0,03 s di ranking. I valori esatti sono nell'evidenza JSON. Retrieval comprende Elasticsearch, trasporto, decodifica e controlli della risposta; non è una misura del solo tempo di rete. Il prossimo intervento motivato è il pilot C già in roadmap, mantenendo posting complete e risultati equivalenti; non è stato eseguito in B.

## Risorse e correttezza

- Picco working set del processo diagnostico **775.192.576 → 850.870.272 byte**: circa 72 MiB aggiuntivi, non una riduzione RAM. Il processo include anche profiler e AppTest; non equivale al solo server dell'utente. Il footer e le cache sono limitati; nessuna tabella/corpus intero in una lista Python.
- Snapshot durante il confronto: circa **85,7% della RAM di sistema occupata**, 2,33 GB disponibili. Pressione memoria presente; paging e contributo causale alla latenza non dimostrati. Nessun processo chiuso, servizio riavviato o configurazione RAM modificata per migliorare artificialmente le misure.
- **55/55 fingerprint equivalenti**: pagine catalogo, dettagli completi delle tre tabelle campione, viewport, N/df e cinque ricerche candidate ripetute. Per le candidate si confrontano tutte le corrispondenze positive per colonna e il top-10 per tabella, non solo il primo vincitore. Nessuna discrepanza. Questo non è un BF globale sul full.
- Audit streaming della cache su **550.271 righe e tutti i campi**, uguaglianza Arrow esatta, zero discrepanze; schema e locator invariati.
- **252 test offline passati, 6 integrazioni deselezionate, zero errori/fallimenti/saltati, 37,71 s**. Nuovi test: valori condivisi oltre 10k hit e page size 1/1002, confronto BF nei due ranking, cache frequenze limitata e mutata, uguaglianza e mutazione della cache catalogo. `pip check` riuscito. Le ricerche full live del pilot sono distinte dai test d'integrazione esclusi.

I report principali richiedono 331,53 + 149,42 s; audit/probe supplementari meno di un minuto. Totale ampiamente entro il budget di 60 minuti di misure. Nessuna rigenerazione M2/full, lettura raw, reindicizzazione, modifica indice, pulizia o campagna M5.

## Riproduzione e provenienza

Driver `analysis/v2_performance.py`: richiede `--authorize-costly`, `--output` nuovo e budget esplicito; `--compare` punta al report baseline. Rifiuta cartelle già esistenti. Usa al massimo tre ripetizioni e query con non oltre un milione di posting logiche ciascuna; non avvia servizi. Non rilanciare per riottenere evidenze già valide.

Esecuzioni effettuate: output `results/benchmarks/raw/v2-4/baseline/` e `optimized/`, ciascuna con budget 1.200 s; la seconda confronta `baseline/report.json`. Report grezzi privati e hash, sorgenti eseguiti (working tree modificato), configurazioni, versioni, hardware e campioni sono referenziati nell'evidenza compatta. L'audit completo metadati è riproducibile con `analysis/v2_catalog_cache_audit.py --output <nuovo-report.json>`. Versioni verificate: Python 3.12.10, DuckDB 1.5.6, PyArrow 23.0.1, Elasticsearch client 8.19.3, Streamlit 1.68.0, Pytest 9.2.0.
