# AGENTS_V2.md — Regole operative per la V2

Estensione di `AGENTS.md`, attiva per i task V2 esplicitamente autorizzati. `docs/v2/PRD_V2.md` e `docs/v2/ROADMAP_V2.md` sono la specifica e il piano correnti per V2; `docs/v1/PRD.md`, `docs/v1/ROADMAP.md`, protocollo M5 e documenti V1 restano riferimenti storici. Le nuove regole di ranking, UI, uso di DuckDB per catalogo, parallelismo e join prevalgono sulle restrizioni di scope V1 soltanto per V2. Non modificare la baseline per adeguarla alla nuova UI.

## Prima di lavorare

**Convenzioni confermate e incarico successivo a V2.0:** documenti canonici in `docs/v2/` e V1 in `docs/v1/`; regole comuni in `AGENTS.md` nella root. Lavorare su `main`, senza branch/tag aggiuntivi. L'utente autorizza commit e push ordinari al termine della milestone assegnata; nessun consenso aggiuntivo per questa pubblicazione, nessun force-push. V2.0 è conclusa; ora sono autorizzati implementazione V2.1 e gate fixture (builder/audit, catalogo, anteprima). Pilot 10k/full e fasi successive restano subordinati a incarichi/autorizzazioni distinti. Conservare anche metadati tipizzati delle celle e `Rows`, come approvato dall'utente. Il prompt CODEX_V2 descrive l'avvio storico V2.0: non ripeterlo automaticamente.

- Leggere AGENTS.md, questo file, PRD_V2, ROADMAP_V2, HANDOFF, artifacts e i documenti del modulo interessato. Verificare branch, HEAD, git status, file e schemi effettivi. Il backlog V2 storico contiene anche proposte non approvate: non trattarlo come ordine di implementazione.
- Registrare baseline V1 e stato reale; usare `main` secondo la scelta dell'utente. Non sovrascrivere cambiamenti altrui; commit/push ordinari sono autorizzati per questo incarico, merge, reset distruttivi e pubblicazione dei dati restano esclusi. Non presumere accesso al PC locale da cloud.
- Implementare una sottofase alla volta. Prima di ogni fase dichiarare file, dipendenze, test, rischi; mantenere codice semplice e spiegabile, logica in src e UI in demo. Non introdurre nuove dipendenze sostanziali senza giustificazione e approvazione.

## Dati e integrità

- Conservare JSONL immutabile, Parquet V1, indici, manifest, statistiche, query, giudizi e risultati originali. Non rigenerare M2 o reindicizzare per costruire la V2. Non scaricare nuovamente il dataset. Nuovi artefatti versionati e manifest separati; file voluminosi/privati fuori Git.
- `full_tables.parquet`: nuova rappresentazione sparsa annidata a una riga per tabella; coordinate, duplicati, flag header, testo, categorie dei nulli, titolo/referenceContext, source, ID, dimensioni e metadati V3. Riusare il reader e la validazione M2. Verificare schema effettivo, non inventare metadati. Conservare il raw per campi non materializzati. Pilot 10k prima del full; full e operazioni costose solo su autorizzazione separata. Non materializzare griglie enormi né leggere il corpus intero in RAM.
- Nulli, testi assenti/vuoti e coordinate mancanti: esclusi da query/join matching, posizioni conservate. Header per cella esclusi. Coordinate invalide: quarantena secondo V1; niente riparazioni semantiche, filtri frequenti o deduplicazione delle celle complete. Le colonne vuote restano nei dati/diagnostica ma non nell'indice.
- Riconciliare ID, coordinate, flag e distinti con raw e Parquet V1. `columns.parquet` resta per ricerca, BF e statistiche; `tables.parquet` per diagnostica/catalogo; `values.parquet` per df dello scope. Rifiutare incompatibilità manifest/indice, non degradare silenziosamente a fixture.

## Ricerca, ranking e performance

- Baseline V1 intatta: overlap + ID, conteggio esplicito, BF indipendente. V2 Standard = overlap, poi IDF; Informative = IDF, poi overlap; ultimo pareggio ID crescente. Nessun embedding, similarità header, ranking metadati, BM25 o modifica matching nella V2. I metadati servono a catalogo, visualizzazione e futura V3.
- Usare w(v)=ln(N/df(v)), N e df coerenti con lo scope; casi assenti e denominatore nullo secondo PRD §4. Non modificare df dopo esclusione sorgente. Contare O e I in modo riproducibile anche in parallelo. BF non dipende da ES o contatori MergeList.
- Query multicolonna: insiemi distinti separati; migliore colonna per Q_i e tabella, media coverage con zeri per i mancanti, score informativo normalizzato come PRD §4.2. Non dedurre chiave composta; niente merge indiscriminato di valori. Non tagliare candidati per query prima di aggregare. Top-k tabelle esatto; mantenere ranking colonne separato per valutazione. Non nascondere eventuali più match nella stessa tabella.
- Escludere intera tabella sorgente tramite ID prima della selezione dei risultati. Nessun auto-match dedotto dalla sola lista di valori manuale. Paginazione UI e k non sono page size ES né limiti delle posting.
- Recupero completo e coerente di ID, PIT/search_after, niente scoring ES, niente risultati parziali. Sperimentare page size e parallelizzazione limitata per valori diversi; `_msearch` è un'opzione. L'attuale sessione muta PIT e Metrics: non condividerla ingenuamente tra thread. Gestire snapshot/immutabilità, cursori, cleanup, errori, ordine deterministico e memoria. Conservare fallback sequenziale. Non attuare altri backend, cache persistente posting o reindicizzazione come scorciatoia.
- Telemetria wall-clock distinta dalla somma delle richieste concorrenti. Numero richieste HTTP e sottoricerche, posting, candidati, fasi, memoria, errori. Confronti stessi input e risultati. Pilot tecnico per scegliere configurazione; campagna scientifica finale soltanto in V2.5. Nessun speedup inventato.

## UI, join e valutazione

- Web locale Streamlit, localhost. Catalogo titolo/header e gruppi per pagina. Selezione per coordinate/ID stabili: celle, colonne, intera tabella; non solo pagina visibile. Mostrare 5/10/20/custom/tutti con 10 default, tabelle e colonne/celle evidenziate, tempi; dettagli e metadati differiti. Avvisi e rendering sparso; testo escapato, nessun HTML raw eseguito. Nessun avvio Docker/reindex automatico.
- Join esplicito su una coppia di colonne, scelta attributi, left join completo e CSV; chiavi nulle non si uniscono, duplicati preservati, avviso e conteggio espansione. Nessuna modifica delle sorgenti o join composto automatico.
- Valutazione ultima fase; test automatici sempre. Preservare M5 e relative assegnazioni/giudizi. Pool comune per ranking colonne V1/V2, metriche per tabelle separate, compatibilità e novità distinte. Pacchetti HTML autonomi offline, per annotatore, con tabelle e senza rank/score; salvataggio, ripresa ed export/import validati. Nessun invio automatico o voto generato dall'agente. Non attribuire a un giudizio V1 una valutazione della novità.
- Aggiornare README, docs/decisions.md, guide e ROADMAP_V2 solo con evidenze reali; riportare test superati/falliti/saltati, versioni, fingerprint, limiti, assunzioni e attività aperte. Non dichiarare chiuse M5 o presentazione V1 solo perché inizia V2.

## Gate a ogni task

Pytest mirato e regressione offline quando possibile, integrazioni su fixture isolate o letture non distruttive, manuali per UI. Nessun indebolimento delle ground truth V1. Per operazioni full/costose o modifiche semantiche non coperte dal PRD, fermarsi prima dell'esecuzione e chiedere approvazione; presentare comandi ripetibili all'utente. Se manca un artefatto, indicarlo e usare fixture senza inventare esiti. Riportare file, decisioni, comandi realmente eseguiti, risultati e prossimo gate; non avviare automaticamente la fase successiva.
