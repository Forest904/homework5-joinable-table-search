> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# Dataset — discovery M1

Fonte dichiarata: [Mentor Datasets](https://gitlab.com/Rm3UofA/Mentor/Datasets), sezione Tables. Il README fornito descrive circa 550.000 tabelle Wikipedia in JSON Lines. La scansione locale M1 conta **550.271 righe fisiche**; M2 ha successivamente decodificato e accettato tutte le tabelle, confermando lo stesso SHA-256 e l'unicità degli ID. Run completo revisionato il **6 dicembre 2026**: **2.469.387 colonne**, **25.174.440 appartenenze valore-colonna distinte**, **9.357.185 valori normalizzati distinti**. Risultati globali e conclusioni in `docs/v1/processing.md`; le sezioni di discovery qui sotto conservano le osservazioni campionarie M1.

## Acquisizione

Il gruppo conferma il download manuale il **4 dicembre 2026** di archivi **`.tar.gz`**, poi estratti con **WinRAR**. Nomi degli archivi, URL specifici di download e checksum del fornitore non sono stati comunicati: non si ricostruiscono per supposizione. Gli originali estratti restano immutati e non versionati.

Inventario verificato il 5 dicembre 2026 tramite metadati del filesystem:

| File locale | Dimensione (byte) | Ruolo |
|---|---:|---|
| `data/raw/tables.json` | 15.278.412.180 | Corpus Tables del progetto |
| `data/raw/bicolumnsAll.json` | 3.549.952.433 | BiColumns, opzionale P2, non analizzato in M1 |
| `data/raw/bicolumnsTyped.json` | 1.693.681.143 | BiColumns, opzionale P2, non analizzato in M1 |

`dataset.raw_path` in `config/settings.yaml` è stato allineato a `data/raw/tables.json`. I primi byte e i record campionati confermano testo JSON Lines UTF-8 non compresso, con un oggetto per riga. L'estensione `.json` non indica un array dell'intero corpus. La validità JSON di tutte le righe è stata verificata nel successivo run M2, senza esclusioni.

## Scansione completa e campione finale

Artefatto di riferimento: `results/statistics/discovery-full.json`, prodotto dall'utente con `python -m src.discovery --config config/settings.yaml --full-scan`, poi analizzato e verificato dall'agente. Il codice riutilizzabile è in `src/discovery.py`; non sostituisce reader, extractor o pipeline Parquet di M2.

- Scansionati tutti i **15.278.412.180 byte** fino a EOF: **550.271 righe fisiche**. `complete_scan = true`, `sampling_frame = entire_file`.
- SHA-256 del raw: `7cab75eee7a298e18fd9c64cd6f8f041d0f7969cd2f7e23d94890a9328433800`.
- Reservoir uniforme sulle righe dell'intero file, **seed 42**, **200 righe selezionate**, distribuite tra le righe originali 11.806 e 548.476. Tutte sono oggetti JSON strutturalmente validi per i controlli M1 e hanno ID distinti nel campione.
- Campione locale: `data/processed/discovery/full-sample.jsonl`, **4.555.967 byte**, escluso da Git; SHA-256 `7bd0deb1ba536dc657741963fff4825f8be35b88d48f35200a2d5d37a681c8d7`.
- Riga più grande nell'intero file: **12.298.478 byte**, circa **11,73 MiB**. Non è una misura del testo di una singola cella né della RAM del record decodificato.
- Provenienza del run: Python **3.12.10**, DuckDB **1.5.6**, `Windows-11-10.0.26300-SP0`; commit base `3099ce4` con working tree modificata. Hash del codice eseguito: `4687cc39c8354358146ed37895bfbed9309bb3432d21a479529bcedc4e6f684e`.

Il manifest riporta circa **33,68 secondi** per lettura/hash/campionamento, con I/O non controllato: è un dato tecnico di questo run, **non un benchmark** della pipeline o di MergeList. La profilazione successiva del campione non è inclusa in quel tempo.

La revisione ha verificato metadati del raw, hash del codice e del campione, SHA di ogni riga campionata, selezione deterministica delle 200 righe e uguaglianza completa fra diagnostici ricalcolati e JSON salvato. Il file completo non è stato riletto o ricalcolato dall'agente. L'hash globale proviene dalla scansione dell'utente; senza checksum esterno non prova integrità rispetto al fornitore.

**Limite della sola discovery M1:** solo le 200 righe selezionate erano state decodificate; quel conteggio non certificava la validità JSON del corpus, verificata poi da M2. Frequenze, distribuzioni e anomalie sotto riportate restano riferite al campione e non vanno confuse con i risultati globali in `docs/v1/processing.md`.

### Prefisso iniziale conservato come confronto

`results/statistics/discovery-prefix.json` conserva la prima esplorazione: 1.000 righe, 30.546.619 byte, 200 record campionati con seed 42, 911 colonne e 2 colonne vuote. Il relativo SHA dei soli byte del prefisso è `2e188247516eff840ce35e770f4a6664cd23cce629008a7660ee911dfce32a02`; non è l'hash del corpus. Questi risultati non vengono sostituiti o presentati come rappresentativi e le loro proiezioni sono superate dal campione sull'intero file.

## Schema osservato sui record reali

| Campo | Forma osservata e uso |
|---|---|
| `_id` | Oggetto con `$oid` stringa; identificativo di tabella candidato |
| `id` | Stringa URI DBpedia con pagina e riferimento alla tabella; conservarla come provenienza |
| `referenceContext` | Stringa con il contesto della pagina Wikipedia |
| `cells` | Lista di oggetti; l'ordine nella lista non determina la colonna |
| `cells[].Coordinates` | Oggetto con interi `row` e `column`, zero-based |
| `maxDimensions` | Oggetto con `row` e `column` massimi inclusivi: righe = row + 1, colonne = column + 1 |
| `cells[].isHeader` | Booleano; può essere `true` anche dopo la prima riga |
| `cells[].cleanedText` | Stringa nel campione; osservate stringhe vuote/spazi, non JSON null o campo assente |
| `headersCleaned` | Lista presente in 181 record e campo assente in 19: metadato opzionale, non una mappa posizionale né un requisito di validità |
| `keyColumn` | Intero; tutte le 200 posizioni campionate sono entro i limiti, ma l'euristica non certifica una chiave |
| `beginIndex`, `endIndex` | Stringhe nel campione, non interi da inferire dal nome; non servono al matching |

Nel campione sono presenti **13.312 celle**, **1.181 celle header**, **1.770 testi vuoti o di soli spazi** e **1.035 coordinate della griglia senza cella**. I conteggi diagnostici dei testi includono anche eventuali header vuoti; non sono lo stesso denominatore dei nulli di una colonna di ricerca.

| Caratteristica | Tabelle nel campione (N = 200) |
|---|---:|
| Header dopo la prima riga | 23 |
| Header su più righe | 23 |
| Nessun header segnalato | 16 |
| Griglia con coordinate senza cella | 8 |
| `headersCleaned` assente | 19 |
| Coordinate duplicate o fuori limite | 0 osservate |

Queste caratteristiche possono sovrapporsi. Coordinate mancanti non provano celle unite; non sono state osservate annotazioni `rowspan`/`colspan` nei testi HTML controllati del campione. Non si espandono celle né si inventano valori per ricostruire rettangoli. Assenza di anomalie nel campione non ne dimostra l'assenza nel corpus.

Esempi riproducibili nel campione locale: riga 26.951 senza header; riga 22.825 con header alle righe fisiche 0 e 1; riga 38.384 con coordinate mancanti. I numeri di riga originali e gli ID sono nel manifest.

## Contratto conservativo da applicare in M2

La discovery diagnostica questo contratto su piccoli record. La pipeline M2 è implementata e il run completo è stato revisionato il 6 dicembre 2026. Comandi, schemi effettivi, misure globali e limiti in `docs/v1/processing.md`.

1. Identificare le posizioni con `Coordinates.row` e `.column`, mai con `headersCleaned` o con l'ordine della lista di celle. `maxDimensions` definisce l'estensione fisica della griglia.
2. Separare ogni cella con `isHeader == true`, in qualunque riga/colonna. Non eliminare automaticamente l'intera prima riga o altre righe contenenti header. I testi di header rimangono metadati di presentazione.
3. Per celle non header: distinguere cella assente, `cleanedText` assente, JSON null e stringa vuota dopo `str.strip()`. Sono categorie diverse, tutte senza valore di ricerca. Non confondere la stringa `null` con JSON null.
4. Conservare il testo come stringa, applicare solo trim, mantenere il case e deduplicare per colonna. Non tokenizzare valori multi-parola; preservare `0`, `NA`, `-`, `null`, anni e valori frequenti. I numeri JSON non stringa sono uno schema inatteso da segnalare, non una conversione automatica.
5. Segnalare e mettere in quarantena per la futura indicizzazione record con dimensioni/coordinate non intere o negative, coordinate oltre i limiti, coordinate duplicate, flag header non booleani, testo non stringa/non nullo, Unicode non codificabile o ID mancante. Non scegliere il primo/ultimo valore in conflitto e non correggere le coordinate per euristica. Conservare conteggi e motivazione dei record esclusi.
6. Non usare l'assenza di header o di `keyColumn` valido come criterio di esclusione. Una colonna con zero valori validi resta nelle statistiche strutturali, ma non nell'indice.
   Anche `headersCleaned` assente è ammesso: ricavare gli header dalle singole celle e non escludere la tabella per questo metadato mancante.
7. ID deterministico adottato in M2: `table_id = _id.$oid`, `column_id = mentor:{table_id}:{column_index}`. Stabilità riferita a questa versione raw, senza fallback a titoli o testo. Il run completo ha verificato zero ID tabella duplicati e 2.469.387 ID colonna unici; M3 ha successivamente riconciliato 2.355.380 documenti non vuoti e 114.007 colonne vuote escluse dall'indice, conservate nei Parquet.

Coordinate duplicate, JSON null, campo testo assente, colonna vuota e header ripetuti sono coperti dalla fixture **sintetica** `data/synthetic/mentor_schema_cases.jsonl`, costruita manualmente usando la forma di coordinate osservata. Non sono presentati come esempi reali del corpus.

### Conteggi e schema intermedio previsto

Per colonna valida: `row_count` = numero di righe fisiche, `header_count` = celle header presenti, `non_null_count` = celle non header con stringa valida (inclusi duplicati), `null_count` = coordinate senza cella + testi mancanti/nulli/vuoti nelle celle non header. Vale `row_count = header_count + null_count + non_null_count`; `distinct_count <= non_null_count`. Celle header vuote appartengono solo alla categoria header in questa partizione.

Schema Parquet implementato e verificato sul campione M2: `table_id`, `column_id`, `source` stringhe; `column_index`, `row_count`, `header_count`, `missing_cell_count`, `non_null_count`, `distinct_count`, `null_count` int64; `header` stringa nullable con le etichette delle celle header in ordine di riga per la visualizzazione; `values` lista di stringhe distinte; `is_key_column` booleano nullable. La presentazione dell'header non modifica i valori di ricerca. Categorie dettagliate dei mancanti restano disponibili nelle colonne e nei diagnostici. Versioni di contratto e normalizzazione nei manifest M2: `mentor-oid-column-v1` e `trim-case-sensitive-v1`. Schema completo e percorsi in `docs/v1/processing.md`.

## Dimensioni e stime preliminari

Aggregazioni DuckDB sui 200 record campionati; non sul corpus completo:

| Metrica | N | Media | Mediana | p95 | Massimo |
|---|---:|---:|---:|---:|---:|
| Righe fisiche per tabella | 200 | 14,25 | 9 | 45,15 | 115 |
| Colonne per tabella | 200 | 4,67 | 4 | 7,05 | 68 |
| Distinti per colonna | 934 | 7,574 | 5 | 21 | 105 |

Le **934 colonne** comprendono **58 colonne vuote** (6,21%); **876** hanno almeno un valore di ricerca. Le appartenenze valore-colonna distinte sono **7.074**, non la dimensione del vocabolario globale. I distinti valgono dopo trim case-sensitive ed esclusione delle singole celle header. Partizione riconciliata: 14.347 posizioni = 1.181 header + 2.788 nulli + 10.378 valori non nulli, prima della deduplicazione.

Il testo di cella non vuoto più lungo ispezionato nel campione finale occupa **418 byte UTF-8** prima del trim; il precedente campione del prefisso arrivava a 952 byte. Nessuno dei due massimi garantisce il rispetto dei limiti dei termini Elasticsearch nel resto del file.

### Outlier e confronto con il prefisso

La tabella alla riga **537.850**, ID `5a70ec0cc868a712fd7b8741`, ha **34 righe e 68 colonne**. Gli indici massimi osservati nelle celle sono effettivamente 33 e 67, coerenti con `maxDimensions`. Ha 1.320 celle, 992 coordinate mancanti e **53 colonne vuote su 68**. Quindi una sola tabella concentra **53 delle 58 colonne vuote** e **992 delle 1.035 coordinate mancanti** del campione. Va conservata nelle statistiche; eliminarla automaticamente altererebbe i risultati.

| Media osservata | Prefisso, 200 record | Intero file, 200 record |
|---|---:|---:|
| Righe per tabella | 20,79 | 14,25 |
| Colonne per tabella | 4,555 | 4,67 |
| Distinti per colonna | 13,733 | 7,574 |

Sono due campioni diversi, non un cambiamento del corpus o un test di significatività. Il campionamento uniforme sul file rimuove il vincolo al prefisso, ma 200 record non garantiscono precisione sulle code o sugli outlier; non sono stati calcolati intervalli di confidenza.

### Proiezioni di risorse, non misure globali

Usando le **550.271 righe fisiche conteggiate** e le medie del campione finale, il manifest M1 proiettava circa **2,57 milioni di colonne**, **2,41 milioni non vuote**, **19,46 milioni di appartenenze distinte** e **0,326 GiB di solo payload UTF-8 dei valori distinti**. Sono stime condizionate storiche, superate per le quantità misurate dal successivo run M2: 2.469.387 colonne, 2.355.380 non vuote e 25.174.440 appartenenze distinte. Non sono previsioni dello spazio dell'indice. Metadata, serializzazione, compressione Parquet e overhead Elasticsearch sono esclusi dal payload stimato.

La proiezione ricorsiva degli oggetti Python è circa **35,22 GiB** se tutti i record somigliassero al campione; il record campionato più pesante decodificato occupa circa **0,785 MiB**, secondo `sys.getsizeof`. Non sono misure RSS né limiti RAM garantiti. La riga raw massima dell'intero file (11,73 MiB) è molto più grande di quelle campionate: per M2 servono streaming, batch e controlli di memoria anche sui casi estremi. Per stime credibili di disco Parquet/indice servirà un pilot misurato nelle milestone successive.

## Riproduzione e riuso della scansione

La scansione completa è stata eseguita dall'utente e revisionata; **non serve ripeterla**. Per riusare gli artefatti compatibili dalla root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m src.discovery --config config/settings.yaml --full-scan
```

Il comando riutilizza il JSON e il campione locale se parametri, percorsi, dimensione/mtime del raw, hash del codice e hash del campione coincidono. In caso contrario avvia una nuova lettura completa: non lanciarlo per una semplice revisione del JSON, ma soltanto quando è davvero necessario rigenerare gli artefatti. Non richiede Elasticsearch.

Output conservati: `results/statistics/discovery-full.json` e `data/processed/discovery/full-sample.jsonl`. La revisione ha verificato il riuso anche sostituendo la funzione di scansione con un errore preventivo: nessun fallback costoso può essere passato inosservato in quella verifica. Il notebook preferisce il manifest completo e mostra il confronto con il prefisso.

Limiti espliciti in configurazione: riga massima 64 MiB, reservoir raw massimo 128 MiB. Se superati lo script fallisce con errore, senza troncare o scartare silenziosamente dati; adeguare il budget e ripetere solo dopo valutazione delle risorse. Un hash locale identifica la versione del file, ma non prova da solo l'integrità rispetto al fornitore senza un checksum esterno. Il conteggio completo delle righe non prova che ogni riga sia una tabella JSON valida.

Il notebook `analysis/01_dataset_exploration.ipynb` richiama gli artefatti della discovery e non avvia scansioni costose. La copia eseguita, con anteprime di celle reali, resta locale in `data/processed/discovery/01_dataset_exploration.executed.ipynb`, esclusa da Git.

## Verifiche effettivamente eseguite

- `.\.venv\Scripts\python.exe -m pytest tests/test_discovery.py`: **24 superati**, inclusa regressione per `headersCleaned` assente.
- `.\.venv\Scripts\python.exe -m pytest`: **26 superati**, nessun test fallito o saltato.
- Discovery sul prefisso: eseguita; riesecuzione con artefatti compatibili verificata senza una nuova scansione.
- Notebook aggiornato con outlier e confronto prefisso/intero file; **8 celle di codice eseguite** con `.venv` sul manifest completo, senza errori. Output reale mantenuto solo nella copia locale ignorata da Git.
- Percorso `--full-scan`: verificato su file sintetici temporanei e poi eseguito dall'utente sul corpus reale. Il report reale è stato riconciliato con il campione salvato, senza ripetere la scansione del corpus.
- Test coprono nulli distinti, testo vuoto, duplicati, case-sensitive, valori multi-parola esatti, header tardivi, colonne vuote, coordinate in conflitto, schemi invalidi, UTF-8 invalido, chiavi JSON duplicate, limiti di memoria, conservazione del raw e riuso del manifest. Il primo test di riuso aveva rilevato chiavi numeriche/stringhe diverse dopo serializzazione JSON: corretto il formato del risultato, mantenendo l'asserzione di uguaglianza completa.

**M1 completata il 5 dicembre 2026:** inventario, hash, conteggio delle righe, schema campionato, fixture, regole conservative e stime preliminari sono documentati. URL/nomi degli archivi e checksum esterni mancanti restano limiti di tracciabilità. Validazione di tutte le righe, unicità globale degli ID, Parquet, statistiche globali e misure effettive di risorse appartengono a M2 e successive; non sono dichiarati acquisiti da questa discovery.

## Verifica mirata M3.1 (6 dicembre 2026)

Manifest e schema Parquet M2 verificati senza rigenerazione. Report con ID, coordinate e hash delle sole righe lette: `results/statistics/m3-contracts.json`. Nella tabella alla riga 1.075 (`5a708ab8c868a712fd72ab62`), `Majority` e `Turnout` sono celle non header nelle colonne 0, 1 e 2; `Swing` è non header nella colonna 3. Il simbolo `—` compare con `isHeader=false` alla riga 432 (`5a708a8cc868a712fd72a882`), con header su più righe. Le righe 22.825 e 26.951 confermano rispettivamente header multipli e assenti. La riga 16.799 conferma l'outlier da 28.999 colonne già documentato. Non è stato dedotto alcun nuovo criterio di esclusione: valgono i flag originali, non l'apparenza lessicale o la frequenza dei testi.
