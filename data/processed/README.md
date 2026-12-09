# Artefatti elaborati

**Pacchetto dell'app: `v2/v1/full/{full_tables.parquet,catalog.parquet,manifest.json,validation.json}`.** Un clone non lo include: ottenerlo dal gruppo, senza ricostruire o sostituirlo con M2. [Avvio V2](../../docs/guides/quickstart.md).

- `discovery/`: campioni/profili iniziali M1.
- `m2/v1/`: baseline delle colonne, con scope sample/full. Usata dalla ricerca scientifica.
- `v2/v1/full/`: tabelle complete e catalogo correnti dell'Explorer.
- `v2/v1/10k/`: pilot reale conservato come evidenza.
- `v2/v1/fixture/` e `v2/fixture-reference/`: piccoli output sintetici di sviluppo.
- `archive/v2-fixture-initial/`: prima fixture, superata e fuori dai percorsi operativi.

Tutti questi payload sono locali e ignorati da Git. I percorsi validati di M1/M2/full rimangono invariati. [Mappa dei dati](../README.md).
