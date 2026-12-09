> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# M3 — Ricerca esatta, indicizzazione progressiva e verifiche

Nota di lettura dell'8 dicembre 2026: questo documento conserva lo stato storico M3/M4. M5 è successivamente arrivata alla preparazione/pilot revisionati e M6 all'app implementata; lo stato di passaggio e i limiti sono in `docs/archive/HANDOFF.md`, ora storico; per lo stato V2 vedere `docs/v2/BASELINE_V1.md`. Non interpretare i riferimenti sotto a milestone non avviate come stato corrente.

**Aggiornamento successivo M4 (6 dicembre 2026):** validazione sistematica prevista completata, 132 test superati incluse cinque integrazioni. Risultati, nuove query campionarie e casi limite in [validation.md](validation.md). I conteggi e le indicazioni di attività future sotto descrivono il momento della chiusura M3; i report originali rimangono immutati. M5/M6 non avviate.

**Stato al 6 dicembre 2026: M3 completata nelle quattro sottofasi.** Run personali dell'utente 10k/100k/full revisionati, con riconciliazione finale di 2.355.380 documenti e 8 query full senza discrepanze rispetto a Brute Force (40 confronti sui cinque scope). Nessun corpus M2 rigenerato, nessuna normalizzazione cambiata, nessun filtro di frequenza aggiunto. M4–M6 non avviate.

## Integrazione documentale e compatibilità

Pacchetto letto da `C:/Users/lucac/Downloads/homework5-m3-update/`, inclusi CODEX_M3.md, README_UPDATE.md, patch e file completi. Integrate semanticamente le nuove sezioni, senza applicare le versioni bootstrap sopra i documenti locali. PRD aggiornato alla 0.2 con §3.3 e FR-13; roadmap divisa in quattro sottofasi; AGENTS con regole operative M3. Conferma del gruppo sull'uso di Elasticsearch e istruzione esplicita dell'utente prevalgono sul gate obsoleto del pacchetto; nessuna risposta del docente inventata.

Percorso corrente: `data/processed/m2/v1/{sample,full}/columns.parquet`, non il vecchio `data/processed/columns.parquet`. La chiave `dataset.processed_path` è ancora usata dalla discovery per ricavare la cartella campioni; M3 legge `processing.output_root`. Il vecchio nome indice `mentor-columns-v1` del bootstrap non è usato: M3 richiede indici isolati `mentor-m3-*` e rifiuta sovrascritture.

Fonti API consultate: [paginazione Elasticsearch 8.19](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/paginate-search-results.html), [keyword 8.19](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/keyword.html), [bulk e refresh 8.19](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/tune-for-indexing-speed.html). Compatibilità effettivamente verificata con server 8.19.0 e client Python 8.19.3.

## M3.1 — Contratti e dati immutabili

`src/m3_data.py` verifica manifest, hash dei tre artefatti M2, provenienza e schemi Arrow. Legge Parquet a batch da 256 colonne; non modifica file raw o processati. `select_table_ids` seleziona le 10k/100k tabelle con minore SHA-256 di `seed:table_id`, seed 42, indipendentemente dall'ordine fisico dei Parquet. Nel manifest registra algoritmo, numero di tabelle e hash della lista ordinata di ID; la selezione è riproducibile senza riscrivere il corpus. Gli attesi vengono calcolati per lo scope effettivo.

`src/search.py` definisce Query, SearchHit, Metrics, PostingSession e PostingBackend. Query = insieme distinto di valori validi, normalizzazione M2 condivisa; `k` intero positivo, risultati con overlap positivo, pareggi per `column_id` crescente. Per una query originata dal corpus il chiamante passa l'ID di origine in `excluded_ids`; le esclusioni avvengono dopo la lettura delle posting. Per query vuota nessun PIT e nessun risultato.

Il contratto `all_matching_columns(value)` è un iteratore completo di ID. MergeList usa il corrispondente iteratore di pagine per misurare il conteggio a blocchi; non materializza l'intera posting list. Una sessione rappresenta un unico snapshot condiviso fra tutti i valori e i metadati finali. Cursori strettamente crescenti e singolo indice fisico garantiscono unicità documentale senza trattenere una seconda copia completa delle posting.

Anomalie mirate e SHA delle sole righe lette sono in `results/statistics/m3-contracts.json` e `docs/v1/dataset.md`. Gli esempi confermano i flag `isHeader=false` sui valori elettorali frequenti e sul simbolo `—`. Nessuna correzione lessicale o esclusione automatica introdotta.

## M3.2 — Mapping e bulk

`config/mapping.json` conserva i campi M2 usati per presentazione e conteggi. `values` è keyword indicizzato, `doc_values=false`, `norms=false`, `index_options=docs`, senza normalizer o `ignore_above` restrittivo. `_source` rimane disponibile; `_id=column_id`. Configurazione locale: 1 shard, 0 repliche. La riduzione effettiva di spazio rispetto al mapping precedente non è stata misurata.

`src/indexing.py` prepara NDJSON a massimo 1.000 documenti o 5 MiB codificati per richiesta, configurabili. Le colonne vuote sono escluse. Valori ripetuti/inconsistenti, termini oltre 32.766 byte, ID oltre 512 byte e documenti oltre il budget bulk falliscono esplicitamente, senza troncamenti. Nessuna rinormalizzazione in indicizzazione.

Gli errori per item e di trasporto vengono registrati. Retry espliciti limitati e idempotenti per status transitori 429/502/503/504 o errori di connessione; dopo successi parziali vengono ritentati soltanto gli item falliti. Nessun retry nascosto del client. Errori irrisolti impediscono il manifest di successo e la promozione dello scope.

Il refresh precedente viene salvato, disabilitato durante il bulk e ripristinato in `finally`, anche in caso di errore. Segue refresh esplicito, controlli `_count`, assenza di vuote e `_ignored`, frequenze esatte, mapping effettivo e conteggio dei documenti inviati. Dopo successo l'indice viene bloccato in scrittura, per rendere immutabile la versione cercata. Indice UUID, provenienza e configurazione sono nel manifest; run compatibili sono riusati senza bulk. Indici incompatibili o parziali rimangono disponibili per diagnosi e non vengono cancellati automaticamente.

Due test reali iniziali hanno rilevato particolarità della serializzazione API: GET mapping omette parametri uguali ai default; GET settings con `include_defaults` espone `index.mapping.ignore_above=2147483647`. I controlli sono stati corretti confrontando i valori effettivi documentati e rifiutando soglie restrittive. I conteggi attesi e il contratto keyword non sono stati indeboliti. Gli indici di questi tentativi restano conservati, senza manifest di promozione.

## M3.3 — MergeList, Brute Force e telemetria

`src/postings.py` apre un solo PIT per query, mantiene l'ultimo PIT ID ricevuto e lo chiude anche in caso di errore. Per ogni valore usa filter term, `_source=false`, nessun stored field, `_shard_doc`, `search_after` e `track_total_hits=false`. Richiede pagine fino a una risposta vuota, anche quando il numero di match è multiplo esatto della page size. La page size non dipende da k.

Timeout, risultati parziali, shard failure, cursori non crescenti, indici fisici diversi o metadati mancanti causano errore: nessun top-k parziale restituito. Un errore di cleanup PIT viene segnalato senza nascondere l'errore primario. La validazione sistematica di concorrenza e oltre 10.000 hit resta in M4.

`src/mergelist.py` incrementa esplicitamente un dizionario Python `column_id -> overlap`, poi chiama `heapq.nsmallest(k, counts.items(), key=(-overlap, column_id))`. Nessuna selezione anticipata delle posting. Recupera solo i metadati dei vincitori dal medesimo PIT e restituisce ID colonna/tabella, header, sorgente, overlap e coverage. Heap riduce la selezione per k piccolo, non il volume delle posting o la memoria dei contatori.

`src/brute_force.py` legge le stesse colonne M2 e calcola intersezioni dirette con la query, senza usare posting, contatori MergeList o Elasticsearch. Usa sort completo indipendente come riferimento. Fixture e casi casuali seed 42 verificano i pareggi heap/sort.

Metriche per query, con `time.perf_counter()`:

| Campo | Definizione effettiva |
|---|---|
| `query_cardinality` | distinti validi dopo normalizzazione |
| `postings_read` | hit lette prima delle esclusioni, confrontate con W(Q) |
| `candidate_count` | ID distinti positivi dopo esclusioni |
| `http_requests` | chiamate API tentate dalla ricerca, incluse PIT e metadati; retry trasporto disabilitati |
| `posting_requests` / `posting_pages` | richieste posting incluse risposte vuote / sole pagine non vuote |
| `pit_requests` / `metadata_requests` | chiamate del ciclo PIT / recupero metadati |
| `retries` | zero nella ricerca; bulk ha contatori separati nel manifest d'indice |
| `retrieval_time_ms` | chiamate di recupero posting, decodifica e validazione risposta |
| `counting_time_ms` | aggiornamenti contatori/esclusioni misurati per pagina |
| `ranking_time_ms` | selezione heap top-k |
| `metadata_time_ms` | recupero e validazione metadati finali |
| `total_time_ms` | ricerca end-to-end, inclusa normalizzazione e chiusura PIT |
| `overhead_time_ms` | totale meno le quattro fasi disgiunte: PIT, normalizzazione, assemblaggio e gestione iteratori |

I timer non si sovrappongono. La baseline ha un tempo separato e non entra nel totale MergeList. Le richieste amministrative di indicizzazione, riconciliazione e lettura della provenienza sono fuori dalla query. `paging_api_metrics` nel report smoke riguarda soltanto l'audit API delle frequenze; i campi di conteggio/ranking non sono valorizzati lì. La telemetria completa delle query è nei record JSONL grezzi. Nessun tempo di questo smoke è un benchmark definitivo M5.

## Comandi verificati e risultati reali

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_m3_contracts.py
.\.venv\Scripts\python.exe -m pytest tests/test_indexing.py tests/test_postings.py tests/test_mergelist.py tests/test_m3_failures.py
$env:M3_INTEGRATION_URL = 'http://localhost:9200'
.\.venv\Scripts\python.exe -m pytest tests/test_search_integration.py
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m src.m3 --scope fixture --page-size 2
.\.venv\Scripts\python.exe -m src.m3 --scope sample --page-size 17
```

Esiti: 8 test M3.1, 20 test mirati successivi e 1 integrazione reale; suite totale **77 superati**, nessun test fallito/saltato nel run finale abilitato. Senza la variabile ambiente il test di integrazione viene dichiarato saltato; `-m "not integration"` esegue soltanto i 76 offline. Gli indici temporanei creati dai test sono isolati `mentor-m3-fixture-*` e conservati.

| Scope eseguito | Fixture sintetica | Campione reale M1 |
|---|---:|---:|
| Tabelle | 5 sintetiche | 200 reali |
| Colonne totali / documenti | 5 / 4 | 934 / 876 |
| Colonne vuote escluse dall'indice | 1 | 58 |
| Appartenenze valore-colonna | 11 | 7.074 |
| Errori bulk irrisolti / campi ignorati | 0 / 0 | 0 / 0 |
| Query confrontate con Brute Force | 8 | 8 |
| Discrepanze | 0 | 0 |
| Page size smoke | 2 | 17 |

Indice stabile fixture `mentor-m3-fixture-v1`; campione `mentor-m3-sample-v1`. Test reale anche con page size 1 e 2. Sul campione frequenze esatte e ID paginati: `Turnout=131`, `Majority=96`, `Swing=45`, `—=23`. Tre valori aggiuntivi reali, inclusi multi-parola, hanno df 1, 1 e 4; un valore assente ha df 0. La query `{Turnout, Majority}`, k=5, legge 227 posting, produce 137 candidati prima del top-k e restituisce lo stesso ranking di Brute Force. Il confronto con esclusione della sorgente è verificato su fixture e sulle query che includono i valori della prima colonna reale.

Manifest: `results/benchmarks/mentor-m3-{fixture,sample}-v1-index.json` e `*-smoke.json`. Log bulk `*.errors.jsonl`; query grezze in `results/benchmarks/raw/`, ignorate da Git. I manifest includono hash dei dati/codice, UUID indice, configurazione, seed/provenienza, software e risorse. Working tree modificata e commit base registrati, senza attribuire tutto il codice al solo commit base.

## M3.4 — Progressione completata fino al full

L'utente ha eseguito personalmente 10k, 100k e infine full, dopo la revisione dei campioni, comunicandone il completamento. Manifest e misure sono stati revisionati il 6 dicembre 2026. Non serve ripeterli. Docker/Elasticsearch erano già attivi; heap 2 GB e loopback. Gli snapshot delle risorse descrivono i run conclusi e non garantiscono la RAM libera futura; una nuova elaborazione costosa richiede autorizzazione.

Comandi usati dall'utente, riportati per riproducibilità e riuso degli artefatti compatibili, **non per ricaricare gli indici**:

```powershell
.\analysis\run_m3_scope.ps1 -Scope 10k -AuthorizeCostly
```

Poi revisionare `results/benchmarks/mentor-m3-10k-v1-{index,smoke}.json`. Solo dopo esito positivo:

```powershell
.\analysis\run_m3_scope.ps1 -Scope 100k -AuthorizeCostly
```

Dopo revisione del 100k, il comando full eseguito personalmente dall'utente è stato:

```powershell
.\analysis\run_m3_scope.ps1 -Scope full -AuthorizeCostly
```

Lo script invoca `python -m src.m3 --scope SCOPE --authorize-costly`. La CLI rifiuta scope costosi senza flag e richiede un report smoke positivo del precedente (fixture → 10k → 100k → full); il campione aggiuntivo M1 non sostituisce questa progressione. Per nomi diversi usare `--index`, `--previous-smoke` e, se serve una nuova misura sul medesimo indice, una nuova cartella `--reports`. `--action index` e `--action smoke` separano caricamento e verifica. Cartelle, indici e log incompatibili non vengono sovrascritti. Non passare automaticamente allo scope successivo dopo un errore.

Risultati **full verificati sull'indice**: 2.355.380 documenti, zero vuote/campi ignorati/errori irrisolti; df `Turnout=341.216`, `Majority=233.152`, `Swing=111.242`, `—=60.516`. Ogni scope deriva i propri attesi dai Parquet selezionati. Un conteggio o ranking discrepante blocca la promozione. Riconciliazione full e M3 completate; dettagli del run finale sotto. Nessun benchmark ripetuto M5 o demo M6 eseguito.

## Risultati revisionati dei run 10k e 100k

Fonti: `results/benchmarks/mentor-m3-{10k,100k}-v1-index.json`, `*-smoke.json`, log errori e JSONL grezzi. Timestamp dei manifest, in ora locale CET: 10k indicizzato alle 16:57, smoke concluso alle 17:04; 100k indicizzato alle 17:08, smoke concluso alle 17:17 del 6 dicembre 2026. Gli orari di completamento non sostituiscono timer di durata delle singole fasi.

| Misura | 10k tabelle | 100k tabelle |
|---|---:|---:|
| Colonne totali del sottoinsieme | 44.870 | 445.342 |
| Documenti indicizzati, cioè colonne non vuote | 42.704 | 430.471 |
| Colonne vuote escluse dall'indice | 2.166 | 14.871 |
| Appartenenze valore-colonna distinte | 462.984 | 4.642.697 |
| Richieste bulk / retry | 43 / 0 | 431 / 0 |
| Errori bulk irrisolti / campi ignorati | 0 / 0 | 0 / 0 |
| Tempo osservato nel caricamento/riconciliazione | 93,41 s | 152,57 s |
| Query confrontate con Brute Force / discrepanze | 8 / 0 | 8 / 0 |
| Page size | 1.000 | 1.000 |

Le dimensioni 10k/100k indicano **tabelle**, non documenti Elasticsearch. Un documento rappresenta una colonna non vuota. I due sottoinsiemi sono selezionati con lo stesso seed e criterio deterministico; i relativi hash degli ID sono nei manifest. La revisione ha ricostruito la selezione dai soli ID nei Parquet, verificando entrambi gli hash e che il 10k sia incluso nel 100k. La tabella estrema da 28.999 colonne non appartiene a nessuno dei due sottoinsiemi: i campioni non coprono ogni anomalia del corpus completo. I conteggi non sono proiezioni dal campione M1: sono gli attesi dei Parquet selezionati, confrontati con gli indici.

Frequenze per valore esatto, coincidenti in attesi Parquet, `_count` Elasticsearch e numero di ID recuperati tramite paginazione:

| Valore | 10k | 100k |
|---|---:|---:|
| `Turnout` | 6.205 | 61.819 |
| `Majority` | 4.278 | 42.315 |
| `Swing` | 1.957 | 20.109 |
| `—` | 1.200 | 10.915 |
| Valore assente di controllo | 0 | 0 |

Nel 10k, i tre valori multi-parola di controllo sono nomi di sottospecie `Ursus arctos` (df 1 ciascuno). Nel 100k sono `Brian Billick`, `John Harbaugh` e `Ted Marchibroda` (df 2 ciascuno). Sono query diverse scelte dai rispettivi scope: non confrontare direttamente i loro tempi come se fossero lo stesso carico.

### Query frequente: `{Turnout, Majority}`, k=5

| Metrica, esecuzione senza esclusione | 10k | 100k |
|---|---:|---:|
| Posting lette = W(Q) | 10.483 | 104.134 |
| Candidati distinti | 6.337 | 63.537 |
| Pagine posting non vuote | 12 | 105 |
| Richieste posting, incluse le due pagine vuote finali | 14 | 107 |
| Richieste API totali, inclusi PIT e metadati | 17 | 110 |
| Recupero posting | 456,05 ms | 1.826,17 ms |
| Conteggio Python | 4,88 ms | 60,29 ms |
| Ranking heap | 1,51 ms | 14,94 ms |
| Metadati finali | 9,82 ms | 9,33 ms |
| Overhead residuo | 21,82 ms | 86,21 ms |
| Ricerca end-to-end | 494,08 ms | 1.996,93 ms |

Il risultato contiene al massimo 5 colonne, ma tutte le posting vengono lette prima della selezione. Le colonne contenenti entrambi i valori contribuiscono due volte a W(Q), una volta per valore: per questo le posting superano i candidati distinti. Nel 100k le frequenze singole e la query combinata superano concretamente 10.000 hit, con recupero completo verificato su questi casi. Questo non chiude la validazione sistematica M4.

La query frequente con esclusione esplicita della colonna sorgente ha gli stessi conteggi in questi due scope, perché quella colonna non contiene i valori elettorali. L'effetto dell'esclusione è osservato nelle query rare: nel 10k i candidati passano da 1 a 0 e nel 100k da 3 a 2; le posting lette restano rispettivamente 2 e 4, come previsto dall'esclusione applicata dopo il recupero.

I timer si riconciliano con il totale. Nella prima query 100k, il recupero occupa circa il 91% del totale e il ranking meno dell'1%. La seconda esecuzione con esclusione ha però richiesto 5.423,30 ms nel 100k, contro 1.996,93 ms nella prima, pur leggendo le stesse posting: è variabilità osservata, senza misure sufficienti per attribuirla a cache, memoria, I/O o carico server. Non ricavare uno speedup, una legge di scalabilità o un effetto causale dell'esclusione da questi smoke singoli.

### Brute Force, risorse e limiti della misura

Il confronto ha verificato uguaglianza di risultati e ranking per tutte le 16 query aggiuntive, incluse esclusioni, assenze e query vuote. Il tempo Brute Force registrato comprende lettura e decodifica dei Parquet: l'iteratore attuale attraversa il file completo e poi filtra gli ID del sottoinsieme in Python. Quindi i tempi Brute Force di 10k/100k non sono un confronto pulito fra insiemi già residenti in memoria né una misura proporzionale alla sola dimensione del campione. Nel run sono circa 52–103 s per query non vuota nel 10k e 65–121 s nel 100k; non vengono usati per dichiarare uno speedup scientifico rispetto a MergeList. Nessun refactoring o nuova elaborazione è stato avviato in questa revisione.

I picchi working set registrati nel processo Python sono 340.422.656 byte (circa 324,65 MiB) nel 10k e 348.848.128 byte (circa 332,69 MiB) nel 100k. Non comprendono la memoria del processo Elasticsearch/Docker. Gli snapshot finali mostrano circa 1,5 GiB liberi sul PC: non sono picchi o garanzie di risorse per il full. I 93,41/152,57 s di caricamento non includono la preparazione dello scope prima dell'indice o gli smoke successivi; cache, ordine dei run e carico non controllati impediscono di interpretarli come benchmark M5.

Verifiche effettive della revisione: hash dei Parquet/manifest M2, del codice, dei log bulk e dei JSONL delle query; uguaglianza di attesi, frequenze paginated e conteggi riportati; W(Q), somme dei timer e contatori HTTP. Verificati anche in lettura sugli indici correnti UUID, blocco scrittura, refresh ripristinato, numero di documenti, assenza di vuote/valori ignorati e tutte le frequenze di controllo, senza ricaricamento o nuova ricerca paginata completa. La selezione dei sottoinsiemi è stata ricostruita dai soli ID, senza una nuova scansione del raw o ricalcolo di tutte le frequenze dai valori. Rieseguito `python -m pytest -m "not integration"`: **76 superati, 1 deselezionato** (test di integrazione escluso dal marker, non fallito o saltato). Il precedente run completo di test rimane di 77 superati; in questa revisione non sono stati creati altri indici di test.

Questa revisione intermedia aveva verificato la progressione fino a 100k tabelle. La revisione finale del full, riportata sotto, completa M3. I report originali rimangono immutati; nessuna indicizzazione, query Brute Force costosa o aggregazione globale è stata ripetuta durante le revisioni.

## Risultati full e chiusura M3 — 6 dicembre 2026

Fonti: `results/benchmarks/mentor-m3-full-v1-index.json`, `mentor-m3-full-v1-smoke.json`, log bulk `mentor-m3-full-v1-index.errors.jsonl` e query grezze locali `raw/mentor-m3-full-v1-queries.jsonl`. Indice fisico `mentor-m3-full-v1`, UUID `GoI5XKbnRo2BtcI9vI1S5A`. Manifest indice concluso alle 18:04 CET, smoke alle 18:12 CET; questi timestamp non sono durate. Ambiente: Windows, Python 3.12.10, Elasticsearch 8.19.0, client Python 8.19.3; mapping e limiti bulk descritti sopra.

| Controllo | Risultato full |
|---|---:|
| Tabelle accettate M2 | 550.271 |
| Colonne totali nei Parquet M2 | 2.469.387 |
| Documenti indicizzati: colonne non vuote | 2.355.380 |
| Colonne vuote escluse, conservate nei Parquet | 114.007 |
| Appartenenze distinte valore-colonna | 25.174.440 |
| Bulk / retry | 2.356 / 0 |
| Errori bulk irrisolti / campi ignorati / vuote indicizzate | 0 / 0 / 0 |
| Caricamento e riconciliazione | 407,32 s (6 min 47 s) |
| Query confrontate con Brute Force / discrepanze | 8 / 0 |
| Page size | 1.000 ID |

La somma documenti + vuote coincide con le 2.469.387 colonne M2. Il full comprende tutte le tabelle accettate, incluso l'outlier da 28.999 colonne; nessuna nuova esclusione introdotta. Normalizzazione immutata `trim-case-sensitive-v1`; nessun valore eliminato per frequenza.

| Valore esatto | Atteso M2 = count indice = ID paginati |
|---|---:|
| `Turnout` | 341.216 |
| `Majority` | 233.152 |
| `Swing` | 111.242 |
| `—` | 60.516 |
| `First Division` | 1.658 |
| `League of Ireland` | 40 |
| `Third Division` | 913 |
| Sentinella assente | 0 |

I tre controlli multi-parola full hanno frequenza inferiore ai valori elettorali, ma non df=1. Non equivalgono alle query rare dei sottoinsiemi. Le frequenze complete del vocabolario restano quelle M2; il recupero paginato è verificato per questi valori di controllo, senza affermare di aver cercato separatamente tutti i 9.357.185 valori.

### Query e conseguenze pratiche

| Query full, k=5, senza esclusione | `{Turnout, Majority}` | `{League of Ireland, Third Division}` |
|---|---:|---:|
| Posting lette = W(Q) | 574.368 | 953 |
| Candidati distinti | 350.542 | 949 |
| Pagine posting non vuote / richieste posting | 576 / 578 | 2 / 4 |
| Richieste HTTP totali | 581 | 7 |
| Recupero posting | 12.229,64 ms | 44,78 ms |
| Conteggio Python | 382,60 ms | 0,34 ms |
| Ranking heap | 42,27 ms | 0,22 ms |
| Metadati vincitori | 16,17 ms | 10,39 ms |
| Overhead residuo | 431,24 ms | 11,11 ms |
| Totale MergeList | 13.101,92 ms | 66,84 ms |

Entrambe le query restituiscono lo stesso ranking di Brute Force. Nella prima i cinque vincitori hanno overlap 2 e coverage 1; nella seconda i primi quattro hanno overlap 2, il quinto overlap 1 (coverage 0,5). Questo certifica l'intersezione esatta per queste query, senza giudicare l'utilità semantica dei risultati.

Nella query frequente, chiedere solo cinque risultati comporta comunque il recupero completo di 574.368 appartenenze: le colonne presenti in entrambe le posting vengono contate una volta per valore. Le 581 richieste comprendono 578 richieste posting (due terminali vuote), due chiamate PIT e una per i metadati finali. Il recupero occupa circa il 93% del tempo, mentre l'heap circa lo 0,32%: in questa esecuzione il costo principale è ottenere tutte le posting, non selezionare cinque vincitori. Non basta ridurre k per eliminare quel costo.

Con esclusione della sorgente, la query frequente conserva conteggi e impiega 13,53 s; la sorgente non conteneva quei valori. Nella query multi-parola i candidati scendono da 949 a 948, le posting rimangono 953 e il totale è 61,24 ms: l'esclusione opera correttamente dopo la lettura. La sentinella assente restituisce zero risultati in 13,56/15,87 ms, con tre chiamate API. Le due query vuote restituiscono subito zero risultati senza HTTP o PIT. Gli otto confronti full includono entrambe le varianti di esclusione per ciascuna delle quattro query.

### Revisione, risorse e limiti

La revisione ha verificato hash e schemi M2, provenienza concordante nei report, hash del codice corrente, log bulk vuoto (0 byte), hash e otto record JSONL con stato `ok`. W(Q), contatori HTTP, timer disgiunti e overhead si riconciliano per ogni query. Le frequenze attese coincidono con quelle indicizzate e con il numero di ID paginati registrato dallo smoke. Controlli live di sola lettura confermano UUID, blocco scrittura, refresh ripristinato al default, documenti, assenza di vuote/valori ignorati e otto frequenze. Cluster green e zero contesti di ricerca aperti al momento del controllo. Non sono stati ripetuti indicizzazione, paginazione completa o Brute Force.

Il report `paging_api_metrics` registra separatamente l'audit delle otto posting: 763 chiamate API, di cui 761 richieste posting e due PIT, 753 pagine non vuote, circa 16,97 s di recupero. Non rappresenta una query top-k; i suoi campi di conteggio/ranking/totale non valorizzati non vanno interpretati come tempi nulli delle query.

Il picco working set del solo processo Python è 514.347.008 byte (circa 490,52 MiB); esclude Elasticsearch e Docker. Lo snapshot finale registra 2.306.818.048 byte di RAM libera (circa 2,15 GiB) su circa 15,16 GiB fisici e circa 623,72 GiB di disco libero: non misura il minimo di RAM durante il run, il picco dell'intero sistema o lo spazio occupato dall'indice. Il timer 407,32 s esclude preparazione precedente dello scope e smoke successivi.

Brute Force impiega circa 68,53–74,01 s per query non vuota, includendo lettura/decodifica del Parquet completo e intersezioni indipendenti. Il confronto non usa dati già residenti in memoria; cache e condizioni I/O non sono controllate e mancano ripetizioni. Non si deducono speedup scientifici o leggi di scalabilità da questi tempi. Otto query full non sostituiscono validazione sistematica M4, annotazione semantica o esperimenti E01–E05 M5.

Rieseguito in questa revisione: `.\.venv\Scripts\python.exe -m pytest -m "not integration"`, **76 superati, 1 deselezionato in 10,57 s**. Il test di integrazione è escluso intenzionalmente; il precedente run completo di 77 test superati resta documentato separatamente. Nessun nuovo indice di test creato. M3 è completata nelle quattro sottofasi; M4, M5 e M6 rimangono da avviare.
