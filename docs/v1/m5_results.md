> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# M5 — Risultati della preparazione e del pilot

**Revisione del 7 dicembre 2026: preparazione riuscita.** Lo script è stato eseguito personalmente dall'utente. Disponibili 30 query full, 300 coppie reali, pacchetti annotatori, copie BF e un pilot 10k concluso. Non sono ancora disponibili giudizi umani, Precision@10 semantica o benchmark estesi. M5 resta aperta.

Evidenza compatta: [preparation-review-2026-12-07.json](../../results/benchmarks/m5/preparation-review-2026-12-07.json). Protocollo approvato: [experimental_protocol.md](experimental_protocol.md). I file originali del run sono conservati in `results/benchmarks/raw/m5/v1/`, esclusi da Git. Non rilanciare lo script per consultare i risultati.

## Dove trovare i pacchetti

Nella cartella `results/benchmarks/raw/m5/v1/annotations/`:

| Annotatore | Cosa aprire nel browser | File da compilare | Coppie iniziali |
|---|---|---|---:|
| Utente | `user.html` | `user.csv` | 134 |
| Annotatore 2 | `annotator_2.html` | `annotator_2.csv` | 133 |
| Annotatore 3 | `annotator_3.html` | `annotator_3.csv` | 133 |

Ogni sezione HTML ha un ID opaco, la colonna A, la candidata B, header/sorgente e tutti i rispettivi valori distinti espandibili. Non contiene ranking, overlap o coverage. Cercare lo stesso `pair_id` nel CSV e compilare `label` con `compatible`, `incompatible` o `undetermined`; usare `notes` per motivare ambiguità o osservazioni. Le celle label sono ancora tutte vuote al controllo.

Distribuire manualmente soltanto i due file del rispettivo annotatore. I file `pairs.json`, `queries.json`, `assignments.json` e `searches.jsonl` sono del coordinatore e possono rivelare ranking/punteggi: non includerli nei pacchetti se si vuole mantenere la valutazione senza condizionamento. Non è stato eseguito alcun invio automatico.

Per conservare gli originali, copiare i tre CSV compilati in una nuova cartella `results/benchmarks/raw/m5/v1/responses/`, mantenendo nomi e ID. I giudizi si riferiscono alla compatibilità delle colonne, non all'utilità dell'arricchimento o all'uguaglianza completa degli insiemi. Con contesto insufficiente usare `undetermined`, non un rifiuto automatico.

## Selezione delle query: esito effettivo

Controllate **180 sorgenti** deterministiche nel pool M2 del campione M1 di 200 tabelle: **144 ammissibili**. Selezionate 30 sorgenti da 30 tabelle diverse; le destinazioni sono cercate nell'indice full da 2.355.380 documenti. Ogni ricerca ha prodotto esattamente dieci vincitori e ha escluso tutta la tabella sorgente.

| Distribuzione delle 30 query | Numero |
|---|---:|
| Cardinalità 1–5 valori | 12 |
| Cardinalità 6–20 valori | 9 |
| Cardinalità almeno 21 valori | 9 |
| Candidate 20–99 | 8 |
| Candidate 100–999 | 11 |
| Candidate almeno 1.000 | 11 |

Cardinalità effettiva: **1–96 valori**. Candidate dopo esclusione: **25–353.715**, quindi tutte rispettano il requisito di almeno 20. W(Q), prima delle esclusioni: **37–647.460 appartenenze**. Le classi sono diversificate ma non perfettamente bilanciate, come previsto dall'uso delle classi effettivamente disponibili. Il pool delle sorgenti rimane campionario: non tutte le tabelle full avevano probabilità di essere scelte come sorgenti in questo run.

Le 30 ricerche full di preparazione hanno totalizzato **61,57 s di tempo interno di ricerca**: minimo 34,60 ms, mediana 452,15 ms, massimo 20.207,81 ms. Sono query diverse eseguite una volta, non ripetizioni controllate o durata totale dello script: non sommano screening, recupero contesti, esportazione pacchetti, verifica dati o preparazione BF. Non si deduce un p95 per cella o una prestazione media universale.

## Assegnazioni e giudizi ancora attesi

Confermati 300 ID di coppia distinti: **200 coppie singole e 100 doppie**. Le assegnazioni contengono 400 giudizi iniziali: utente 134, altri due 133 ciascuno. La duplicazione riguarda singole coppie, non necessariamente intere query. Tutti gli ID nei CSV coincidono con le assegnazioni congelate.

Quando arrivano tutti i CSV, l'importazione verifica completezza ed etichette; nei disaccordi prepara compiti aggiuntivi al terzo annotatore. I voti iniziali restano conservati. Precision@10 inferiore/superiore sarà calcolata solo dopo i giudizi finali necessari. Non esiste ancora una conclusione sull'efficacia semantica.

## Copie Brute Force

I Parquet in `baselines/` sono copie sperimentali degli scope esatti, senza modifiche a M2 o alla normalizzazione:

| Scope | Colonne totali | Non vuote, come i documenti M3 | File, byte |
|---|---:|---:|---:|
| 10k tabelle | 44.870 | 42.704 | 37.741.157 |
| 100k tabelle | 445.342 | 430.471 | 109.264.430 |

Verificati hash, schema Arrow, conteggio delle righe nei metadati e non vuote contro i manifest M3. Il timer registrato di copia/riconciliazione è **83,50 s**: non include tutte le altre fasi della preparazione, come verifica iniziale/hash del full e selezione delle tabelle. Nessuna nuova indicizzazione o elaborazione raw.

## Pilot: riuscito, con un limite importante

File: `pilot/measurements.jsonl`, riepilogo `pilot/manifest.json`. Una cella E02, query `Q28`, scope 10k, k=10, zero warm-up e una sola ripetizione:

| Misura | Esito |
|---|---:|
| Valori della query | 3 |
| Posting e candidati nel 10k | 0 / 0 |
| Risultati di entrambi i metodi | Nessuno |
| MergeList end-to-end | 180,09 ms |
| Brute Force con lettura/decodifica del solo scope 10k | 2.922,95 ms |
| Stato del confronto | `ok`, nessuna discrepanza |

La query è ammissibile sul **full**, mentre nel sottoinsieme 10k i suoi valori non compaiono. Non contraddice il requisito dei 20 candidati, che riguarda la selezione delle query sul full. Il pilot verifica il flusso di esecuzione e la baseline sullo scope esatto per un caso senza match; non misura il costo di contare/rankare molti candidati. Non usare il rapporto fra questi due tempi come speedup generale o base sufficiente per stimare tutta la campagna.

Prima di autorizzare il run esteso è opportuno integrare il pilot con celle positive e più frequenti già presenti nel piano congelato, senza cambiare le 30 query o selezionarle in base ai tempi. Nessun run aggiuntivo avviato durante questa revisione.

## Piano esteso e controlli della revisione

`plan.json` contiene 42 celle: E02=9, E03=15, E04=6, E05=12. Proposta ancora da autorizzare: 1 warm-up + 5 ripetizioni, quindi **252 ricerche MergeList e 54 BF**. Nessuna campagna estesa eseguita; i pacchetti per gli annotatori sono già utilizzabili indipendentemente da essa.

Durante la revisione sono stati controllati hash dei file, configurazione, codice e input registrati; valori delle 30 sorgenti ed esclusioni contro il campione M2; conteggi di ammissibilità, dieci vincitori per query, ordinamento, coverage e tutti i 300 overlap ricalcolati dagli insiemi dei contesti; assegnazioni e CSV; hash/schema/conteggi dei Parquet; hash e stato del pilot. Non è stata rieseguita alcuna ricerca o BF, né indicizzazione o scansione raw. Nessuna modifica funzionale: i 144 test offline superati nella preparazione restano l'ultimo run di test, senza dichiararne uno nuovo. Nessun commit/push.
