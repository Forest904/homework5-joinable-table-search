> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# PRD — Homework 5: Joinable Table Search

**Versione:** 0.5 · 8 dicembre 2026 (passaggio V1/V2 e ambiente di discussione; requisiti algoritmici preservati)
**Stato:** M0–M4 completate; preparazione/pilot M5 revisionati, giudizi e campagna estesa attesi. App M6 implementata, materiali di presentazione aperti. M7 dedicata alla verifica e al passaggio documentato; ambiente browser ancora da attivare nell'account. Elasticsearch confermato dal gruppo (decisione del 5 dicembre 2026).

**Avanzamento verificato, 6 dicembre 2026:** M3 completata nelle quattro sottofasi, incluso full personale dell'utente. 2.355.380 documenti riconciliati con M2, zero errori bulk/campi ignorati, frequenze di controllo e ID paginati coincidenti; 8 query full senza discrepanze Brute Force (40 sui cinque scope). Evidenze in `results/benchmarks/mentor-m3-full-v1-{index,smoke}.json` e `docs/v1/search.md`. M4 successivamente completata: 132 test superati, incluse cinque integrazioni, ground truth manuale, differenziali con seed, 20 query sul campione reale e posting sintetiche oltre 10k; evidenze in `docs/v1/validation.md` e `results/validation/m4-summary.json`. Nessuna modifica alla normalizzazione o ai Parquet M2. I paragrafi successivi aggiornano M5/M6.
**Consegna:** 13 dicembre 2026, ore 18:00.

**App M6 approvata dall'utente:** input manuale un valore per riga, full predefinito, scope avanzati, tutti i risultati positivi consultabili a pagine, metadati/valori caricati progressivamente, fonti e metriche, esportazione completa CSV/JSON, fixture offline esplicita e accesso solo localhost. Il core top-k e la valutazione M5 a k=10 restano invariati; `rank_all` è un entrypoint aggiuntivo sul medesimo conteggio per la consultazione completa. Input manuale senza identità sorgente non comporta esclusioni automatiche. Selezione sorgente/integrazione query e annotazioni rinviate; join/arricchimento in V2. Stato/test in `docs/guides/demo.md`.

**M5 avviata il 7 dicembre:** approvati 30 query reali × top-10, almeno 20 candidate dopo esclusione dell'intera tabella sorgente, selezione deterministica diversificata e giudizi di compatibilità con classe non determinabile. Tre annotatori: 134/133/133 coppie, 100 su 300 doppie; spareggi al terzo con carico aggiuntivo. Preparazione/pilot saranno eseguiti personalmente dall'utente; campagna estesa e giudizi non ancora acquisiti. Protocollo e comandi in `docs/v1/experimental_protocol.md`. Arricchimento effettivo rinviato a V2.

**Aggiornamento dopo il run, 7 dicembre:** preparazione/pilot eseguiti dall'utente e revisionati. Le 30 query hanno 25–353.715 candidate, tutte con dieci risultati; pacchetti 134/133/133 e copie BF disponibili. Pilot 10k con zero match per entrambi i metodi, quindi nessuna conclusione generale sui tempi. Giudizi e campagna estesa ancora attesi; stato ed evidenze in `docs/v1/m5_results.md`. M5 resta aperta.

## 1. Contesto e obiettivo

**Passaggio V1/V2 approvato l'8 dicembre:** sostituire la precedente M7 con verifica tecnica, documentazione e preparazione del contesto Codex nel browser. Il punto 8 prepara l'ambiente per discutere le caratteristiche V2; non autorizza implementazioni V2. Percorso, confini e inventario in `docs/archive/HANDOFF.md`, `docs/guides/codex_browser.md` e `docs/artifacts.md`; proposte in `docs/archive/V2_BACKLOG.md`. Restano distinti gli obblighi di valutazione/presentazione/consegna ancora aperti. Nessun nuovo backend, dataset o algoritmo introdotto.

Realizzare un sistema di Joinable Table Search che, ricevuta una colonna di query, individui le colonne di un corpus di tabelle con il maggiore numero di valori distinti in comune. Il sistema deve implementare esplicitamente MergeList, dimostrarne la correttezza e studiarne efficacia ed efficienza sul dataset Mentor Tables.

L'obiettivo applicativo è trovare tabelle potenzialmente utili per arricchire un dataset tramite join; l'overlap lessicale non garantisce da solo la compatibilità semantica o la qualità del join.

### 1.1 Requisiti della consegna

- Implementare MergeList per Joinable Table Search utilizzando Apache Lucene.
- Verificare la correttezza su un piccolo insieme di tabelle costruito appositamente.
- Valutare efficacia ed efficienza sul dataset `tables` di Mentor.
- Caratterizzare il dataset con statistiche e rappresentazioni grafiche.
- Preparare una presentazione di circa 20 minuti con caratteristiche del dataset, sfide tecniche e metodologiche, obiettivi e metriche degli esperimenti, e una demo live.

Elasticsearch si basa su Lucene, ma non equivale all'uso diretto della libreria. Il gruppo ha confermato il 5 dicembre 2026 di poter utilizzare Elasticsearch per questa consegna, senza necessità di ulteriore conferma (vedere `docs/decisions.md`). Il backend adottato è quindi Elasticsearch, mantenendo separato il contratto delle posting list dall'algoritmo Python.

## 2. Dataset e modello del problema

Fonte: [Mentor Datasets](https://gitlab.com/Rm3UofA/Mentor/Datasets), sezione Tables. Il README descrive circa 550.000 tabelle Wikipedia in JSON Lines, derivate da DBpedia. Ogni record contiene celle (`cells`), coordinate (`Coordinates`), testo superficiale (`cleanedText`), flag `isHeader`, dimensioni indicizzate da zero (`maxDimensions`), identificativi e contesto (`referenceContext`). `headersCleaned` è ordinato lessicograficamente: non usarlo come mapping posizionale. `keyColumn` è un'euristica, non una chiave certificata.

La discovery M1 completata il 5 dicembre 2026 ha contato 550.271 righe fisiche e calcolato lo SHA-256 del raw completo. Il campione uniforme di 200 record sull'intero file (seed 42) ha verificato coordinate `row`/`column`, dimensioni come indici massimi inclusivi, header anche dopo la prima riga, stringhe vuote e coordinate senza cella. `headersCleaned` è assente in 19 record campionati: metadato opzionale, non criterio di esclusione. Esempi, regole conservative e limiti sono in `docs/v1/dataset.md`. Il successivo run M2, revisionato il 6 dicembre, ha validato e accettato tutte le 550.271 tabelle, senza ID duplicati o esclusioni: 2.469.387 colonne, 25.174.440 appartenenze distinte e 9.357.185 valori normalizzati distinti. Evidenze globali in `results/statistics/m2-full.json` e `docs/v1/processing.md`; celle unite e anomalie non osservate non vanno inferite. Validità strutturale non garantisce qualità semantica o relazionalità.

Ogni colonna X è rappresentata come insieme di valori distinti. Per una query Q:

```text
score(Q, X) = |Q ∩ X|
```

Il risultato è il top-k delle colonne con overlap più elevato. Per la prima versione si propone il seguente contratto, da validare nel gruppo:

- indicizzare tutte le colonne con almeno un valore valido, non soltanto `keyColumn`;
- includere sia valori numerici sia testuali, trattandoli inizialmente come stringhe, senza conversioni numeriche che alterino identificativi o zeri iniziali;
- usare una normalizzazione conservativa e documentata: esclusione di header e nulli effettivi, trim, deduplicazione; confronto case-sensitive come baseline, variante casefold separata;
- non trattare automaticamente stringhe come `NA`, `0`, `-` o `null` come mancanti senza evidenza dal dataset;
- restituire al massimo k risultati con overlap positivo; a parità di overlap ordinare per `column_id` crescente; query vuota => nessun risultato; k intero positivo;
- se la query proviene dal corpus, escludere la colonna di origine tramite ID; per l'efficacia misurare e dichiarare separatamente l'eventuale esclusione dell'intera tabella di origine.

Queste convenzioni sono scelte di progetto, non requisiti testuali della consegna. Devono essere identiche per MergeList e Brute Force. Eventuali modifiche richiedono aggiornamento dei test e del protocollo.

## 3. Architettura e tecnologie approvate dal gruppo

| Componente | Tecnologia | Responsabilità |
|---|---|---|
| Linguaggio | Python | Pipeline, algoritmo, valutazione |
| Ambiente | Docker Compose | Elasticsearch locale riproducibile |
| Persistenza | Parquet | Colonne elaborate e statistiche |
| Analisi | DuckDB | SQL sui file Parquet e aggregazioni |
| Grafici | Jupyter + Matplotlib | Esplorazione e visualizzazione |
| Indice | Elasticsearch | Ricerca esatta valore → colonne |
| Algoritmo | MergeList in Python | Conteggio e ranking per overlap |
| Baseline | Brute Force in Python | Riferimento matematico indipendente |
| Testing | Pytest | Test unitari e di integrazione |
| Demo | Streamlit | Inserimento query e visualizzazione risultati |

Flusso: Mentor JSONL → lettura streaming → estrazione/normalizzazione → Parquet → Elasticsearch → MergeList → top-k. Da Parquet partono anche DuckDB (analisi) e Brute Force (validazione).

### 3.1 Contratto dei dati intermedi

- `data/processed/m2/v1/{sample,full}/columns.parquet`: una riga per colonna accettata, con `table_id`, `column_id`, `column_index`, `header` (nullable), `source`, `values` (lista di stringhe distinte), `row_count`, `header_count`, `non_null_count`, `distinct_count`, `null_count`, categorie dei mancanti e `is_key_column` (nullable). Conservare anche le colonne vuote per la profilazione, pur escludendole dall'indice.
- `data/processed/m2/v1/{sample,full}/tables.parquet`: una riga per riga fisica letta, incluse invalide/escluse, con conteggi strutturali ricostruibili, celle mancanti, indicatori di qualità, validità e motivi di esclusione. `rejections.jsonl` registra le esclusioni e la provenienza.
- `results/statistics/m2/{sample,full}/values.parquet`: una riga per valore normalizzato e `document_frequency` (numero di colonne distinte che lo contengono), calcolata esattamente da DuckDB sul corpus del run, con spill su disco se necessario. Nessuna frequenza sul campione è presentata come globale.

Usare ID stabili (tabella + posizione di colonna). Schema, unità dei conteggi, criteri di esclusione e versione della normalizzazione sono documentati in `docs/v1/dataset.md` e `docs/v1/processing.md`; implementazione verificata su fixture, campione e corpus completo M2. Conservare il dataset raw immutato per tracciabilità e anteprime.

### 3.2 Implementazione di MergeList

Un documento Elasticsearch corrisponde a una colonna. Il campo `values` deve usare matching esatto (`keyword`), non analisi linguistica. Validare eventuali limiti di indicizzazione dei valori lunghi; nessun valore deve essere scartato silenziosamente.

```text
counts = {}
for value in distinct(query):
    for column_id in all_matching_columns(value):
        if column_id not in excluded_ids:
            counts[column_id] += 1
return heapq.nsmallest(k, counts.items(), key=lambda item: (-item[1], item[0]))
```

`all_matching_columns` rappresenta la posting list logica, ottenuta mediante ricerca esatta e recupero completo dei match. Le API ordinarie di Elasticsearch non espongono direttamente le posting list interne di Lucene. Non troncare i risultati alla prima pagina; mantenere una vista coerente dell'indice durante le query e prevenire doppioni. Testare esplicitamente liste che superano la dimensione di una pagina. Niente BM25, embedding, conteggi approssimati o top-k intermedi che alterino l'overlap.

Brute Force deve leggere le stesse colonne elaborate e calcolare direttamente l'intersezione degli insiemi, senza usare il backend o la logica di conteggio di MergeList. È possibile condividere il preprocessing e le regole del ranking, non l'algoritmo di calcolo.

### 3.3 Revisione M3 approvata (6 dicembre 2026)

Le seguenti modifiche sono obbligatorie per M3 e non cambiano la funzione obiettivo o il preprocessing M2.

**A. Recupero completo e leggero.** Un documento per colonna non vuota. Usare `_id = column_id` stabile. Un unico PIT per l'intera query logica, condiviso tra le ricerche dei diversi valori; aggiornare all'ultimo PIT ID restituito e chiuderlo in `finally`. Per ciascun valore distinto usare `term` in contesto filter, `_source: false`, `sort: ["_shard_doc"]`, `search_after` con il cursore dell'ultima hit e `size` configurabile (inizialmente 1.000, proposta da verificare). Iterare tutte le pagine fino a esaurimento, senza limite di 10.000 e senza materializzare l'intera posting list. `track_total_hits: false` nella ricerca ordinaria; conteggi esatti in controlli separati. Recuperare solo gli ID durante il conteggio e i metadati dei vincitori alla fine (ad es. ricerca per ID sul medesimo PIT o lookup Parquet coerente con la stessa versione). Rifiutare risultati parziali, timeout, PIT scaduti e shard failure; non restituire top-k parziali né ricontare pagine. Nessun `_msearch` obbligatorio in questa milestone.

**B. Mapping alleggerito.** Campo `values`: `type: keyword`, `index: true`, `doc_values: false`, `norms: false`, `index_options: docs`. Nessuna analisi linguistica o normalizer aggiuntivo; conservare `_source` per i metadati finali. Evitare `ignore_above` restrittivo anche a livello di indice; controllare eventuali campi `_ignored` e tutti gli errori bulk. M2 riporta massimo 12.705 byte UTF-8 per valore e zero associazioni oltre limite: nessun hashing necessario; verificare il limite di 32.766 byte all'ingresso e fallire esplicitamente se superato. Controllare compatibilità del mapping con la versione Elasticsearch effettiva. Un singolo shard, zero repliche come configurazione locale iniziale; non cambiare il mapping di un indice esistente in modo distruttivo. Trade-off: minore flessibilità per aggregazioni su `values`, risparmio di risorse da misurare, non presunto.

**C. Top-k esatto.** Dopo avere completato tutti i conteggi, usare `heapq.nsmallest(k, counts.items(), key=lambda item: (-item[1], item[0]))` o equivalente, con ordinamento finale deterministico. Per k piccolo rispetto ai candidati C, costo di selezione O(C log k) per k >= 2 (lineare per k=1), senza ridurre il costo delle posting né la memoria O(C) dei contatori. Conservare il sort completo come riferimento di test, non come secondo motore obbligatorio. Brute Force resta indipendente e usa intersezioni dirette.

**D. Colonne vuote e anomalie.** Escludere dall'indice le 114.007 colonne vuote ma mantenerle nei Parquet/statistiche. Esaminare in modo mirato la tabella con 28.999 colonne, i termini `Turnout`, `Majority`, `Swing` e il simbolo `—`, nonché un piccolo campione di header anomali. M2 riporta 78.061 header dopo la prima riga, 77.014 multiple header rows, 38.430 no headers, 27.721 unoccupied coordinates (categorie sovrapponibili; verificare unità dei conteggi nello schema reale). Registrare esempi, ID e conclusioni in `docs/v1/dataset.md` o `docs/decisions.md`; non assumere che si tratti di errori. Nessun filtro aggiuntivo o nuova normalizzazione senza decisione esplicita e nuova versione del corpus.

**E. Caricamento progressivo e riconciliazione.** Fixture → campione deterministico di 10.000 tabelle → 100.000 → full, con indici/versioni isolati per evitare contaminazione. Le dimensioni campione sono obiettivi operativi, non conteggi di colonne prefissati. Leggere Parquet a batch, bulk con limiti configurabili in documenti e byte; usare ID stabili per retry idempotenti, log degli errori per item e controlli di compatibilità con manifest M2, mapping e versione normalizzazione. Su indice nuovo, disabilitare temporaneamente il refresh periodico durante il bulk se opportuno, ripristinare il valore precedente anche in caso di errore, poi refresh esplicito prima delle verifiche. Non cancellare indici esistenti automaticamente; richiedere autorizzazione per operazioni costose/distruttive e per il run full secondo AGENTS. Non serve implementare un sistema di checkpoint distribuito.

| Controllo indice full (prima delle esclusioni query) | Atteso |
|---|---:|
| Documenti (`_count`) | 2.355.380 |
| Colonne vuote indicizzate | 0 |
| Errori bulk irrisolti / valori ignorati | 0 |
| `Turnout` | 341.216 |
| `Majority` | 233.152 |
| `Swing` | 111.242 |
| `—` | 60.516 |
| Discrepanze sui test con Brute Force | 0 |

Per le frequenze usare query esatte/count e confrontare anche un campione deterministico di valori rari, assenti e multi-parola con il Parquet M2. Verificare che il numero di ID realmente paginati per le posting list testate coincida con la frequenza esatta; il solo `_count` non dimostra l'integrità dei valori. Per ogni sottoinsieme derivare i propri conteggi attesi. Se full non fattibile, indicare scope, limite e misure effettive, senza attribuire al campione le statistiche full.

**F. Telemetria per query.** Usare `time.perf_counter()`; registrare dati grezzi in JSONL o CSV e manifest in `results/benchmarks/`. Definizioni:

| Campo | Definizione |
|---|---|
| `query_cardinality` | Numero di valori distinti validi dopo normalizzazione |
| `postings_read` | Numero di hit elaborate prima delle esclusioni query (una per coppia valore-colonna) |
| `candidate_count` | Numero di ID distinti con overlap positivo dopo esclusioni |
| `http_requests` | Numero di chiamate API Elasticsearch della query, incluse PIT e metadati; indicare separatamente pagine, eventuali retry e cosa è misurabile |
| `retrieval_time_ms` | Tempo wall-clock delle chiamate di recupero delle posting e decodifica della risposta |
| `counting_time_ms` | Tempo di aggiornamento contatori/esclusioni, misurato a blocchi per non cronometrare ogni hit |
| `ranking_time_ms` | Tempo di selezione e ordinamento top-k |
| `metadata_time_ms` | Tempo recupero metadati finali |
| `total_time_ms` | Latenza end-to-end della ricerca, comprese normalizzazione, PIT, recupero, conteggio, ranking e metadati |

Non sommare due volte le fasi: misurare intervalli disgiunti, esplicitare overhead residuo e regola di conteggio delle richieste/retry. Per un indice full coerente, `postings_read = W(Q)` se le esclusioni avvengono in Python dopo il recupero; controllare su query di test. Non dichiarare tempi M2 come benchmark M3. Nessun target numerico di latenza finché non esistono misure ripetute.

**Trade-off e fonti.** Il 79% circa dei valori ha df=1, il 95° percentile è 5, il massimo 341.216: paginazione e traffico HTTP sono criticità diverse. L'uso di PIT richiede contesti server e gestione accurata delle risorse; il recupero dei soli ID rinvia i metadati. L'indice progressivo richiede più tempo/disco rispetto a un solo caricamento, ma consente di verificare errori prima del full. L'instrumentazione ha overhead da limitare e dichiarare. Riferimenti API per Elasticsearch 8.19: [paginazione](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/paginate-search-results.html), [indicizzazione](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/tune-for-indexing-speed.html), [keyword](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/keyword.html).

## 4. Requisiti funzionali e criteri di accettazione

P0 = essenziale; P1 = estensione ad alto valore; P2 = opzionale.

| ID | Priorità | Requisito | Criterio di accettazione |
|---|---|---|---|
| FR-01 | P0 | Lettura Mentor | Lettura JSONL incrementale; record invalidi contati e tracciati; modalità campione ripetibile |
| FR-02 | P0 | Estrazione colonne | Coordinate, header, nulli e duplicati gestiti secondo regole documentate; fixture con risultati attesi |
| FR-03 | P0 | Persistenza Parquet | Schema esplicito, ID stabili e rilettura senza perdita dei valori validi |
| FR-04 | P0 | Indicizzazione | Bulk progressivo, mapping leggero, conteggi e frequenze riconciliati, zero errori irrisolti; §3.3 B/D/E |
| FR-05 | P0 | MergeList | PIT, paginazione completa solo ID, conteggio esplicito, heap top-k deterministico e metadati finali; §3.3 A/C |
| FR-06 | P0 | Brute Force | Intersezioni dirette indipendenti; output confrontabile con MergeList |
| FR-07 | P0 | Analisi dataset | Statistiche e grafici obbligatori della sezione 5, generati dai dati reali |
| FR-08 | P0 | Validazione | Fixture costruite a mano e test differenziali; nessuna discrepanza nei test previsti |
| FR-09 | P0 | Esperimenti | Valutazione di efficacia ed efficienza con protocollo, query e misure conservate |
| FR-10 | P0 | Demo | Streamlit locale consente valori manuali e tutti i match positivi ordinati, pagine, dettagli/fonti/metriche ed export; top-k rimane API del motore e top-10 della valutazione M5 |
| FR-11 | P1, V2 | Anteprima join | Rinviata dall'utente: righe originali, match e duplicati del join non fanno parte dell'app V1 |
| FR-13 | P0 | Telemetria M3 | Metriche per query e manifest riproducibili secondo §3.3 F |
| FR-12 | P2 | BiColumns | Esplorare annotazioni semantiche come evidenza ausiliaria, non come ground truth certificata |

## 5. Analisi statistica e grafici

Calcolare sul corpus reale: numero di tabelle e colonne, medie di righe, colonne e valori nulli per tabella; aggiungere mediana, percentili e massimi. Distinguere celle assenti, presenti ma vuote, header e valori validi; chiarire denominatori e unità in ogni grafico. La distribuzione dei valori distinti deve includere anche le colonne vuote.

| ID | Grafico | Obiettivo | Priorità |
|---|---|---|---|
| G01 | Istogramma righe per tabella + ECDF | Dimensioni e code lunghe | P0 |
| G02 | Barre del numero di colonne per tabella | Dimensione dell'indice | P0 |
| G03 | Istogramma numero/percentuale di nulli per tabella | Qualità e incompletezza | P0 |
| G04 | Distribuzione cardinalità delle colonne | Dimensioni effettive degli insiemi | P0 |
| G05 | Distribuzione unicità (distinti / non nulli) | Duplicati e potenziali chiavi | P1 |
| G06 | Distribuzione delle lunghezze delle posting list (scala log se utile) | Costo di MergeList | P0 |
| G07 | Barre orizzontali dei 20 valori più frequenti per numero di colonne | Valori dominanti e candidati poco discriminanti | P0 |
| G08 | Hexbin righe vs cardinalità | Relazione tra dimensione e duplicati | P1 |

Produrre conteggi aggregati riproducibili con DuckDB e grafici Matplotlib in SVG e PNG. Usare classi non sovrapposte, assi con unità e indicare N, versione del preprocessing e se il grafico deriva da campione o corpus completo. Per l'analisi di frequenza, contare ogni valore una volta per colonna.

## 6. Protocollo di valutazione

### 6.1 Correttezza

Costruire un corpus sintetico piccolo, leggibile e con ground truth calcolata a mano. Includere match completo/parziale, disgiunti, duplicati, nulli, intestazioni, query vuota, pareggi, k maggiore dei candidati, esclusione della query originale, valori con spazi/punteggiatura e posting list multipagina. Testare inoltre corpus casuali a seed fisso contro Brute Force. Obiettivo: zero discrepanze nei punteggi e nei risultati ordinati secondo il contratto.

### 6.2 Efficacia

Disegno approvato il 7 dicembre 2026: **30 query reali e k=10**, una sorgente per tabella, ammissibili se esistono almeno **20 colonne candidate distinte con overlap positivo dopo esclusione di tutta la tabella sorgente**. Il vincolo non impone df>=20 a ciascun valore. Selezione deterministica diversificata nel pool M2 del campione M1 di 200 tabelle, destinazioni nell'indice full; seed, classi e limiti fissati in `docs/v1/experimental_protocol.md` prima del run. Non filtrare valori o cambiare normalizzazione.

Valutare compatibilità del significato di A e B e plausibilità del collegamento: `compatible`, `incompatible`, `undetermined`. Non richiedere uguaglianza completa degli insiemi. Possibilità concreta di arricchimento, scelta degli attributi, ricostruzione delle righe ed esecuzione del join sono rinviate a V2; non sono l'obiettivo di questa annotazione. Mostrare contesto e tutti i valori distinti, nascondere ranking/punteggi agli annotatori e non scambiare assenza di contesto per incompatibilità.

Tre annotatori su 300 coppie: 200 singole e 100 doppie = **400 giudizi iniziali**, carichi utente 134, altri due 133 ciascuno. Nei disaccordi il terzo annotatore risolve con giudizio aggiuntivo, anche non determinabile. Conservare voti originali e accordo prima degli spareggi. Con C compatibili e U non determinabili per query, Precision@10 ha limite inferiore C/10 e superiore (C+U)/10; riportare medie macro, esiti per query e conteggi. Sono limiti per incertezza dei giudizi, non intervalli di confidenza. Coverage rimane overlap/cardinalità, separata dalla qualità semantica. Niente recall globale o NDCG senza ground truth/pool adeguati; nessuna variante casefold prevista nel run approvato.

### 6.3 Efficienza

| Esperimento | Variabile | Misure |
|---|---|---|
| E01 | Dimensione corpus (es. 1k, 10k, 100k tabelle, poi corpus completo se fattibile) | Tempo di preprocessing e indicizzazione, documenti/s, spazio disco |
| E02 | Dimensione corpus, query fisse | Latenza end-to-end MergeList e Brute Force, mediana, p95, speedup |
| E03 | Cardinalità query | Latenza e candidati distinti |
| E04 | Frequenza dei valori, a cardinalità query comparabile | Latenza vs W(Q), candidati, numero di richieste/pagine |
| E05 | k (es. 1, 5, 10, 50) | Latenza e costo del ranking |

W(Q) = somma delle document frequency dei valori distinti della query; rappresenta il numero logico di posting da elaborare prima di eventuali esclusioni. Misurare il numero di posting effettivamente recuperate e confrontarlo con la latenza: è un'ipotesi sperimentale, non una conclusione già verificata. Con Elasticsearch misurare, quando possibile, separatamente recupero HTTP e conteggio/ranking Python.

Usare query e sottoinsiemi deterministici, ripetizioni, warm-up e condizioni di cache dichiarate. Registrare hardware, RAM, sistema operativo, versioni, configurazione Elasticsearch (shard, replica, heap), commit, seed, dimensioni effettive e tempi grezzi. Confrontare backend con le stesse colonne e query, specificando se Brute Force include I/O o dati già in memoria. Riportare anche errori, timeout e limiti di risorse. Non fissare target di latenza senza misurazioni preliminari.

## 7. Requisiti non funzionali

- Elaborazione incrementale e in batch; non caricare il corpus originale interamente in RAM.
- Dipendenze e immagine Docker versionate dopo verifica; configurazione esterna; niente credenziali nel repository.
- Operazioni ripetibili: indicizzazione con ID stabili, reset esplicito, controlli di integrità, manifest dei run.
- Codice modulare e comprensibile durante la discussione accademica; niente complessità non giustificata.
- Nessun dato grezzo, indice o file voluminoso in Git; conservare fixture, configurazioni, query, risultati aggregati e istruzioni di riproduzione.

## 8. Deliverable e Definition of Done

Repository con README, PRD, ROADMAP, AGENTS, codice, configurazione, fixture e test; statistiche e figure reali; protocollo e risultati degli esperimenti; demo riproducibile; presentazione circa 20 minuti. Il progetto è pronto quando i P0 sono completati o le eventuali limitazioni sono esplicitamente documentate e il gruppo ha verificato la conformità alla consegna. Non presentare risultati sintetici come misure reali.

## 9. Fuori scope e decisioni da verificare

Fuori scope per MVP: ricerca semantica con LLM/embedding, ProbeSet/JOSIE, cluster multinodo, interfaccia web complessa, integrazione sistematica di BiColumns. Nessun requisito di eseguire materialmente tutti i join.

M1 ha documentato schema campionato, hash e regole conservative; M2 ha completato validazione e profiling del corpus reale con misure di risorse della pipeline in `docs/v1/processing.md`. M3 ha verificato indicizzazione full, recupero coerente delle posting di controllo e correttezza differenziale negli smoke, con telemetria e risorse del processo Python in `docs/v1/search.md`. M4 ha completato la validazione sistematica prevista, con prove manuali, differenziali e di integrazione descritte in `docs/v1/validation.md`. Restano qualità semantica e benchmark ripetuti M5, misure dello spazio indice e del picco complessivo Elasticsearch/Docker; definire il campione annotato e completare il protocollo sperimentale. La correttezza nei casi testati non sostituisce queste verifiche.

## 10. Fonti di riferimento

- `id-homework-5.pptx`, slide 2–5: consegna, valutazione, statistiche e scadenza.
- `id-04-source-discovery.pptx`, slide 12–24: overlap, top-k e MergeList.
- `Lucene Elasticsearch 2026 (1).pdf`, pagine 56, 68–70: Elasticsearch, mapping e bulk indexing.
- [Mentor Datasets — README](https://gitlab.com/Rm3UofA/Mentor/Datasets): schema dichiarato di Tables e BiColumns.
