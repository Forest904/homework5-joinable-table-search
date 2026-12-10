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

## 5. Generare le descrizioni con Ollama

Sul server predisporre WSL 2 con accesso SSH diretto, Docker Compose e il pacchetto Parquet completo della sezione 2. Conservare modello e output sul filesystem Linux di WSL. Per il server Ada verificare `nvidia-smi` dalla distribuzione e l'accesso GPU da Docker.

Per preparare lo ZIP per il collega, eseguire `scripts/semantic/New-Pacchetto.ps1 -Destination .\mentor-descrizioni.zip`. Estrarre la cartella `Mentor-Descrizioni` sulla chiavetta ed eseguire `Avvia.cmd` dal terminale del collega. Il primo avvio crea `server.json`. Compilare host e porta SSH e percorsi WSL, quindi rilanciare il comando. Il launcher trasferisce automaticamente il worker, usa l'accesso SSH del collega e avvia Ollama sul server. Il modello viene scaricato e mantenuto sul server. Dal checkout si può avviare anche con:

```powershell
.\scripts\semantic\Genera-Descrizioni.ps1 -Config .\server.json
```

Il primo avvio scarica immagine e modello se assenti. Il terminale riporta velocità, ETA e percorso remoto. Lo stesso comando segue una run attiva o riprende una run incompleta. La ripresa mantiene la selezione e usa una nuova finestra di esecuzione. L'esempio fissa il digest di Qwen2.5. Per provare l'altro modello, cambiare `model`, lasciare `modelDigest` vuoto durante il pilot e riportare nell'impostazione il digest ottenuto prima della produzione. Usare un output distinto per un altro modello o snapshot. Per includere gli ID dei casi annotati, collocare un array JSON di stringhe in `required-ids.json` nella directory di output prima della prima esecuzione.

In WSL sul PC locale si può usare lo stesso worker, anche su CPU, senza SSH. Dalla root della repository, valorizzare `mentor_input` con il percorso Linux del pacchetto validato ed eseguire:

```bash
mentor_input=/percorso/al/pacchetto/v2
mentor_package="$(mktemp -d)"
mentor_output="$HOME/mentor-pilot-qwen25"
cp scripts/semantic/{compose.yml,gpu.yml,Dockerfile,run.sh} src/semantic/descriptions.py "$mentor_package/"
(
  cd "$mentor_package"
  tr -d '\r' < run.sh | bash -s -- "$mentor_input" "$mentor_output" \
    ollama/ollama:0.12.11 qwen2.5:1.5b-instruct-q4_K_M - cpu pilot
)
```

Ripetere con `qwen3:4b-instruct-2507-q4_K_M` e un altro output. Per riprodurre la sola prova locale, preparare una fixture sintetica dalla root del checkout e usare la cartella risultante come `mentor_input` nel comando WSL qui sopra:

```powershell
.\.venv\Scripts\python.exe -c "import runpy; from pathlib import Path; runpy.run_path('tests/test_semantic_descriptions.py')['fixture_catalog'](Path('data/processed/mentor-fixture-input'))"
```

Il comando di prova lavora soltanto sulla fixture se `mentor_input` punta a quella cartella. Per i futuri artefatti finali, avviare dal proprio PC con le credenziali SSH immesse dal collega e attendere che il worker abbia iniziato a scrivere il log prima di disconnettersi. Il giorno dopo si può rilanciare lo stesso comando per leggere lo stato o riprendere la run.

A fine lavoro, `selection.json` elenca le candidate, `profiles.parquet` contiene le descrizioni validate e `report.json` distingue descritte, saltate per copertura e pendenti. Le pendenti producono un codice di uscita diverso da zero. Usare un output nuovo per il formato `mentor-ollama-profile-v2`. [Protocollo di validazione](VALIDATION.md#pilot-ollama-e-budget)
