# Stato operativo — 9 dicembre 2026

## Incarico corrente

**Milestone in pausa su richiesta dell'utente.** Completata la semplificazione del setup dopo che un nuovo clone era stato avviato erroneamente con la UI V1. Non riprendere automaticamente prestazioni C, pulizia dati, valutazione o nuove fasi.

**Avvio canonico: [Table Explorer V2](../guides/quickstart.md).** Unica app `demo/explorer.py`, porta 8502, full. Per visualizzare occorre l'intero pacchetto `data/processed/v2/v1/full/{full_tables.parquet,catalog.parquet,manifest.json,validation.json}`; i soli Parquet M2 non bastano. Per candidati servono anche frequenze full e indice Elasticsearch esistente compatibile. Mancanze: ottenere gli artefatti dal gruppo, senza rebuild, reindex o fallback a fixture/V1.

Baseline precedente: `725feff`. L'utente ha autorizzato commit e push su `main` di requirements unificati e setup esclusivamente V2; le milestone restano in pausa. Per il gruppo: [guida breve](../TEAM_BRIEF.md), [HTML](../TEAM_BRIEF.html) e [grafici spiegati](../../results/figures/overview/index.html).

## Stato verificato

- UI V1, configurazione, servizio dedicato e test UI/export ritirati. Controlli indice condivisi estratti invariati in `src/index/identity.py`, usati dalla V2 e verificati da test. Conservati test di ranking completo/Brute Force, normalizzazione, posting e validazione scientifica.
- README, AGENTS, inventario e avvio rapido indicano esplicitamente V2 e pacchetti da trasferire. Devcontainer aggiornato a Python 3.12, Explorer/8502 e requirements unico; nessuna installazione Linux eseguita o dichiarata verificata.
- Guide operative ridotte; vecchia guida demo sostituita da rimando e bootstrap Windows spostato nella documentazione storica V1. Documenti V1 marcati come consultazione storica; comandi ed evidenze passati non sono istruzioni di setup.
- **248 test offline superati, 5 integrazioni deselezionate, zero fallimenti/errori/saltati, 60,28 s; pip check riuscito.** La suite precedente aveva 255 offline/6 integrazioni: ritirati 13 casi offline e un'integrazione dedicati alla vecchia UI, conservati 5 casi scientifici e aggiunti 6 controlli dell'indice usati dalla V2. [Evidenza](../../results/validation/v2-only-summary.json).
- Un solo `requirements.txt`: tutte le 119 versioni esatte del lock originale, con marker Windows per `pywinpty`. Guide e setup aggiornati; compatibilità Linux da verificare.
- Raw, M2, Parquet V2, indici, query, giudizi e risultati originali preservati; nessun avvio servizi, build full o reindex in questo task. Le fixture temporanee dei test restano sintetiche.
- V1: M0–M4 concluse; giudizi/campagna M5 e presentazione aperti. V2.1 ha pilot/full riconciliati; V2.2/V2.3 implementate, con prove manuali del workflow ancora aperte. Diagnosi B precedente nel [rapporto](PERFORMANCE_REPORT.md); ottimizzazioni ulteriori non avviate.

## Prossima azione

Dopo aver aggiornato il checkout da `main`, far seguire ai colleghi esclusivamente la guida di avvio V2. Ottenere dal gruppo i pacchetti mancanti sul loro PC. Attendere richiesta esplicita per riprendere le milestone; non rigenerare artefatti per adattare i fingerprint ai nuovi percorsi.
