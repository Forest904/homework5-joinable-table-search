# Registro decisioni

| Data | Decisione | Stato / motivazione |
|---|---|---|
| 2026-12-05 | Python, Parquet, DuckDB, Pytest, Jupyter/Matplotlib, Streamlit, Docker Compose | Confermati dal gruppo |
| 2026-12-05 | Elasticsearch + MergeList esplicito Python | Utilizzo confermato dal gruppo nella richiesta di aggiornamento di M0; non serve un'ulteriore conferma |
| 2026-12-05 | Layout e mapping iniziali; Elasticsearch 8.19.0, heap 2 GB | Proposte di bootstrap da verificare su ambiente locale |
| 2026-12-05 | Semantica baseline e normalizzazione del PRD | Proposte da validare in M1 |

## 2026-12-05 — Utilizzo di Elasticsearch confermato (M0)

- **Fonte e motivazione:** nella richiesta di aggiornamento della roadmap, il gruppo conferma di sapere già di poter utilizzare Elasticsearch e chiarisce che non serve chiedere ulteriore conferma.
- **Alternativa superata:** mantenere l'adozione del backend in attesa di conferma e prevedere il passaggio a Lucene diretto in caso di diniego.
- **Conseguenze:** rimosso il vincolo di approvazione da M0 e dai documenti collegati. Restano invariati MergeList esplicito in Python, matching esatto e recupero completo delle posting list tramite un'interfaccia separata dal backend. La conferma non attesta l'avvio o la verifica tecnica dell'ambiente.

## 2026-12-05 — Attività residue di M0

- **Fonte e motivazione:** nella richiesta di aggiornamento di `ROADMAP.md`, il gruppo limita le attività residue di M0 al primo commit su GitHub e alla verifica dell'ambiente di sviluppo, installando quanto manca.
- **Alternativa superata:** mantenere revisione dei documenti e definizione di convenzioni/responsabili come attività obbligatorie aggiuntive per chiudere M0.
- **Conseguenze:** M0 mantiene aperte soltanto la creazione e pubblicazione del primo commit e la preparazione/verifica dell'ambiente. Revisione e organizzazione del lavoro restano attività di collaborazione continua. Commit, pubblicazione, installazioni e verifiche tecniche non sono dichiarati eseguiti da questo aggiornamento documentale.

## 2026-12-05 — Ambiente Python e pubblicazione M0

- **Decisione e fonte:** il gruppo ha richiesto l'implementazione del piano M0 con Python 3.12 e `.venv`, GitHub CLI e nuovo repository pubblico `lucese001/homework5-joinable-table-search`.
- **Motivazione e alternative:** un interprete dedicato evita di modificare Thonny o Anaconda; l'alternativa Conda non è stata scelta. I vincoli diretti restano in `requirements.txt` e la risoluzione effettiva Windows/Python 3.12 è salvata in `requirements-lock.txt` per riproducibilità.
- **Conseguenze:** installati Python 3.12.10 e GitHub CLI 2.106.1; dipendenze e test di bootstrap verificati. Il lock non è dichiarato compatibile con altre piattaforme. Repository pubblico creato e primo commit `7ec1db4` pubblicato con hash locale/remoto riconciliato. Nessuna modifica ad API, algoritmi o dati raw. Elasticsearch 8.19.0 verificato con heap 2 GB, loopback, cluster green, HTTP 200 e client Python 8.19.3. Evidenze e limiti in `docs/environment.md`; M0 completata.

## 2026-12-05 — Arresto temporaneo dei container preesistenti

- **Decisione e fonte:** l'utente ha autorizzato esplicitamente l'arresto temporaneo di `elasticsearch` e `wikinews-search-engine-elasticsearch-1`, conservando container e volumi.
- **Motivazione e alternativa:** i due servizi di altri progetti occupavano circa 5,6 GiB e le porte 9200/9201; mantenerli attivi avrebbe rinviato la verifica del servizio M0 per insufficienza di memoria e conflitto sulla porta 9200.
- **Conseguenze:** arrestati entrambi senza cancellare container, dati o volumi. Il servizio di questo progetto usa un volume dedicato e la porta loopback 9200. I due servizi precedenti restano arrestati; non riavviarli automaticamente mentre tale porta e le risorse sono utilizzate da M0.

Aggiungere nuove decisioni con motivazione, alternative, conseguenze e riferimento al task/PR.
