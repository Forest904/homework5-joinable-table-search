# Homework 5 — Joinable Table Search

Progetto di gruppo per Ingegneria dei Dati. Implementazione esplicita di MergeList per trovare colonne con il massimo overlap di valori distinti nel dataset Mentor Tables. **Consegna: 13 dicembre 2026, ore 18:00.**

**Stato: M0 completata il 5 dicembre 2026.** Ambiente Python e dipendenze verificati, Elasticsearch 8.19.0 avviato e primo commit pubblicato su GitHub. Parsing, indicizzazione, algoritmo, benchmark e demo devono ancora essere implementati. Evidenze in [docs/environment.md](docs/environment.md).

## Documenti di riferimento

- [PRD.md](PRD.md): requisiti, architettura, criteri di accettazione e grafici G01–G08.
- [ROADMAP.md](ROADMAP.md): milestone e checklist.
- [AGENTS.md](AGENTS.md): istruzioni per Codex e gli agenti AI.
- [docs/architecture.md](docs/architecture.md), [docs/dataset.md](docs/dataset.md), [docs/experimental_protocol.md](docs/experimental_protocol.md), [docs/decisions.md](docs/decisions.md).
- `docs/references/`: materiali locali del corso e README del dataset; non pubblicare le slide del corso senza autorizzazione.

## 1. Dataset (già disponibile in locale)

I dati Mentor sono già stati scaricati manualmente e inseriti in `data/raw/`, come confermato dal gruppo. Il 5 dicembre 2026 è stata verificata la presenza di `tables.json` (15.278.412.180 byte), `bicolumnsAll.json` e `bicolumnsTyped.json`. L'inventario completo è in [docs/dataset.md](docs/dataset.md). Non serve ripetere il download.

Il corpus previsto per il progetto è **Tables**; la disponibilità dei file BiColumns non cambia la loro priorità opzionale (P2). Secondo il README Mentor, Tables contiene circa 550.000 tabelle Wikipedia in JSON Lines: il conteggio e il formato dei file locali devono ancora essere verificati in M1, insieme a schema, integrità e hash.

La configurazione iniziale `config/settings.yaml` indica ancora `data/raw/tables.jsonl`, mentre il file presente è `data/raw/tables.json`: allineare `dataset.raw_path` al percorso effettivo prima di eseguire la futura pipeline, senza rinominare o modificare gli originali. Non caricare il dataset completo in memoria.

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

I test iniziali verificano soltanto la struttura e il mapping, non MergeList. I moduli segnaposto non sono eseguibili come pipeline. Quando saranno presenti test di integrazione Elasticsearch, `-m "not integration"` selezionerà i soli test offline.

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

## 4. Primo task con Codex

Aprire la root in Codex, fargli leggere AGENTS, PRD e ROADMAP. I dati sono già presenti: il prossimo task sui dati è **M1 — Dataset discovery**, partendo da `data/raw/tables.json`. Richiedere l'ispezione dei record reali e l'allineamento del percorso in configurazione, non l'implementazione anticipata dell'indice. Per aprire il notebook: `jupyter lab`.

## 5. Struttura del lavoro

`src/`: reader, preprocessing, estrazione, indice, MergeList, baseline. `analysis/`: notebook e produzione statistiche. `tests/`: test offline e integrazione. `experiments/`: query e protocolli eseguibili. `results/`: statistiche, misure e figure. `demo/`: interfaccia Streamlit. I moduli e i notebook iniziali sono segnaposto espliciti.

Grafici previsti: righe per tabella, colonne per tabella, nulli, cardinalità, unicità, lunghezze posting list, valori più frequenti, righe vs cardinalità. Salvare SVG e PNG in `results/figures/`; nessun risultato simulato deve essere presentato come reale.

## 6. Git

Il repository pubblico è [lucese001/homework5-joinable-table-search](https://github.com/lucese001/homework5-joinable-table-search), branch `main`. Il primo commit `7ec1db4` è stato pubblicato e verificato il 5 dicembre 2026. Da un altro PC usare il clone:

```bash
git clone https://github.com/lucese001/homework5-joinable-table-search.git
cd homework5-joinable-table-search
```

Verificare `git status` prima di ogni commit: dataset, credenziali, ambiente virtuale e materiali didattici locali devono restare esclusi. Usare branch per task e pull request.
