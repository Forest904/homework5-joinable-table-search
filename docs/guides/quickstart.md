# Avvio rapido locale

Eseguire i comandi dalla root. La V1 funziona con Python 3.12; il lock verificato è Windows/Python 3.12.10. L’Explorer V2 è implementato: [uso e verifiche correnti](results_join.md). Lo [stato operativo](../v2/STATE.md) riporta i gate ancora aperti.

## Checkout e Python

```bash
git clone https://github.com/lucese001/homework5-joinable-table-search.git
cd homework5-joinable-table-search
```

Se `.venv` esiste, riusarlo. Solo per una nuova installazione Windows:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

Il lock contiene 119 versioni Windows; `requirements.txt` contiene i vincoli diretti. Per il workflow Linux offline vedere [Codex browser](codex_browser.md) e `requirements-codex.txt`, senza assumere già verificata una nuova installazione.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -m "not integration" --tb=short
```

Ultima regressione V2.3 revisionata: 240 casi offline superati; le integrazioni sono escluse dal comando. I risultati storici delle singole milestone restano nelle guide e nei riepiloghi originali; questo comando non avvia servizi, scarica il corpus o ricrea gli indici.

## App senza Elasticsearch

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/app.py
```

Aprire <http://127.0.0.1:8501> e selezionare **Fixture sintetica (offline)**. Provare `Roma` e `Milano` come due righe. È una fixture dichiarata, non un risultato reale del corpus. La ricerca parte solo premendo Cerca. [Guida demo](demo.md).

## Ricerca sul corpus locale esistente

Un clone non include raw, Parquet o volume Elasticsearch: verificare prima l'[inventario](../artifacts.md), senza ricostruire gli artefatti mancanti. Se il servizio è fermo, il suo avvio è un'azione esplicita dell'utente, non parte dei test offline o dell'app.

Per un avvio locale intenzionale: configurazione privata da `.env.example` se necessaria, almeno 4 GiB liberi sull'host e al motore Docker; non avviare altri container o modificare automaticamente l'heap di 2 GB.

```powershell
# Solo se .env non esiste: Copy-Item .env.example .env
docker compose config --quiet
docker compose up -d --wait --wait-timeout 180 elasticsearch
docker compose ps
```

La porta Elasticsearch è vincolata al loopback. Non usare reset del volume o reindicizzazione per avviare la demo. Per verifiche e contratti vedere [ricerca M3](../v1/search.md); le istruzioni di run storico in quella guida non sono comandi di avvio rapido.

Le integrazioni Pytest sono una verifica distinta: richiedono servizio e artefatti compatibili e alcune creano indici sintetici isolati, conservati. Eseguirle solo nel relativo incarico:

```powershell
$env:M3_INTEGRATION_URL = 'http://localhost:9200'
.\.venv\Scripts\python.exe -m pytest --tb=short
```

La suite offline non dimostra lo stato live dell'indice o le prestazioni sul full. Le copie eseguite dei notebook e i report grezzi restano locali. JupyterLab si avvia con `.\.venv\Scripts\jupyter.exe lab`; i notebook devono leggere artefatti già prodotti.

La configurazione `.devcontainer/devcontainer.json` preesistente usa Python 3.11 e un avvio automatico Streamlit con opzioni diverse da questa guida: non è l'ambiente Python 3.12 verificato. Non è stata modificata o eseguita nel riordino V2.0.
