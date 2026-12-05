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
| Elasticsearch | Previsto 8.19.0, heap 2 GB, accessibile solo su loopback; avvio da verificare |
| RAM fisica visibile al sistema | 15.898.288 KiB (circa 15,16 GiB) |

Python è stato installato con `winget install --id Python.Python.3.12 --exact --source winget --scope user --silent`. Thonny e Anaconda sono stati mantenuti. GitHub CLI è stato installato con `winget install --id GitHub.cli --exact --source winget --silent`.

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
| `gh api user --jq .login` | `lucese001`, usando l'autenticazione già disponibile in Git Credential Manager |
| Repository e primo push | Repository pubblico `lucese001/homework5-joinable-table-search`, branch `main`; commit `7ec1db4628cb43eda8e9f44172e392bca9bc6853` identico in locale e remoto |
| Controllo dei 47 file del primo commit | Esclusi raw, `.env`, `.venv`, materiali del corso e artefatti voluminosi; nessun pattern di credenziali rilevato |

I test disponibili verificano soltanto struttura e mapping: non attestano correttezza o prestazioni del motore di ricerca. La prova in memoria usa dati sintetici e non produce statistiche sul corpus.

Il tentativo di login persistente GitHub CLI con le credenziali esistenti è stato rifiutato per mancanza dello scope `read:org`. L'accesso API è invece riuscito usando la stessa credenziale tramite `GH_TOKEN` limitato al processo, senza aggiungere scope e senza salvare il token nel repository. `gh auth login --web` rimane il comando standard per chi configura autonomamente GitHub CLI su un altro PC.

## Verifiche ancora aperte

- Risolvere il conflitto con i container Elasticsearch preesistenti, conservandone dati e volumi, e verificare nuovamente la memoria prima di avviare il servizio di questo progetto.
- Verificare versione e stato HTTP del server e collegamento tramite client Python, senza creare indici.

L'avvio Docker/Elasticsearch richiede almeno 4 GiB liberi sull'host e almeno 4 GiB disponibili al motore Docker. Dopo che l'utente ha liberato memoria, sono stati rilevati 6,44 GiB liberi prima di avviare Docker Desktop. Il motore ha poi riavviato automaticamente due container Elasticsearch 9.5.6 di altri progetti, con policy `unless-stopped`: `elasticsearch` (porta 9200 occupata, circa 4,2 GiB usati) e `wikinews-search-engine-elasticsearch-1` (porta 9201, circa 1,4 GiB usati). La RAM libera sull'host è scesa sotto 1 GiB. È stata richiesta una decisione sull'arresto temporaneo dei due container; nessun container o volume è stato cancellato e l'Elasticsearch 8.19.0 di questo progetto non è ancora stato avviato.
