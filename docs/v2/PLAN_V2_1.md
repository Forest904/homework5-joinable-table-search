# V2.1 — Progetto della persistenza completa e del catalogo

> Aggiornamento operativo: mantenuti solo columns/full_tables/catalog/values full. Intermedi e builder dipendenti da essi sono ritirati; le sezioni originali conservano la storia delle milestone. Seguire [STATE](STATE.md) e [avvio corrente](../guides/quickstart.md), non i vecchi comandi di costruzione.

**8 dicembre 2026 · Piano approvato; implementazione e gate fixture successivamente verificati.** Requisiti: [PRD V2 §2–3](PRD_V2.md); gate: [roadmap V2](ROADMAP_V2.md), D01/U01. Baseline: [V2.0](BASELINE_V1.md). La [guida V2.1](../guides/explorer.md) descrive i comandi ora implementati, lo scope sintetico verificato e le evidenze. Il pilot 10k è stato successivamente autorizzato ed eseguito dall’utente: [rapporto](PILOT_V2_1.md). Il full è stato successivamente autorizzato ed eseguito: [rapporto](FULL_V2_1.md). I contratti di progetto sotto rimangono il riferimento; `src/tables/full_table_schema.py` contiene lo schema tipizzato condiviso da builder e catalogo.

## Artefatti e schema Arrow

Directory separate da M2: `data/processed/v2/v1/{sample,10k,full}/`. Ogni scope conterrà `full_tables.parquet`, `catalog.parquet`, `validation.json` e `manifest.json`; temporanei del solo run in una sottocartella dedicata. Dati e temporanei restano ignorati da Git. Una riga per tabella accettata da M2; schema esplicito, non JSON serializzato in una stringa. `?` indica nullable; gli altri campi e gli elementi delle liste obbligatorie non possono essere null.

```text
table_id: string
source: string?
reference_context: string?
line_number: int64
byte_offset: int64
source_line_sha256: string
row_count: int64
column_count: int64
key_column: int64?
issues: list<string>
table_metadata: struct<
  class_name: string?,
  type: string?,
  classe: string?,
  begin_index: string?,
  end_index: string?,
  headers_cleaned: list<string>?
>
columns: list<struct<
  column_index: int64,
  column_id: string,
  header: string?,
  is_key_column: bool?,
  cells: list<struct<
    row_index: int64,
    text: string?,
    is_header: bool,
    text_status: string,
    cell_metadata: struct<
      class_name: string?,
      type: string?,
      rows: list<struct<
        href: string?,
        title: string?,
        link_blue: bool?
      >>?
    >
  >>
>>
```

Mappatura raw → Arrow: `_id.$oid` → `table_id`, `id` → `source`, `referenceContext` → `reference_context`; dimensioni fisiche = massimi inclusivi + 1. `className`, `type`, `classe`, `beginIndex`, `endIndex`, `headersCleaned` sono copiati nei campi tipizzati di `table_metadata`; `className` e `type` delle celle in `cell_metadata`. `Rows[].Href/Title/LinkBlue` → `rows[].href/title/link_blue`. Nessuna interpretazione di `Rows` come coordinate o espansione di celle unite.

I tipi sono stati osservati sui 200 record M1 (13.312 celle, 6.970 elementi link). `beginIndex/endIndex` sono stringhe, non numeri da convertire. Questo audit non certifica i metadati opzionali su tutto il corpus: tipi incompatibili, chiavi aggiuntive dentro i metadati materializzati o strutture inattese saranno diagnosticati e impediranno la promozione fino alla revisione dello schema. Campi opzionali assenti/null diventano null senza inferire valori; l'assenza del solo `cleanedText` è distinta da JSON null mediante `text_status`. L'HTML e altri campi non materializzati restano nel raw. Non dichiarare una copia lossless dell'intero JSON.

Contratti obbligatori:

- Materializzare tutte le colonne `0..column_count-1`, anche completamente assenti o vuote. Per ciascuna usare `column_id = mentor:{table_id}:{column_index}`. Le coordinate senza cella non producono celle artificiali.
- Colonne ordinate per indice; celle ordinate per `row_index`. Testo `cleanedText` originale con spazi/newline intatti, valori ripetuti in coordinate distinte preservati. Coordinate duplicate non vengono deduplicate: sono invalidità secondo V1.
- `text_status`: `missing_field` se manca `cleanedText`, `json_null` se JSON null, `blank` se stringa vuota dopo `str.strip()`, `present` altrimenti. Per `blank`, conservare la stringa originale; per i primi due stati `text = null`. Stessa classificazione anche sulle celle header.
- Header per singola cella conservati; `header` aggregato esattamente come V1. `headers_cleaned` non è una mappa posizionale. Nessuna eliminazione di intere righe miste o tardive.
- `key_column` conserva l'intero originale anche fuori intervallo; nessuna conversione di booleani o stringhe. `is_key_column` è null se l'euristica non è valida, come in V1. Un tipo inatteso viene diagnosticato prima della promozione.
- Nessuna modifica di normalizzazione: query/riconciliazione usano `normalize_value` V1. Nessuna deduplicazione delle celle; solo gli insiemi derivati per il confronto con M2 sono distinti.

## Costruzione streaming, provenienza e riuso

Moduli implementati: `src/tables/full_table_schema.py` per schema e proiezioni, `src/tables/full_tables.py` per builder, validazione e CLI; `src/tables/table_catalog.py` per catalogo e lookup. Configurazione in `config/v2.yaml`; nessuna nuova dipendenza. Entry point e comportamento V1 preservati.

1. Verificare manifest e hash M2, schema, fingerprint raw e provenienza M1/M3. Il registro `tables.parquet` M2 determina identità e accettazione: includere una volta ogni ID accettato, senza riammettere record scartati o scegliere una copia di ID duplicati. Incompatibilità interrompono il run.
2. **Sample:** riusare i 200 numeri di riga M1, recuperando gli offset dal `tables.parquet` full. Non applicare al raw gli offset del file campione. **10k:** riusare `select_table_ids`, SHA-256(`42:table_id`) crescente, e confrontare il digest della selezione M3 `6766280e61d0b20e29d8ffbe295419875bf789a903c9e684ee4a9ee1752327df`.
3. Per sample/10k, leggere le sole righe selezionate tramite seek sugli offset originali, in ordine di riga, con limite di lunghezza e controllo dello SHA di ogni riga. Copiarle byte per byte in un unico JSONL temporaneo. Il reader V1 lo legge con `source_line_numbers`; prima dell'estrazione ripristinare il `byte_offset` originale mediante la mappa di provenienza, non quello del temporaneo. Non creare un file per tabella.
4. Per il full, usare direttamente il reader V1 sul raw in ordine fisico, una tabella in memoria alla volta. Riutilizzare validazione/contratti di estrazione V1; confrontare il risultato con il registro M2. Nessuna scrittura negli output M2 e nessuna nuova indicizzazione.
5. Scrivere Parquet ZSTD in batch e row group limitati. Un nuovo writer annidato stima ricorsivamente il payload: il writer M2 assume liste di stringhe e non supporta la struttura proposta. Un singolo record oltre il budget batch viene scritto isolatamente e riportato, senza scarto; il budget non è un limite RSS.
6. Dopo la rilettura degli output, confrontare **ogni** tabella con il raw originale: coordinate, flag, testo, ripetizioni, categorie dei nulli e metadati materializzati. Sul full questa è una seconda passata raw sequenziale, esplicitamente inclusa nella futura autorizzazione. Calcolare e confrontare SHA globale e provenienza durante le passate, senza una scansione preliminare aggiuntiva solo per l'hash.
7. Ricavare dalle celle persistite gli insiemi normalizzati V1 in Python e confrontarli esattamente con `columns.parquet`, per ID. Usare batch e join/sort DuckDB con spill su temporanei del run per il confronto globale: non caricare corpus o vocabolario in RAM. Eventuali rappresentazioni temporanee per l'audit non sostituiscono M2.
8. Scrivere `validation.json` con conteggi e discrepanze; pubblicare il manifest di successo solo dopo riconciliazione completa e controllo finale degli input. Conservare output parziali per diagnosi senza promuoverli. Rimuovere solo temporanei creati dal run riuscito, dopo averne registrato il picco disco.

Il manifest registra versioni schema/ID/normalizzazione, scope e selezione, raw e M2 di riferimento con hash, fingerprint esatti dei sorgenti eseguiti e blob Git/LF distinti, commit e working tree, parametri, versioni software, conteggi, hash degli output, tempi disgiunti, RAM e disco. Riusare soltanto output completi e compatibili dopo verifica degli hash; nessuna sovrascrittura o ricostruzione automatica di directory incomplete/incompatibili.

## Budget iniziali e interfacce

| Parametro | Default di progetto |
|---|---|
| Batch/row group | Massimo 128 tabelle o 8 MiB di payload stimato |
| Riga raw / larghezza | 64 MiB / 100.000 colonne, stessi limiti V1 |
| DuckDB | 512 MB interni, due thread, spill nel temporaneo del run |
| RSS | Obiettivo 2 GiB; controlli fra tabelle/batch, nessuna garanzia sui picchi transitori |
| Preflight RAM host | Almeno 4 GiB liberi prima di un'elaborazione reale |
| Pilot disco | 8 GiB fra output e temporanei; controllare spazio residuo e interrompere esplicitamente se superato |
| Full disco | Stimare dal picco pilot, scalando per 550.271/10.000 con margine doppio e aggiungendo almeno 10 GiB di riserva libera; mostrare il calcolo prima dell'autorizzazione |

I limiti non autorizzano esclusioni di tabelle. Se insufficienti, fermarsi e rivedere le risorse prima di promuovere il run. Non liberare memoria terminando applicazioni o modificando servizi automaticamente.

CLI implementata: `python -m src.tables.full_tables {build,validate,inspect}` con `--config`, `--scope` esplicito e directory di output configurata. `build` e gli audit reali `validate` richiedono `--authorize-costly`; `inspect` legge solo manifest/footer e non ricostruisce. Fixture e test sono offline in directory V2/temporanee dedicate; il riferimento sintetico si prepara solo con il flag esplicito documentato nella guida. Il full richiede inoltre un report pilot riconciliato riferito allo stesso schema/codice/raw/M2 e una nuova autorizzazione umana: un flag non sostituisce il consenso.

## Catalogo e anteprima V2.1

`catalog.parquet`: una riga per tabella, con ID, source, reference_context, dimensioni, issues, riepiloghi colonna (`column_index`, `column_id`, `header`, `distinct_count`) e locator (`row_group`, `row_in_group`) del nuovo Parquet. I locator sono generati sul file finale e vincolati al suo hash nel manifest; non sono offset raw né ID visuali. La duplicazione dei soli metadati è intenzionale per evitare la scansione delle celle nel catalogo.

Interfacce di `src/tables/table_catalog.py`:

- `search_tables(text, *, limit=25, offset=0)` restituisce pagina, totale e riferimenti di gruppo. Filtro letterale case-insensitive su contesto/source/header, parametri SQL separati; `%` e `_` non sono wildcard implicite. Query catalogo vuota elenca le tabelle. Ordinamento stabile per contesto/source e `table_id`; validare limit positivo e offset non negativo.
- `get_table(table_id)` verifica manifest e locator, legge con PyArrow il row group individuato e restituisce la tabella sparsa per ID. Un ID assente restituisce assenza esplicita, un locator incoerente errore; nessun fallback al raw o a scope ridotti. Il row group contiene più tabelle: non promettere lookup O(1).

Raggruppamento per `reference_context`; se assente usare source chiaramente etichettato oppure «Senza contesto». Non inventare titoli/categorie. Nessun uso del catalogo per scoring MergeList.

Alla fase V2.1 la pagina `demo/explorer.py` offriva catalogo e anteprima sparsa; query grafica, ranking e join erano previsti nelle fasi successive e sono ora implementati. L'app corrente usa solo full e la UI V1 è ritirata. Per comportamento e avvio effettivi seguire [avvio V2](../guides/quickstart.md) e [risultati/join](../guides/results_join.md). Testo escaped; lettura e preparazione viewport hanno timer separati, il completamento browser non è misurato.

## Test e gate

Nuovi test implementati in `tests/test_full_tables.py` e `tests/test_table_catalog.py`; attesi manuali separati dalla logica di estrazione, oltre al confronto con gli output M2 di fixture temporanee. Ground truth V1 non modificata.

| Area | Accettazione |
|---|---|
| Round-trip | Schema e nullability, ID, testo originale, coordinate, flag, duplicati e tutti i metadati materializzati uguali agli attesi manuali |
| Nulli/header | Assenti/missing/null/blank distinti, newline e letterali intatti, header multipli/tardivi/misti esclusi solo dagli insiemi di ricerca |
| Invalidità | Coordinate duplicate/negative/non intere/fuori limite, testo e flag invalidi, ID duplicati: quarantena V1 e nessuna promozione discrepante con M2 |
| Sparsità | Colonne completamente assenti e solo-header/null, fixture 22 × 28.999 con 28.994 colonne vuote; numero celle persistite pari alle sole celle presenti |
| Equivalenza M2 | Tutti gli insiemi e i conteggi per colonna, header, sorgente e flag chiave; includere vuote, Unicode, multi-parola, spazi, `0`, `null`, `—` |
| Provenienza/riuso | Offset originali distinti dai temporanei, hash riga, input cambiato, manifest incompatibile, directory parziale, schema o locator errato: errore esplicito |
| Budget | Flush per righe/byte, record isolato oltre budget, stop per limiti senza perdita silenziosa e senza manifest di successo |
| Catalogo/UI | Contesto/header assenti, header ripetuti, filtro letterale case-insensitive, gruppi e pagine deterministiche, ID stabili, niente HTML raw o densificazione completa |

**Gate fixture:** test mirati e regressione offline riusciti; nessuna implementazione delle fasi V2.2–V2.6. Presentare esiti e comando pilot, poi attendere autorizzazione separata.

**Gate pilot 10k:** tutte le 10.000 tabelle e le 44.870 colonne riconciliate (42.704 non vuote, 2.166 vuote; 462.984 appartenenze), selezione coincidente con M3 e zero discrepanze. Misurare dimensione/risorse e lookup Parquet contro raw offset sugli stessi ID deterministici, includendo casi piccoli e più grandi del pilot; dichiarare cache e ripetizioni, separare prima lettura e successive e non dedurre speedup universali. Misurare il rendering separatamente. L'outlier reale da 28.999 colonne non appartiene al pilot M3: fixture prima, audit completo nel full.

**Gate full, solo dopo review/autorizzazione:** 550.271 tabelle, 2.469.387 colonne, 2.355.380 non vuote, 114.007 vuote, 43.452.478 celle presenti; insiemi e categorie uguali a M2 e celle/metadati uguali al raw su tutto lo scope. Audit streaming completo, non un campione presentato come totale. Una discrepanza blocca la promozione; un audit alternativo richiede decisione umana esplicita. Un pilot riuscito non chiude D01 full o l'intera V2.1.

I parametri di ranking PRD §4.1–4.2 e join §6 restano documentati nella specifica approvata; V2.1 non li implementa e non introduce ulteriori scelte semantiche. Pubblicazione della futura milestone su `main` secondo l'incarico esplicito; dati e pacchetti privati sempre esclusi.
