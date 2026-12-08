# Prompt operativo per Codex — avvio V2

**Integrazione dell'8 dicembre 2026:** questo documento conserva l'incarico di avvio, adattato al piano approvato. Le richieste dell'utente prevalgono sulle istruzioni del pacchetto: documenti in `docs/v2/`, riordino prima delle milestone, lavoro su `main` e due commit con push ordinario alla chiusura V2.0. Nessuna autorizzazione a pilot, full o implementazione V2.1. Per incarichi successivi verificare lo stato della roadmap, senza ripetere V2.0 o assumere un'autorizzazione dalla sola lettura di questo prompt.

Il gruppo ha approvato la V2 del progetto Joinable Table Search. La specifica è in `docs/v2/PRD_V2.md`, il piano in `docs/v2/ROADMAP_V2.md`, i vincoli in `AGENTS.md` e `docs/v2/AGENTS_V2.md`. Leggili integralmente; leggi anche `docs/archive/HANDOFF.md`, `docs/artifacts.md`, `docs/v1/processing.md`, `docs/v1/search.md`, `docs/guides/demo.md`, `docs/v1/experimental_protocol.md` e `docs/v1/m5_results.md` per non perdere il contesto V1. Le proposte del vecchio `docs/archive/V2_BACKLOG.md` non prevalgono sulle decisioni approvate.

## Obiettivo

Costruire un Table Explorer web locale: ricerca catalogo per titolo/header, raggruppamento per pagina, visualizzazione delle tabelle, query da celle/colonne multiple/tabella, top-k tabelle distinte con highlight, tempo di ricerca, left join e CSV. Due ranking: Standard overlap con spareggio IDF; Informative IDF con spareggio overlap; ultimo pareggio ID. V1 originale conservata come baseline, ricerca semantica dei metadati rimandata a V3. Valutazione finale dopo sistema funzionante con HTML autonomo offline per valutatori, doppio giudizio. Sperimentare page size e parallelizzazione, senza presupporre miglioramenti.

## Primo incarico: V2.0 e preparazione V2.1, non tutta la V2

1. Controlla branch, HEAD, git status e differenze rispetto alla V1 pubblicata. Leggi i manifest e lo stato locale, verifica che il dataset/indici esistano senza ripetere una scansione full. Se alcuni artefatti mancano, dichiaralo.
2. Organizza e integra i documenti in `docs/v1/`, `docs/v2/`, `docs/guides/` e `docs/archive/`; conserva README e AGENTS comuni nella root, con rimandi PRD/ROADMAP. Integra il richiamo V2 senza sovrascrivere AGENTS locale. Il controllo della patch è riuscito, ma i riferimenti vanno adattati alla struttura approvata. Aggiorna README, `docs/decisions.md` e il backlog archiviato; non alterare M5, M6 o ROADMAP V1 per simulare completamento. Consolida prima i contenuti unici, poi elimina il prompt superato e le duplicazioni.
3. Resta su `main`, come scelto dall'utente. Registra baseline e ambiente; esegui i test offline senza generare indici o dataset. Crea due commit (riordino/integrazione e rapporto V2.0/piano V2.1), poi esegui il push ordinario autorizzato e verifica il commit remoto. Nessun force-push o tag.
4. Presenta un piano circoscritto V2.1: schema Arrow effettivo di `full_tables.parquet`, strategia streaming e sparsa, metadati da conservare per V3, test di riconciliazione con `columns.parquet`, catalogo DuckDB e pilot 10k. Proponi file, CLI e budget RAM/disco. Segnala le convenzioni tecniche da confermare in PRD §4.1–4.2, §6; non assumere scelte ulteriori.
5. Fermati alla fine di V2.0 con il piano V2.1. Non avviare il pilot 10k o il full senza autorizzazione separata. Non rifare M2, non reindicizzare, non lanciare benchmark estesi, non modificare raw. Non implementare V2.2–V2.6 nel primo incarico.

## Istruzioni per i successivi incarichi

Procedere per gate di ROADMAP_V2. Quando è autorizzata V2.1, implementare/testare schema e reader con fixture, poi pilot e full solo su consenso. Verificare correttezza a ogni passo. Le ottimizzazioni devono dare identici risultati e gestire snapshot e contatori in concorrenza. La UI non deve ordinare tutti i candidati se richiede solo k tabelle. L'aggregazione deve però esaminare tutte le candidate necessarie prima del taglio. Nessun ranking basato su header/metadati fino a V3.

Per la valutazione preservare i pacchetti V1; pool V2 comune e anonimizzato con nuovi giudizi, nessuna contaminazione di rank/score, nessun voto inventato. Non anticipare la campagna M5/V2.5. Preparare la presentazione con dati realmente misurati.

## Output di ogni incarico

File modificati, decisioni e loro motivazione, test eseguiti/esiti e limiti, eventuali blocker, checklist aggiornata con evidenze, prossimo gate e comandi locali da autorizzare. Non dichiarare un test/benchmark non eseguito, non committare o pubblicare senza consenso.
