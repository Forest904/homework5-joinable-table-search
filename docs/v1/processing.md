> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# M2 — Pipeline, statistiche e run completo

Aggiornamento successivo M4 (6 dicembre 2026): campione Parquet riutilizzato senza rigenerazione per 20 query differenziali reali; suite complessiva 132 test superati. Nessuna modifica a preprocessing o normalizzazione. Evidenze e limiti in [validation.md](validation.md); le verifiche di correttezza allora future sotto conservano il contesto del run M2.

**Stato al 6 dicembre 2026: M2 completata.** L'utente ha eseguito il preprocessing e la profilazione del corpus completo; manifest, artefatti, aggregati e figure sono stati revisionati. Tutte le 550.271 tabelle sono accettate, senza ID duplicati o violazioni degli invarianti. La successiva M3 è ora completata: i medesimi Parquet, senza rigenerazione o cambi di normalizzazione, hanno prodotto 2.355.380 documenti Elasticsearch, riconciliati con le colonne non vuote M2. Le 114.007 vuote restano nei Parquet; frequenze e posting di controllo coincidono. Evidenze e limiti in [search.md](search.md).

## Riproduzione e riuso del run completo

Il run completo esiste già e **non va ripetuto**. I comandi seguenti ne verificano il riuso quando gli artefatti sono compatibili. Il codice non avvia automaticamente una nuova elaborazione su cartelle incompatibili/incomplete.

Dalla root del progetto, in PowerShell:

```powershell
.\analysis\run_m2_full.ps1
```

Lo script usa esclusivamente `.venv`, esegue i due comandi seguenti in sequenza e interrompe la procedura se uno fallisce. Non cambia la policy PowerShell del PC. Se l'esecuzione di script è bloccata dalla policy locale, usare direttamente questi comandi, eseguendo il secondo solo dopo l'esito positivo del primo:

```powershell
.\.venv\Scripts\python.exe -m src.pipeline --config config/settings.yaml --mode full
.\.venv\Scripts\python.exe -m analysis.generate_statistics --config config/settings.yaml --mode full
```

Il primo comando legge i 15,3 GB originali una sola volta, decodifica ogni riga e verifica SHA-256 e conteggio rispetto a M1. Il secondo legge i Parquet prodotti: non ripete la lettura del raw e non richiede Elasticsearch. Il campione M1 e i file originali restano immutati. Le righe di avanzamento del primo comando sono emesse circa ogni 256 MiB.

Al termine, i file principali da revisionare sono:

- `data/processed/m2/v1/full/manifest.json`: provenienza, versioni, conteggi, ID duplicati, invarianti, tempi, risorse e hash degli artefatti.
- `data/processed/m2/v1/full/rejections.jsonl`: motivi e posizione di ogni record escluso, senza duplicare il testo raw.
- `results/statistics/m2/full/summary.json`: distribuzioni, frequenze, limiti e hash dei risultati.
- `results/figures/m2/full/`: G01–G07 in SVG e PNG.

Il manifest di preprocessing è scritto soltanto dopo tutti i controlli; `summary.json` soltanto dopo aggregazioni e figure riuscite. In caso di errore, conservare messaggio e cartella parziale per la diagnosi. Non cancellare il raw, non modificare le esclusioni e non rilanciare automaticamente su un'altra cartella.

## Riuso e versionamento dei run

I comandi riusano un run compatibile dopo la verifica degli hash degli output. Parametri, metadati dell'input, codice, versione della normalizzazione e provenienza sono registrati nel manifest. Il riuso non ricalcola l'hash del raw: si basa sui metadati già verificati e sugli hash degli artefatti; il file originale deve restare immutabile.

Una cartella esistente incompleta o incompatibile causa un errore, senza sovrascrittura. Per un run nuovo intenzionale usare `--output` nel preprocessing e poi `--run`, `--statistics`, `--figures` nel profiling, indicando cartelle nuove coerenti. La cartella iniziale `data/processed/m2/sample/` è un pilot precedente all'aggiunta delle misure di memoria; il campione verificato corrente è **`data/processed/m2/v1/sample/`**.

## Reader, estrazione e quarantena

`src/dataset_reader.py` legge una riga binaria per volta e registra numero di riga, offset nel file letto e SHA-256 dei byte originali della riga. Decodifica UTF-8 e JSON rigorosa: campi duplicati, costanti non JSON, righe vuote o malformate sono diagnosticate. Nel campione i numeri di riga provengono dal corpus originale, mentre l'offset si riferisce al file campione.

`src/column_extractor.py` riusa i controlli strutturali M1 (`inspect_table`) e applica il contratto di `docs/v1/dataset.md`: coordinate reali, esclusione delle singole celle `isHeader`, trim case-sensitive, valori distinti interi e senza conversioni numeriche. La funzione condivisa `src.preprocessing.normalize_values` applica la stessa normalizzazione alle future query. Header tardivi, header assenti, `headersCleaned` assente, colonne vuote e `keyColumn` non valido non causano esclusione.

Record con schema invalido sono conservati nei diagnostici e non producono colonne di ricerca. Metadati ID/sorgente non stringa o con Unicode non codificabile sono segnalati come `invalid_metadata`. Gli ID leggibili restano disponibili anche sui record invalidi per la verifica globale. Se uno stesso ID di tabella compare più volte, **tutti** i record con quell'ID vengono messi in quarantena: non viene scelto arbitrariamente il primo o l'ultimo. Gli ID mancanti non vengono inventati. La verifica vale per il corpus del run: sul campione non prova unicità globale.

Le colonne vuote delle tabelle accettate sono presenti nei Parquet e nelle statistiche, con `values = []`; saranno escluse dall'indice in M3. Un valore normalizzato di oltre **32.766 byte UTF-8** viene conservato integralmente e segnalato tramite `overlong_value_count`: non è dichiarato compatibile con il termine `keyword` di Elasticsearch e richiederà verifica in M3. Nessun valore è troncato o rimosso per questo limite diagnostico.

## Schemi Parquet espliciti

`data/processed/m2/v1/{sample,full}/columns.parquet` contiene una riga per colonna di una tabella accettata:

| Campi | Tipo Arrow |
|---|---|
| `table_id`, `column_id`, `source`, `header` | string; sorgente/header possono essere null |
| `line_number`, `column_index`, `row_count`, `header_count` | int64 |
| `missing_cell_count`, `missing_text_count`, `json_null_count`, `blank_count` | int64 |
| `null_count`, `non_null_count`, `distinct_count` | int64 |
| `distinct_value_utf8_bytes`, `max_value_utf8_bytes`, `overlong_value_count` | int64 |
| `values` | list di string, distinte e ordinate per riproducibilità |
| `is_key_column` | boolean nullable: null se l'euristica non è valida |

`column_id = mentor:{table_id}:{column_index}`, versione `mentor-oid-column-v1`. L'header per visualizzazione concatena le etichette delle celle header, ordinate per riga, con ` | `; non contribuisce ai valori di ricerca. Normalizzazione `trim-case-sensitive-v1`.

`tables.parquet`, nella stessa cartella, conserva **tutte le righe lette**, anche non JSON o escluse: ID/sorgente disponibili, riga, offset, SHA della riga, dimensioni note, conteggi strutturali, `valid_structure`, `accepted`, lista `issues` ed eventuale `parse_error`. I campi non ricostruibili sono null, non zero inventato. `valid_structure` non include il conflitto globale di ID, mentre `accepted` lo include. I conteggi su griglie invalide sono diagnostici e non entrano nelle distribuzioni delle tabelle accettate. Le categorie di testo nella tabella includono anche gli header, come nella discovery; quelle per colonna riguardano solo celle non header.

Invarianti verificati dopo rilettura dei Parquet:

```text
row_count = header_count + null_count + non_null_count
null_count = missing_cell_count + missing_text_count + json_null_count + blank_count
distinct_count <= non_null_count
distinct_count = lunghezza(values) = numero di valori unici di values
numero colonne = somma column_count delle tabelle accettate
column_id univoci; nessuna colonna proveniente da tabella esclusa
somma document_frequency = somma distinct_count
```

## Aggregazioni e figure

`analysis/generate_statistics.py` usa DuckDB sui Parquet, senza caricare corpus o vocabolario in liste Python/Pandas. Salva separatamente:

- `table_metrics.parquet`: dimensioni e conteggi per tabella accettata;
- `values.parquet`: ogni valore normalizzato e `document_frequency`, contata per colonna distinta;
- `issues.parquet`: numero di tabelle con ciascun diagnostico, anche escluse;
- `column_count_distribution.parquet`: distribuzione esatta delle larghezze;
- `aggregates.json`: classi, conteggi grezzi, distribuzioni e primi 20 valori;
- `summary.json`: riepilogo, provenienza e hash di Parquet, aggregati e figure.

G01 mostra l'istogramma delle righe e l'ECDF valutata ai limiti delle classi. G02 mostra le singole larghezze se al massimo 50 diverse, altrimenti classi. G03 mostra nulli per tabella e quota sui posti non header; G04 include le colonne vuote. G05 esclude le colonne vuote dal rapporto distinti/non nulli perché indefinito. G06 mostra le frequenze dei valori come lunghezze delle posting list **del corpus analizzato**, senza usare Elasticsearch. G07 mostra i 20 valori più frequenti; le etichette sono abbreviate solo nella figura, i dati JSON/Parquet restano integri. G08 opzionale è rinviato.

Classi numeriche non sovrapposte `[lower, upper)`; per i rapporti il valore esattamente 1 ha una classe finale separata. Il totale dei conteggi viene riconciliato con N; denominatori nulli sono contati e dichiarati. Le figure riportano provenienza, N, unità, versione di normalizzazione e SHA dell'input. Le frequenze sul campione non sono frequenze globali.

## Risorse e risultati effettivi sul campione

Verificato il **6 dicembre 2026**, su Windows 11/Python 3.12.10, PyArrow 23.0.1, DuckDB 1.5.6 e Matplotlib 3.11.2. Snapshot reale nel manifest: 16 CPU logiche, 16.279.846.912 byte RAM totale, circa 5,85 GiB disponibili prima del preprocessing e circa 628 GiB di disco libero.

Limiti configurati: scrittura iniziale a batch al massimo 1.000 righe o 8 MiB di payload stimato, riga raw al massimo 64 MiB, larghezza al massimo 100.000 colonne; superare i limiti di riga/larghezza interrompe il run, senza esclusioni silenziose. Il budget batch non include overhead Python/Arrow e un singolo record può superarlo. La rilettura finale per fissare lo schema Arrow usa batch da 1.000 righe e non garantisce il medesimo limite in byte. Ogni tabella è decodificata in memoria, poi rilasciata; non viene creata una lista del corpus. DuckDB usa 2 thread, limite interno 512 MB e cartella temporanea dedicata al run su disco. Questi limiti **non sono un tetto alla memoria RSS dell'intero processo**.

| Misura sul campione reale | Risultato |
|---|---:|
| Righe lette / tabelle accettate / escluse | 200 / 200 / 0 |
| Colonne totali / non vuote / vuote | 934 / 876 / 58 |
| Appartenenze valore-colonna distinte | 7.074 |
| Vocabolario distinto nel campione | 5.466 |
| Document frequency media / massima | 1,294 / 131 |
| Valore più frequente | `Turnout`, 131 colonne |
| Nulli non header per tabella: media / mediana / massimo | 13,94 / 0 / 1.991 |
| Valori oltre 32.766 byte nel campione | 0 osservati |
| Preprocessing, inclusi scrittura e riconciliazione | circa 0,82 s |
| Profilazione e 7 coppie SVG/PNG | circa 4,10 s |
| Picco working set Windows: preprocessing / profilazione | circa 122,2 / 177,7 MiB |

I conteggi di righe/colonne/cardinalità coincidono con M1; ogni riga campionata è riconciliata tramite numero originale e SHA. Il preprocessing produce circa 135 kB di artefatti locali inclusi manifest; statistiche circa 89 kB; figure circa 886 kB. Sono misure di un singolo run piccolo, con cache/I/O non controllati, **non benchmark né garanzie per il corpus completo**. In particolare la riga raw più grande del campione è 222.381 byte, molto meno degli 11,73 MiB massimi osservati nell'intero file. Non è stato misurato un limite di risorse che giustifichi la chiusura di M2 sul solo campione.

Evidenza compatta versionabile del campione: `results/statistics/m2-sample.json`; quella del corpus completo è `results/statistics/m2-full.json`. Manifest completi, campioni e Parquet restano locali e ignorati da Git. Il run completo è stato prodotto dall'utente e revisionato successivamente, come descritto sotto.

## Comandi verificati e attività aperte

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_dataset_reader.py tests/test_preprocessing.py tests/test_pipeline.py tests/test_statistics.py
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m src.pipeline --mode sample
.\.venv\Scripts\python.exe -m analysis.generate_statistics --mode sample
```

22 test M2 e 48 test complessivi superati, nessuno saltato. Copertura: normalizzazione, categorie di nulli, header tardivi/assenti, testo multi-parola esatto, ordine delle celle, ID deterministici, coordinate in conflitto, duplicati globali inclusi record invalidi, conservazione delle colonne vuote e dei valori lunghi, JSON rigoroso, limiti di lettura, Arrow/Parquet, riconciliazione, frequenze per colonna, denominatori indefiniti, classi e figure. Il primo test del profiling aveva rilevato un alias SQL senza `AS`: corretto il codice, lasciando intatte le aspettative manuali.

Il notebook `analysis/02_dataset_statistics.ipynb` legge soltanto artefatti già prodotti, preferendo il run completo se disponibile. Eseguite le 5 celle di codice con `.venv` sul campione senza errori; controllati visivamente G03 e G07. Non avvia preprocessing o profilazioni e non carica il vocabolario completo. La copia con output resta locale in `data/processed/m2/v1/sample/02_dataset_statistics.executed.ipynb`. Sintassi dello script PowerShell verificata senza eseguire il run completo; verificati riuso protetto da scansioni e frequenze del campione anche con conteggio Python indipendente.

**M2 completata:** esecuzione completa dell'utente e revisione di manifest, esclusioni, risorse e statistiche globali concluse il 6 dicembre 2026. Le verifiche di MergeList e dell'indice appartengono alle milestone successive.

## Risultati e conclusioni sul corpus completo

Fonti immutate: `data/processed/m2/v1/full/manifest.json`, `results/statistics/m2/full/summary.json` e `aggregates.json`. Preprocessing terminato il 6 dicembre 2026 alle 12:02 CET, profilazione alle 13:27 CET (timestamp UTC dei manifest convertiti). Codice e versioni coincidono con il campione verificato. Il run mantiene il commit base `3099ce4` con working tree modificata: non attribuire i risultati al solo contenuto di quel commit.

| Quantità osservata | Corpus completo |
|---|---:|
| Righe decodificate / tabelle accettate | 550.271 / 550.271 |
| Tabelle escluse / ID tabella duplicati / violazioni invarianti | 0 / 0 / 0 |
| Colonne totali / non vuote / vuote | 2.469.387 / 2.355.380 / 114.007 |
| Percentuale colonne vuote | 4,6168% |
| Appartenenze valore-colonna distinte | 25.174.440 |
| Valori normalizzati distinti (vocabolario) | 9.357.185 |
| Celle presenti / celle header | 43.452.478 / 3.044.429 |
| Coordinate senza cella | 2.815.443 |
| Testi vuoti/spazi, incluse celle header | 3.967.119 |
| `cleanedText` assente / JSON null nelle celle | 0 / 0 |
| Nulli non header / valori non nulli prima della deduplicazione | 6.749.571 / 36.473.921 |
| Massimo valore normalizzato UTF-8 / appartenenze oltre 32.766 byte | 12.705 byte / 0 |

Partizione globale delle colonne: **46.267.921 posizioni = 3.044.429 header + 6.749.571 nulli + 36.473.921 valori non nulli**. Le categorie di testi vuoti che includono header hanno denominatore diverso dai nulli non header. Le appartenenze distinte non sono il vocabolario: lo stesso valore può comparire in più colonne.

| Distribuzione | N | Media | Mediana | p95 | Massimo |
|---|---:|---:|---:|---:|---:|
| Righe per tabella | 550.271 | 18,2044 | 10 | 57 | 6.102 |
| Colonne per tabella | 550.271 | 4,4876 | 4 | 7 | 28.999 |
| Nulli non header per tabella | 550.271 | 12,2659 | 0 | 26 | 608.842 |
| Distinti per colonna, incluse vuote | 2.469.387 | 10,1946 | 6 | 32 | 5.992 |
| Document frequency per valore | 9.357.185 | 2,6904 | 1 | 5 | 341.216 |
| Quota nulli per tabella, posizioni non header | 550.271 | 0,0890 | 0 | 0,3121 | 1 |
| Distinti/non nulli, colonne non vuote | 2.355.380 | 0,8088 | 1 | 1 | 1 |

La media delle quote per tabella non è la quota pesata sulle celle dell'intero corpus. Nessuna tabella ha denominatore nullo per la quota di mancanti; 101 tabelle hanno solo nulli nelle posizioni non header. Le 114.007 colonne vuote sono escluse dal rapporto di unicità, mantenendole nella distribuzione di cardinalità.

Caratteristiche strutturali (possono sovrapporsi): header dopo la prima riga in **78.061** tabelle, header su più righe in **77.014**, nessun header segnalato in **38.430**, coordinate mancanti in **27.721**. La validità strutturale rispetto al contratto non certifica qualità semantica, chiavi o utilità dei join.

### Posting list e implicazioni per M3

**7.390.943 valori (78,99% del vocabolario) compaiono in una sola colonna**; mediana 1 e p95 5, ma la coda raggiunge 341.216. I primi valori sono `Turnout` (341.216 colonne), `Majority` (233.152) e `Swing` (111.242). `Turnout` interessa il 14,49% delle colonne non vuote. Si tratta di frequenze esatte sui Parquet completi, non di richieste già verificate su Elasticsearch.

La coda lunga rende essenziali recupero completo e paginazione coerente delle posting list: un limite alla prima pagina perderebbe match. I valori frequenti rimangono nel baseline, senza filtri euristici; la loro utilità semantica richiederà giudizi separati. Il massimo di 12.705 byte è inferiore alla soglia diagnostica di 32.766, eliminando per questi dati la presenza osservata di termini oltre soglia. La successiva M3 ha verificato mapping, bulk senza valori ignorati e recupero completo delle posting di controllo, inclusa `Turnout`; dettagli in `docs/v1/search.md`.

### Outlier reale e limiti delle stime M1

La tabella alla riga **16.799**, ID `5a708ec4c868a712fd72efa2`, contiene **22 righe e 28.999 colonne**, delle quali **28.994 vuote**. Concentra 608.706 coordinate mancanti e 608.842 nulli non header. La revisione ha letto soltanto questa riga tramite offset (5.412.180 byte), verificando `maxDimensions = {row: 21, column: 28998}`, massimi osservati identici e 28.999 coordinate di colonna distinte. La larghezza non è stata corretta o esclusa per euristica; ciò non prova che la tabella sia semanticamente relazionale.

Il campione M1 stimava circa 19,46 milioni di appartenenze distinte; il conteggio effettivo è **25,17 milioni**. I distinti medi per colonna sono 10,19, contro 7,57 nel campione. Le proiezioni preliminari rimangono conservate come storia della discovery, ma i risultati completi le sostituiscono per pianificare M3. Nessun dato campionario viene riscritto.

### Tempi, memoria e dimensioni effettive

| Misura del singolo run | Risultato |
|---|---:|
| Preprocessing, inclusa riconciliazione | 865,87 s (14,43 min) |
| Sola fase di lettura/estrazione/scrittura iniziale | 812,63 s |
| Profilazione e G01–G07 | 5.082,67 s (84,71 min) |
| Somma dei tempi delle due fasi | 5.948,54 s (99,14 min) |
| Picco working set preprocessing | 1.313.263.616 byte (1.252,43 MiB) |
| Picco working set profiling | 959.295.488 byte (914,86 MiB) |
| `columns.parquet` / `tables.parquet` | 308.107.298 / 34.855.384 byte |
| `values.parquet` / `table_metrics.parquet` | 167.294.195 / 4.680.463 byte |

Il run dimostra che questa pipeline ha elaborato il corpus da 15,28 GB sulla macchina registrata, con RAM totale 16.279.846.912 byte e i budget configurati, senza caricare tutto il raw in memoria. Il limite interno DuckDB di 512 MB non è il limite RSS del processo. La profilazione è la fase osservata più lunga; non sono presenti misure per attribuirne il tempo a singole query, spill, hashing o rendering. Cache/I/O e ripetizioni non controllati: questi tempi non sono benchmark E01–E05, né stime dello spazio dell'indice Elasticsearch. Non è stato misurato il picco di spazio temporaneo su disco.

### Revisione effettivamente eseguita

- Verificati metadati del raw, SHA M1, fingerprint del codice, hash dei tre artefatti di processing e dei 19 artefatti di statistica/figure; report e JSON originali lasciati immutati. Nessuna nuova scansione del corpus o nuova profilazione.
- Verificato il riuso sostituendo reader e connessione di profiling con errori preventivi: nessun fallback costoso può essere stato eseguito in quella prova.
- Verificati schema Arrow, conteggi strutturali dai Parquet, somme dei metrici per tabella, frequenze (`sum(df) = 25.174.440`, vocabolario 9.357.185, massimo 341.216), classi e aggregati rispetto al riepilogo. La document frequency non è stata ricalcolata da zero con una seconda aggregazione del vocabolario.
- `python -m pytest`: **48 test nuovamente superati**, nessun test fallito o saltato. Questi test non validano ancora MergeList o Elasticsearch.
- Eseguite le **5 celle** del notebook 02 sugli artefatti completi, senza errori; output locale in `data/processed/m2/v1/full/02_dataset_statistics.executed.ipynb`. Controllata visivamente G06 sul corpus completo; la coda lunga è rappresentata con classi disgiunte e asse delle frequenze logaritmico.

**Aggiornamento dopo M3:** indicizzazione full e recupero delle posting di controllo verificati il 6 dicembre, con 8 query full senza discrepanze Brute Force. Mapping/bulk non hanno ignorato valori; nessuna modifica al preprocessing. I passaggi sopra descrivono il run M2 originale; le verifiche di indice allora future sono documentate in `docs/v1/search.md`. Rimangono M4 per validazione sistematica e M5 per efficacia ed efficienza. G08 opzionale rinviato; provenienza degli archivi e checksum esterni rimangono limiti documentati in M1.
