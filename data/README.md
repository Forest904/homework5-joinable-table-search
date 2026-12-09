# Dati attuali

**Un clone non comprende i payload.** Per trasferirli seguire [pacchetto e destinazioni](../docs/guides/share_data.md).

| File mantenuto | Ruolo |
|---|---|
| `processed/v2/v1/full/full_tables.parquet` | Celle, coordinate e metadati originali |
| `processed/v2/v1/full/catalog.parquet` | Ricerca iniziale e locator delle tabelle |
| `processed/m2/v1/full/columns.parquet` | Sorgente normalizzata dell'indice e riferimento scientifico |
| `../results/statistics/m2/full/values.parquet` | Frequenze N/df per la ricerca attuale |

Conservare manifest, validation e summary associati. L'app richiede display/catalogo e, per i candidati, frequenze e indice Elasticsearch compatibile. Le colonne M2 non sono richieste nell'esecuzione UI.

Il raw JSON resta immutabile in `raw/` e non viene letto dall'app. `synthetic/` contiene fixture versionate per test offline; i test scrivono soltanto gli output temporanei necessari. Gli altri Parquet e le copie persistenti sample/pilot/fixture sono stati ritirati su richiesta dell'utente. I metadati rimasti in quei percorsi sono storici, non pacchetti da usare.

La sigla `v2/v1` indica V2 e revisione del formato, non un'altra app V1. Nessun rebuild, reindex o pulizia semantica dei valori è parte del setup.
