# Stato operativo — 9 dicembre 2026

## Incarico corrente

**Milestone in pausa su richiesta dell'utente.** Riordino e preparazione della riunione conclusi: non riprendere automaticamente prestazioni C, pulizia dati, valutazione o nuove fasi. Per i colleghi partire dalla [guida breve](../TEAM_BRIEF.md), disponibile anche come [HTML stampabile](../TEAM_BRIEF.html); [galleria spiegata](../../results/figures/overview/index.html).

Baseline precedente al riordino: `7f9e230`. Commit e push del riordino su `main` autorizzati esplicitamente dall'utente; la pubblicazione non riprende le milestone. Preservare il working tree e usare la [mappa di migrazione](../guides/module-migration.json) per orientarsi; nessun obbligo di leggere tutti i documenti storici.

## Stato verificato

- Codice in `src/data`, `index`, `search`, `tables`, `query`, `join`, `ui`. Analisi in `analysis/notebooks`, `statistics`, `diagnostics`; comandi in `scripts/`. Import, CLI, mock, notebook e guide attive aggiornati; due check ridondanti sostituiti da `scripts/check.ps1`.
- Raw, M1/M2, full Parquet, indici, query e giudizi non modificati. La sola fixture iniziale è spostata in `data/processed/archive/v2-fixture-initial/`; `full-interrupted` risultava già assente. [Mappa dati](../../data/README.md).
- Sette nuovi grafici PNG/SVG e galleria da aggregati M2 verificati, senza ricampionare dati. I 28 originali sample/full coincidono ancora con gli hash scientifici. [Riordino e limiti](../guides/repository_layout.md).
- **255 test offline superati, 6 integrazioni deselezionate, zero errori/fallimenti/saltati, 55,63 s; pip check riuscito.** Sintassi PowerShell/notebook e CLI help verificati; 20 moduli algoritmici invariati escludendo gli import. I cinque sorgenti storici M2 sono verificati in Git, senza fingere identità con il codice riorganizzato. [Evidenza](../../results/validation/reorganization-summary.json).
- AppTest sull'Explorer full riuscito: 10 risultati iniziali, zero errori. Riavviato soltanto l'Explorer già in esecuzione su localhost:8502 per caricare i nuovi package; health HTTP 200. Nessun avvio Docker/Elasticsearch o nuova ricerca live.
- V1: M0–M4 concluse, giudizi/campagna M5 e presentazione M6 aperti. V2.1 ha pilot/full riconciliati; V2.2/V2.3 implementate, apertura candidate confermata, CSV join e workflow completo conservano prove manuali aperte. Non dichiarare chiuse le milestone sulla sola regressione offline.
- Diagnosi B precedente conclusa: [rapporto](PERFORMANCE_REPORT.md). Le query frequenti restano lente nel retrieval; caching selezione e pilot posting restano da discutere, non avviati da questo riordino.

## Prossima azione

Riunione: mostrare scheda breve, pipeline, galleria e app; concordare suddivisione del lavoro. Attendere una richiesta esplicita per riprendere le milestone. Dopo il cambio di namespace i vecchi comandi piatti non sono più canonici: consultare soltanto la guida pertinente, senza rigenerare artefatti per adattare i fingerprint.