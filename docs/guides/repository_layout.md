# Riordino per la riunione — 9 dicembre 2026

Aggiornamento: la successiva semplificazione ha ritirato la UI V1 e il package `src/ui`; i controlli condivisi sono ora in `src/index/identity.py`. Per avvio e dati usare esclusivamente [Avvio V2](quickstart.md). Il resto della pagina documenta il precedente riordino.

Milestone in pausa; questo intervento riguarda leggibilità, navigazione e presentazione, non nuove funzioni di ricerca.

## Cosa cambia

- 22 moduli piatti di `src` separati in `data`, `index`, `search`, `tables`, `query`, `join`, `ui`; nessuna copia/wrapper legacy. Aggiornati import, mock, CLI, guide e notebook. [Mappa completa](module-migration.json).
- Analisi separate in `notebooks`, `statistics`, `diagnostics`; comandi operativi separati in `scripts/data`, `scripts/index`, `scripts/evaluation`.
- Eliminati i due check V2.2/V2.3 ridondanti, sostituiti dall'unico `scripts/check.ps1`. I report storici conservano i comandi realmente eseguiti.
- Mappe dei dati e dei risultati nei rispettivi README. Archiviata **solo la prima fixture sintetica**: da `data/processed/v2/v1/fixture-initial/` a `data/processed/archive/v2-fixture-initial/`. Il vecchio `full-interrupted` risultava già assente: non è stato cancellato da questo intervento.
- Guida breve [Markdown](../TEAM_BRIEF.md) e [HTML stampabile](../TEAM_BRIEF.html); galleria [grafici spiegati](../../results/figures/overview/index.html).

## Cosa viene conservato

Raw, M1/M2, full Parquet, indici, query e giudizi non sono spostati, rigenerati o riscritti. Le figure originali `results/figures/m2/` e la documentazione scientifica V1 rimangono disponibili. Non eliminare file unici come se fossero copie: il materiale storico utile è separato dagli ingressi correnti.

I vecchi import `src.*` piatti e le relative CLI sono cambiati: per esempio `src.full_tables` diventa `src.tables.full_tables`. Riavviare una volta il processo Streamlit per usare i nuovi package. I percorsi di dati in configurazione restano gli stessi.

Le chiavi logiche dei fingerprint sono preservate da `src/layout.py`; i nuovi sorgenti hanno hash diversi e non vengono dichiarati identici a quelli che produssero i dati. Il notebook verifica i cinque sorgenti storici M2 nel commit `7f9e230`, oltre agli hash degli artefatti, anziché confrontarli erroneamente con il runtime riorganizzato. Un builder futuro non deve sovrascrivere artefatti perché il layout è cambiato.

## Grafici

La nuova galleria legge solo `aggregates.json` e `summary.json` full esistenti, verifica hash e conteggi, esporta sette PNG/SVG e spiega ogni metrica. Classi vuote omesse solo dalla presentazione; scale log esplicite rendono visibili le code senza tagliarle. La cumulata resta valutata ai limiti delle classi. Nessun ricampionamento, nuova statistica o pulizia dei dati.

Aggiornare il testo breve in `docs/TEAM_BRIEF.md`, poi `python scripts/export_brief.py` per l'HTML. Il renderer dei grafici è `python -m analysis.statistics.render_overview`; `--refresh` consente di aggiornare solo una galleria derivata dallo stesso hash sorgente. Non eseguire `generate_statistics` per ristampare queste figure.

## Verifiche

Regressione finale: **255 test offline superati, 6 integrazioni deselezionate, zero fallimenti/errori/saltati, 55,63 s**; `pip check` e sintassi PowerShell riusciti. Audit AST: 20 moduli algoritmici invariati escludendo gli import; gli altri due moduli hanno adeguamenti di risoluzione dei fingerprint. Sintassi dei notebook e cinque hash sorgenti M2 storici verificati. Le CLI principali rispondono a `--help` senza avviare operazioni.

[Audit sorgenti](../../results/validation/reorganization-source-audit.json). Le figure G01 e G05 sono state ispezionate visivamente; l'app è verificata con fixture e apertura reale, senza nuove ricerche Elasticsearch o prove prestazionali.
