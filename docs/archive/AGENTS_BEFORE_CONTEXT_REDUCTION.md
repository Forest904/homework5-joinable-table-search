# AGENTS.md — Istruzioni per gli agenti AI

## Aggiornamento V2 — 8 dicembre 2026

Per i task V2 approvati leggere [PRD V2](docs/v2/PRD_V2.md), [roadmap V2](docs/v2/ROADMAP_V2.md) e [AGENTS V2](docs/v2/AGENTS_V2.md), insieme alle fonti V1 del modulo interessato. Le regole V2 prevalgono sulle sole decisioni di scope V1 espressamente aggiornate; invarianti, vincoli operativi e baseline scientifica restano validi. L'indice è in [docs/README.md](docs/README.md). Il backlog archiviato non autorizza implementazioni.

**Incarico corrente, 9 dicembre 2026:** l’utente autorizza V2.2: query grafica per coordinate e ranking esatto per tabelle secondo PRD §3–4. V2.1 ha pilot e full eseguiti dall’utente, audit senza discrepanze e prova visuale confermata; manca ancora una misura numerica del rendering browser, da non inventare. Parquet resta il backend di visualizzazione scelto. La formula IDF normalizzata del PRD, compresi gli assenti, è confermata. La ricerca V2 è autorizzata soltanto sul full; gli altri scope rimangono consultabili e le fixture sono usate nei test offline. Conservare tutti i progressi locali. Commit e push ordinari su `main` restano autorizzati a fine milestone, senza branch/tag o force-push. Per comandi lunghi preparare il comando per l’utente e poi revisionare gli esiti. Nessun M2 rigenerato, reindex, campagna estesa o V2.3–V2.6 automatica.

I documenti V1 sono in `docs/v1/`, le guide in `docs/guides/` e handoff/backlog storici in `docs/archive/`. `PRD.md` e `ROADMAP.md` nella root sono rimandi alle due versioni. Non eliminare evidenze scientifiche come ridondanze; consolidare soltanto informazioni duplicate o istruzioni superate, mantenendo provenienza e contenuti unici.

## 1. Missione e fonti di verità

Questo repository contiene l'Homework 5 del corso di Ingegneria dei Dati: Joinable Table Search sul dataset Mentor Tables, con implementazione esplicita di MergeList, verifica di correttezza e valutazione sperimentale. Consegna: 13 dicembre 2026 ore 18:00.

Prima di modificare il progetto leggere `docs/v1/PRD.md`, `docs/v1/ROADMAP.md`, questo file e, quando disponibili, `docs/v1/architecture.md`, `docs/v1/dataset.md`, `docs/v1/experimental_protocol.md`, `docs/decisions.md`. Per file non ancora creati, usare i documenti esistenti e segnalare l'assenza. La consegna del docente prevale sulle proposte implementative. In caso di conflitto o requisito ambiguo, esplicitarlo e chiedere una decisione umana se cambia la semantica, il backend o i risultati scientifici.

L'utilizzo di Elasticsearch per la consegna è confermato dal gruppo il 5 dicembre 2026, come registrato in `docs/decisions.md`; non serve chiedere ulteriore conferma. Mantenere il recupero delle posting list separato dall'algoritmo Python per consentire un backend alternativo.

Per il passaggio V1/V2 leggere anche `docs/archive/HANDOFF.md`, `docs/artifacts.md`, `docs/archive/V2_BACKLOG.md` e `docs/guides/codex_browser.md`. Il backlog contiene proposte, non autorizzazioni. Se l'utente richiede solo una discussione, non implementare le proposte. Nel cloud non presumere accesso al corpus o ai servizi locali; usare le fixture per le verifiche offline e dichiarare gli artefatti mancanti. Non ricostruirli automaticamente.

## 2. Stack e struttura prevista

Python; Elasticsearch via Docker Compose; Parquet; DuckDB; Pytest; Jupyter e Matplotlib; Streamlit. Non introdurre altri servizi o dipendenze sostanziali senza giustificazione e approvazione. Preferire codice semplice, leggibile e spiegabile dagli studenti.

```text
README.md                      # installazione, comandi e riproduzione
PRD.md                         # requisiti e criteri di accettazione
ROADMAP.md                     # milestone e stato reale
AGENTS.md                      # queste istruzioni
config/                        # settings.yaml, mapping.json
data/raw/                      # originali immutabili, non versionati
data/processed/                # Parquet generati, non versionati se voluminosi
data/synthetic/                # piccole fixture versionate
src/                           # reader, preprocessing, extractor, index, search
analysis/                      # notebook e script di profilazione
experiments/                   # query, protocollo eseguibile e benchmark
tests/                         # unit test e integration test
results/statistics/            # statistiche generate
results/benchmarks/            # misure e manifest
results/figures/               # grafici SVG e PNG
demo/                          # app Streamlit
docs/                          # architettura, dataset, protocollo, decisioni
```

## 3. Invarianti algoritmiche (non negoziabili senza revisione del PRD)

- Un documento indicizzato rappresenta una colonna con un ID univoco e stabile. Una colonna di ricerca è un insieme di valori distinti, non un testo libero.
- Usare il testo della cella `cleanedText` e le coordinate reali, non la posizione di `headersCleaned` (ordinato lessicograficamente). Escludere gli header secondo il contratto documentato.
- Matching esatto dei valori normalizzati: campo Elasticsearch `keyword`; vietati tokenizzazione in parole, stemming, BM25, similarità vettoriale nel baseline MergeList.
- Non dedurre tipi, significato o chiavi a partire da euristiche non validate. Non eliminare automaticamente anni, zero, valori comuni o stringhe sospette; qualsiasi variante deve essere separata e misurata.
- MergeList recupera la posting list logica completa per ciascun valore distinto della query, incrementa un dizionario `column_id -> overlap`, poi seleziona il top-k esatto tramite heap con ordinamento deterministico. Una colonna contribuisce al massimo una volta per valore.
- Non troncare le liste per limiti API o per il parametro k. Garantire paginazione completa, vista coerente e assenza di doppioni. Verificare i limiti relativi ai valori molto lunghi; nessuna perdita silenziosa di dati.
- Brute Force calcola intersezioni direttamente dalle colonne elaborate. Non deve dipendere dal backend o riutilizzare la logica di conteggio di MergeList.
- Rispettare il contratto di query del PRD (k, risultati positivi, pareggi, auto-match). Se aggiornato con decisione umana, allineare implementazioni, test e documentazione.

## 4. Regole per dati e performance

La M2 completa ha verificato 550.271 tabelle, 2.469.387 colonne e 2.355.380 colonne non vuote; leggere manifest, schemi e risultati in `docs/v1/processing.md` prima di M3. Non rigenerare gli artefatti M2. Non inventare nomi dei campi interni di `Coordinates`, dimensioni, distribuzioni, tempi o configurazioni. Ispezionare i file reali prima di implementare parsing definitivo.

- Leggere JSONL una riga per volta; utilizzare batch per scrivere Parquet e indicizzare. Non caricare il corpus completo in una lista Python/Pandas.
- Non modificare i file raw; registrare record malformati, celle mancanti, nulli e criteri di esclusione. Conservare le statistiche strutturali anche per colonne vuote/non indicizzate.
- Usare schema Parquet esplicito e versionare regole di normalizzazione. Stessa trasformazione in indicizzazione e query; ID deterministici.
- DuckDB è destinato alle analisi; non sostituire MergeList con query SQL o aggregazioni Elasticsearch. Usare aggregazioni scalabili e dichiarare eventuali campioni.
- Non ripetere download, preprocessing completo o reindicizzazione se esistono artefatti validi compatibili. Chiedere prima di operazioni costose o distruttive; non cancellare indici esistenti per default. Usare indici di test isolati.
- Mantenere configurazione e percorsi esterni al codice. Non esporre Elasticsearch su reti pubbliche o inserire credenziali nei file versionati.

### 4.1 Regole operative M3 (revisione approvata 6 dicembre)

Stato verificato il 6 dicembre 2026: M3 completata, incluso `mentor-m3-full-v1` con 2.355.380 documenti, zero errori irrisolti/campi ignorati e 8 query full senza discrepanze Brute Force. Leggere `docs/v1/search.md` e i manifest `results/benchmarks/mentor-m3-full-v1-{index,smoke}.json`; preservare gli indici compatibili e non ripetere il full per ricostruire risultati già disponibili. Le regole seguenti restano valide per eventuali nuove operazioni autorizzate. M4 mantiene la validazione sistematica, M5 i benchmark; non anticiparle senza richiesta.

- Consultare PRD §3.3 e ROADMAP M3 per criteri dettagliati. Preservare artefatti e codice M1/M2; verificare hash e schema reali, non imporre i path ipotizzati al bootstrap. Se i documenti locali sono più recenti, integrare senza sovrascrivere progressi.
- Indicizzare solo colonne non vuote, ID stabili `_id = column_id`, mapping keyword alleggerito con `doc_values: false`, `norms: false`, `index_options: docs`. Nessun `ignore_above` che scarti valori reali. Validare byte UTF-8 e loggare errori; niente hashing non necessario. Tenere `_source` per metadati finali.
- Per tutte le posting list di una query usare la stessa vista PIT; aggiornare il PIT ID, paginare con `_shard_doc` e `search_after`, `_source: false`, filter term e chiusura in `finally`. Mai usare k come page size/limite di risultati. Non restituire risultati parziali per timeout, errori shard o PIT scaduto; non ricontare pagine in retry. Recuperare metadati soltanto per vincitori da snapshot/versione coerente.
- Incrementare i contatori Python per ogni hit prima di selezionare il top-k via `heapq.nsmallest` con chiave `(-overlap, column_id)`. Esclusioni dopo lettura per mantenere confrontabilità con W(Q). Sort completo consentito come riferimento nei test; Brute Force indipendente. Non sostituire il conteggio con scoring Elasticsearch.
- Caricare a batch con retry idempotenti ed errori per item; limiti in documenti e byte configurabili. Usare indici separati per fixture, 10k, 100k e full; restore del refresh anche in caso di errore e refresh prima della riconciliazione. Non eseguire full o cancellazioni senza autorizzazione prevista dalle regole sopra.
- Riconciliare documenti e df con lo scope effettivo. Full atteso: 2.355.380 documenti, Turnout=341.216, Majority=233.152, Swing=111.242, —=60.516; zero errori irrisolti o valori ignorati. Verificare anche campioni rari/assenti e conteggi paginati. Non considerare una semplice verifica `_count` sufficiente.
- Ispezionare anomalie M2 senza cambiare normalizzazione: tabella da 28.999 colonne, header multipli, valori elettorali frequenti, simbolo `—`. Documentare evidenze e non eliminare valori sulla base della frequenza.
- Registrare telemetria secondo PRD §3.3 F: cardinalità query, posting lette, candidati, chiamate/pagine, tempi retrieval/counting/ranking/metadata/total. Misurare fasi disgiunte con monotonic clock a blocchi, dichiarare overhead e retry. Non eseguire benchmark definitivi al posto di M5. `_msearch`, filtri dei valori frequenti e nuove strategie di ranking sono fuori scope M3.

## 5. Qualità del codice e collaborazione

Aggiornamento M6 del 7 dicembre: app di ricerca locale implementata in `demo/app.py`, guida `docs/guides/demo.md`. L'utente ha richiesto tutti i risultati positivi nell'app, mentre la valutazione M5 resta top-10. `rank_all` e `search` condividono il conteggio esatto; dettagli differiti solo su indici immutabili verificati. Non integrare automaticamente query/giudizi M5 o join V2. Server vincolato a localhost; nessun avvio Docker/reindicizzazione dall'app. M6 rimane aperta per query dimostrative, slide e prova; nessun push autorizzato in questo task.

Aggiornamento dopo run M5 dell'utente, 7 dicembre: preparazione/pilot conclusi e revisionati in `docs/v1/m5_results.md`, evidenza `results/benchmarks/m5/preparation-review-2026-12-07.json`. Non ripetere screening, selezione o copie BF già valide. 30 query, 300 coppie e pacchetti annotatori pronti; giudizi/campagna estesa ancora attesi. Il pilot 10k è un caso senza match, quindi non basta a stimare le ricerche positive/frequenti. Le indicazioni di preparazione futura sotto conservano il contesto iniziale; prevale questo aggiornamento per lo stato corrente.

Stato M5 del 7 dicembre: protocollo approvato in `docs/v1/experimental_protocol.md`, configurazione `config/m5.yaml`. L'utente eseguirà personalmente preparazione costosa e pilot con `analysis/run_m5_preparation.ps1`; l'agente non deve avviarli automaticamente. Campagna estesa subordinata a revisione del pilot e conferma separata. Preservare query/pacchetti/giudizi originali; nessun invio automatico agli annotatori, nessun giudizio umano inventato. Valutazione della compatibilità delle colonne, arricchimento rinviato a V2. M5 resta aperta finché mancano run, annotazioni/spareggi e risultati finali.

Stato successivo M4, verificato il 6 dicembre 2026: validazione completata con 132 test superati, incluse cinque integrazioni, senza modifiche applicative o normalizzazione. Consultare `docs/v1/validation.md` e `results/validation/m4-summary.json` prima di ripetere operazioni; questi esiti aggiornano lo stato storico M3 sopra. Le fixture live `mentor-m3-m4-*` sono sintetiche, separate dagli indici del corpus e conservate. M5/M6 rimangono da avviare su richiesta; M4 non ne dimostra efficacia o prestazioni.

- Prima del task: leggere file interessati, verificare `git status`, individuare requisiti e dipendenze. Non sovrascrivere modifiche altrui.
- Implementare soltanto la milestone o il task assegnato; evitare refactoring generici, architetture superflue e modifiche non correlate.
- Funzioni piccole con responsabilità chiare, type hint per le interfacce, docstring per contratti e commenti che spieghino il perché. Usare nomi coerenti con il modello dati.
- Mantenere la logica riutilizzabile in `src/`; i notebook devono richiamarla, non duplicarla. Preferire entrypoint CLI ripetibili agli script con path hardcoded.
- Aggiungere una dipendenza solo se necessaria; fissare versioni effettivamente verificate. Aggiornare README/config quando cambia un comando o contratto.
- Non eseguire push, merge, force-push, reset distruttivi o pubblicazione di dati senza autorizzazione. Non leggere/esporre segreti non necessari.
- Non dichiarare di aver eseguito comandi, test, analisi o benchmark se non sono stati realmente eseguiti.

## 6. Testing obbligatorio per le modifiche

Usare Pytest. I comandi obiettivo sono `python -m pytest` per la suite completa e `python -m pytest tests/<file>.py` per test mirati, quando l'ambiente e i file esistono. Separare test unitari offline da test di integrazione Elasticsearch mediante marker/configurazione documentati; i test di integrazione devono usare un indice dedicato.

Per ogni modifica funzionale aggiungere o aggiornare test pertinenti. In particolare: fixture manuali con risultati attesi, confronto differenziale Brute Force, test seed fissi, nulli, header, duplicati, match multi-parola esatti, colonne vuote, pareggi, query vuota, auto-match e paginazione oltre la prima pagina (in M4 anche oltre 10.000 hit), pareggi heap/sort, page size 1, multipli esatti di pagina, valori lunghi e errori di PIT/shard. Controllare anche riconciliazione dei documenti indicizzati e gestione errori di bulk.

Non modificare la ground truth o indebolire le asserzioni semplicemente per far passare i test. Se un test è errato, dimostrarlo con la specifica e documentare la correzione. Segnalare esplicitamente test falliti, saltati e non eseguibili.

## 7. Statistiche, grafici ed esperimenti

- Consultare PRD §5–6 e il protocollo sperimentale prima di generare risultati definitivi.
- Distinguere dataset sintetici, campioni reali e corpus completo. Vietato inventare osservazioni, tempi, grafici o conclusioni.
- Salvare misure grezze e aggregati separatamente dalle figure. Conservare query, seed, ID dei campioni, versione dati, commit, versioni software, hardware, configurazione indice, cache, ripetizioni e condizioni I/O.
- Rispettare le metriche: overlap su distinti, coverage su query non vuota, document frequency per numero di colonne, W(Q) come somma delle frequenze della query. Correttezza matematica ≠ utilità semantica.
- Per i grafici prioritari produrre righe, colonne, nulli, cardinalità, lunghezza delle posting list e valori frequenti; poi grafici di latenza. Usare DuckDB per aggregazioni e Matplotlib per figure. Esportare SVG e PNG, titoli leggibili, assi con unità, N, provenienza e classi non sovrapposte.
- Non sostituire un confronto semantico con una metrica tautologica sull'overlap; non dichiarare recall globale se la ground truth è incompleta. Se manca un dato, indicare il limite, non inventarlo.

## 8. Definition of Done per un task

Un task è completato soltanto quando il codice richiesto è presente, i test pertinenti sono stati eseguiti (o il blocco dichiarato), i risultati sono riproducibili e le modifiche sono spiegabili. Aggiornare ROADMAP con evidenza di completamento, non con stime. Registrare le decisioni tecniche significative in `docs/decisions.md` con data, motivazione, alternative e conseguenze.

Al termine di ogni task riportare sinteticamente:

1. Requisiti e file modificati.
2. Scelte implementative e motivazione.
3. Comandi/test realmente eseguiti e loro esito.
4. Limiti, assunzioni e attività rimaste.

Non implementare automaticamente tutto il PRD quando è richiesto un singolo task. Il gruppo decide le priorità e approva le variazioni di scope.
