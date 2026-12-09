# Source Discovery · avvio e stato

L'Explorer apre il catalogo Mentor, costruisce query da celle o colonne e mostra i candidati con un'anteprima del join.

- [Prodotto](PRD.md)
- [Dalla lezione al sito](SOURCE_DISCOVERY.md)
- [Architettura](ARCHITECTURE.md)
- [Protocollo di validazione](VALIDATION.md)
- [Dentro il dataset · analisi e pagina interattiva](DATA_ANALYSIS.md)

## Stato verificato

Nel checkout Windows del 9 dicembre 2026, .venv usa Python 3.12.2, requirements.txt è installato e pip check è riuscito. Il raw è in data/raw/tables.json (15.278.412.180 byte). Dimensione verificata dopo lo spostamento. Hash non ricalcolato.

L'ultima verifica registrata ha superato 248 test offline con 5 integrazioni deselezionate. Restano aperti i giudizi della campagna sul corpus e le prove manuali del flusso. Il prossimo lavoro sulla consegna è completare la valutazione e preparare presentazione e demo. [Esito test](../results/validation/v2-only-summary.json)

## 1. Ambiente

Usare `main` aggiornato e Python **3.12**. Dalla root, su Windows, creare `.venv` solo se assente:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Unico file dipendenze: `requirements.txt`, versioni esatte verificate su Windows. Su Linux usare un ambiente Python 3.12 e gli stessi requirements; l'installazione Linux non è stata verificata. Non reinstallare un ambiente già compatibile.

## 2. Trasferire gli artefatti esistenti

**Git contiene il codice, non il dataset né l'indice.** Chiedere al gruppo una copia degli artefatti già prodotti e conservare questi percorsi relativi alla root:

| Operazione | File necessari |
|---|---|
| Cercare nel catalogo, aprire tabelle, selezionare celle | Tutti e quattro i file di `data/processed/v2/v1/full/`: **`full_tables.parquet`**, **`catalog.parquet`**, **`manifest.json`**, **`validation.json`** |
| Cercare candidati tramite le colonne selezionate | Quanto sopra, più `results/statistics/m2/full/values.parquet`, `results/statistics/m2/full/summary.json`, il manifest versionato `results/benchmarks/mentor-m3-full-v1-index.json` e l'indice Elasticsearch full già costruito e compatibile |

Il full Parquet delle celle occupa **740.751.135 byte** (circa 706 MiB); il catalogo **50.781.875 byte** (circa 48 MiB). Sono artefatti Explorer distinti da M2. Copiare l'intero pacchetto validato, senza rinominare i file o mescolare run.

**`columns.parquet` e `tables.parquet` M2 da soli non bastano e non sono richiesti dall'app in esecuzione.** Servono a pipeline e verifiche scientifiche. Il raw JSON non serve a visualizzare le tabelle. Nessun download, builder, audit full o reindex è un passo di installazione.

Se manca il pacchetto full: fermarsi e procurarsi il pacchetto dal gruppo. Se manca l'indice: catalogo e visualizzazione rimangono utilizzabili, ricerca candidati indisponibile. Avviare un container vuoto non ripristina l'indice; richiedere un trasferimento/ripristino concordato, senza avviare automaticamente una nuova indicizzazione. Configurazioni in `config/v2.yaml` e `config/settings.yaml`; non aggirare verifiche UUID, provenienza e immutabilità.

## 3. Avviare l'unica interfaccia

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/explorer.py --server.port 8502
```

Aprire <http://127.0.0.1:8502>. Compare **Table Explorer**, con **Cerca tabelle**. Aprire una tabella, selezionare colonne/celle o **Seleziona tutta la tabella**, poi **Avvia ricerca**.


Codespaces/devcontainer usa Python 3.12 e avvia lo stesso Explorer sulla porta 8502. Il corpus e il servizio del PC non diventano disponibili nel cloud: occorre trasferirli/configurarli separatamente; senza artefatti compare un avviso. La configurazione non attesta un'installazione Linux riuscita.

## 4. Verifiche offline

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not integration" --tb=short
```

Le fixture servono ai test, non sono il dataset dell'app. Questi test non avviano servizi e non attestano disponibilità dell'indice o prestazioni del full. Per ripetere una verifica locale completa usare `scripts/check.ps1`; per elaborazioni lunghe concordare prima il comando.
