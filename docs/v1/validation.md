> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# M4 — Validazione di correttezza

**Completata il 6 dicembre 2026.** Suite finale: **132 test superati**, zero fallimenti, errori o test saltati, in 41,42 s nel riepilogo console. Sono inclusi 127 test offline e 5 integrazioni Elasticsearch (una M3 e quattro nuove M4). Nessuna modifica al codice applicativo, al mapping o alla normalizzazione: i controlli non hanno evidenziato difetti del motore nei casi verificati.

Evidenza compatta versionabile: [m4-summary.json](../../results/validation/m4-summary.json). Include versioni, commit base con working tree modificata, hash delle fixture e dei nuovi test, hash dei report JUnit locali, conteggi, indici isolati e controlli di conservazione M3. I report XML restano locali in `results/validation/`, ignorati da Git perché contengono percorsi, hostname e traceback.

## Contratto verificato

Una query è un insieme di valori dopo la normalizzazione M2 `trim-case-sensitive-v1`: trim, esclusione dei nulli effettivi e delle stringhe vuote, deduplicazione, maiuscole conservate. I risultati sono colonne con overlap positivo; coverage = overlap / cardinalità della query non vuota. k è un intero positivo, i pareggi si risolvono per `column_id` crescente. L'esclusione della colonna sorgente è esplicita; l'intera tabella viene esclusa soltanto passando tutti i relativi ID. Query vuota restituisce zero risultati senza aprire PIT.

MergeList recupera posting complete da Elasticsearch e conta in Python prima del top-k via heap. Brute Force resta indipendente nel calcolo dell'overlap: intersezioni dirette e ordinamento completo. Le due implementazioni condividono intenzionalmente la preparazione della query; per evitare un errore condiviso non rilevato dal solo confronto differenziale, la ground truth manuale verifica anche normalizzazione, pareggi, letterali ed esclusioni.

## Copertura e attesi indipendenti

| Area | Prova ed esito effettivo |
|---|---|
| Ground truth manuale | `data/synthetic/m4_ground_truth.json`: 6 colonne sintetiche, una vuota, 11 query con ranking, overlap, coverage e numero di posting scritti a mano; verificate offline con pagine 1/2/7 e su Elasticsearch con pagine 1. |
| Parsing → Parquet → ricerca | Solo la piccola fixture sintetica `mentor_schema_cases.jsonl` attraversa la pipeline; attesi manuali su header non posizionali e ripetuti, nulli, duplicati, multi-parola, `0`, `NA`, `-` e `null` letterale. Nessuna elaborazione M2 ripetuta. |
| Differenziale casuale | Seed 0, 42, 2026; 75 colonne per seed, 30 query e k=1/5/75/100: 360 configurazioni confrontate con Brute Force. Altre 360 verifiche invertono l'ordine delle colonne/query e aggiungono duplicati/nulli alla query, senza cambiare il risultato. |
| Limite 10.000 hit e top-k | Indice sintetico con 10.020 colonne contenenti `common`; query con k=1 legge comunque tutte le posting. Con `New York` aggiunto, W(Q)=10.022, candidati=10.020 prima dell'esclusione. Verificato sia offline sia su Elasticsearch. |
| Pagine e fine lista | Pagine reali 1.002: dieci pagine esatte per `common`, poi risposta vuota; pagine 10.000: due pagine non vuote. `New York` ha 2 hit, verificate anche con page size 1 e richiesta vuota terminale. Nessuna prova da 10.020 chiamate HTTP con page size 1: non necessaria per verificare separatamente i due invarianti. |
| Snapshot coerente | Su un nuovo indice di due documenti finali: PIT aperto, sostituzione del documento originario e inserimento di un nuovo ID, refresh. Il vecchio PIT conserva ID e header originali; uno nuovo vede le modifiche. Nessun indice M3 modificato. |
| Valori lunghi | Esattamente 32.766 byte UTF-8 accettati offline e recuperati integralmente su Elasticsearch (10.922 simboli euro). 32.767 byte ASCII e 32.769 byte multibyte rifiutati esplicitamente offline. Nessun troncamento o filtro per frequenza. |
| Errori di ricerca | Fault injection: timeout, terminazione anticipata, shard falliti/incompleti anche dopo pagine valide, PIT incompleto/scaduto, cursori invalidi, doppioni nella pagina, source inatteso, valori ignorati, metadati mancanti/duplicati/incoerenti e cleanup fallito. Nessun top-k parziale restituito. |
| Bulk e promozione | Budget in byte inclusivo al limite, documento/ID oltre soglia, duplicati nei valori, risposte bulk con numero/ID errato, retry transitori limitati e idempotenti, errori fatali, restore refresh originale/default senza manifest di successo dopo errore. Conteggi, vuote, campi ignorati e frequenze errati bloccano la riconciliazione. |
| Campione reale | 20 query seed 42 sulle 934 colonne del campione M2/M1, indice esistente da 876 documenti. k=1/5/25, esclusioni alternate e valori assenti aggiunti: risultati/ranking uguali a Brute Force e posting lette = W(Q). |

Le prove casuali sono ripetibili ma non esauriscono tutti i dataset possibili. Le prove degli errori di servizio usano mock controllati; non è stata provocata una perdita reale di shard o esaurimento di memoria. Le prove di paginazione, snapshot durante mutazione, limite keyword e campione reale usano invece Elasticsearch effettivo.

## Ambiente, comandi ed esiti

Windows 11, Python 3.12.10, Pytest 9.2.0, PyArrow 23.0.1, Elasticsearch server 8.19.0 e client 8.19.3. Commit base `9cd36cbc4615b7a437c39e04ae8c337722008df3` con modifiche M4 locali: i nuovi test non appartengono ancora a quel commit; hash nel riepilogo.

Docker era fermo. Dopo che l'utente ha liberato RAM, rilevati circa 4,16 GiB liberi sul PC e 7,34 GiB disponibili al motore Docker; eseguiti `docker compose config --quiet` e `docker compose up -d elasticsearch`. Conservati volume e container. Il primo tentativo di integrazione è partito durante startup/recupero shard: **1 fallimento e 3 errori**, per connessione rifiutata e HTTP 503. Report locale `m4-integration-startup.xml` e conteggi nel riepilogo: nessun risultato nascosto o atteso cambiato.

Correzione limitata all'infrastruttura di test: la fixture live M4 attende esplicitamente `green`, con timeout di 30 s, prima delle prove; un timeout resta un errore, senza retry nascosti della ricerca. Le asserzioni di correttezza sono rimaste invariate. Dopo disponibilità del servizio:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_m4_correctness.py tests/test_m4_failures.py -q
# Eseguito: 51 superati in 4,60 s.

$env:M3_INTEGRATION_URL = 'http://localhost:9200'
.\.venv\Scripts\python.exe -m pytest tests/test_m4_integration.py -q --tb=short --junitxml=results/validation/m4-integration.xml
# Eseguito: 4 superati in 25,58 s.

.\.venv\Scripts\python.exe -m pytest --tb=short --junitxml=results/validation/m4-pytest.xml
# Eseguito: 132 superati in 41,42 s, nessun test saltato.
```

Il report JUnit finale ha un timer interno di 41,335 s; il riepilogo console 41,42 s include il proprio overhead. Sono tempi della suite, non latenze del motore o benchmark M5.

Per eseguire solo offline: `python -m pytest -m "not integration"`. Questo comando seleziona 127 test e deseleziona le cinque integrazioni; il totale deriva dalla suite finale, non da una nuova esecuzione offline separata. Senza `M3_INTEGRATION_URL`, le integrazioni vengono dichiarate saltate; il campione reale richiede anche il Parquet locale già disponibile e il relativo indice M3 compatibile. Non viene rigenerato in automatico. Se un controllo non è eseguito, M4 non va dichiarata riconfermata integralmente sul nuovo ambiente.

## Dati e indici conservati

Ogni esecuzione live crea nuovi indici sintetici isolati `mentor-m3-m4-{large,manual,snapshot}-<uuid>`. Il prefisso mantiene il vincolo di isolamento del builder M3 senza modificarlo; gli indici sono fixture M4, non nuovi scope del corpus. Non vengono cancellati automaticamente. Una nuova esecuzione crea altre fixture: non occorre ripetere i test già conclusi per consultare i risultati. La suite completa esegue anche la precedente integrazione M3 su un suo indice isolato.

Indici del run finale: `mentor-m3-m4-large-5ad05fa7e92f`, `mentor-m3-m4-manual-f33d4e7d80fe`, `mentor-m3-m4-snapshot-c13861fbc3dd`. Conservati anche i tre indici del precedente run mirato riuscito. L'indice snapshot viene modificato soltanto per la prova e bloccato in scrittura alla fine. Quelli large/manual sono riconciliati e bloccati dal builder.

Controlli finali live: cluster `green`, zero contesti di ricerca aperti; UUID, blocco scrittura e documenti M3 sample/full invariati (876 e 2.355.380). Verificati hash del Parquet campione e dei manifest M2 sample/full contro i manifest M3; non ricalcolato l'hash del Parquet full in questa milestone. Nessuna modifica ai file `src/`, alla configurazione, al raw o alla pipeline M2; nessuna reindicizzazione full o nuova Brute Force sul corpus completo.

## Confini della conclusione

M4 dimostra concordanza con i risultati manuali e con Brute Force nei casi definiti, insieme alla corretta gestione dei casi limite e dei fallimenti verificati. Non costituisce una prova formale per ogni possibile input, né una valutazione dell'utilità semantica dei join. Efficacia, annotazioni indipendenti, misure ripetute E01–E05, cache/I/O controllati e demo restano in M5/M6, non avviate da questo task. Nessun commit o push M4 eseguito.
