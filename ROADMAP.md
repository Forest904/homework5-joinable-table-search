# ROADMAP — Homework 5

**Baseline:** 5 dicembre 2026 · **Consegna:** 13 dicembre 2026, ore 18:00.  
Le date intermedie sono proposte operative; le attività completate riportano evidenze nei file o conferme del gruppo registrate in `docs/decisions.md`. Riferimenti: `PRD.md` (requisiti), `AGENTS.md` (regole di sviluppo).

## Strategia

Prima rendere verificabile una pipeline end-to-end piccola, poi estenderla al corpus reale. Non aspettare l'indicizzazione completa per sviluppare test, demo e protocollo sperimentale. Le statistiche devono guidare le scelte, non essere aggiunte solo alla fine.

| Milestone | Finestra proposta | Dipende da | Risultato verificabile |
|---|---|---|---|
| M0 — Bootstrap | 5 dic | — | Completata: primo commit su GitHub e ambiente verificato il 5 dicembre 2026 |
| M1 — Dataset discovery | 5–6 dic | M0 | Schema reale e campione verificati |
| M2 — Data processing e profiling | 6–7 dic | M1 | Parquet, statistiche e prime figure |
| M3 — Motore di ricerca | 7–8 dic | M1, M2 per i dati reali | Indice e top-k end-to-end su fixture/campione |
| M4 — Validazione | 8–9 dic | M3 | Test sintetici e differenziali superati |
| M5 — Esperimenti | 9–11 dic | M2, M4 | Risultati reali, grafici e interpretazione |
| M6 — Demo e presentazione | 10–12 dic | M3, M5 per i risultati finali | Demo live e slide coerenti con le misure |
| M7 — Revisione | 12–13 dic | M5, M6 | Riproducibilità verificata e consegna |

## M0 — Bootstrap

- [x] Inserire `PRD.md`, `ROADMAP.md`, `AGENTS.md` nella root. (Presenza verificata il 5 dicembre 2026.)
- [x] Registrare l'utilizzabilità di Elasticsearch: confermata dal gruppo il 5 dicembre 2026, senza necessità di ulteriore conferma; decisione in `docs/decisions.md`.
- [x] Creare struttura directory, README iniziale, `.gitignore`, `.env.example`, configurazione e dipendenze. (Bootstrap ZIP; verifiche statiche e due test di struttura superati.)
- [x] Inizializzare il repository Git locale, creare il primo commit e pubblicarlo su GitHub; verificare che dataset raw, segreti e artefatti voluminosi siano esclusi. (Repository pubblico `lucese001/homework5-joinable-table-search`; primo commit `7ec1db4`, hash locale/remoto verificato il 5 dicembre 2026; 47 file inclusi dopo controllo delle esclusioni.)
- [x] Verificare l'ambiente di sviluppo (Git, Python, ambiente virtuale, dipendenze del progetto, Docker e Compose, disco e RAM); installare quanto manca, fissare le versioni compatibili e documentare gli esiti. Verificare la configurazione Compose, l'avvio di Elasticsearch locale e i test di bootstrap (`python -m pytest tests/test_bootstrap.py`). (Verifiche completate il 5 dicembre 2026; dettagli e comandi in `docs/environment.md`.)

**Completamento verificato (5 dicembre 2026):** primo commit pubblicato su GitHub. Python 3.12.10, `.venv`, dipendenze e GitHub CLI installati; `pip check` riuscito, 2/2 test di bootstrap e 2/2 test della suite superati; 119 versioni esatte salvate e riconciliate con l'ambiente in `requirements-lock.txt`. Compose validato e Elasticsearch 8.19.0 avviato: container `healthy`, cluster `green`, HTTP 200, heap effettivo 2 GB e collegamento dal client Python 8.19.3 verificato senza creare indici. Due container preesistenti arrestati temporaneamente con autorizzazione dell'utente, conservando container e volumi. Evidenze, risorse e limiti in `docs/environment.md`.

**Exit gate soddisfatto:** primo commit disponibile su GitHub e ambiente di sviluppo funzionante, con versioni e verifiche documentate e test di bootstrap superati. M0 è completata; il prossimo lavoro sui dati è M1. Revisione dei documenti, convenzioni Git e assegnazione dei responsabili rientrano nella collaborazione continua.

## M1 — Dataset discovery (FR-01/02)

- [x] Scaricare manualmente i dati Mentor e inserirli in `data/raw/`. (Confermato dal gruppo; presenza e dimensioni di `tables.json` e dei due file BiColumns verificate il 5 dicembre 2026 e registrate in `docs/dataset.md`.)
- [ ] Completare la tracciabilità dell'acquisizione (data effettiva, URL specifici, eventuale estrazione), verificare integrità/formato e registrare SHA-256 se possibile.
- [ ] Allineare `dataset.raw_path` in `config/settings.yaml` al file presente `data/raw/tables.json` (attualmente indica `data/raw/tables.jsonl`).
- [ ] Ispezionare record reali piccoli e casi anomali nel notebook `01_dataset_exploration.ipynb`.
- [ ] Verificare coordinate, dimensioni zero-based, header multipli, celle unite, celle mancanti, ID, testo e `keyColumn`.
- [ ] Definire regole per nulli, coordinate duplicate, record invalidi e normalizzazione; documentare esempi in `docs/dataset.md`.
- [ ] Produrre campione ripetibile e stime preliminari di numero di colonne, cardinalità, RAM e disco.

**Exit gate:** schema e regole documentati a partire dai record effettivi; almeno una fixture realistica; nessuna assunzione sul dataset spacciata per osservazione.

## M2 — Data processing e profiling (FR-01/02/03/07)

- [ ] Implementare reader streaming, preprocessing e column extractor, con log dei record esclusi.
- [ ] Scrivere Parquet a batch con schema esplicito e ID stabili.
- [ ] Implementare generazione statistiche strutturali e aggregazioni DuckDB, anche per dati oltre RAM se necessario.
- [ ] Produrre G01–G04 (righe, colonne, nulli, cardinalità); poi G06–G07 (posting list e valori frequenti). G05 e G08 se fattibili.
- [ ] Salvare statistiche grezze/aggregate, figure SVG/PNG e manifest del run; separare dati reali e fixture.
- [ ] Verificare conteggi e invarianti (distinti ≤ non nulli; colonne estratte, valide e indicizzabili riconciliate).

**Exit gate:** pipeline verificata su campione; elaborazione corpus reale completata o limite di risorse misurato e dichiarato. Le figure hanno unità, N, provenienza e versione della normalizzazione.

## M3 — Search engine (FR-04/05/06)

- [ ] Definire contratto `all_matching_columns(value)` indipendente dal backend.
- [ ] Avviare Elasticsearch locale tramite Compose e creare mapping esplicito `keyword`.
- [ ] Implementare indicizzazione bulk, verifica degli errori, recupero completo delle posting list logiche, paginazione coerente e conteggi.
- [ ] Implementare MergeList in Python e Brute Force indipendente.
- [ ] Definire output stabile: column_id, table_id, header, source, overlap e coverage; regole per k, pareggi ed esclusioni.
- [ ] Eseguire prima su fixture, poi su campione reale; indicizzare il corpus completo se fattibile.

**Exit gate:** query end-to-end produce risultati verificabili, senza BM25 e senza perdita di match. Backend Elasticsearch e contratto delle posting list conformi al PRD; documentare ogni deviazione dal piano.

## M4 — Correctness validation (FR-08)

- [ ] Creare tabelle sintetiche e ground truth manuale, indipendente dall'implementazione.
- [ ] Testare parsing, header/nulli, duplicati, valori esatti con spazi, pareggi, query vuota, k e auto-match.
- [ ] Testare posting list multipagina e integrità del bulk indexing con un vero indice di test isolato.
- [ ] Confrontare MergeList e Brute Force su fixture, dataset casuali con seed e campione reale.
- [ ] Registrare esito `pytest` e correzioni; non ignorare test falliti.

**Exit gate:** zero discrepanze nei test previsti; test unitari e di integrazione riproducibili. Se non eseguiti, dichiararlo senza segnare la milestone completata.

## M5 — Experimental evaluation (FR-09)

- [ ] Completare `docs/experimental_protocol.md` prima di raccogliere le misure definitive.
- [ ] Definire query, sottoinsiemi, seed, configurazione, ripetizioni, warm-up e cache.
- [ ] Condurre valutazione semantica su query reali con regole di annotazione e giudizi conservati; separare correctness ed effectiveness.
- [ ] Eseguire E01–E05, adattando le dimensioni alle risorse effettive senza nascondere eventuali timeout.
- [ ] Produrre grafici latenza vs corpus, latenza vs cardinalità, latenza vs W(Q), confronto con Brute Force e tempi/spazio di indicizzazione.
- [ ] Interpretare risultati, casi di fallimento, bias e limiti; confrontare normalizzazioni se resta tempo.

**Exit gate:** ogni risultato presentato deriva da un run riproducibile, con metriche e obiettivo espliciti. Nessun grafico simulato spacciato per reale.

## M6 — Demo e slide (FR-10/11)

- [ ] Realizzare Streamlit: input valori, k, risultati e overlap, sorgente Wikipedia e tempi misurati.
- [ ] Preparare 2–3 query reali significative, più una fixture per fallback chiaramente etichettato.
- [ ] Se possibile aggiungere anteprima del join con valori originali e gestione duplicati.
- [ ] Preparare slide: problema, dataset, architettura, MergeList, correttezza, efficacia, efficienza, limiti, demo.
- [ ] Provare esposizione di circa 20 minuti, inclusa demo se previsto dal gruppo; verificare tempi.

**Exit gate:** demo eseguibile localmente e presentazione coerente con i risultati reali.

## M7 — Final review

- [ ] Eseguire da checkout pulito seguendo README, verificando dipendenze, fixture, test e demo.
- [ ] Controllare PRD, fonti, figure, dati grezzi dei benchmark e decisioni del gruppo.
- [ ] Confermare che i file voluminosi e i segreti non siano versionati.
- [ ] Taggare il commit finale e preparare materiali per la consegna.
- [ ] Inviare entro il 13 dicembre ore 18:00 tramite https://forms.office.com/e/EbqbR7dvK4, verificando cosa richiede il modulo.

## Collaborazione e gestione rischi

Workstream parallelizzabili: A — dataset e analisi; B — indice e motore; C — test e valutazione; demo e presentazione condivise. Sono ruoli suggeriti, non persone assegnate. Ogni task ha un responsabile umano e una branch dedicata; integrare tramite pull request e review.

| Rischio | Azione |
|---|---|
| Corpus troppo grande | Streaming, batch, sottoinsiemi deterministici, misurare e dichiarare il coverage effettivo |
| Posting list molto lunghe | Recupero completo e misure; non introdurre cutoff silenziosi |
| Dati ambigui o malformati | Log, fixture, regole esplicite, statistiche prima/dopo |
| Tempo insufficiente | Priorità P0; rinviare BiColumns, anteprima join e ottimizzazioni opzionali |

Aggiornare i checkbox solo dopo verifica, con commit/PR o riferimento al risultato. Registrare cambiamenti significativi in `docs/decisions.md`.
