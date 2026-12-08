# Homework 5 — Joinable Table Search

Progetto di Ingegneria dei Dati: MergeList esplicito sul dataset Mentor Tables, con Elasticsearch come backend Lucene. **Consegna: 13 dicembre 2026, ore 18:00.**

La **V1 è la baseline scientifica**: matching esatto, overlap sui valori distinti e pareggi per ID. M0–M4 sono completate; M5 ha preparazione e pilot revisionati, con giudizi e campagna estesa ancora aperti. La demo V1 è implementata; query dimostrative, slide e prova di presentazione restano aperte.

La progettazione **V2 Table Explorer è approvata**. V2.0 è conclusa; V2.1 ha builder/audit del Parquet sparso, catalogo DuckDB e anteprima Streamlit separata, verificati su **fixture sintetiche**. [Guida e gate aperti](docs/guides/explorer.md). Pilot 10k e full non sono stati eseguiti: il nuovo Parquet del corpus reale non è ancora disponibile. L'approvazione del progetto non autorizza reindicizzazione o campagne sperimentali.

**V2.0 verificata l'8 dicembre:** [rapporto baseline](docs/v2/BASELINE_V1.md), [piano V2.1](docs/v2/PLAN_V2_1.md). Regressione offline: **162 superati, 6 integrazioni deselezionate**. M2 verificata sui file esistenti; Elasticsearch non raggiungibile al controllo, senza avvio automatico.

## Da dove iniziare

- [Indice della documentazione](docs/README.md): percorsi per usare l'app, riprodurre le verifiche e lavorare sulla V2.
- [Avvio rapido](docs/guides/quickstart.md): ambiente Python, test offline, Elasticsearch e app locale.
- [PRD V1](docs/v1/PRD.md) e [roadmap V1](docs/v1/ROADMAP.md): requisiti, avanzamento ed evidenze storiche.
- [PRD V2](docs/v2/PRD_V2.md) e [roadmap V2](docs/v2/ROADMAP_V2.md): specifica approvata e gate delle nuove milestone.
- [AGENTS.md](AGENTS.md) e [regole V2](docs/v2/AGENTS_V2.md): vincoli per gli agenti; [incarico V2](docs/v2/CODEX_V2.md).
- [Artefatti](docs/artifacts.md) e [decisioni](docs/decisions.md): disponibilità Git/locale e motivazioni delle scelte.

## Usare la demo V1

Dalla root, con l'ambiente esistente:

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/app.py
```

Aprire <http://127.0.0.1:8501>, inserire un valore per riga e premere **Cerca**. L'app mostra tutti i risultati positivi a pagine, dettagli progressivi ed export CSV/JSON; M5 continua a valutare top-10 colonne. Il full richiede l'indice locale esistente. La fixture sintetica offline va selezionata esplicitamente. La [guida demo](docs/guides/demo.md) descrive contratti, errori e limiti.

L'app non avvia Docker e non crea indici. Non confondere l'app V1 disponibile con la futura UI V2 orientata alle tabelle.

## Dati e risultati esistenti

M2 ha accettato **550.271 tabelle**, producendo **2.469.387 colonne**, di cui **2.355.380 non vuote** indicizzate in M3. Raw, Parquet, indici, query e pacchetti M5 sono già presenti sul PC originario e non fanno parte di un clone Git. Non rigenerarli per consultare i risultati.

- [Dataset](docs/v1/dataset.md), [processing M2](docs/v1/processing.md), [ricerca M3](docs/v1/search.md) e [validazione M4](docs/v1/validation.md).
- [Protocollo M5](docs/v1/experimental_protocol.md) e [risultati della preparazione](docs/v1/m5_results.md). I pacchetti si trovano in `results/benchmarks/raw/m5/v1/annotations/`: distribuire manualmente solo HTML e CSV del rispettivo annotatore. Non rilanciare la preparazione conclusa.
- Figure M2 G01–G07 in `results/figures/m2/full/`; notebook in `analysis/` leggono artefatti esistenti. Copie con output reali, dataset, giudizi e file voluminosi restano fuori Git.

## Struttura e collaborazione

`src/` contiene la logica riutilizzabile; `demo/` l'interfaccia; `analysis/` statistiche e notebook; `experiments/` protocolli eseguibili; `tests/` test offline e integrazioni; `config/` impostazioni. Documenti scientifici in `docs/v1/`, progetto corrente in `docs/v2/`, istruzioni operative in `docs/guides/`, contesto superato in `docs/archive/`.

Repository: [lucese001/homework5-joinable-table-search](https://github.com/lucese001/homework5-joinable-table-search). Per questo incarico l'utente ha scelto **`main` e commit/push al termine della milestone**. Nessun force-push, tag, pubblicazione dei dati o passaggio automatico alla milestone successiva. Le altre autorizzazioni operative restano separate.
