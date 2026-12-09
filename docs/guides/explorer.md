# Persistenza e catalogo V2

Per avvio e trasferimento usare [Avvio V2](quickstart.md) e [pacchetto dati](share_data.md).

Sono mantenuti quattro Parquet canonici:

| File | Ruolo |
|---|---|
| `data/processed/v2/v1/full/full_tables.parquet` | Celle originali, coordinate e metadati |
| `data/processed/v2/v1/full/catalog.parquet` | Catalogo leggero e locator dei row group |
| `data/processed/m2/v1/full/columns.parquet` | Insiemi normalizzati che hanno prodotto l'indice |
| `results/statistics/m2/full/values.parquet` | Frequenze globali N/df |

Manifest e riepiloghi originali restano immutati. I riferimenti ad altri output nei manifest documentano il run storico: non indicano file da ricreare. `tables.parquet`, statistiche Parquet ausiliarie e scope persistenti sample/pilot/fixture sono stati ritirati su richiesta dell'utente.

Il catalogo si mantiene: due prove per modalità hanno misurato prima pagina in mediana 8,50 s con catalogo e 10,26 s con proiezione dal full (+21%). Cache OS non controllata, solo lato server, prototipo senza distinct_count globale: non è una misura del rendering browser né un confronto completo dei contratti. [Evidenza](../../results/validation/catalog-source-comparison.json).

`src/tables/full_tables.py` ora verifica soltanto gli artefatti esistenti. Builder, audit basato sul vecchio riferimento M2 e relativa CLI sono ritirati; le loro versioni complete sono recuperabili nel commit `b6d4f5a`. Non rilanciarli dal vecchio piano per avviare l'app.

Ispezione leggera, senza lettura delle celle:

```powershell
.\.venv\Scripts\python.exe -m src.tables.full_tables
```

Per controllare anche gli hash aggiungere `--verify-hashes`: legge sequenzialmente circa 792 MB di file. Nessuna riscrittura o elaborazione raw. Per l'uso attuale: [risultati e join](results_join.md). Per le regole scientifiche e gli audit originali: [piano V2.1 storico](../v2/PLAN_V2_1.md), [baseline V1](../v1/README.md).
