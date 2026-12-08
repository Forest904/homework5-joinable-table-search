# V2.1 — Persistenza sparsa e Table Explorer su fixture

8 dicembre 2026. **Gate fixture implementato e verificato; milestone V2.1 ancora aperta per pilot 10k e full.** Contratto: [PLAN_V2_1](../v2/PLAN_V2_1.md). Evidenza: [v2-1-fixture-summary.json](../../results/validation/v2-1-fixture-summary.json). Nessun cambiamento a normalizzazione, MergeList, test V1, indici o Parquet M2 reali.

## Cosa è disponibile

- Schema Arrow annidato esplicito, con tutte le colonne fisiche e sole celle presenti. Testo originale, coordinate, header, quattro categorie di testo e metadati/link tipizzati preservati; HTML lasciato nel raw.
- Builder streaming con writer annidato, batch/byte configurabili, manifest compatibile, output non sovrascritti e riuso senza decodifica raw. Catalogo e locator sono costruiti nello stesso flush dei row group.
- Audit completo dopo la rilettura: celle/metadati contro raw e tutti i campi M2 contro metriche ricalcolate dalle celle persistite. I conteggi V1 di estrazione non sono l'oracolo dell'audit. Un errore lascia artefatti diagnostici ma nessun manifest di successo.
- Catalogo DuckDB con filtro letterale case-insensitive, gruppi per contesto/source, paginazione e lookup per ID. Hash verificati all'apertura; identità dei file controllata prima/dopo le letture. Un locator invalido o un file cambiato dà errore, senza fallback.
- Anteprima locale separata `demo/explorer.py`, con pagine di righe/colonne e coordinate originali. Densificazione limitata al viewport; colonne prive di valori validi nascoste per default e riattivabili. Query grafica, ranking e join non sono ancora disponibili.

Moduli: `src/full_table_schema.py` (schema/proiezione/metriche), `src/full_tables.py` (writer, orchestrazione e audit), `src/table_catalog.py` (lettura). Nessuna nuova dipendenza.

## Preparare la sola fixture sintetica

Dalla root, con `.venv` esistente:

```powershell
.\.venv\Scripts\python.exe -m src.full_tables build --scope fixture --prepare-fixture-reference
.\.venv\Scripts\python.exe -m src.full_tables inspect --scope fixture
.\.venv\Scripts\python.exe -m src.full_tables validate --scope fixture
```

Il primo comando prepara **esplicitamente** un riferimento M2 della sola piccola fixture versionata, sotto `data/processed/v2/fixture-reference/`; non tocca `data/processed/m2/`. Senza il flag, un riferimento mancante è un errore. Il nuovo output è `data/processed/v2/v1/fixture/`, ignorato da Git. Nessun input fixture può puntare al raw/M2 reale o superare 8 MiB.

File prodotti: `full_tables.parquet`, `catalog.parquet`, `validation.json`, `manifest.json`. La fixture ha **3 tabelle, 5 colonne fisiche, 4 non vuote, 13 celle e 5 appartenenze distinte**; una quarta tabella è esclusa per coordinate duplicate come nel riferimento V1. Sono numeri sintetici, non statistiche o misure del corpus.

Un build riuscito legge il raw due volte (costruzione e audit). `validate` esegue un audit aggiuntivo con una sola passata e crea una directory diagnostica `_audit-*`, senza modificare i file promossi. `inspect` legge manifest/footer, non costruisce e dichiara che non ricalcola gli hash dei payload. Output incompatibili/incompleti non vengono sovrascritti: per una nuova esecuzione intenzionale usare `--output` con una directory nuova. I fingerprint dei byte eseguiti determinano il riuso; hash Git/LF e commit sono provenienza separata, per non invalidare il riuso quando gli stessi sorgenti vengono committati.

## Aprire l'anteprima

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/explorer.py --server.port 8502
```

Aprire <http://127.0.0.1:8502> e scegliere **fixture**. L'ascolto localhost e la configurazione Streamlit del progetto restano invariati. Il full è inizialmente selezionato: se manca il suo manifest compare un avviso, senza caricare la fixture automaticamente. La porta 8502 permette di mantenere distinta la demo V1 su 8501; nessun server è stato avviato in questo incarico.

Ricercare titolo, source o header; `%` e `_` sono caratteri letterali. Le tabelle vengono raggruppate per pagina e selezionate tramite ID. L'anteprima distingue header, cella assente, campo testo mancante e JSON null. Spazi e newline originali rimangono nei dati. I tempi di lettura dettagli sono distinti dalla preparazione/invio del viewport; non misurano il completamento del rendering browser.

La verifica UI usa Streamlit AppTest offline, non una prova visuale in browser sul corpus reale. Non sono stati misurati lookup Parquet contro raw o speedup.

## Verifiche e gate successivi

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_full_tables.py tests/test_table_catalog.py -q --tb=short
.\.venv\Scripts\python.exe -m pytest -m 'not integration' --tb=short --junitxml=results/validation/v2-1-fixture-pytest.xml
```

Nuovi test: 34 casi raccolti nei due moduli; attesi manuali, confronto con riferimenti M2 sintetici, quarantena di tutti gli ID duplicati, corruzioni raw/M2/catalogo, selezioni con offset originali, JSON/metadata incompatibili, budget, directory parziali e riuso. La fixture larga conserva 28.999 strutture colonna e solo cinque celle, senza materializzare 637.978 posizioni. Le integrazioni ES sono escluse intenzionalmente: nessun server o indice creato.

Ultima regressione dopo le modifiche finali: **196 superati, 6 integrazioni deselezionate, zero fallimenti/errori/saltati, 43,35 s**. `pip check` riuscito. Eseguiti anche build/validate/inspect/riuso della fixture locale e AppTest sull'artefatto locale reale, con tre tabelle mostrate. Il JUnit rimane locale e ignorato da Git; hash e provenienza sono nel riepilogo. La prima fixture prodotta durante lo sviluppo è conservata separatamente come `fixture-initial`, senza sovrascriverla; il run finale è in `fixture`.

**Prossimo gate, non eseguito:** pilot su 10.000 tabelle reali selezionate come M3, autorizzazione separata e almeno 4 GiB di RAM libera. Il comando predisposto è:

```powershell
# Eseguire soltanto dopo autorizzazione separata e controllo delle risorse.
.\.venv\Scripts\python.exe -m src.full_tables build --scope 10k --authorize-costly
```

Il comando verifica manifest/hash/schema M2, provenienza e hash della selezione M3. Usa gli offset full per estrarre un unico JSONL temporaneo; il reader V1 riporta poi gli offset originali. Batch 128/8 MiB stimati, limite riga 64 MiB, 100.000 colonne massime, DuckDB 512 MB/due thread, obiettivo RSS 2 GiB verificato ai checkpoint e budget disco iniziale 8 GiB. Sono parametri, non limiti RSS assoluti o prestazioni verificate. Percorsi e budget sono in `config/v2.yaml`.

Prima del full servono review del pilot, misure lookup/render/risorse previste dal piano e consenso esplicito distinto. Il full richiede `--pilot` verso un run 10k riconciliato con schema, codice, M2 e raw compatibili; il disco viene stimato dal picco campionato pilot con margine doppio e 10 GiB di riserva. Il flag tecnico non sostituisce il consenso umano. Nessun comando sample/10k/full è stato eseguito in questo incarico; nessun risultato di queste modalità è attestato dai test sintetici.
