# PRD V2 — Joinable Table Search & Table Explorer

**Versione:** 2.0, 8 dicembre 2026 · **Stato:** specifica delle decisioni approvate; implementazione da avviare.
**Consegna:** 13 dicembre 2026, ore 18:00. Repository: `lucese001/homework5-joinable-table-search`.

**Integrazione V2.0/V2.1:** [baseline verificata](BASELINE_V1.md), [piano V2.1 approvato](PLAN_V2_1.md), [implementazione e gate fixture](../guides/explorer.md). Lo schema sotto è la proposta logica iniziale; il piano la precisa con tutte le colonne fisiche, metadati estesi tipizzati di tabella/cella e link `Rows`, provenienza degli offset, writer annidato e audit completo. Builder e audit full sono stati eseguiti dall’utente e riconciliati senza discrepanze; [rapporto](FULL_V2_1.md). La query grafica e il motore V2.2 sono ora implementati, con gate di verifica ancora aperti: [guida](../guides/query_builder.md). Le specifiche V1 sono conservate in `docs/v1/`; la baseline scientifica resta invariata.

## 1. Obiettivi e confini

Trasformare il motore V1 in un'applicazione web locale orientata alle tabelle: trovare una tabella Mentor, selezionare graficamente i dati di interesse, cercare altre tabelle collegabili, ispezionare i match e scegliere attributi da aggiungere. Migliorare il ranking tramite informatività e sperimentare il recupero più efficiente delle posting list. Completare la valutazione scientifica dopo avere una V2 funzionante; i test automatici accompagnano invece ogni fase.

La consegna del docente resta MergeList esplicito con Lucene (Elasticsearch adottato secondo decisione V1), correttezza, efficacia, efficienza, statistiche e demo. Conservare il motore V1 e il suo ranking overlap + ID come riferimento scientifico, non come terza modalità della UI V2. Non modificare la normalizzazione o i risultati storici. Non presentare ricerca multicolonna, informatività o join come parte dell'algoritmo originale del docente.

### 1.1 Punto di partenza documentato

Fonti repository: `docs/archive/HANDOFF.md`, `docs/artifacts.md`, `docs/v1/processing.md`, `docs/v1/search.md`, `docs/guides/demo.md`, `docs/v1/m5_results.md`, `docs/v1/experimental_protocol.md` e report versionati. Al momento della discussione V1: M0–M4 completate, demo di ricerca M6 implementata, 168 test dichiarati superati (6 integrazioni); 30 query e 300 coppie M5 predisposte, giudizi e campagna estesa non pubblicati come conclusi. Conservare queste evidenze, verificare eventuali avanzamenti locali. `docs/archive/HANDOFF.md` identifica una baseline V1 storica; registrare il commit effettivo del checkout prima di implementare V2. Non attestare un nuovo run di test senza eseguirlo.

| Evidenza V1 | Valore documentato |
|---|---:|
| Tabelle accettate | 550.271 |
| Colonne totali / non vuote | 2.469.387 / 2.355.380 |
| Colonne vuote | 114.007 |
| Appartenenze distinte valore-colonna | 25.174.440 |
| Vocabolario | 9.357.185 |
| JSONL originale | 15.278.412.180 byte |
| Indice full (inventario E01, 7 dicembre) | 866.183.791 byte |
| Query Turnout + Majority (singolo smoke, non benchmark) | 574.368 posting, 581 richieste, 13,10 s; circa 93% retrieval |

## 2. Architettura e dati

Stack invariato: Python, Elasticsearch Docker locale, Parquet, DuckDB, Pytest, Jupyter/Matplotlib, Streamlit. Browser su localhost, nessun hosting pubblico. Riutilizzare gli indici esistenti in sola lettura. Non introdurre servizi nuovi.

```
Mentor JSONL immutabile
  ├─ V1 columns.parquet ─→ indice Elasticsearch ─→ MergeList
  │                     └→ Brute Force / statistiche
  ├─ V1 tables.parquet ───→ catalogo / diagnostica / offset
  ├─ V1 values.parquet ───→ df / informatività
  └─ V2 full_tables.parquet ─→ visualizzazione / query builder / join
                                 ↑ catalogo e risultati per table_id
```

### 2.1 Artefatti esistenti da preservare

- `data/processed/m2/v1/full/columns.parquet`: una riga per colonna con lista di valori distinti normalizzati, ID, header, source, cardinalità, nulli, unicità calcolabile, `is_key_column`. Rimane il dataset per indicizzazione, Brute Force e analisi. Non rigenerare.
- `data/processed/m2/v1/full/tables.parquet`: catalogo strutturale, `table_id`, `source`, `line_number`, `byte_offset`, `source_line_sha256`, dimensioni e diagnostica; non contiene tutte le celle.
- `results/statistics/m2/full/values.parquet`: document frequency esatta per valore. Le statistiche appartengono allo scope del rispettivo artefatto. Conservare tutte le altre statistiche e figure M2.
- `data/raw/tables.json`: JSONL originale immutabile; gli offset full sono riferiti a questi byte, non al file sample.
- ID V1: `mentor:{table_id}:{column_index}`. Non ricodificare gli ID né usare gli header come identificatori.

### 2.2 Nuovo full_tables.parquet (P0)

Proposta di percorso: `data/processed/v2/v1/{sample,10k,full}/full_tables.parquet` con manifest adiacente; confermare layout locale prima di implementare. Una riga per tabella accettata, struttura annidata sparsa per colonna, non una matrice densa. Conservare duplicati e coordinate, nessuna deduplicazione delle celle. La ridondanza con `columns.parquet` è intenzionale.

Schema logico proposto (Arrow esplicito, nomi definitivi dopo ispezione; non salvare JSON come semplice stringa):

```text
full_tables
  table_id: string
  source: string?                 # id originale DBpedia come in V1
  reference_context: string?      # referenceContext del raw, non confondere con source
  line_number: int64
  byte_offset: int64
  source_line_sha256: string
  row_count: int64                # dimensioni fisiche, incluse celle header
  column_count: int64
  key_column: int64?              # euristica originale, non chiave certificata
  issues: list<string>
  columns: list<struct<
    column_index: int64,
    column_id: string,
    header: string?,              # derivato come V1; anche header cell-by-cell sotto
    is_key_column: bool?,
    cells: list<struct<
      row_index: int64,
      text: string?,              # cleanedText originale non deduplicato
      is_header: bool,
      text_status: string         # present / missing_field / json_null / blank
    >>
  >>
```

La posizione della colonna è implicita nel gruppo, la posizione della riga è esplicita. Le coordinate senza cella non vengono materializzate come celle artificiali. Per le colonne totalmente assenti si può evitare il gruppo vuoto, mantenendo dimensioni e indici originali; per quelle con sole celle header/null conservare le celle presenti. Metadati globali V1 disponibili tramite join per ID; non duplicare ogni statistica se non necessario. Conservare header multipli, contesto, source e metadati utili alla V3; `className`, `type`, `classe`, `beginIndex`, `endIndex`, `headersCleaned` e altri campi opzionali del raw possono essere conservati come metadati tipizzati se utili e presenti, senza inferirne significato o inventare valori. `headersCleaned` non è una mappa posizionale. HTML originale non necessario al rendering, rimane nel raw. Non dichiarare il nuovo Parquet una copia lossless dell'intero JSON: è completo rispetto alle celle e ai metadati richiesti dalla UI/ricerca futura.

Leggere il raw in streaming con il reader V1, riusare validazione e contratto M2, non alterare M2. Scrittura a batch e limite byte; manifest con fingerprint di raw, M2, schema, codice, scope, conteggi, hash, tempi e risorse. Pilot deterministico 10k tabelle (riusare selezione M3 se compatibile) prima del full; misurare dimensione e tempi di lookup/render confrontandoli con accesso per offset su identiche tabelle. Test fixture anche prima del pilot. Ordinamento fisico per ID o row group e proiezioni selettive da verificare; evitare un file per tabella. Non promettere latenza O(1) per lookup Parquet. Full solo dopo riconciliazione pilot e autorizzazione esplicita. La UI full usa il nuovo Parquet completo compatibile; niente fallback silenzioso al raw o allo scope ridotto.

Criteri: ID, dimensioni, coordinate, flag, testo, duplicati e categorie nulli uguali al raw; una sola tabella per ID accettato. Per ogni colonna ricavare l'insieme dei valori validi con normalizzazione V1 e confrontare con columns.parquet, almeno su tutto il pilot e con riconciliazione completa in streaming sul full (se risorse non consentono dichiarare e concordare un audit alternativo). Nessun cambiamento alle posting, all'indice o ai manifest V1.

### 2.3 Anomalie (approvato)

- Celle assenti, campo testo assente, JSON null e stringhe vuote dopo trim non partecipano alla query né al matching del join. Conservare distinzione e posizione per visualizzazione/diagnostica. Nessun match NULL–NULL.
- Escludere singole celle `isHeader=true` dalla query anche se in righe miste o tardive. Non scartare l'intera prima riga per convenzione.
- Celle disordinate: ordinare per coordinate. Coordinate duplicate, negative, non intere, fuori dimensioni o altri errori strutturali: regole di quarantena V1, niente scelta arbitraria della cella. Incoerenze con M2 bloccano la promozione.
- Tabelle sparse: paginazione righe/colonne, nascondere colonne prive di valori validi per default (opzione mostra), mostrare avviso e coordinate reali. Mai densificare ciecamente l'intera griglia. Caso reale da 28.999 colonne, 28.994 vuote, 22 righe da coprire con test.
- Nessuna correzione semantica automatica: `—`, `0`, `null` letterale, valori frequenti e header non riconosciuti rimangono secondo V1. Nessun filtro IDF che elimini valori.

## 3. Esperienza utente (P0)

### 3.1 Table Explorer

Ricerca per titolo/`referenceContext` (pagina Wikipedia) e per header, con filtro testuale case-insensitive sul catalogo, paginazione e raggruppamento per pagina. Se contesto assente usare source chiaramente etichettato o gruppo senza contesto; non inventare categorie tematiche. Ricerca catalogo distinta dal matching esatto MergeList. Mostrare titolo, dimensioni e anteprima; selezionare tabella via ID. DuckDB su metadati dei Parquet, proiezioni mirate; eventuale vista catalogo locale derivata se necessario, niente secondo indice obbligatorio. CSV esterno, classificazione automatica delle tabelle e hosting pubblico non richiesti in V2.

### 3.2 Query Builder grafico

Selezione di una colonna intera, sottoinsieme di celle di una colonna, più colonne o intera tabella. L'azione colonna intera comprende tutte le righe originali, non solo la pagina visibile. Tabella intera = tutte le colonne con valori validi. Conservare selezione tramite ID e coordinate originali anche cambiando pagina/ordinamento; non usare posizioni visuali come ID. Mostrare intestazione e numero di distinti per colonna. Passare liste/insiemi di valori direttamente al motore (anche celle con newline); niente split testuale. Header e nulli non selezionabili come query; colonne selezionate senza valori validi ignorate con avviso, query interamente vuota non eseguita. La ricerca parte su azione esplicita, non ad ogni rerun. Modalità manuale V1 opzionale avanzata, senza inferire la sorgente dai valori.

### 3.3 Risultati

Top 10 **tabelle distinte** predefinito; top 20, custom intero positivo e modalità esplicita tutti i risultati (paginati; nessun limite occulto). Il k scientifico V1 resta numero di colonne. Escludere l'intera tabella sorgente prima dell'aggregazione/ranking (in Python dopo le posting per mantenere confrontabilità); query manuale senza identità non ha esclusione dedotta.

Ogni risultato: titolo/pagina, tabella con colonne candidate e celle condivise evidenziate, overlap/coverage essenziali, tempo di ricerca visibile. Colore con legenda e distinguibile anche senza colore. Mostrare tutte le colonne positive della tabella risultante, con corrispondenze per colonna query; non solo quelle che determinano lo score. Caricare contenuti delle sole tabelle visualizzate, paginati; mantenere i dettagli tecnici e gli export del ranking in pannello avanzato. Permettere di usare una colonna della candidata come nuova query. Misurare separatamente latenza del motore (retrieval, df, conteggio, aggregazione, ranking) e caricamento/render dei dettagli; non dichiarare il timer del motore come tempo completo UI.

## 4. Motore e ranking

Manteniamo una colonna come documento ES e `values` keyword esatto; nessuna tokenizzazione, BM25, embedding, LLM o nuovi metadati usati nello score. Query normalizzata con `trim-case-sensitive-v1`; una corrispondenza per coppia valore-colonna. Recuperare tutte le posting dei distinti senza troncamenti, conteggio esplicito Python, snapshot coerente, errori visibili. Brute Force indipendente su columns.parquet.

### 4.1 Due modalità approvate

Per query distinta Q e candidata X:

- O(Q,X) = |Q ∩ X|
- w(v) = ln(N / df(v)), con N numero di colonne non vuote dello scope indicizzato e df numero di tali colonne contenenti v. Nessuna df calcolata sui soli risultati o dopo esclusione sorgente.
- I(Q,X) = somma di w(v) per v in Q ∩ X.
- `Standard` (default): O decrescente, I decrescente, column_id crescente.
- `Informative`: I decrescente, O decrescente, column_id crescente.
- V1 storica: O decrescente, column_id crescente. Conservare funzione e test originali, non esporre come terza modalità principale.

Si includono tutte le candidate con O > 0, anche se I = 0. Un valore assente (df=0) non ha posting e non contribuisce allo score; verificare coerenza df/indice e non calcolare log(0). Per normalizzazione multicolonna sotto, scelta tecnica proposta: w(v)=ln(N/max(1,df(v))) anche per assenti (penalizza copertura incompleta); scope vuoto restituisce zero risultati. df=N → peso zero; somma pesi nulla → usare coverage ordinaria. Usare double precision e ordine di accumulo deterministico rispetto ai valori ordinati; la parallelizzazione non può cambiare i pareggi. Evitare tolleranze arbitrarie che cambino l'ordinamento. Calcolare overlap e informatività nello stesso attraversamento; lookup df dei soli valori query da Parquet/versione coerente. Scope alternativi necessitano df proprie o lookup esatto nel medesimo indice, non df full. Non scaricare l'intero vocabolario in RAM.

### 4.2 Query multicolonna e ranking per tabella

Decisione utente: MergeList separato per ciascuna colonna, aggregazione tramite coverage media. Non unire valori di attributi diversi; non inferire chiavi composte. Proposta tecnica che rende tale decisione deterministica:

Per ogni Q_i non vuota, per ogni tabella candidata T, selezionare la migliore colonna X di T secondo la modalità scelta (eventuali corrispondenze multiple restano visibili). Se non esistono match, contributo zero. Definire C_i=O_i/|Q_i| e J_i=I_i/somma dei pesi di Q_i, con fallback C_i se denominatore nullo. Per m colonne query, C(T)=media dei C_i e J(T)=media dei J_i, includendo i contributi zero. Standard ordina C(T), poi J(T), poi table_id; Informative ordina J(T), poi C(T), poi table_id (decrescente per score, crescente per ID). Per m=1 l'ordine per score è equivalente a quello non normalizzato della migliore colonna, salvo il determinismo finale per table_id. L'uso della coverage informativa normalizzata evita che una colonna lunga domini le altre. La stessa colonna destinazione può essere la migliore per più Q_i: ricerca di corrispondenze indipendenti, non matching biunivoco o prova di chiave composta. Esplicitare questo limite; non automatizzare un join multiplo.

Aggregare prima del taglio top-k. Non prendere top-k colonne per query e poi raggrupparle: si perderebbero tabelle potenzialmente vincitrici. Utilizzare selezione heap dopo aggregazione esatta; ordinamento completo solo in modalità tutti. Conservare anche il ranking per colonne per la valutazione; UI e metriche scientifiche non confondono unità. Test manuali con molte colonne della stessa tabella, assenze, pareggi, differenze di cardinalità, m=1, stessa colonna destinazione, k custom e source exclusion. Nuova baseline BF calcola intersezioni e score direttamente e aggrega indipendentemente, senza posting.

## 5. Prestazioni: esperimenti autorizzati come obiettivo, non esiti

Sperimentare page size 1.000 (baseline), 2.500, 5.000, 10.000 e concorrenza limitata delle richieste di valori diversi (ad es. 1/2/4/8, da adattare alla RAM). `_msearch` è un'opzione da confrontare con worker limitati; non obbligatorio implementare entrambe le forme se una risulta inadatta. Pagine successive dello stesso valore dipendono dal cursore: non parallelizzare alla cieca. Mantenere snapshot coerente e recupero completo, PIT aggiornato/chiuso, contatori senza race, nessuna risposta parziale. L'attuale ElasticSession muta PIT e Metrics: non condividerla tra worker senza riprogettare la gestione. Verificare API/versione e test; se PIT condiviso non gestibile in modo sicuro, usare sessioni separate solo sul medesimo indice fisico immutabile verificato (UUID/write block prima/dopo) con eccezione documentata, o mantenere sequenziale. Rifiutare indice mutable o mismatch; non introdurre retry che duplichino hit. Bounded queue, memoria e backpressure; nessuna lista di tutte le posting del corpus in RAM.

Confronto a parità di query, scope, k e modalità: risultati, O/I, W(Q), candidate, pagine, richieste HTTP fisiche vs sottoricerche, latenza wall-clock, tempi retrieval/count/rank, RAM Python e se possibile sistema/ES, errori. In parallelo la somma delle durate delle richieste non è latenza wall-clock; distinguere le due metriche e non sommare intervalli sovrapposti. Pilot tecnico piccolo durante implementazione, benchmark comparativo finale dopo V2 funzionante. Query rare/frequenti, molti valori, positive e assenti; warm-up e ripetizioni dichiarate; cache controllata o limite dichiarato. Nessun speedup presunto, nessuna soglia arbitraria. Se ottimizzazione non porta vantaggio o è instabile, mantenere configurazione sequenziale verificata e riportare esito negativo. Cache posting, indice ausiliario, Lucene diretto: fuori scope V2 salvo revisione esplicita.

## 6. Join (P0)

Utente seleziona una tabella candidata, una coppia di colonne compatibili e gli attributi da aggiungere. Anteprima **left join** ed export CSV locale. Nessuna esecuzione automatica del join multicolonna/composito. Per default join sulle righe dati complete della sorgente, non solo sulle celle utilizzate per cercare; distinguere e mostrare questa scelta. Matching su valori normalizzati V1; preservare testo originale delle celle in output. Una riga sorgente senza match resta con nulli nelle nuove colonne; chiavi nulle non si uniscono. Duplicati destinazione generano legittimamente più righe: avvisare prima del join, mostrare numero righe previsto, non deduplicare/aggregare arbitrariamente. Proposta tecnica: calcolare cardinalità attesa sum(max(1, n_dest(key))) per riga sorgente con chiave valida (1 per nulla); limiti configurabili per anteprima/export, errore esplicito o conferma se enorme, niente troncamento invisibile. Righe puramente header escluse dal join; in righe miste trattare le celle header come non dati; preservare altre righe fisiche, incluse quelle con dati mancanti. Non inventare espansioni di celle unite. Nomi duplicati e header mancanti: nomi output deterministici con ID/suffisso, conservare coordinate. Non modificare sorgente o corpus, esportare un nuovo file. Nessuna inferenza automatica di utilità/novità, decisione all'utente.

## 7. Valutazione finale (P0, ultima fase)

Preservare M5 V1: protocollo, query e assegnazioni congelate, eventuali giudizi già acquisiti. Non rilanciare preparazione M5 o riscrivere manifest. Completare la valutazione V1 e quella V2 con protocollo aggiuntivo versionato dopo la stabilizzazione tecnica, evitando doppio lavoro dove le unità e i criteri sono identici.

- Correttezza: regressione V1 + fixture manuali e BF indipendente per O/I, aggregazione, top-k, nulli/coordinate, esclusione, join, parallelismo e paginazione. Test durante ogni fase.
- Efficacia: confrontare V1 overlap+ID, V2 Standard e Informative sulle stesse query e sullo stesso scope. Conservare P@10 per **colonne** con giudizi compatibili; costruire pool unione dei top-10 dei tre metodi, annotare nuove coppie senza confondere non giudicate con irrilevanti. Valutare a parte top-k **tabelle** (anche multicolonna) e utilità delle nuove informazioni con protocollo dichiarato. Campione e numero di giudizi da fissare dopo misura del pool; nessun cambiamento del campione in base ai risultati desiderati. Non dichiarare recall globale. Riportare limiti per giudizi incerti come in M5 e accordo tra annotatori prima di spareggi.
- Interfaccia valutatori: pacchetto HTML/JS autonomo per ogni valutatore, apribile offline sul proprio PC, senza installazioni o corpus completo. Mostrare le due tabelle e le colonne/celle coinvolte, senza rank, score, modalità o ordine originario; pacchetti assegnati con ID opachi e ordine mescolato. Due giudizi separati: compatibilità semantica e utilità/novità rispetto alla sorgente, ciascuno compatibile/utile, incompatibile/non utile, non determinabile (etichette macchina distinte, da fissare nel protocollo); note e motivi per incertezza. I giudizi V1 già esistenti non vengono alterati né riutilizzati automaticamente per la novità. Regole per accordo, terzo valutatore e incertezze definite prima della raccolta. Salvataggio locale con export/import di risposte e ripresa esplicita; non affidarsi solo alla persistenza browser su file://. Validare ID, assegnazioni, completezza, duplicati e label. Nessun invio automatico, telemetria remota o codice HTML del raw eseguito. Pacchetti limitati al necessario, non pubblicati in Git.
- Efficienza: completare E01–E05 con i limiti e baseline documentati, estendere con confronto page size/concorrenza, latenza rendering Parquet/lookup e ranking; separare ricerca, lettura, join e UI. Conservare raw log, aggregati, figure SVG/PNG, manifest con commit, dati, parametri, hardware, cache e ripetizioni. Il pilot V1 senza match non è sufficiente; scegliere celle positive/frequenti dal piano prima delle misure. Non avviare campagne costose senza autorizzazione.

## 8. Criteri di accettazione e non funzionali

| ID | Requisito | Gate |
|---|---|---|
| V2-D01 | Full tables | Pilot riconciliato, full compatibile e manifest; nessuna perdita di celle richieste |
| V2-U01 | Catalogo | Ricerca titolo/header, raggruppamento per pagina, paginazione e selezione ID |
| V2-U02 | Query grafica | Intera colonna/celle/più colonne/intera tabella, esattezza rispetto a V1 |
| V2-S01 | Ranking | Due modalità, baseline V1 preservata, BF e fixture senza differenze |
| V2-S02 | Top-k tabelle | Aggregazione completa prima del top-k, esclusione sorgente, k 5/10/20/custom/tutti |
| V2-U03 | Risultati | Tabelle evidenziate, tempi, dettagli differiti, navigazione a nuova query |
| V2-P01 | Prestazioni | Pilot page size e parallelismo con parità risultati, configurazione misurata e fallback |
| V2-J01 | Join | Left join con preview, duplicati/nulli corretti, CSV e protezione espansione |
| V2-E01 | Valutazione | Pacchetti offline, giudizi reali e confronto V1/V2, risultati riproducibili |
| V2-R01 | Consegna | Demo locale, slide circa 20 min, istruzioni e prova; limiti espliciti |

Non caricare tutto il corpus in RAM; risorse configurabili, letture limitate e cache limitate. Nessun raw/HTML non sanificato in UI: usare testo escaped. Localhost per Streamlit/ES. Nessuna credenziale, dataset o output voluminoso in Git. Nuovi moduli riutilizzabili in `src/`, UI separata. Registrare risultati effettivi e failure, niente dati sintetici spacciati per reali.

## 9. Fuori scope V2

V3: ranking con header/metadati, embedding/LLM, categorizzazione tematica, ranking di novità automatica, join composto, eventuale backend Lucene diretto o posting materializzate. Conservare i metadati necessari ora senza implementare la ricerca semantica. Upload CSV esterni e hosting pubblico sono estensioni non approvate per la V2 corrente. Non sostituire la V1 o cambiare i requisiti della consegna. Per scadenza, se risorse insufficienti il gruppo decide riduzione esplicita di scope, mai completamento fittizio.


### Aggiornamento UI approvato il 9 dicembre 2026

Il catalogo e i candidati offrono Top 10/20/custom/tutti con paginazione. La tabella si apre con un clic; selezione manuale di colonne/celle o pulsante tutta tabella, poi **Avvia ricerca**. Candidato aperto in confronto affiancato con colonne sorgenti evidenziate. Eliminare il testo introduttivo e le diagnostiche sempre visibili; mantenere tempo di ricerca, titolo, righe/colonne e voce **id**, che rivela e copia l'identificativo al clic. Dettagli tecnici e corrispondenze rimangono espandibili. Non cambia la semantica dei dati, del ranking o del join.
