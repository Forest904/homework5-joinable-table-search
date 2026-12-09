# Artefatti per usare la V2

**Fonte operativa: [avvio V2](guides/quickstart.md).** Un clone contiene codice, configurazioni, fixture, aggregati e report; non contiene corpus, Parquet voluminosi o indici. Ottenere dal gruppo i pacchetti esistenti compatibili, senza ricostruirli automaticamente.

| Artefatto | In Git | Ruolo attuale |
|---|---|---|
| `data/processed/v2/v1/full/{full_tables.parquet,catalog.parquet,manifest.json,validation.json}` | No | **Pacchetto obbligatorio per catalogo e visualizzazione V2**; 550.271 tabelle e 43.452.478 celle; [audit full](v2/FULL_V2_1.md) |
| `results/statistics/m2/full/{values.parquet,summary.json}` | No | Frequenze globali N/df richieste dalla ricerca candidati V2 |
| `results/benchmarks/mentor-m3-full-v1-index.json` | Sì | Provenienza, UUID e conteggi dell'indice full esistente |
| Indice Elasticsearch `mentor-m3-full-v1` | No | Posting esatte per la ricerca; 2.355.380 documenti. Un container vuoto non lo sostituisce |
| `data/processed/m2/v1/full/columns.parquet` e manifest originale | No | Sorgente normalizzata dell'indice e baseline scientifica. **Non sostituisce il pacchetto V2 e non serve all'avvio dell'app** |
| `data/raw/tables.json` | No | Originale immutabile, 15.278.412.180 byte; non letto dall'app V2 |
| `data/synthetic/` | Sì | Fixture per test offline, mai fallback nell'app full |
| `results/statistics/`, figure e riepiloghi di validazione versionati | In parte | Evidenze scientifiche già prodotte, non dataset utilizzabile dalla UI |
| `results/benchmarks/raw/m5/v1/` | No | Query, coppie, pacchetti annotatori, giudizi e run originali privati; [stato M5](v1/m5_results.md) |
| `.env`, ambienti Python e volumi Docker | No | Configurazione privata e servizi locali; non trasferire credenziali |

Copiare pacchetti interi conservando percorsi e manifest. Catalogo e celle devono provenire dallo stesso run; indice, frequenze e display devono avere provenienza compatibile. L'app rifiuta discrepanze: non modificarne i manifest per aggirarle. Gli altri Parquet, inclusi quelli diagnostici, sample/pilot e cache di benchmark, sono ritirati; i vecchi hash nei manifest restano prove storiche. I soli quattro Parquet canonici sono quelli elencati sopra.

Il full V2 valido è nel percorso `full/`; i nomi `full-retry` e `full-interrupted` nei rapporti sono storici. `full-interrupted` risultava già assente all'ultimo riordino. La fixture di sviluppo iniziale è stata archiviata in `data/processed/archive/v2-fixture-initial/`.

M2 conta 550.271 tabelle e 2.469.387 colonne, di cui 2.355.380 non vuote. Per schema e hash storici consultare [processing V1](v1/processing.md); non ripetere preprocessing, indicizzazione o hash del corpus per aprire un clone. Query e giudizi M5 restano privati: nessun invio o giudizio automatico.
