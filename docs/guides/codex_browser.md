# Sviluppo e test offline nel cloud

Leggere [AGENTS](../../AGENTS.md) e [STATE](../v2/STATE.md). Usare `main` aggiornato, Python **3.12** e il solo `requirements.txt`. I vecchi handoff M7 e prompt di discussione non sono istruzioni di setup.

Per preparare un ambiente Linux di test:

```bash
bash scripts/setup_codex.sh
```

Lo script crea `.venv-codex`, installa i requirements, esegue `pip check` e Pytest senza integrazioni. Non avvia app, Docker, elaborazioni dei dati o indicizzazioni. Le versioni provengono dall'ambiente Windows; installazione e compatibilità Linux restano da verificare. In caso di errore riportarlo, senza dichiarare il setup completato.

Per aprire l'app reale seguire soltanto [Avvio V2](quickstart.md), inclusa la lista degli artefatti. L'unico entrypoint è `demo/explorer.py`; non esiste una demo V1 alternativa. Le fixture versionate consentono i test offline, non sostituiscono il full nell'app.

Il localhost del cloud non raggiunge il PC del proprietario. Un clone non include Parquet e volume Elasticsearch: non scaricare soltanto i file M2 e non ricostruire automaticamente gli artefatti. Con dati mancanti dichiarare il blocco e ottenere dal gruppo i pacchetti compatibili. Il funzionamento dei test offline non dimostra quello della ricerca live.
