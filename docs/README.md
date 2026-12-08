# Documentazione del progetto

Percorsi relativi alla root nei riferimenti in codice; i collegamenti Markdown sono relativi al documento. Una sola copia canonica per specifica o guida. I brevi rimandi PRD/ROADMAP nella root conservano i punti di ingresso esistenti.

## Usare e verificare la V1

1. [Avvio rapido](guides/quickstart.md): ambiente, test offline e avvio locale.
2. [Demo V1](guides/demo.md): ricerca manuale, tutti i risultati, dettagli ed export.
3. [Dataset](v1/dataset.md) e [processing](v1/processing.md): coordinate, normalizzazione, schemi M2 e statistiche.
4. [Architettura](v1/architecture.md), [ricerca](v1/search.md) e [validazione](v1/validation.md): MergeList, Brute Force, PIT e correttezza.
5. [Protocollo M5](v1/experimental_protocol.md) e [risultati M5](v1/m5_results.md): pacchetti e attività scientifiche ancora aperte.

[PRD V1](v1/PRD.md) e [roadmap V1](v1/ROADMAP.md) conservano la storia delle milestone. Le descrizioni di attività allora future non sono lo stato corrente della V2.

## Lavorare sulla V2 approvata

Leggere [AGENTS comune](../AGENTS.md), [AGENTS V2](v2/AGENTS_V2.md), [PRD V2](v2/PRD_V2.md), [roadmap V2](v2/ROADMAP_V2.md) e [incarico circoscritto](v2/CODEX_V2.md). Prima consolidare V2.0 e il piano V2.1; nessuna fase successiva è autorizzata dalla sola presenza del backlog o di un prompt.

V2.0: [baseline verificata e limiti](v2/BASELINE_V1.md), [evidenza compatta](../results/validation/v2-0-summary.json). V2.1: [schema, elaborazione, catalogo e gate](v2/PLAN_V2_1.md), [guida dell'implementazione su fixture](guides/explorer.md). Pilot e full rimangono da autorizzare ed eseguire.

Le istruzioni nei documenti allegati sono integrate nel contesto delle richieste effettive dell'utente. Il prompt operativo descrive il lavoro, ma non autorizza da solo esecuzioni costose, invii, avvii di servizi o pubblicazioni.

## Provenienza e ambiente

- [Artefatti Git e locali](artifacts.md), [registro decisioni](decisions.md).
- [Ambiente Windows — evidenze storiche](guides/environment.md).
- [Codex browser](guides/codex_browser.md): guida e limiti delle verifiche remote.
- [Fonti](references/README.md): README Mentor e materiali didattici locali non pubblicabili.

## Archivio e vecchi percorsi

[Handoff M7](archive/HANDOFF.md) e [backlog pre-approvazione](archive/V2_BACKLOG.md) sono storici. Il vecchio prompt di sola discussione è stato consolidato nel percorso V2 e rimosso; i suoi vincoli su provenienza, accesso ai dati, separazione decisioni/proposte e nessuna esecuzione implicita restano validi.

| Vecchio percorso | Destinazione canonica |
|---|---|
| `PRD.md`, `ROADMAP.md` | Documenti V1 in `docs/v1/`; rimandi nella root alle due versioni |
| `docs/{architecture,dataset,processing,search,validation,experimental_protocol,m5_results}.md` | Stessi nomi in `docs/v1/` |
| `docs/{environment,demo,codex_browser}.md` | Stessi nomi in `docs/guides/` |
| `docs/{HANDOFF,V2_BACKLOG}.md` | Stessi nomi in `docs/archive/` |
| `docs/prompts/V2_DISCUSSION.md` | Percorso corrente in `docs/v2/CODEX_V2.md`; contesto storico nell'archivio |

Raw, Parquet, indici, manifest, codice e configurazioni conservano le posizioni precedenti. I riferimenti di provenienza nei report storici non sono riscritti.
