# V2.1 — Persistenza sparsa e Table Explorer su fixture

**Per avviare un clone usare [Avvio V2](quickstart.md), non i builder di questa pagina.** Questo documento conserva implementazione e verifiche V2.1. I comandi di costruzione/audit sotto sono riproduzioni storiche e richiedono un incarico esplicito; non sono prerequisiti per visualizzare il pacchetto full già prodotto. Il workflow attuale è in [Risultati e join](results_join.md).

8 dicembre 2026. **Fixture, pilot 10k e full costruiti e riconciliati; prova visuale confermata dall’utente il 9 dicembre dopo la correzione della ricerca catalogo vuota. La misura numerica del rendering browser resta aperta. Per selezione grafica e ranking vedere la [guida V2.2](query_builder.md).** Contratto: [PLAN_V2_1](../v2/PLAN_V2_1.md). Evidenza: [v2-1-fixture-summary.json](../../results/validation/v2-1-fixture-summary.json). Nessun cambiamento a normalizzazione, MergeList, test V1, indici o Parquet M2 reali.

## Cosa è disponibile

- Schema Arrow annidato esplicito, con tutte le colonne fisiche e sole celle presenti. Testo originale, coordinate, header, quattro categorie di testo e metadati/link tipizzati preservati; HTML lasciato nel raw.
- Builder streaming con writer annidato, batch/byte configurabili, manifest compatibile, output non sovrascritti e riuso senza decodifica raw. Catalogo e locator sono costruiti nello stesso flush dei row group.
- Audit completo dopo la rilettura: celle/metadati contro raw e tutti i campi M2 contro metriche ricalcolate dalle celle persistite. I conteggi V1 di estrazione non sono l'oracolo dell'audit. Un errore lascia artefatti diagnostici ma nessun manifest di successo.
- Catalogo DuckDB con filtro letterale case-insensitive, gruppi per contesto/source, paginazione e lookup per ID. Hash verificati all'apertura; identità dei file controllata prima/dopo le letture. Un locator invalido o un file cambiato dà errore, senza fallback.
- Anteprima locale separata `demo/explorer.py`, con pagine di righe/colonne e coordinate originali. Densificazione limitata al viewport; colonne prive di valori validi nascoste per default e riattivabili. Query grafica, ranking e join non sono ancora disponibili.

Moduli: `src/tables/full_table_schema.py` (schema/proiezione/metriche), `src/tables/full_tables.py` (writer, orchestrazione e audit), `src/tables/table_catalog.py` (lettura). Nessuna nuova dipendenza.

## Preparare la sola fixture sintetica

Dalla root, con `.venv` esistente:

```powershell
.\.venv\Scripts\python.exe -m src.tables.full_tables build --scope fixture --prepare-fixture-reference
.\.venv\Scripts\python.exe -m src.tables.full_tables inspect --scope fixture
.\.venv\Scripts\python.exe -m src.tables.full_tables validate --scope fixture
```

Il primo comando prepara **esplicitamente** un riferimento M2 della sola piccola fixture versionata, sotto `data/processed/v2/fixture-reference/`; non tocca `data/processed/m2/`. Senza il flag, un riferimento mancante è un errore. Il nuovo output è `data/processed/v2/v1/fixture/`, ignorato da Git. Nessun input fixture può puntare al raw/M2 reale o superare 8 MiB.

File prodotti: `full_tables.parquet`, `catalog.parquet`, `validation.json`, `manifest.json`. La fixture ha **3 tabelle, 5 colonne fisiche, 4 non vuote, 13 celle e 5 appartenenze distinte**; una quarta tabella è esclusa per coordinate duplicate come nel riferimento V1. Sono numeri sintetici, non statistiche o misure del corpus.

Un build riuscito legge il raw due volte (costruzione e audit). `validate` esegue un audit aggiuntivo con una sola passata e crea una directory diagnostica `_audit-*`, senza modificare i file promossi. `inspect` legge manifest/footer, non costruisce e dichiara che non ricalcola gli hash dei payload. Output incompatibili/incompleti non vengono sovrascritti: per una nuova esecuzione intenzionale usare `--output` con una directory nuova. I fingerprint dei byte eseguiti determinano il riuso; hash Git/LF e commit sono provenienza separata, per non invalidare il riuso quando gli stessi sorgenti vengono committati.

## Aprire l'anteprima

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/explorer.py --server.port 8502
```

Aprire <http://127.0.0.1:8502>: l’interfaccia usa lo scope **full**. Le fixture restano disponibili per i test offline. L'ascolto localhost e la configurazione Streamlit del progetto restano invariati. Se manca il manifest full compare un avviso, senza caricare fixture automaticamente. La porta 8502 identifica l'unica app attuale; la demo V1 è ritirata.

Ricercare titolo, source o header; `%` e `_` sono caratteri letterali. Le tabelle vengono raggruppate per pagina e selezionate tramite ID. L'anteprima distingue header, cella assente, campo testo mancante e JSON null. Spazi e newline originali rimangono nei dati. I tempi di lettura dettagli sono distinti dalla preparazione/invio del viewport; non misurano il completamento del rendering browser.

La verifica UI usa Streamlit AppTest offline, non una prova visuale in browser sul corpus reale. Non sono stati misurati lookup Parquet contro raw o speedup.

## Verifiche e gate successivi

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_full_tables.py tests/test_table_catalog.py -q --tb=short
.\.venv\Scripts\python.exe -m pytest -m 'not integration' --tb=short --junitxml=results/validation/v2-1-fixture-pytest.xml
```

Nuovi test: 34 casi raccolti nei due moduli; attesi manuali, confronto con riferimenti M2 sintetici, quarantena di tutti gli ID duplicati, corruzioni raw/M2/catalogo, selezioni con offset originali, JSON/metadata incompatibili, budget, directory parziali e riuso. La fixture larga conserva 28.999 strutture colonna e solo cinque celle, senza materializzare 637.978 posizioni. Le integrazioni ES sono escluse intenzionalmente: nessun server o indice creato.

Ultima regressione dopo le modifiche finali: **196 superati, 6 integrazioni deselezionate, zero fallimenti/errori/saltati, 43,35 s**. `pip check` riuscito. Eseguiti anche build/validate/inspect/riuso della fixture locale e AppTest sull'artefatto locale reale, con tre tabelle mostrate. Il JUnit rimane locale e ignorato da Git; hash e provenienza sono nel riepilogo. La prima fixture prodotta durante lo sviluppo è conservata separatamente come `fixture-initial`, senza sovrascriverla; il run finale è in `fixture`.

**Pilot eseguito dall’utente:** 10.000 tabelle reali selezionate come M3; zero discrepanze. [Risultati e limiti](../v2/PILOT_V2_1.md). Il comando utilizzato è:

```powershell
# Per una nuova esecuzione serve autorizzazione e una directory di output nuova.
.\.venv\Scripts\python.exe -m src.tables.full_tables build --scope 10k --authorize-costly
```

Il comando verifica manifest/hash/schema M2, provenienza e hash della selezione M3. Usa gli offset full per estrarre un unico JSONL temporaneo; il reader V1 riporta poi gli offset originali. Batch 128/8 MiB stimati, limite riga 64 MiB, 100.000 colonne massime, DuckDB 512 MB/due thread, obiettivo RSS 2 GiB verificato ai checkpoint e budget disco iniziale 8 GiB. Sono parametri, non limiti RSS assoluti; le misure del singolo pilot sono nel rapporto. Percorsi e budget sono in `config/v2.yaml`.

Il full è stato eseguito dall’utente dopo autorizzazione e riconciliato con zero discrepanze: [rapporto](../v2/FULL_V2_1.md). Lo scope sample non è stato eseguito. Il confronto esplorativo di lookup è documentato [qui](../v2/LOOKUP_V2_1.md); la prova visuale è stata confermata dall’utente, mentre la misura del rendering browser resta aperta. Il full valido è ora in `data/processed/v2/v1/full/`, percorso predefinito dell’Explorer; il tentativo interrotto è conservato in `full-interrupted/`.
