# PRD — Homework 5: Joinable Table Search

**Versione:** 0.1 · 5 dicembre 2026  
**Stato:** baseline progettuale; utilizzo di Elasticsearch confermato dal gruppo (decisione del 5 dicembre 2026).  
**Consegna:** 13 dicembre 2026, ore 18:00.

## 1. Contesto e obiettivo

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

Il numero effettivo di record, il formato concreto delle coordinate, la gestione delle celle unite e la rappresentazione dei nulli devono essere verificati sui dati reali. Non assumere che tutte le tabelle siano relazionali o rettangolari.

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

### 3.1 Contratto dei dati intermedi (proposto)

- `data/processed/columns.parquet`: una riga per colonna, con `table_id`, `column_id`, `column_index`, `header` (nullable), `source`, `values` (lista di stringhe distinte), `row_count`, `non_null_count`, `distinct_count`, `null_count`, `is_key_column` (nullable). Conservare anche le colonne vuote per la profilazione, pur escludendole dall'indice.
- `results/statistics/tables.parquet`: una riga per tabella, conteggi strutturali, nulli, celle mancanti, indicatori di qualità e di validità.
- `results/statistics/values.parquet`: una riga per valore normalizzato e `document_frequency` (numero di colonne distinte che lo contengono), se le risorse lo consentono; altrimenti calcolare aggregazioni esatte a blocchi/disco e dichiarare eventuali campionamenti.

Usare ID stabili (tabella + posizione di colonna). Lo schema definitivo, le unità dei conteggi, i criteri di esclusione e la versione della normalizzazione vanno documentati in `docs/dataset.md` dopo l'ispezione dei record. Conservare il dataset raw immutato per tracciabilità e anteprime.

### 3.2 Implementazione di MergeList

Un documento Elasticsearch corrisponde a una colonna. Il campo `values` deve usare matching esatto (`keyword`), non analisi linguistica. Validare eventuali limiti di indicizzazione dei valori lunghi; nessun valore deve essere scartato silenziosamente.

```text
counts = {}
for value in distinct(query):
    for column_id in all_matching_columns(value):
        if column_id not in excluded_ids:
            counts[column_id] += 1
return top_k(counts, order=(-overlap, column_id))
```

`all_matching_columns` rappresenta la posting list logica, ottenuta mediante ricerca esatta e recupero completo dei match. Le API ordinarie di Elasticsearch non espongono direttamente le posting list interne di Lucene. Non troncare i risultati alla prima pagina; mantenere una vista coerente dell'indice durante le query e prevenire doppioni. Testare esplicitamente liste che superano la dimensione di una pagina. Niente BM25, embedding, conteggi approssimati o top-k intermedi che alterino l'overlap.

Brute Force deve leggere le stesse colonne elaborate e calcolare direttamente l'intersezione degli insiemi, senza usare il backend o la logica di conteggio di MergeList. È possibile condividere il preprocessing e le regole del ranking, non l'algoritmo di calcolo.

## 4. Requisiti funzionali e criteri di accettazione

P0 = essenziale; P1 = estensione ad alto valore; P2 = opzionale.

| ID | Priorità | Requisito | Criterio di accettazione |
|---|---|---|---|
| FR-01 | P0 | Lettura Mentor | Lettura JSONL incrementale; record invalidi contati e tracciati; modalità campione ripetibile |
| FR-02 | P0 | Estrazione colonne | Coordinate, header, nulli e duplicati gestiti secondo regole documentate; fixture con risultati attesi |
| FR-03 | P0 | Persistenza Parquet | Schema esplicito, ID stabili e rilettura senza perdita dei valori validi |
| FR-04 | P0 | Indicizzazione | Bulk indexing, conteggio documenti riconciliato, errori segnalati, match esatti verificati |
| FR-05 | P0 | MergeList | Conteggio esplicito di tutte le posting list logiche, ordinamento deterministico, top-k corretto |
| FR-06 | P0 | Brute Force | Intersezioni dirette indipendenti; output confrontabile con MergeList |
| FR-07 | P0 | Analisi dataset | Statistiche e grafici obbligatori della sezione 5, generati dai dati reali |
| FR-08 | P0 | Validazione | Fixture costruite a mano e test differenziali; nessuna discrepanza nei test previsti |
| FR-09 | P0 | Esperimenti | Valutazione di efficacia ed efficienza con protocollo, query e misure conservate |
| FR-10 | P0 | Demo | Streamlit consente query, scelta k, risultati ordinati con ID, contesto e overlap |
| FR-11 | P1 | Anteprima join | Mostrare righe e match dalle tabelle originali; distinguere overlap da cardinalità del join |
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

Distinguere esattezza dell'overlap da utilità semantica. Selezionare query reali con contesto e cardinalità diverse, escludere l'auto-match e annotare i candidati con regole scritte (compatibilità delle entità/attributi, corrispondenza dei valori, possibilità di arricchimento). Proposta: 20 query e k=5 come punto di partenza, da adattare alle risorse; due annotatori su un sottoinsieme per verificare la coerenza.

Metriche: Precision@k semantica (rilevanti/k, anche se mancano risultati), coverage della query (overlap / cardinalità della query, se non vuota), NDCG@k solo con giudizi e insieme di riferimento esplicitati. Non dichiarare recall semantico globale senza ground truth esaustiva. Confrontare, se fattibile, baseline esatta e variante casefold con query e pool comuni. Annotare ambiguità e limiti del campionamento.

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

Da verificare: schema reale, dimensioni e qualità dei dati; disponibilità disco/RAM; regole definitive per normalizzazione e nulli; fattibilità del corpus completo; dimensione del campione annotato. Le tecnologie sono confermate dal gruppo; queste sono decisioni operative ancora da validare, non risultati acquisiti.

## 10. Fonti di riferimento

- `id-homework-5.pptx`, slide 2–5: consegna, valutazione, statistiche e scadenza.
- `id-04-source-discovery.pptx`, slide 12–24: overlap, top-k e MergeList.
- `Lucene Elasticsearch 2026 (1).pdf`, pagine 56, 68–70: Elasticsearch, mapping e bulk indexing.
- [Mentor Datasets — README](https://gitlab.com/Rm3UofA/Mentor/Datasets): schema dichiarato di Tables e BiColumns.
