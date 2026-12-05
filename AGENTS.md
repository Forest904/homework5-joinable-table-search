# AGENTS.md — Istruzioni per gli agenti AI

## 1. Missione e fonti di verità

Questo repository contiene l'Homework 5 del corso di Ingegneria dei Dati: Joinable Table Search sul dataset Mentor Tables, con implementazione esplicita di MergeList, verifica di correttezza e valutazione sperimentale. Consegna: 13 dicembre 2026 ore 18:00.

Prima di modificare il progetto leggere `PRD.md`, `ROADMAP.md`, questo file e, quando disponibili, `docs/architecture.md`, `docs/dataset.md`, `docs/experimental_protocol.md`, `docs/decisions.md`. Per file non ancora creati, usare i documenti esistenti e segnalare l'assenza. La consegna del docente prevale sulle proposte implementative. In caso di conflitto o requisito ambiguo, esplicitarlo e chiedere una decisione umana se cambia la semantica, il backend o i risultati scientifici.

L'utilizzo di Elasticsearch per la consegna è confermato dal gruppo il 5 dicembre 2026, come registrato in `docs/decisions.md`; non serve chiedere ulteriore conferma. Mantenere il recupero delle posting list separato dall'algoritmo Python per consentire un backend alternativo.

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
- MergeList recupera la posting list logica completa per ciascun valore distinto della query, incrementa un dizionario `column_id -> overlap`, poi ordina. Una colonna contribuisce al massimo una volta per valore.
- Non troncare le liste per limiti API o per il parametro k. Garantire paginazione completa, vista coerente e assenza di doppioni. Verificare i limiti relativi ai valori molto lunghi; nessuna perdita silenziosa di dati.
- Brute Force calcola intersezioni direttamente dalle colonne elaborate. Non deve dipendere dal backend o riutilizzare la logica di conteggio di MergeList.
- Rispettare il contratto di query del PRD (k, risultati positivi, pareggi, auto-match). Se aggiornato con decisione umana, allineare implementazioni, test e documentazione.

## 4. Regole per dati e performance

Il README di Mentor dichiara circa 550.000 tabelle JSONL, ma non fornisce record reali o statistiche complete. Non inventare nomi dei campi interni di `Coordinates`, dimensioni, distribuzioni, tempi o configurazioni. Ispezionare i file reali prima di implementare parsing definitivo.

- Leggere JSONL una riga per volta; utilizzare batch per scrivere Parquet e indicizzare. Non caricare il corpus completo in una lista Python/Pandas.
- Non modificare i file raw; registrare record malformati, celle mancanti, nulli e criteri di esclusione. Conservare le statistiche strutturali anche per colonne vuote/non indicizzate.
- Usare schema Parquet esplicito e versionare regole di normalizzazione. Stessa trasformazione in indicizzazione e query; ID deterministici.
- DuckDB è destinato alle analisi; non sostituire MergeList con query SQL o aggregazioni Elasticsearch. Usare aggregazioni scalabili e dichiarare eventuali campioni.
- Non ripetere download, preprocessing completo o reindicizzazione se esistono artefatti validi compatibili. Chiedere prima di operazioni costose o distruttive; non cancellare indici esistenti per default. Usare indici di test isolati.
- Mantenere configurazione e percorsi esterni al codice. Non esporre Elasticsearch su reti pubbliche o inserire credenziali nei file versionati.

## 5. Qualità del codice e collaborazione

- Prima del task: leggere file interessati, verificare `git status`, individuare requisiti e dipendenze. Non sovrascrivere modifiche altrui.
- Implementare soltanto la milestone o il task assegnato; evitare refactoring generici, architetture superflue e modifiche non correlate.
- Funzioni piccole con responsabilità chiare, type hint per le interfacce, docstring per contratti e commenti che spieghino il perché. Usare nomi coerenti con il modello dati.
- Mantenere la logica riutilizzabile in `src/`; i notebook devono richiamarla, non duplicarla. Preferire entrypoint CLI ripetibili agli script con path hardcoded.
- Aggiungere una dipendenza solo se necessaria; fissare versioni effettivamente verificate. Aggiornare README/config quando cambia un comando o contratto.
- Non eseguire push, merge, force-push, reset distruttivi o pubblicazione di dati senza autorizzazione. Non leggere/esporre segreti non necessari.
- Non dichiarare di aver eseguito comandi, test, analisi o benchmark se non sono stati realmente eseguiti.

## 6. Testing obbligatorio per le modifiche

Usare Pytest. I comandi obiettivo sono `python -m pytest` per la suite completa e `python -m pytest tests/<file>.py` per test mirati, quando l'ambiente e i file esistono. Separare test unitari offline da test di integrazione Elasticsearch mediante marker/configurazione documentati; i test di integrazione devono usare un indice dedicato.

Per ogni modifica funzionale aggiungere o aggiornare test pertinenti. In particolare: fixture manuali con risultati attesi, confronto differenziale Brute Force, test seed fissi, nulli, header, duplicati, match multi-parola esatti, colonne vuote, pareggi, query vuota, auto-match e paginazione oltre la prima pagina. Controllare anche riconciliazione dei documenti indicizzati e gestione errori di bulk.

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
