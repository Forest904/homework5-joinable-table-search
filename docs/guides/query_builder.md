# V2.2 — Query grafica e ranking per tabella

**Avvio corrente: [guida unica V2](quickstart.md). Uso corrente: [risultati e join](results_join.md).** Le sezioni seguenti documentano contratti e verifiche della fase V2.2; le descrizioni delle funzionalità allora future e i percorsi dei tentativi interrotti sono storici. Non costruire artefatti per aprire un clone e non rilanciare controlli live già conclusi per il solo setup.

9 dicembre 2026. Implementazione e test mirati offline disponibili; regressione completa e prova Elasticsearch reale ancora da eseguire. La V1 conserva codice, ordinamento overlap/ID e risultati originali. La prova visuale V2.1 è stata confermata dall’utente dopo la correzione della query catalogo vuota; il rendering browser non ha ancora una misura numerica.

## Uso dell’Explorer

Avvio locale dalla root:

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/explorer.py --server.port 8502
```

Aprire <http://127.0.0.1:8502>. L’interfaccia usa direttamente lo scope full; trovare la tabella e selezionarla tramite ID. Il nuovo full validato è in `data/processed/v2/v1/full/`; `full-interrupted/` conserva il tentativo incompleto e non viene caricato.

Nella griglia selezionare celle oppure intestazioni: un’intestazione seleziona la colonna su tutte le righe originali, non soltanto il viewport. Il pulsante **Seleziona tutta la tabella** seleziona tutte le colonne con valori validi. Le selezioni si sommano per coordinate originali e rimangono salvate cambiando pagina o tabella; **Svuota selezione** le azzera per la sorgente corrente. Celle header, mancanti, null e blank non diventano termini; le colonne selezionate senza valori validi sono segnalate e ignorate. L’interfaccia mostra il numero delle colonne selezionate. Una cella con newline resta un valore unico, senza split testuale.

Scegliere **Standard** o **Informative**, poi Top 10/20, un intero positivo personalizzato o **Tutti**. Solo **Avvia ricerca** esegue il motore; rerun e paginazione non rilanciano la ricerca. Modificare selezioni o parametri rende esplicitamente non attuali i risultati precedenti. Il risultato è un ranking di tabelle, paginato senza troncamenti nascosti. I dettagli evidenziati e la nuova query da una candidata appartengono a V2.3; il join non è implementato qui.

**Decisione utente del 9 dicembre: ricerca soltanto sul full.** Gli scope 10k, sample e fixture non compaiono nell’interfaccia. Il servizio rifiuta tali scope anche se chiamato direttamente. Le fixture continuano a verificare offline l’algoritmo e la UI simulando il full, senza accedere a Elasticsearch.

## Contratti del motore

- `src/query/query_builder.py`: selezioni pure per coordinate, normalizzazione V1, query multicolonna separate.
- `src/query/frequencies.py`: verifica hash/provenienza di `values.parquet` full e lookup dei soli termini query. La ricerca applicativa usa soltanto N/df full.
- `src/query/engine.py`: uno snapshot PIT per l’intera ricerca multicolonna, posting complete e conteggi Python di overlap/informatività. Verifica anche le frequenze osservate nelle posting, inclusa la sorgente; solo dopo la lettura esclude tutta la tabella sorgente.
- `src/query/reference.py`: due letture streaming indipendenti di `columns.parquet` per N/df e intersezioni; nessun backend o contatore MergeList, aggregazione propria tramite ordinamento completo.
- `src/query/service.py`: collega manifest V2/M2/indice, UUID, blocco scrittura e conteggi live. Nessun avvio servizio, ricostruzione o fallback a fixture.

Standard ordina overlap, informatività, ID; Informative inverte i primi due criteri. La migliore colonna per query e tabella determina coverage e coverage informativa; si calcola poi la media su tutte le colonne query, con zero per quelle senza match. Il top-k viene applicato soltanto dopo questa aggregazione completa. Le altre colonne positive sono conservate nel risultato e il ranking per colonne resta disponibile per la valutazione separata.

La formula per i valori assenti è stata confermata dall’utente il 9 dicembre: `ln(N/max(1,df))` anche nel denominatore informativo. Se tutti i pesi sono zero si usa coverage ordinaria. Le candidate con overlap positivo e informatività zero rimangono valide. La stessa colonna destinazione può corrispondere a più colonne query: non è una chiave composta né un vincolo biunivoco.

Il tempo totale comprende verifiche d’identità e df; le metriche riportano df, retrieval, conteggio, aggregazione e ranking separati. La preparazione/invio del viewport è distinta dal rendering browser, che non è cronometrato. Non è stato eseguito un benchmark scientifico.

Verificata anche la lettura del `values.parquet` reale full: N=2.355.380, df(Turnout)=341.216, df(Majority)=233.152 e zero per un valore assente, coerenti con le evidenze M3. Questa è una verifica Parquet in lettura, non una conferma live dell’indice.

## Verifiche e comandi predisposti

Test mirati già eseguiti: motore 24 casi, frequenze/servizio 14 casi, flusso editor da selezione a ricerca 1 caso. Includono attesi manuali, confronto differenziale su seed fissi per entrambi i ranking e k 1/5/10/20/7/tutti, assenti/df=N, esclusione, newline, selezione oltre viewport, mismatch e fallimenti senza risultati parziali. I test catalogo/UI preesistenti sono stati eseguiti durante l’integrazione; la regressione finale completa rimane da eseguire.

La regressione corrente usa `scripts/check.ps1`; i due script di verifica V2.2/V2.3 sono consolidati. I report storici conservano i comandi realmente eseguiti. Lo stato verificato e in [STATE](../v2/STATE.md).

Verifica live opzionale, solo con Elasticsearch già disponibile e autorizzazione esplicita al piccolo controllo in lettura:

```powershell
.\.venv\Scripts\python.exe -m analysis.diagnostics.v2_live_smoke --authorize-costly --output results/benchmarks/raw/v2-2/live-full-v1.json
```

Esegue due ricerche full (una per ranking) e verifica gli overlap delle candidate top-10 contro le celle persistite, oltre ai controlli completi posting/df del motore. Non esegue un confronto BF globale, né crea copie o modifica indici. Le ricerche su valori frequenti possono richiedere tempo; lo script stampa la modalità corrente. È stato successivamente eseguito dall’utente: report `live-full-v1.json` concluso il 9 dicembre, zero discrepanze per entrambe le modalità; [review](../../results/validation/v2-2-live-summary.json). Se il report esiste già, lo script rifiuta il rilancio: revisionarlo senza eliminarlo o ripetere il run. Il confronto BF globale resta limitato alle fixture offline, senza inventare una validazione full.

Anteprima: l’intestazione derivata compare in cima; le righe composte esclusivamente da celle header sono nascoste. Le righe miste restano visibili con le celle header vuote, senza eliminare dati. Il numero di riga originale non è mostrato; la mappatura interna conserva le coordinate per selezione e paginazione. Nessun Parquet viene riscritto.
