> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# Ambiente di sviluppo — M0

Verifica del 5 dicembre 2026. Questo documento registra lo stato tecnico del bootstrap; non contiene benchmark o risultati sul corpus.

## Ambiente locale

| Componente | Stato rilevato |
|---|---|
| Sistema operativo | Windows 11 Home x64, versione 10.0.26200 |
| Python dedicato | 3.12.10, installazione per utente; ambiente `.venv` |
| pip | 26.3 nell'ambiente `.venv` |
| Git | 2.52.0.windows.1; repository inizializzato su `main` |
| GitHub CLI | 2.106.1; account `lucese001` verificato tramite API |
| Docker CLI e motore | 29.9.2; Docker Desktop avviato |
| Docker Compose | v5.6.1; configurazione con `.env` validata |
| Risorse motore Docker | 7.883.067.392 byte di RAM (circa 7,34 GiB), 16 CPU logiche |
| Elasticsearch | 8.19.0, heap effettivo 2.147.483.648 byte, `healthy`, cluster `green`, HTTP 200 |
| RAM fisica visibile al sistema | 15.898.288 KiB (circa 15,16 GiB) |
| Disco C: | 628,95 GiB liberi dopo installazioni e avvio Elasticsearch |

Python è stato installato con `winget install --id Python.Python.3.12 --exact --source winget --scope user --silent`. Thonny e Anaconda sono stati mantenuti. GitHub CLI è stato installato con `winget install --id GitHub.cli --exact --source winget --silent`.

Nota attuale (9 dicembre): i tre file sono consolidati in `requirements.txt`, mantenendo tutte le versioni esatte; `pywinpty` si applica solo a Windows. I nomi dei file riportati sotto descrivono il bootstrap storico.

Le dipendenze sono state installate in `.venv` dai vincoli di `requirements.txt`; le 119 versioni esatte risultanti sono salvate in `requirements-lock.txt` tramite `python -m pip freeze --all`. Il lock include dipendenze Windows e pip, ed è riferito a Windows 11 x64 / CPython 3.12.10. Non è stato verificato su altri sistemi operativi.

Versioni dirette installate: Elasticsearch client 8.19.3, PyArrow 23.0.1, DuckDB 1.5.6, pandas 3.1.2, Matplotlib 3.11.2, JupyterLab 4.6.7, Pytest 9.2.0, Streamlit 1.68.0, PyYAML 6.0.4.

## Verifiche eseguite

Comandi Python eseguiti con `.venv/Scripts/python.exe`:

| Verifica | Esito |
|---|---|
| `python -m pip check` | Nessuna dipendenza incompatibile rilevata |
| `python -m pytest tests/test_bootstrap.py` | 2 passed, 0 failed, 0 skipped |
| `python -m pytest` | 2 passed, 0 failed, 0 skipped; gli altri file di test sono segnaposto |
| Import delle nove librerie dirette | Riuscito, incluse le estensioni native |
| Prova sintetica in memoria | Parquet scritto e riletto senza differenze; somma DuckDB attesa 3 su valori 1 e 2; conversione pandas coerente; esportazioni Matplotlib SVG/PNG non vuote |
| `docker compose config --quiet` | Exit code 0 con `.env` locale |
| `docker desktop start --timeout 120` e `docker info` | Avvio riuscito e motore raggiungibile |
| `docker compose up -d --wait --wait-timeout 180 elasticsearch` | Exit code 0; container `homework5-joinable-table-search-elasticsearch-1` healthy |
| `GET http://localhost:9200/` | HTTP 200, versione server 8.19.0 |
| Client Python Elasticsearch 8.19.3 | `info`, `cluster.health`, `nodes.info` e `cat.indices` riusciti; un nodo, cluster green, heap 2 GB, zero indici osservati |
| Binding della porta | Verificato `127.0.0.1:9200` verso `9200/tcp` del container |
| Riconciliazione del lock | Tutte le 119 versioni coincidono con quelle installate |
| `gh api user --jq .login` | `lucese001`, usando l'autenticazione già disponibile in Git Credential Manager |
| Repository e primo push | Repository pubblico `lucese001/homework5-joinable-table-search`, branch `main`; commit `7ec1db4628cb43eda8e9f44172e392bca9bc6853` identico in locale e remoto |
| Controllo dei 47 file del primo commit | Esclusi raw, `.env`, `.venv`, materiali del corso e artefatti voluminosi; nessun pattern di credenziali rilevato |

I test disponibili verificano soltanto struttura e mapping: non attestano correttezza o prestazioni del motore di ricerca. La prova in memoria usa dati sintetici e non produce statistiche sul corpus.

Il tentativo di login persistente GitHub CLI con le credenziali esistenti è stato rifiutato per mancanza dello scope `read:org`. L'accesso API è invece riuscito usando la stessa credenziale tramite `GH_TOKEN` limitato al processo, senza aggiungere scope e senza salvare il token nel repository. `gh auth login --web` rimane il comando standard per chi configura autonomamente GitHub CLI su un altro PC.

## Docker, memoria e stato finale

Il container del progetto usa il volume dedicato `homework5-joinable-table-search_esdata`. L'immagine scaricata è `docker.elastic.co/elasticsearch/elasticsearch:8.19.0`, digest `sha256:e1e66bfabae0fd03a0a36651a9bb198e7f061e0c99f457a6203b116e053e9cdb`.

Prima degli avvii sono stati verificati almeno 4 GiB liberi sull'host e almeno 4 GiB disponibili al motore Docker: 6,44 GiB liberi prima di Docker Desktop, 4,25 GiB liberi prima di Elasticsearch, 7,34 GiB disponibili al motore Docker. Il primo tentativo di avvio Elasticsearch è stato fermato dal controllo preventivo perché, dopo il download, risultavano solo 3,23 GiB liberi. La cache del filesystem WSL è stata sincronizzata e rilasciata prima del nuovo controllo; nessuna applicazione dell'utente è stata terminata. Queste operazioni riguardano il bootstrap, non un protocollo di benchmark.

Docker Desktop aveva riavviato automaticamente due container Elasticsearch 9.5.6 di altri progetti con policy `unless-stopped`. **Con autorizzazione esplicita dell'utente**, sono stati arrestati temporaneamente `elasticsearch` e `wikinews-search-engine-elasticsearch-1`, conservando entrambi i container e i rispettivi volumi `esdata` e `wikinews-search-engine_elasticsearch-data`. Restano arrestati al termine di M0. Per riutilizzare il vecchio container `elasticsearch`, liberare prima la porta 9200 arrestando il servizio di questo progetto con `docker compose stop elasticsearch`.

Tutte le verifiche di M0 sono completate. Dataset raw immutati; nessun preprocessing, indicizzazione o creazione di indici eseguiti. Le verifiche scientifiche di M1 e successive restano da svolgere.

## Ripetere la verifica del client

Con il servizio avviato, da PowerShell nella root:

```powershell
@'
from pathlib import Path
import yaml
from elasticsearch import Elasticsearch

settings = yaml.safe_load(Path('config/settings.yaml').read_text(encoding='utf-8'))
with Elasticsearch(settings['elasticsearch']['url'], request_timeout=30) as client:
    assert client.info()['version']['number'] == '8.19.0'
    health = client.cluster.health(wait_for_status='yellow', timeout='30s')
    assert not health['timed_out'] and health['status'] in {'green', 'yellow'}
    assert health['number_of_nodes'] == 1
    nodes = client.nodes.info(metric='jvm')['nodes']
    assert all(node['jvm']['mem']['heap_max_in_bytes'] == 2 * 1024**3 for node in nodes.values())
    print('Client collegato, versione e heap verificati; nessun indice creato.')
'@ | .\.venv\Scripts\python.exe -
```
