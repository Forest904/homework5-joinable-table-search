# ROADMAP V2 — dal motore di ricerca al Table Explorer

> Aggiornamento operativo: mantenuti solo columns/full_tables/catalog/values full. Intermedi e builder dipendenti da essi sono ritirati; le sezioni originali conservano la storia delle milestone. Seguire [STATE](STATE.md) e [avvio corrente](../guides/quickstart.md), non i vecchi comandi di costruzione.

**Milestone in pausa su richiesta del 9 dicembre:** incarico corrente limitato a riordino della repository, presentazione dei grafici e guida per la riunione. Non avviare pilot prestazioni, pulizia dati o nuove fasi senza ripresa esplicita. [Guida per il gruppo](../TEAM_BRIEF.md).

8 dicembre 2026 · Consegna 13 dicembre 2026 ore 18:00.
Requisiti: `docs/v2/PRD_V2.md`. Regole: `AGENTS.md`. Stato operativo corrente: [STATE](STATE.md); consultare solo la milestone interessata. La roadmap V1 resta storica; M5 e presentazione non vanno marcate chiuse per il solo fatto che inizia la V2. Le nuove attività restano da eseguire salvo i gate esplicitamente completati con evidenze. Le date sono una proposta di pianificazione, non una stima di durata garantita.

| Fase | Finestra proposta | Dipendenza | Esito |
|---|---|---|---|
| V2.0 | 8 dic | V1 pubblicata | Baseline congelata, piano verificato |
| V2.1 | 8–9 dic | V2.0 | Full tables + catalogo |
| V2.2 | 9–10 dic | V2.1 (fixture/pilot) | Query grafica e ranking tabelle |
| V2.3 | 10 dic | V2.2 | Risultati e join funzionanti |
| V2.4 | 10–11 dic | V2.2 | Ottimizzazioni posting, pilot e regressioni |
| V2.3.1 (rinviata) | dopo V2.4 | Navigazione e diagnosi prestazioni | Analisi e piano di pulizia dati |
| V2.5 | 11–12 dic | V2.1–4 | Valutazione finale e annotatori |
| V2.6 | 12–13 dic | V2.5 | Demo, presentazione, rilascio |

V2.1 e V2.2 possono sovrapporsi usando fixture con schema condiviso; V2.3 e V2.4 possono procedere in parallelo su moduli separati. Non rinviare la preparazione grafica delle slide: si possono predisporre struttura e figure M2 in parallelo, inserendo le misure finali soltanto dopo V2.5. Nessun benchmark esteso o raccolta nuovi giudizi prima della stabilizzazione del sistema.

## V2.0 — Baseline e documentazione
- [x] Verificare branch/HEAD, git status, file handoff, stato effettivo M5/M6 e artefatti locali. Baseline `b0b7efbd7a7e4529e517053c8084be00d6768045`, `main` locale/remoto coincidenti al controllo iniziale; nessun nuovo branch o tag.
- [x] Prima della milestone, riordinare e integrare i documenti in `docs/v1/`, `docs/v2/`, `docs/guides/`, `docs/archive/`, con indice e rimandi nella root. Audit di preservazione sui 14 documenti spostati riuscito; backlog storico mappato alle scelte approvate, prompt superato consolidato. Primo commit `afed78abe26ccb79ea1ae555ba2558c1ab81f481`.
- [x] Verificare schema/manifest/hash M2 e test offline; dichiarare il servizio non accessibile. M2 coerente, 162 test superati e sei integrazioni deselezionate; Elasticsearch localhost rifiuta la connessione, indice non riconfermato live. Nessuna nuova elaborazione full.
- [x] Presentare e documentare il [piano V2.1](PLAN_V2_1.md): schema, metadati estesi, streaming, riconciliazione, catalogo, budget e test. Nessun builder/pilot/full implementato o avviato.
- [x] Separare riordino/integrazione e rapporto/piano in due commit su `main`; registrare il push ordinario autorizzato come chiusura dell'incarico. Verifica HEAD/remoto a pubblicazione conclusa nel resoconto di consegna, senza force-push o tag.

Gate: stato V1 tracciabile, regressioni identificabili, piano di file/contratti concordante con PRD.

**V2.0 completata, 8 dicembre 2026:** [rapporto e limiti](BASELINE_V1.md), [evidenza compatta](../../results/validation/v2-0-summary.json). Differenze hash dei sorgenti M2 spiegate dai CRLF del checkout: blob Git LF coincidenti con gli hash storici. M5 e presentazione M6 restano aperte. La mancata verifica live ES è esplicita e dovrà essere risolta prima di usare l'indice, senza ricostruirlo. Nessuna fase successiva avviata.

## V2.1 — Persistenza completa e catalogo (D01, U01)

**In corso, fixture, pilot 10k e audit full conclusi:** [PLAN_V2_1.md](PLAN_V2_1.md) precisa lo schema; [guida ed esiti](../guides/explorer.md), [evidenza sintetica](../../results/validation/v2-1-fixture-summary.json). Builder/audit, catalogo e anteprima sono implementati e verificati offline. Pilot 10k eseguito dall’utente: 10.000 tabelle, 44.870 colonne, zero discrepanze; [rapporto](PILOT_V2_1.md). Full eseguito dall’utente con zero discrepanze: [rapporto](FULL_V2_1.md). Full disponibile nel percorso predefinito e AppTest sul corpus riuscito (550.271 tabelle, zero errori/eccezioni). Confronto esplorativo lookup completato; l’utente conferma la prova visuale il 9 dicembre dopo la correzione della ricerca catalogo vuota. La misura numerica del rendering browser resta aperta, senza bloccare l’avvio V2.2 richiesto dall’utente.

Regressione finale: **196 test superati, sei integrazioni deselezionate, zero fallimenti/errori/saltati in 43,35 s**. Fixture locale: tre tabelle, cinque colonne, 13 celle, zero discrepanze. Nessuna modifica al core V1, ai suoi test o agli artefatti M2 reali; nessun avvio server o reindex.

- [x] Schema annidato sparso, metadati tipizzati, test manuali su duplicati, nulli, coordinate, header tardivi/multipli e fixture larga 22 × 28.999 con sole cinque celle presenti.
- [x] Builder streaming e audit raw/M2 indipendente dai conteggi di estrazione, manifest e riuso senza nuova decodifica; verificati su fixture. Pilot e full reali costruiti e riconciliati.
- [x] Pilot 10k deterministico: celle, coordinate e insiemi V1 riconciliati; dimensioni e risorse registrate, senza rigenerare M2.
- [x] Confronto esplorativo lookup pilot e preparazione viewport su tre tabelle: [risultati](LOOKUP_V2_1.md), senza conclusioni generali sui tempi.
- [x] Prova visuale sul full confermata dall’utente il 9 dicembre dopo la correzione catalogo.
- [ ] Misura numerica del rendering browser: non dedotta da AppTest o dal timer Python.
- [x] Catalogo DuckDB su fixture: ricerca letterale case-insensitive titolo/source/header, gruppi, paginazione, lookup per ID e locator verificati; assenza contesto/header coperta. Anteprima Streamlit separata con viewport limitato e AppTest offline.
- [x] Full autorizzato: 550.271 tabelle e 2.469.387 colonne riconciliate con M2 e raw; zero discrepanze e hash output verificati. Manifest e limiti nel [rapporto](FULL_V2_1.md).
- [x] Full validato disponibile nel percorso predefinito `full`; il tentativo interrotto è conservato in `full-interrupted`.

Gate: ricostruzione verificabile e catalogo funzionante; full pronto o stato esplicitamente limitato al pilot, non dichiarare full se assente.

## V2.2 — Query builder e motore V2 (U02, S01, S02)

**Avviata su richiesta il 9 dicembre. Implementata, gate finale aperto:** [guida](../guides/query_builder.md). Test mirati motore, servizio e UI riusciti; regressione completa predisposta per l’utente. Il successivo smoke full dell’utente è riuscito ed è stato revisionato; nessun indice ricostruito.
- [x] Selezione grafica per coordinate: colonna, celle, più colonne, tabella intera; conservare selezioni durante paginazione; query non vuota e normalizzazione V1.
- [x] Lookup df per scope; conteggio O/I esplicito, due ranking V2, baseline V1 invariata.
- [x] Aggregare per tabella con coverage media e score informativo normalizzato come PRD §4.2; esclusione intera sorgente; top-k di tabelle dopo aggregazione completa.
- [x] BF indipendente per score/ranking e aggregazione; test manuali e differenziali, incluso pareggio alla soglia k, più colonne nella medesima tabella, df zero/N, esclusioni e query multilinea.
- [x] UI collegata al servizio reale soltanto sul full, come richiesto dall’utente; scope ridotti solo consultabili, fixture per i test offline. Contratti top 5/10/20/custom/tutti verificati offline.
- [x] Regressione offline completa: 240 test superati, zero errori/fallimenti/saltati; report locale V2.3.
- [x] Verifica reale in lettura sul full: due modalità, 10 tabelle ciascuna e zero discrepanze; [evidenza](../../results/validation/v2-2-live-summary.json). UUID, write block e conteggio riconfermati alla review; nessuna ricerca ripetuta.
- [ ] Prova manuale della selezione grafica e dei due ranking nel browser.

Gate: stessi risultati BF e MergeList V2 per casi previsti; UI genera i valori corretti e nessun auto-match della sorgente.

## V2.3 — Risultati e join (U03, J01)

**In corso, implementazione locale:** risultati selezionabili con anteprima e indicatore testuale ✓, corrispondenze per colonna query, nuova query dalla candidata e left join con anteprima/export limitati. Test mirati su fixture riusciti; regressione offline dell’utente: 240 superati, zero errori/fallimenti/saltati in 273,04 s. Smoke live full revisionato con zero discrepanze; la prova browser reale resta aperta. [Guida](../guides/results_join.md).
- [ ] Viewer paginato/sparso, evidenziare colonne e celle condivise, mostrare tutte le corrispondenze per tabella, tempo di ricerca distinto da render.
- [ ] Risultati essenziali con pannello avanzato; nuova query da risultato, metadati coerenti con manifest; no esecuzione HTML raw.
- [ ] Selezione coppia di chiavi e attributi; anteprima left join, conteggio espansione, gestione nulli e duplicati, export CSV.
- [ ] Test UI offline e integrazione reale limitata; prove manuali in browser con tabelle reali e caso sparso. Preparare 2–3 query demo reali, una fixture esplicita di riserva.

Gate: workflow completo dal catalogo al CSV, con anomalie e avvisi corretti. Nessun join implicito multicolonna.

## V2.4 — Prestazioni (P01)

**Priorità aggiornata su richiesta dell'utente:** precede l'analisi di pulizia. Scelta B eseguita autonomamente; [rapporto](PERFORMANCE_REPORT.md), [evidenza](../../results/validation/v2-4-summary.json). L'utente conferma che l'apertura delle candidate funziona; questo non chiude gli altri gate V2.3. La fase conservativa è conclusa, il pilot posting C resta aperto.
- [x] Diagnosi trasversale riproducibile: 55 confronti equivalenti, tempi per fase, RAM e cache dichiarate; rendering browser non misurato. Due run principali 480,95 s complessivi, entro il budget B.
- [x] Ottimizzazioni conservative: catalogo temporaneo compatto e filtro unico, riuso footer, frequenze limitate con guardie, connessione IPv4, fan-out delle posting condivise senza cache posting. 252 test offline passati, 6 integrazioni escluse; audit esatto delle 550.271 righe catalogo. Avvio AppTest e picco RAM peggiorati esplicitamente riportati.
- [ ] Pilot page size 1k/2,5k/5k/10k, stessa query/scope e parità dei risultati.
- [ ] Implementare concorrenza limitata di richieste per valori indipendenti, verificare `_msearch` come alternativa; snapshot e metriche race-free, fail closed. Conservare modalità sequenziale.
- [ ] Test oltre 10k, cursori, errori parziali, ordine/accumulo deterministico, chiusura PIT e memoria; pilot tecnico ripetibile, senza campagna M5.
- [ ] Selezionare configurazione provvisoria secondo evidenze; registrare i parametri e gli esiti anche negativi. Campagna completa rimandata a V2.5.

Gate: nessuna regressione funzionale; motivazione misurata della configurazione, nessun miglioramento dichiarato senza dati.

## V2.3.1 — Analisi e piano di pulizia dati (rinviata dopo V2.4)

**Rinvio richiesto il 9 dicembre:** prima diagnosi e prestazioni, poi questa fase; il codice identificativo viene conservato per non rompere i riferimenti. Esaminare anomalie osservabili (ad esempio stringhe dimensionali incorporate in testi e intestazioni), raccogliere esempi reali e quantificare l’impatto. Presentare regole candidate, casi ambigui e test differenziali prima di qualsiasi modifica semantica. La baseline V1, raw, Parquet e indici esistenti restano conservati; eventuali dati puliti e indici derivati richiedono un piano e autorizzazioni specifiche. Nessuna regola o risultato di pulizia è qui presunto.

## V2.5 — Valutazione finale (E01)
- [ ] Congelare protocollo aggiuntivo V2: query comuni V1/V2, pool top-10 per colonne, separate unità tabella/multicolonna, criteri semantica/novità, budget giudizi, accordo e spareggi. Preservare pacchetti e giudizi M5 storici.
- [ ] Generare HTML autonomo per valutatore con tabelle evidenziate, due label, note, salvataggio/ripresa ed export; test offline e import rigoroso. Distribuzione manuale dopo approvazione.
- [ ] Raccogliere giudizi umani e spareggi; completare M5 originale e confronto V2 su pool appropriato. Nessun giudizio inventato, nessuna precision definitiva con risposte mancanti.
- [ ] Review pilot M5 e celle positive/frequenti; autorizzare ed eseguire campagna E01–E05 + confronti page size/concorrenza e lookup/render. BF con stessi scope, cache/warmup e ripetizioni dichiarate; log errori.
- [ ] Aggregare metriche e figure, spiegare limiti, incertezza, tie-break, costi e qualità del join separatamente. Aggiornare stato M5 con evidenze effettive.

Gate: risultati reali, protocolli riproducibili e limiti dichiarati. Se annotatori/risorse non disponibili, mantenere attività aperte e concordare riduzione del piano, mai inventare misure.

## V2.6 — Presentazione e rilascio (R01)
- [ ] Guida avvio locale (Docker/ES, full_tables compatibile, Streamlit); prova in browser senza dipendenza Internet e senza reindicizzazione. Test su checkout pulito compatibile e fixture offline.
- [ ] Slide circa 20 minuti: problema applicativo, dataset, statistiche, architettura, MergeList originale, validazione, efficacia/efficienza, demo e limiti. Distinguere contributi V2 dall'algoritmo richiesto.
- [ ] Prova cronometrata con demo e backup registrato/fixture etichettata; niente risultati simulati spacciati per reali.
- [ ] Verificare suite finale, artifact manifest, istruzioni riproduzione, stato V1/V2 e file esclusi da Git; commit/tag/push solo con consenso. Chiudere checklist con evidenze.

## Rischi e mitigazioni

| Rischio | Mitigazione |
|---|---|
| Tempo fino al 13 dicembre | Sviluppo parallelo su interfacce stabili; privilegiare flusso funzionante, valutazione essenziale e presentazione; riduzione scope esplicita dal gruppo |
| Full tables costoso o lookup lento | Pilot, schema sparso, row group e letture selettive, non rigenerare M2 |
| Query frequenti e parallelismo instabile | Concorrenza limitata, configurazione sequenziale sicura, telemetria e test di errore |
| Top-k per tabelle errato | Aggregazione esatta prima del taglio, BF indipendente |
| Giudizi insufficienti | Pacchetti offline, pool congelato e workload dichiarato, nessuna conclusione non supportata |
| Join esplosivo o UI enorme | Conteggio righe prima dell'esecuzione, preview limitata e avvisi, paginazione sparsa |

## Fuori scope

Ranking metadati/embedding (V3), categorie tematiche, chiavi composte, backend alternativo, cache posting, hosting pubblico, upload CSV esterno non approvato. Non aggiungerli di iniziativa.
