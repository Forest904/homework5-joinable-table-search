# Indice della documentazione

## Ingresso operativo

**Per installare o aprire il progetto: [Avvio V2](guides/quickstart.md).** Unica app `demo/explorer.py`, full, porta 8502. Il pacchetto V2 completo è obbligatorio per visualizzare tabelle; i soli Parquet M2 non bastano. La UI V1 è rimossa, le sue guide sono storiche.

**Per i colleghi:** [il progetto in tre minuti](TEAM_BRIEF.md), [versione apribile nel browser](TEAM_BRIEF.html), [grafici spiegati](../results/figures/overview/index.html).

Per iniziare un task leggere soltanto [AGENTS](../AGENTS.md) e [STATE V2](v2/STATE.md). Poi consultare la sezione della specifica o guida necessaria. Non leggere integralmente tutte le versioni per impostazione predefinita.

| Informazione | Fonte canonica | Consultazione |
|---|---|---|
| Regole comuni | [AGENTS](../AGENTS.md) | Sempre all’inizio del task |
| Stato, autorizzazioni e prossima azione | [STATE](v2/STATE.md) | Sempre all’inizio del task |
| Gate delle milestone | [Roadmap V2](v2/ROADMAP_V2.md) | Solo milestone interessata |
| Contratti dati/UI, ranking, join | [PRD V2](v2/PRD_V2.md) §2–4/6 | Solo area modificata |
| Schema e audit della persistenza | [Piano V2.1](v2/PLAN_V2_1.md) | Se cambia il modello dati |
| Comandi e uso dell’app | Guide sotto | Solo operazione necessaria |
| Decisioni e loro motivazione | [Registro](decisions.md) | Se serve ricostruire una scelta |
| Disponibilità degli artefatti | [Inventario](artifacts.md) | Se serve un artefatto locale |

## Guide operative

- [Avvio locale](guides/quickstart.md): ambiente e servizio Elasticsearch.
- [Passare i dati ai compagni](guides/share_data.md): ZIP privato, percorsi di estrazione, checksum e limite Elasticsearch.
- [Catalogo e persistenza](guides/explorer.md): schema operativo e comandi di costruzione/audit, da non rilanciare per consultare i risultati.
- [Query e controllo live](guides/query_builder.md): ranking e smoke full in sola lettura.
- [Risultati e join](guides/results_join.md): navigazione, CSV e regressione corrente.
- [Diagnosi prestazioni V2](v2/PERFORMANCE_REPORT.md): misure, ottimizzazioni conservative, limiti e riproduzione.
- [Ambiente Windows storico](guides/environment.md) e [ambiente browser/cloud](guides/codex_browser.md): solo nell’ambiente pertinente.

## Specifiche ed evidenze conservate

V2: [baseline](v2/BASELINE_V1.md), [pilot](v2/PILOT_V2_1.md), [full](v2/FULL_V2_1.md), [lookup esplorativo](v2/LOOKUP_V2_1.md). I rapporti mantengono le condizioni al momento delle verifiche; lo stato operativo è soltanto STATE.

V1 resta integralmente in `docs/v1/`: [PRD](v1/PRD.md), [roadmap](v1/ROADMAP.md), [architettura](v1/architecture.md), [dataset](v1/dataset.md), [processing](v1/processing.md), [ricerca](v1/search.md), [validazione](v1/validation.md), [protocollo M5](v1/experimental_protocol.md) e [risultati M5](v1/m5_results.md). Consultarla quando il task coinvolge la baseline o richiede un confronto storico.

[Archivio](archive/README.md): handoff, backlog, vecchie istruzioni e prompt. Nessun obbligo di lettura universale; nessuna autorizzazione deriva da un documento storico. [Fonti](references/README.md): provenienza e materiali didattici locali.
