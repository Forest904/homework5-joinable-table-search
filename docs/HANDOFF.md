# Passaggio V1 → discussione V2

Stato del 8 dicembre 2026. Leggere prima AGENTS.md, PRD.md e ROADMAP.md, poi questo documento. Baseline pubblicata: branch `m1-dataset-discovery`, commit `d8e5bce6985244af375916150060ec523954fc26`. Queste nuove istruzioni M7 devono essere pubblicate prima che una chat remota possa leggerle. Verificare sempre `git rev-parse HEAD` e `git status --short`: il branch può avanzare.

## Stato reale

M0–M4 complete. M5 ha 30 query reali e 300 coppie top-10 preparate, 100 doppie; 400 giudizi iniziali assegnati 134/133/133. Mancano giudizi, spareggi, campagna estesa e figure finali. Pilot su una query senza match: non dimostra uno speedup generale. Non rilanciare la preparazione. M6 ha l'app di ricerca, ma non slide, prova di esposizione o selezione di query dimostrative. La V1 tecnica non equivale a consegna scientifica completa.

Ultima suite M6 locale: 168 superati, incluse sei integrazioni, il 7 dicembre. Sono esiti storici, non prove eseguite nel cloud. La verifica M7 da checkout separato è in `docs/codex_browser.md`.

## Percorso di lettura e funzionamento

1. `docs/dataset.md` e `docs/processing.md`: provenienza, schema, normalizzazione e risultati M2. JSONL letto in streaming; colonne trasformate in insiemi distinti. `columns.parquet` conserva i valori, non l'allineamento delle righe; `tables.parquet` conserva metadati e diagnostici, non tutte le celle. Gli originali rimangono in raw.
2. `docs/architecture.md` e `docs/search.md`: `src/postings.py` recupera tutte le posting list esatte con un PIT per query e paginazione. `src/mergelist.py` conta in Python e usa heapq per il ranking deterministico; `src/brute_force.py` confronta direttamente gli insiemi, indipendentemente da Elasticsearch. Nessun filtro per frequenza.
3. `docs/validation.md`: attesi manuali, confronti differenziali, errori, Unicode e oltre 10.000 hit. I test provano proprietà e casi verificati, non utilità semantica globale.
4. `docs/experimental_protocol.md` e `docs/m5_results.md`: selezione, esclusione dell'intera tabella sorgente, almeno 20 candidate positive, annotazioni e limiti. La soglia riguarda le candidate della query, non la df di ogni singolo valore.
5. `docs/demo.md`: `demo/app.py` → `src/demo_search.py` → `rank_all`. Input manuale un valore per riga, tutti i risultati positivi, dettagli progressivi ed export. Non si può identificare una colonna sorgente dai soli valori se più colonne coincidono. La top-10 rimane il contratto M5; il ranking completo usa memoria proporzionale alle candidate.
6. `docs/decisions.md`, `docs/artifacts.md`, `docs/V2_BACKLOG.md` e `docs/codex_browser.md`: scelte, disponibilità dei file, questioni aperte e avvio della nuova conversazione.

## Confini del prossimo lavoro

Discutere la V2 senza implementarla finché l'utente non sceglie un intervento. Non cambiare contratti, normalizzazione, ground truth, backend o risultati storici per comodità. Non rigenerare M2, non reindicizzare, non lanciare benchmark costosi, non pubblicare dati o credenziali. Le richieste esplicite dell'utente stabiliscono il successivo scope; AGENTS.md rimane vincolante.

Per un intervento approvato: dichiarare file e incompatibilità, aggiungere test pertinenti, registrare esiti effettivi e limiti, aggiornare roadmap e decisioni. Preservare manifest storici: misure nuove richiedono provenienza e commit nuovi. I comandi locali completi restano nel README e nelle guide di milestone.
