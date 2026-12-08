# Homework 5 — Joinable Table Search

Progetto di gruppo per Ingegneria dei Dati. Implementazione esplicita di MergeList per trovare colonne con il massimo overlap di valori distinti nel dataset Mentor Tables. **Consegna: 13 dicembre 2026, ore 18:00.**

**Stato aggiornato all'8 dicembre 2026:** M0–M4 complete; preparazione M5 revisionata, annotazioni e campagna estesa ancora attese. App M6 implementata: ultima suite locale 168 test superati, incluse sei integrazioni; slide e prova ancora aperte. Le 550.271 tabelle M2 hanno prodotto 2.469.387 colonne, di cui 2.355.380 non vuote indicizzate; dati e normalizzazione conservati. M7 prepara verifica e passaggio alla discussione V2 nel browser, senza implementare la V2 o dichiarare conclusa la valutazione scientifica.

**Per una nuova chat Codex nel browser:** seguire [docs/codex_browser.md](docs/codex_browser.md), leggere [docs/HANDOFF.md](docs/HANDOFF.md) e usare il [prompt di discussione](docs/prompts/V2_DISCUSSION.md). Inventario in [docs/artifacts.md](docs/artifacts.md), opzioni aperte in [docs/V2_BACKLOG.md](docs/V2_BACKLOG.md). Sono disponibili fixture e test offline; corpus, indici e pacchetti annotatori restano sul PC. Pubblicazione dei nuovi file e attivazione dell'ambiente nell'account sono ancora necessarie.

## Documenti di riferimento

**App di ricerca M6 disponibile:** aprire <http://127.0.0.1:8501> se il server è attivo. Per avviarla dalla root:

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/app.py
```

Inserire un valore per riga e premere Cerca: tutti i risultati positivi sono consultabili a pagine, con valori condivisi/dettagli su richiesta ed export CSV/JSON. Full predefinito; fixture sintetica offline selezionabile esplicitamente. App locale senza plugin; istruzioni e limiti in [docs/demo.md](docs/demo.md). M5 continua a valutare solo top-10; annotazione e query preparate non sono ancora integrate nell'interfaccia. Slide e query dimostrative M6 restano da completare.

**M5, run dell'utente revisionato il 7 dicembre:** preparazione conclusa, 30 query × top-10, tutte con almeno 25 candidate esterne alla tabella sorgente; pacchetti annotatori 134/133/133 disponibili in `results/benchmarks/raw/m5/v1/annotations/`. Aprire il proprio HTML e compilare una copia del CSV corrispondente; distribuire solo quei due file al relativo annotatore. Pilot e copie BF verificati, con limite del caso senza match nel 10k. Nessun giudizio umano o benchmark esteso ancora acquisito. Dettagli e posizioni dei file in [docs/m5_results.md](docs/m5_results.md). **Non rilanciare lo script sul run concluso.** Comando storico eseguito dall'utente:

```powershell
.\analysis\run_m5_preparation.ps1 -AuthorizeCostly
```

Lo script ha conservato M2 e gli indici esistenti, preparando pacchetti, copie esatte 10k/100k per BF e un pilot di una query sul 10k. Non ha avviato la campagna estesa. Regole, riservatezza del ranking, importazione giudizi e limiti in [docs/experimental_protocol.md](docs/experimental_protocol.md).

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

La suite comprende 48 test M0–M2, 29 test M3 e 55 nuovi M4: **132 superati**, nessun fallimento, errore o test saltato nella verifica con integrazioni abilitate. `-m "not integration"` seleziona 127 offline e deseleziona cinque integrazioni. Per riprodurre la verifica completa, avviare Elasticsearch e attendere il recupero degli shard, poi:

```powershell
$env:M3_INTEGRATION_URL = 'http://localhost:9200'
.\.venv\Scripts\python.exe -m pytest --tb=short --junitxml=results/validation/m4-pytest.xml
```

Senza variabile le integrazioni sono dichiarate saltate; il confronto reale richiede anche il campione Parquet M2 e l'indice M3 sample compatibili, mai rigenerati automaticamente. I test live creano nuovi piccoli indici sintetici isolati, conservati senza cancellazione automatica; non occorre ripeterli per consultare i risultati. Comandi, copertura, prima prova fallita durante startup e riepilogo verificabile in [docs/validation.md](docs/validation.md) e [m4-summary.json](results/validation/m4-summary.json).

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
