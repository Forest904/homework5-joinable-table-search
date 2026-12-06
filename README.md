# Homework 5 — Joinable Table Search

Progetto di gruppo per Ingegneria dei Dati. Implementazione esplicita di MergeList per trovare colonne con il massimo overlap di valori distinti nel dataset Mentor Tables. **Consegna: 13 dicembre 2026, ore 18:00.**

**Stato: M0–M3 completate; full M3 revisionato il 6 dicembre 2026.** Tutte le 550.271 tabelle M2 sono state accettate: 2.469.387 colonne, di cui 2.355.380 non vuote, ora indicizzate in Elasticsearch. Parquet, aggregati e G01–G07 rimangono immutati. MergeList e Brute Force coincidono nelle 8 query full (40 confronti sui cinque scope); validazione sistematica, benchmark e demo restano nelle milestone successive. Evidenze in [docs/environment.md](docs/environment.md), [docs/dataset.md](docs/dataset.md), [docs/processing.md](docs/processing.md) e [docs/search.md](docs/search.md).

## Documenti di riferimento

- [PRD.md](PRD.md): requisiti, architettura, criteri di accettazione e grafici G01–G08.
- [ROADMAP.md](ROADMAP.md): milestone e checklist.
- [AGENTS.md](AGENTS.md): istruzioni per Codex e gli agenti AI.
- [docs/architecture.md](docs/architecture.md), [docs/dataset.md](docs/dataset.md), [docs/processing.md](docs/processing.md), [docs/experimental_protocol.md](docs/experimental_protocol.md), [docs/decisions.md](docs/decisions.md).
- `docs/references/`: materiali locali del corso e README del dataset; non pubblicare le slide del corso senza autorizzazione.

## 1. Dataset (già disponibile in locale)

I dati Mentor sono stati scaricati manualmente il **4 dicembre 2026** come archivi `.tar.gz`, poi estratti con **WinRAR** e inseriti in `data/raw/`, come confermato dal gruppo. Il 5 dicembre 2026 è stata verificata la presenza di `tables.json` (15.278.412.180 byte), `bicolumnsAll.json` e `bicolumnsTyped.json`. L'inventario completo è in [docs/dataset.md](docs/dataset.md). Non serve ripetere il download.

Il corpus previsto per il progetto è **Tables**; la disponibilità dei file BiColumns non cambia la loro priorità opzionale (P2). Secondo il README Mentor, Tables contiene circa 550.000 tabelle Wikipedia. M1 ha contato **550.271 righe fisiche** e calcolato lo SHA-256 dell'intero file; M2 ha decodificato e accettato tutte le righe, confermando lo stesso hash e l'unicità degli ID. Nessun record escluso e nessuna violazione degli invarianti rilevata. I risultati campionari M1 restano separati dalle statistiche globali M2.

La configurazione `config/settings.yaml` indica `data/raw/tables.json`. Non rinominare o modificare gli originali, né caricare il dataset completo in memoria.

```text
data/
  raw/          # dataset originale locale (escluso da Git)
  processed/    # Parquet generati (esclusi da Git)
  synthetic/    # piccole fixture e ground truth versionabili
```

## 2. Ambiente Python

Ambiente previsto per M0: **Windows 11 x64 e Python 3.12**, con `.venv` dedicato al progetto. Python 3.12.10 è stato installato per l'utente corrente senza modificare Thonny o Anaconda. Eseguire i comandi dalla root; usare esplicitamente l'interprete di `.venv` evita di richiamare il Python di Thonny presente nel PATH. Stato delle verifiche e versioni: [docs/environment.md](docs/environment.md).

```powershell
# Solo se .venv non esiste ancora:
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest tests/test_bootstrap.py
.\.venv\Scripts\python.exe -m pytest
```

`requirements-lock.txt` contiene 119 versioni esatte, risolte e verificate su Windows 11 x64 con Python 3.12.10, incluse dipendenze specifiche di Windows. `requirements.txt` conserva i vincoli delle dipendenze dirette; su altre piattaforme usare questi vincoli in un ambiente separato e verificarne la risoluzione, senza considerare il lock Windows già validato altrove.

La suite comprende 48 test M0–M2 e 29 test M3: **77 superati**, nessuno saltato nel run con integrazione Elasticsearch esplicitamente abilitata. La validazione sistematica M4 resta da eseguire. `-m "not integration"` seleziona i test offline; impostare `M3_INTEGRATION_URL` per eseguire il test reale isolato, altrimenti viene dichiarato saltato.

## 3. Elasticsearch locale

Copiare `.env.example` in `.env` (`cp .env.example .env` oppure `Copy-Item .env.example .env` in PowerShell).

Prima dell'avvio verificare almeno **4 GiB di RAM libera sul PC** e almeno **4 GiB disponibili al motore Docker**. Avviare Docker Desktop se fermo; con memoria insufficiente liberare risorse prima di procedere, senza cambiare automaticamente l'heap previsto di 2 GB.

```bash
docker compose config
docker compose up -d --wait --wait-timeout 180 elasticsearch
docker compose ps
curl http://localhost:9200/_cluster/health
```

Configurazione di sviluppo a singolo nodo, senza autenticazione, porta pubblicata solo su loopback. Non esporre in rete. Verificati server 8.19.0, client Python 8.19.3 e heap 2 GB: container `healthy`, cluster `green`, HTTP 200. La verifica M0 non ha creato indici. Heap configurabile da `.env`; aumentarlo solo se la RAM disponibile lo consente. `docker compose down` arresta il servizio preservando il volume dati; non usare `down -v` salvo reset intenzionale.

## 4. Discovery M1

La discovery streaming in `src/discovery.py` dispone di campionamento a seed fisso, controlli di memoria, hash e aggregazioni DuckDB. La scansione completa è stata eseguita dall'utente e revisionata: 200 record estratti sull'intero file, seed 42, 934 colonne (876 non vuote). Manifest, selezione del campione e aggregati sono stati riconciliati senza rileggere il corpus completo. Non serve ripetere la scansione; per riusare gli artefatti compatibili, dalla root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m src.discovery --config config/settings.yaml --full-scan
```

Non richiede Elasticsearch. Gli output sono `results/statistics/discovery-full.json` e il campione locale `data/processed/discovery/full-sample.jsonl`. Se parametri, metadati del raw, codice o campione non coincidono con il manifest, il comando avvia una nuova scansione completa: usarlo solo quando occorre rigenerare gli artefatti. La scansione conta e calcola l'hash di tutti i byte, ma decodifica soltanto il campione: non certifica la validità JSON di ogni record.

Per ripetere il controllo limitato: stesso comando senza `--full-scan`. Gli artefatti compatibili vengono riutilizzati. Parametri, limiti e interpretazione delle stime sono in [docs/dataset.md](docs/dataset.md).

Il notebook `analysis/01_dataset_exploration.ipynb` legge questi artefatti, preferendo il campione completo se disponibile, senza avviare altre scansioni. Le 8 celle di codice sono state eseguite con `.venv`, inclusi outlier e confronto con il prefisso. Aprirlo con `.\.venv\Scripts\jupyter.exe lab`. Le anteprime reali della copia eseguita restano locali ed escluse da Git. Fixture sintetiche e test della discovery sono separati dai dati reali.

## 5. Processing e statistiche M2

Il run completo eseguito dall'utente è stato revisionato il **6 dicembre 2026**: 550.271 tabelle accettate, **2.469.387 colonne** (114.007 vuote), **25.174.440 appartenenze valore-colonna distinte** e **9.357.185 valori unici**. ID unici, zero esclusioni e zero violazioni degli invarianti; nessun valore normalizzato supera 32.766 byte UTF-8 (massimo 12.705). G01–G07 sono in `results/figures/m2/full/`; `analysis/02_dataset_statistics.ipynb` legge gli artefatti esistenti, preferendo il corpus completo. Il campione M1 è conservato separatamente.

Per riusare i risultati compatibili del campione, dalla root:

```powershell
.\.venv\Scripts\python.exe -m src.pipeline --mode sample
.\.venv\Scripts\python.exe -m analysis.generate_statistics --mode sample
```

Il run completo è già disponibile e non va ripetuto. Per verificarne il riuso, lo script esegue preprocessing e profiling in sequenza, riutilizzando gli artefatti compatibili e fermandosi se un comando fallisce:

```powershell
.\analysis\run_m2_full.ps1
```

Comandi equivalenti, file prodotti, schemi, esclusioni, risorse ed errori sono documentati in [docs/processing.md](docs/processing.md). Output: `data/processed/m2/v1/full/manifest.json` e `results/statistics/m2/full/summary.json`; riepilogo versionabile `results/statistics/m2-full.json`. Tempi osservati: circa 14,43 minuti di preprocessing e 84,71 minuti di profilazione/figure, con picchi di working set di circa 1.252 e 915 MiB; singolo run con I/O non controllato, non benchmark. Nessun indice creato. Gli artefatti compatibili sono riusati senza una nuova elaborazione; quelli incompatibili/incompleti non vengono sovrascritti.

## 6. Struttura del lavoro

`src/`: discovery, reader, preprocessing, estrazione, pipeline Parquet, indice, MergeList, baseline. `analysis/`: notebook e produzione statistiche. `tests/`: test offline e integrazione. `experiments/`: query e protocolli eseguibili. `results/`: statistiche, misure e figure. `demo/`: interfaccia Streamlit. Discovery, processing/profiling, ricerca e indicizzazione sugli scope M3 verificati sono operativi; notebook delle milestone successive restano segnaposto espliciti.

## 7. Ricerca M3 progressiva

PRD §3.3, ROADMAP in quattro sottofasi e AGENTS integrati dal pacchetto aggiornato senza rimuovere i risultati M1/M2. Nessun dato M2 o regola di normalizzazione rigenerato/modificato. MergeList conta in Python e usa `heapq.nsmallest`; Elasticsearch recupera tutte le pagine di ID sul medesimo PIT. Brute Force calcola intersezioni indipendenti.

Run piccoli verificati e riutilizzabili senza ricaricamento:

```powershell
.\.venv\Scripts\python.exe -m src.m3 --scope fixture --page-size 2
.\.venv\Scripts\python.exe -m src.m3 --scope sample --page-size 17
```

Fixture: 4 documenti, 8 query verificate. Campione reale M1: 876 documenti, 8 query verificate; frequenze `Turnout=131`, `Majority=96`, `Swing=45`, `—=23`. Zero discrepanze con Brute Force, zero campi ignorati o errori bulk irrisolti. Scope sample = 200 tabelle, non 10k o corpus completo.

Run progressivi **10k e 100k eseguiti personalmente dall'utente e revisionati il 6 dicembre 2026**: rispettivamente 42.704 e 430.471 documenti, 8 query per scope senza discrepanze con Brute Force, zero campi ignorati/errori irrisolti/retry. Per `Turnout + Majority`, il 100k legge tutte le 104.134 posting e conta 63.537 candidati prima del top-k. Frequenze esatte/paginate e log telemetrici riconciliati. I tempi osservati non sono benchmark controllati.

Il full è stato eseguito personalmente dall'utente con `.\analysis\run_m3_scope.ps1 -Scope full -AuthorizeCostly` e revisionato il 6 dicembre 2026. L'indice `mentor-m3-full-v1` contiene **2.355.380 documenti**, escludendo le 114.007 colonne vuote; zero errori bulk, retry o valori ignorati. Conteggi e frequenze verificate coincidono con M2 e con gli ID effettivamente paginati. Caricamento e riconciliazione: 407,32 s; 8 query full, zero discrepanze con Brute Force. M3 è completata. I manifest `results/benchmarks/mentor-m3-full-v1-{index,smoke}.json` consentono il riuso compatibile: non occorre ripetere il run. Istruzioni, telemetria e limiti in [docs/search.md](docs/search.md). Nessun dato M2 rigenerato o indice cancellato.

Grafici previsti: righe per tabella, colonne per tabella, nulli, cardinalità, unicità, lunghezze posting list, valori più frequenti, righe vs cardinalità. Salvare SVG e PNG in `results/figures/`; nessun risultato simulato deve essere presentato come reale.

## 6. Git

Il repository pubblico è [lucese001/homework5-joinable-table-search](https://github.com/lucese001/homework5-joinable-table-search), branch `main`. Il primo commit `7ec1db4` è stato pubblicato e verificato il 5 dicembre 2026. Da un altro PC usare il clone:

```bash
git clone https://github.com/lucese001/homework5-joinable-table-search.git
cd homework5-joinable-table-search
```

Verificare `git status` prima di ogni commit: dataset, credenziali, ambiente virtuale e materiali didattici locali devono restare esclusi. Usare branch per task e pull request.
