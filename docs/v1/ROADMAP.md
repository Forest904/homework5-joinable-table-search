> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# ROADMAP — Homework 5

**Baseline:** 5 dicembre 2026 · **Revisione M3:** 6 dicembre 2026 · **Consegna:** 13 dicembre 2026, ore 18:00.
Le date intermedie sono proposte operative; le attività completate riportano evidenze nei file o conferme del gruppo registrate in `docs/decisions.md`. Riferimenti: `docs/v1/PRD.md` (requisiti), `AGENTS.md` (regole di sviluppo).

## Strategia

Prima rendere verificabile una pipeline end-to-end piccola, poi estenderla al corpus reale. Non aspettare l'indicizzazione completa per sviluppare test, demo e protocollo sperimentale. Le statistiche devono guidare le scelte, non essere aggiunte solo alla fine.

| Milestone | Finestra proposta | Dipende da | Risultato verificabile |
|---|---|---|---|
| M0 — Bootstrap | 5 dic | — | Completata: primo commit su GitHub e ambiente verificato il 5 dicembre 2026 |
| M1 — Dataset discovery | 5–6 dic | M0 | Completata: scansione completa e campione revisionati il 5 dicembre 2026 |
| M2 — Data processing e profiling | 6–7 dic | M1 | Completata: corpus completo, Parquet, statistiche e G01–G07 revisionati il 6 dicembre 2026 |
| M3 — Motore di ricerca | 7–8 dic | M1, M2 per i dati reali | Completata il 6 dicembre: full riconciliato, 2.355.380 documenti e 8 confronti Brute Force senza discrepanze |
| M4 — Validazione | 8–9 dic | M3 | Completata il 6 dicembre: 132 test superati, incluse 5 integrazioni; ground truth, differenziali e posting oltre 10k verificati |
| M5 — Esperimenti | 9–11 dic | M2, M4 | Avviata il 7 dicembre: protocollo/strumenti verificati; preparazione e pilot a cura dell'utente, annotazioni e campagna ancora aperte |
| M6 — Demo e presentazione | 10–12 dic | M3, M5 per i risultati finali | Demo live e slide coerenti con le misure |
| M7 — Revisione | 12–13 dic | M5, M6 | Riproducibilità verificata e consegna |

## M0 — Bootstrap

- [x] Inserire `PRD.md`, `ROADMAP.md`, `AGENTS.md` nella root. (Presenza verificata il 5 dicembre 2026; PRD/ROADMAP originali ora conservati in `docs/v1/`, con rimandi nella root.)
- [x] Registrare l'utilizzabilità di Elasticsearch: confermata dal gruppo il 5 dicembre 2026, senza necessità di ulteriore conferma; decisione in `docs/decisions.md`.
- [x] Creare struttura directory, README iniziale, `.gitignore`, `.env.example`, configurazione e dipendenze. (Bootstrap ZIP; verifiche statiche e due test di struttura superati.)
- [x] Inizializzare il repository Git locale, creare il primo commit e pubblicarlo su GitHub; verificare che dataset raw, segreti e artefatti voluminosi siano esclusi. (Repository pubblico `lucese001/homework5-joinable-table-search`; primo commit `7ec1db4`, hash locale/remoto verificato il 5 dicembre 2026; 47 file inclusi dopo controllo delle esclusioni.)
- [x] Verificare l'ambiente di sviluppo (Git, Python, ambiente virtuale, dipendenze del progetto, Docker e Compose, disco e RAM); installare quanto manca, fissare le versioni compatibili e documentare gli esiti. Verificare la configurazione Compose, l'avvio di Elasticsearch locale e i test di bootstrap (`python -m pytest tests/test_bootstrap.py`). (Verifiche completate il 5 dicembre 2026; dettagli e comandi in `docs/guides/environment.md`.)

**Completamento verificato (5 dicembre 2026):** primo commit pubblicato su GitHub. Python 3.12.10, `.venv`, dipendenze e GitHub CLI installati; `pip check` riuscito, 2/2 test di bootstrap e 2/2 test della suite superati; 119 versioni esatte salvate e riconciliate con l'ambiente in `requirements-lock.txt`. Compose validato e Elasticsearch 8.19.0 avviato: container `healthy`, cluster `green`, HTTP 200, heap effettivo 2 GB e collegamento dal client Python 8.19.3 verificato senza creare indici. Due container preesistenti arrestati temporaneamente con autorizzazione dell'utente, conservando container e volumi. Evidenze, risorse e limiti in `docs/guides/environment.md`.

**Exit gate soddisfatto:** primo commit disponibile su GitHub e ambiente di sviluppo funzionante, con versioni e verifiche documentate e test di bootstrap superati. M0 è completata. Revisione dei documenti, convenzioni Git e assegnazione dei responsabili rientrano nella collaborazione continua.

## M1 — Dataset discovery (FR-01/02)

- [x] Scaricare manualmente i dati Mentor e inserirli in `data/raw/`. (Confermato dal gruppo; presenza e dimensioni di `tables.json` e dei due file BiColumns verificate il 5 dicembre 2026 e registrate in `docs/v1/dataset.md`.)
- [x] Registrare la procedura di acquisizione nota: download il 4 dicembre 2026 di archivi `.tar.gz`, estrazione con WinRAR; conferma esplicita dell'utente. Nomi degli archivi, URL specifici e checksum del fornitore non comunicati, limite registrato in `docs/v1/dataset.md`.
- [x] Eseguire e revisionare la scansione completa per SHA-256, conteggio delle righe fisiche e campione distribuito sul file. Eseguita dall'utente, revisionata il 5 dicembre 2026: 550.271 righe fisiche, 15.278.412.180 byte, hash e manifest in `results/statistics/discovery-full.json`. Metadati, codice, campione, selezione deterministica e statistiche riconciliati senza ripetere la lettura completa.
- [x] Allineare `dataset.raw_path` in `config/settings.yaml` al file presente `data/raw/tables.json`.
- [x] Ispezionare record reali piccoli e casi anomali nel notebook `01_dataset_exploration.ipynb`. Eseguite le 8 celle di codice con `.venv` sul campione finale, inclusi outlier e confronto con il prefisso; copia con output reali locale, esclusa da Git.
- [x] Verificare sul campione coordinate `row`/`column`, dimensioni zero-based, header multipli, celle mancanti, ID, testo e `keyColumn`. Nessuna espansione di celle unite dedotta per euristica; limite documentato.
- [x] Definire regole per nulli, coordinate duplicate, record invalidi e normalizzazione; documentare esempi e schema previsto in `docs/v1/dataset.md`. Fixture manuali in `data/synthetic/mentor_schema_cases.jsonl`; pipeline completa rinviata a M2.
- [x] Produrre campione ripetibile e stime preliminari: 200 record estratti uniformemente dall'intero file, seed 42, 934 colonne (58 vuote). Aggregati DuckDB e proiezioni condizionate di cardinalità/payload/RAM in `results/statistics/discovery-full.json`; primo campione del prefisso conservato separatamente per confronto. Le proiezioni non sono misure globali né previsioni dello spazio dell'indice.

**Completamento verificato (5 dicembre 2026):** scansione dell'utente revisionata, discovery riutilizzabile, notebook e fixture presenti; 24 test mirati e 26 test della suite superati, 8 celle del notebook eseguite con `.venv`. Confermati `headersCleaned` opzionale (assente in 19 record) e un outlier che concentra 53 delle 58 colonne vuote; nessuna esclusione automatica. Evidenze e SHA-256 in `docs/v1/dataset.md`. M1 completata; preprocessing completo e indicizzazione non sono stati eseguiti.

**Exit gate soddisfatto:** schema e regole documentati a partire dai record effettivi, fixture sintetica con forma realistica e risultati attesi, manifest completo e nuovo campione revisionati. Le statistiche strutturali riguardano il campione: validazione JSON di tutte le righe, unicità globale degli ID e conteggi globali delle colonne rimangono in M2. URL specifici degli archivi e checksum esterni non disponibili sono un limite di tracciabilità documentato.

## M2 — Data processing e profiling (FR-01/02/03/07)

- [x] Implementare reader streaming, preprocessing e column extractor, con log dei record esclusi. (`src/dataset_reader.py`, `src/preprocessing.py`, `src/column_extractor.py`; verifica del 6 dicembre 2026 su fixture e campione M1.)
- [x] Scrivere Parquet a batch con schema esplicito e ID stabili. (`src/pipeline.py`; 934 colonne incluse 58 vuote, schema Arrow e round-trip verificati; duplicati globali messi in quarantena senza scegliere un primo record.)
- [x] Implementare generazione statistiche strutturali e aggregazioni DuckDB, anche per dati oltre RAM se necessario. (`analysis/generate_statistics.py`; run completo riuscito con limite interno 512 MB e 2 thread; picco working set reale circa 915 MiB. Il limite DuckDB non limita la RSS totale.)
- [x] Produrre G01–G04 (righe, colonne, nulli, cardinalità); poi G06–G07 (posting list e valori frequenti). G05 e G08 se fattibili. (G01–G07: 7 coppie SVG/PNG sia in `results/figures/m2/sample/` sia in `results/figures/m2/full/`; G08 opzionale rinviato. G06 completo deriva dalle frequenze esatte sui Parquet, senza indice Elasticsearch.)
- [x] Salvare statistiche grezze/aggregate, figure SVG/PNG e manifest del run; separare dati reali e fixture. (Run completi `data/processed/m2/v1/full/` e `results/statistics/m2/full/`, riepilogo versionabile `results/statistics/m2-full.json`; artefatti del campione conservati separatamente.)
- [x] Verificare conteggi e invarianti (distinti ≤ non nulli; colonne estratte, valide e indicizzabili riconciliate). (550.271 tabelle accettate, 2.469.387 ID colonna unici, 2.355.380 colonne non vuote, 25.174.440 appartenenze distinte, zero violazioni. Nessun indice creato: documenti Elasticsearch da riconciliare in M3.)
- [x] Eseguire il preprocessing completo e revisionare validità di tutte le righe, unicità globale degli ID, esclusioni, risorse e distribuzioni globali. Eseguito personalmente dall'utente e revisionato il 6 dicembre 2026: SHA-256 del raw coincidente con M1, zero righe escluse e zero ID duplicati. Hash di codice, manifest, Parquet, aggregati e figure verificati; nessuna nuova elaborazione completa.

**Completamento verificato (6 dicembre 2026):** run dell'utente revisionato; 48 test complessivi nuovamente superati, nessuno saltato. Vocabolario globale: 9.357.185 valori; 114.007 colonne vuote (4,62%). Posting list massima: `Turnout`, 341.216 colonne; 78,99% dei valori in una sola colonna. Massimo valore normalizzato 12.705 byte, zero valori oltre 32.766 byte. Preprocessing circa 14,43 minuti e profiling/figure circa 84,71 minuti, picchi working set circa 1.252 e 915 MiB: misure di singolo run con I/O non controllato, non benchmark. Evidenze, outlier e conseguenze per M3 in `docs/v1/processing.md`.

**Exit gate soddisfatto:** pipeline verificata su fixture/campione e corpus reale completo elaborato; Parquet, esclusioni, statistiche, risorse e G01–G07 revisionati con unità, N, provenienza e versione della normalizzazione. M2 completata. Indicizzazione, MergeList e confronto differenziale restano nelle milestone successive; G08 è opzionale.

## M3 — Search engine (FR-04/05/06/13)

Prerequisito: M2 eseguita sul full secondo `summary.json`/`aggregates.json` e G01–G07 del 6 dicembre. Verificare i manifest e lo stato M1/M2 nella repo corrente; non rigenerare il corpus. L'uso di Elasticsearch è confermato dal gruppo e richiesto dall'utente; non viene attribuita una risposta non documentata al docente.

### M3.1 — Contratti e verifica dati

- [x] Leggere schema e manifest dei Parquet M2; verificare corpus/normalizzazione e conteggi; mantenere `trim-case-sensitive-v1`.
- [x] Esaminare casi anomali mirati (PRD §3.3 D) e documentare esempi, senza cambiare preprocessing o escludere nuovi valori.
- [x] Definire `all_matching_columns(value)` iterabile con sessione/snapshot condiviso, ID stabile, regole di k/pareggi/esclusioni; mantenere Brute Force indipendente.

**Esito M3.1 (6 dicembre 2026):** 8 test mirati superati; manifest, hash e schemi Arrow M2 verificati. Esempi reali e coordinate in `results/statistics/m3-contracts.json`; contratto backend e query in `src/search.py`, lettura immutabile e campioni deterministici in `src/m3_data.py`. Nessun artefatto M2 modificato.

### M3.2 — Mapping e indicizzazione

- [x] Verificare Docker/Elasticsearch e compatibilità mapping; configurare `values` keyword alleggerito, `_id = column_id`, 1 shard/0 repliche iniziali.
- [x] Implementare lettura Parquet a batch, esclusione vuote, bulk con limiti documenti/byte, gestione errori e retry idempotenti, restore refresh e manifest.
- [x] Usare indici isolati per fixture e campioni deterministici; caricare prima fixture, poi 10k e 100k tabelle in base alle risorse. Derivare attesi dal sottoinsieme. (Run personali dell'utente revisionati il 6 dicembre 2026: 42.704 documenti su 10k tabelle e 430.471 su 100k; conteggi e frequenze coincidenti con gli attesi dei rispettivi Parquet selezionati.)

**M3.2 completata (6 dicembre 2026):** fixture → 10k → 100k eseguiti e revisionati su indici isolati; campione reale M1 conservato come smoke aggiuntivo. Nel 10k escluse 2.166 colonne vuote, nel 100k 14.871; zero campi ignorati, errori bulk irrisolti e retry. Refresh ripristinato e indici bloccati in scrittura. Manifest `results/benchmarks/mentor-m3-{10k,100k}-v1-index.json`; caricamenti osservati circa 93,41 e 152,57 secondi, senza interpretarli come benchmark controllati. Nessun artefatto M2 rigenerato o indice cancellato.

### M3.3 — MergeList, baseline e telemetria

- [x] Implementare ricerche esatte filter con PIT unico per query, `search_after`, `_shard_doc`, `_source: false`, recupero ID completo a pagine, gestione errori/chiusura PIT.
- [x] Implementare MergeList con conteggio Python e heap top-k, recupero metadati soltanto per vincitori e output stabile (column_id, table_id, header, source, overlap, coverage).
- [x] Implementare Brute Force indipendente sui Parquet M2; aggiungere test unitari e smoke test end-to-end con vere posting multipagina e confronto di ranking.
- [x] Raccogliere telemetria con campi e definizioni PRD §3.3 F; salvare misure grezze e manifest, senza interpretarle come benchmark definitivi.

**Esito M3.3 (6 dicembre 2026):** PIT unico, cursori completi solo ID, aggiornamento PIT ID, heap e metadati finali implementati; Brute Force con intersezioni indipendenti sui Parquet. 8 query smoke su fixture e 8 sul campione reale, zero discrepanze; pagine reali da 1/2 ID sulla fixture e da 17 sul campione. Frequenze e ID paginati riconciliati. Telemetria grezza conservata localmente in `results/benchmarks/raw/`, con manifest versionabili. Test finali complessivi: 77 superati, nessuno saltato, inclusa integrazione Elasticsearch esplicitamente abilitata.

**Estensione verificata 10k/100k (6 dicembre 2026):** altre 8 query per scope, zero discrepanze; 32 query smoke complessive sui quattro scope eseguiti. Con pagine da 1.000 ID, `Turnout + Majority` legge 10.483 posting e produce 6.337 candidati nel 10k; 104.134 posting e 63.537 candidati nel 100k. Esclusioni, query rare multi-parola, assenti e vuote verificate. W(Q), richieste API e fasi temporali riconciliati nei log; nessun benchmark M5 anticipato.

### M3.4 — Riconciliazione e passaggio a M4

- [x] Prima del full, verificare spazio/RAM, risultati sui campioni e autorizzazione al run costoso; procedere se fattibile, senza sovrascrivere altri indici. (Dopo revisione 10k/100k, comando con `-AuthorizeCostly` eseguito personalmente dall'utente; snapshot e condizioni del run registrati nei manifest, senza sovrascrivere altri indici.)
- [x] Per full: 2.355.380 documenti, zero vuote, zero errori irrisolti/valori ignorati; df esatte Turnout=341.216, Majority=233.152, Swing=111.242, —=60.516. Verificare anche valori rari/assenti e ID paginati; per campioni usare i rispettivi conteggi attesi. (Manifest full revisionati il 6 dicembre: attesi M2, conteggi Elasticsearch e frequenze paginated coincidenti; controllati anche tre valori multi-parola e un assente.)
- [x] Documentare comandi, test realmente eseguiti, configurazione, tempi e scope; aggiornare README e `docs/decisions.md`.

**M3.4 completata (6 dicembre 2026):** full personale dell'utente revisionato: 550.271 tabelle, 2.355.380 documenti, 114.007 colonne vuote escluse, 25.174.440 appartenenze. 2.356 bulk, zero retry/errori irrisolti/campi ignorati; caricamento e riconciliazione 407,32 s. Tutte le 8 query full coincidono con Brute Force: 40 confronti sui cinque scope, zero discrepanze. Hash M2/codice/log, W(Q), timer e contatori HTTP verificati; controlli live in sola lettura confermano UUID, blocco scrittura, refresh ripristinato, conteggi e frequenze. Cluster green, zero contesti di ricerca aperti al controllo. Rieseguiti 76 test offline superati, 1 integrazione deselezionata; il precedente run completo resta di 77 superati. Nessun nuovo caricamento o confronto Brute Force costoso ripetuto nella revisione. Evidenze: `results/benchmarks/mentor-m3-full-v1-{index,smoke}.json` e `docs/v1/search.md`.

**Exit gate soddisfatto: M3 completata.** Motore e baseline funzionanti da fixture a full, overlap/ranking coincidenti negli smoke eseguiti, recupero multipagina e riconciliazione full verificati, nessuna perdita silenziosa rilevata nei controlli, telemetria disponibile. M4 mantiene la validazione sistematica; M5 i benchmark ripetuti e l'efficacia semantica. M4/M5/M6 non avviate: gli smoke non ne attestano i criteri di completamento.

## M4 — Correctness validation (FR-08)

- [x] Creare tabelle sintetiche e ground truth manuale, indipendente dall'implementazione. (`data/synthetic/m4_ground_truth.json`: 6 colonne, di cui una vuota, e 11 query con risultati e lavoro attesi scritti a mano.)
- [x] Testare parsing, header/nulli, duplicati, valori esatti con spazi, pareggi, query vuota, k e auto-match. (Fixture JSONL sintetica attraverso pipeline Parquet e ricerca; casi manuali a page size 1/2/7 e k non valido rifiutato prima di I/O.)
- [x] Estendere gli smoke test M3: posting list oltre 10.000 hit, page size 1 e multipli esatti di pagina, PIT/errori parziali, integrità bulk, pareggi heap/sort, valori lunghi e riconciliazione con un vero indice di test isolato. (10.020 hit reali con pagine 1.002/10.000 e k=1; page size 1 su posting di 2 hit; snapshot stabile durante modifiche; termine UTF-8 da 32.766 byte recuperato integralmente, oltre soglia rifiutato offline; errori PIT/shard/bulk e restore refresh testati.)
- [x] Confrontare MergeList e Brute Force su fixture, dataset casuali con seed e campione reale. (Seed 0/42/2026, 360 configurazioni query/k e altrettante permutazioni con duplicati query, 20 query seed 42 sulle 934 colonne M2 del campione M1; zero discrepanze. Nessuna scansione del corpus completo.)
- [x] Registrare esito `pytest` e correzioni; non ignorare test falliti. (51 nuovi offline e 4 nuove integrazioni mirate superati; suite completa **132 superati, zero falliti/errori/saltati in 41,42 s**. Primo tentativo live: 1 fallimento/3 errori durante startup shard, conservato nel riepilogo; attesa esplicita `green` aggiunta alla fixture di test, senza indebolire asserzioni.)

**Exit gate soddisfatto: M4 completata (6 dicembre 2026).** Zero discrepanze nelle prove manuali/differenziali previste, recupero reale oltre 10.000 hit e snapshot coerente durante mutazione verificati; suite completa con integrazioni superata. Evidenze, comandi, matrice di copertura, tentativo iniziale fallito e limiti in `docs/v1/validation.md` e `results/validation/m4-summary.json`. M2 e indici M3 preservati; codice applicativo e normalizzazione invariati. Nessun benchmark M5, demo, commit o push anticipato.

## M5 — Experimental evaluation (FR-09)

- [x] Completare `docs/v1/experimental_protocol.md` prima di raccogliere le misure definitive. (Versione 1 del 7 dicembre: scelte utente 1A/2A/3A/4A/6A, 30 query × top-10, >=20 candidate dopo esclusione tabella, tre annotatori 134/133/133; 100 coppie doppie e spareggi aggiuntivi al terzo. Arricchimento rinviato a V2.)
- [ ] Definire query, sottoinsiemi, seed, configurazione, ripetizioni, warm-up e cache. (30 query full congelate dopo screening di 180 sorgenti, 144 ammissibili; almeno 25 candidate effettive, una sorgente per tabella. Copie esatte 10k/100k e piano di 42 celle verificati. Budget definitivo ancora da approvare: proposta 1 warm-up + 5 ripetizioni, 252 ricerche ML e 54 BF; il pilot vuoto 10k va integrato con celle positive/frequenti prima di stimare il carico.)
- [ ] Condurre valutazione semantica su query reali con regole di annotazione e giudizi conservati; separare correctness ed effectiveness. (Pacchetti CSV/HTML reali senza rank/score prodotti e verificati: 300 coppie, 200 singole/100 doppie, carichi 134/133/133; giudizi ancora vuoti. Importazione, spareggi al terzo e limiti Precision@10 pronti. Non distribuire agli annotatori i file coordinatore con ranking.)
- [ ] Eseguire E01–E05, adattando le dimensioni alle risorse effettive senza nascondere eventuali timeout. (Inventario E01 in sola lettura: 17,67/160,54/826,06 MiB per 10k/100k/full, tempi storici M3 separati. Copie BF 44.870/445.342 colonne, hash/schema/conteggi verificati. Pilot Q28 sul 10k concluso: zero match per entrambi, ML 180,09 ms, BF con I/O 2.922,95 ms; un solo run senza warm-up, nessuno speedup generale dedotto. Campagna estesa non avviata.)
- [ ] Produrre grafici latenza vs corpus, latenza vs cardinalità, latenza vs W(Q), confronto con Brute Force e tempi/spazio di indicizzazione.
- [ ] Interpretare risultati, casi di fallimento, bias e limiti; confrontare normalizzazioni se resta tempo.

**Preparazione e run utente revisionati (7 dicembre):** i test della preparazione restano 17 nuovi M5 e regressione offline **144 superati, 5 integrazioni deselezionate in 20,04 s**; nessun nuovo run di test dichiarato. L'utente ha eseguito lo script: verificati hash, assegnazioni, tutti i 300 overlap, ordinamento, esclusione delle tabelle sorgenti, copie BF e pilot. Le 30 ricerche full di selezione hanno totalizzato 61,57 s interni; non benchmark ripetuti o durata totale dello script. Non rilanciare la preparazione conclusa. Pacchetti e risultati in `docs/v1/m5_results.md`, evidenza `results/benchmarks/m5/preparation-review-2026-12-07.json`. M5 rimane aperta per annotazioni e campagna estesa; nessuna Precision umana o figura finale ancora disponibile.

**Exit gate:** ogni risultato presentato deriva da un run riproducibile, con metriche e obiettivo espliciti. Nessun grafico simulato spacciato per reale.

## M6 — Demo e slide (FR-10/11)

- [x] Realizzare Streamlit: input valori, risultati e overlap, sorgente e tempi misurati. (App locale implementata il 7 dicembre secondo scelte A dell'utente: input manuale, full predefinito/scope avanzati, **tutti i risultati positivi**, pagine e dettagli progressivi, export CSV/JSON, fixture offline esplicita, localhost. Nessun selettore k nell'app: top-10 resta il contratto di valutazione M5. Documentazione in `docs/guides/demo.md`; 168 test complessivi superati, incluse sei integrazioni, HTTP 200/health ok su 127.0.0.1:8501.)
- [ ] Preparare 2–3 query reali significative, più una fixture per fallback chiaramente etichettato.
- [ ] Anteprima/esecuzione join e arricchimento: **rinviati a V2 per decisione dell'utente**, fuori dal completamento dell'app V1.
- [ ] Preparare slide: problema, dataset, architettura, MergeList, correttezza, efficacia, efficienza, limiti, demo.
- [ ] Provare esposizione di circa 20 minuti, inclusa demo se previsto dal gruppo; verificare tempi.

**Exit gate:** demo eseguibile localmente e presentazione coerente con i risultati reali.

**Stato parziale M6:** app di ricerca pronta, server locale avviato e verificato; guida `docs/guides/demo.md`, configurazione `config/demo.yaml`, evidenza `results/validation/m6-summary.json`. M6 resta aperta per query reali dimostrative, slide e prova dell'esposizione. Annotazione M5 non integrata nell'app, come richiesto. M2/indici/pacchetti M5 conservati; nessun commit/push.

## M7 — Verifica V1 e preparazione della discussione V2

Revisione richiesta dall'utente l'8 dicembre: il punto 8 prepara il contesto e l'ambiente browser, senza implementare la V2. Non sostituisce la valutazione M5 o i materiali M6 ancora aperti.

1. [x] Registrare baseline V1 e stato reale: branch `m1-dataset-discovery`, commit pubblicato `d8e5bce6985244af375916150060ec523954fc26`; limiti e attività aperte in `docs/archive/HANDOFF.md`.
2. [ ] Verificare avvio da checkout pulito. Test offline eseguiti nel clone separato con interprete Windows esistente; installazione nuova Linux ancora da verificare nel browser. Dettagli nel riepilogo M7.
3. [x] Verificare flussi principali disponibili senza corpus: test UI AppTest, fixture, ricerca, dettagli, pagine ed export inclusi nella suite offline del clone. Le sei integrazioni Elasticsearch restano esiti M6 storici, non rieseguiti in M7.
4. [x] Riconciliare stato corrente in README/PRD e aggiungere percorsi di lettura. Conservare manifest e registrazioni storiche; non dichiarare completate annotazioni o campagna estesa.
5. [x] Documentare artefatti, provenienza e disponibilità Git/locale in `docs/artifacts.md`; dati raw/processati, `.env`, ambienti e log voluminosi esclusi dai file tracciati verificati.
6. [x] Preparare `docs/archive/HANDOFF.md`: funzionamento, contratti, file, limiti e regole per nuovi interventi.
7. [x] Preparare `docs/archive/V2_BACKLOG.md`: alternative, conseguenze e verifiche da concordare; nessuna proposta implementata.
8. [ ] Attivare ambiente Codex browser. Script offline, dipendenze, guida account e prompt pronti in `scripts/setup_codex.sh`, `requirements-codex.txt`, `docs/guides/codex_browser.md`, `docs/archive/CODEX_V2.md` (ora archiviato). Restano push dei nuovi file, collegamento repository, installazione Linux, pubblicazione dell'ambiente e prima apertura nella nuova chat; non eseguibili tramite gli strumenti account disponibili in questa sessione.

**Exit gate M7:** documentazione utilizzabile dal checkout pubblicato e ambiente browser effettivamente verificato. La preparazione locale non attesta l'attivazione nell'account.

**Verifica locale dell'8 dicembre:** clone separato della baseline, senza dati ignorati; suite offline **162 superati, 6 integrazioni deselezionate, zero fallimenti in 32,30 s**. Riutilizzato l'interprete Windows 3.12.10 già installato: non è una nuova installazione né un test Linux. `pip check` riuscito; sintassi Bash dello script verificata con Git Bash, senza eseguirne l'installazione. Evidenza `results/validation/m7-summary.json`. Nessun dato rigenerato, servizio avviato o push eseguito.

### Obblighi di consegna conservati

- [ ] Completare valutazione M5 e materiali M6 oppure dichiarare esplicitamente le parti non completate.
- [ ] Revisione finale PRD, fonti, figure, misure grezze e decisioni; verificare contenuto pubblicabile.
- [ ] Taggare il commit finale e preparare materiali, solo su autorizzazione del gruppo.
- [ ] Inviare entro il **13 dicembre 2026 ore 18:00** tramite https://forms.office.com/e/EbqbR7dvK4, verificando i requisiti del modulo.

## Collaborazione e gestione rischi

Workstream parallelizzabili: A — dataset e analisi; B — indice e motore; C — test e valutazione; demo e presentazione condivise. Sono ruoli suggeriti, non persone assegnate. Ogni task ha un responsabile umano e una branch dedicata; integrare tramite pull request e review.

| Rischio | Azione |
|---|---|
| Corpus troppo grande | Streaming, batch, sottoinsiemi deterministici, misurare e dichiarare il coverage effettivo |
| Posting list molto lunghe | Recupero completo e misure; non introdurre cutoff silenziosi |
| Dati ambigui o malformati | Log, fixture, regole esplicite, statistiche prima/dopo |
| Tempo insufficiente | Priorità P0; rinviare BiColumns, anteprima join e ottimizzazioni opzionali |

Aggiornare i checkbox solo dopo verifica, con commit/PR o riferimento al risultato. Registrare cambiamenti significativi in `docs/decisions.md`.
