> Documento storico V1: non usare per installare o avviare il progetto. Guida corrente: [Table Explorer V2](../guides/quickstart.md). La UI V1 e i suoi test dedicati sono ritirati; le evidenze scientifiche restano conservate.

# Protocollo sperimentale M5 — versione 1, 7 dicembre 2026

**Stato aggiornato dopo il run dell'utente, 7 dicembre:** preparazione e pilot conclusi e revisionati; 30 query full, 300 coppie, pacchetti 134/133/133 e copie BF disponibili. Pilot 10k riuscito su una query senza match: non rappresenta il costo di ricerche positive/frequenti. Giudizi umani e campagna estesa ancora attesi; M5 resta aperta. Risultati e istruzioni in [m5_results.md](m5_results.md). Prerequisito M4: 132 test superati il 6 dicembre, incluse cinque integrazioni; dettagli in `docs/v1/validation.md`.

## 1. Obiettivo e confini approvati

Valutare compatibilità semantica delle colonne e costo della ricerca. La ricostruzione delle righe, scelta di attributi aggiuntivi, anteprima/esecuzione del join e utilità dell'arricchimento sono rinviate a V2. Non modificare M2, normalizzazione `trim-case-sensitive-v1`, matching esatto o ranking MergeList. Nessun filtro sui valori frequenti; i vincoli seguenti selezionano query sperimentali, non alterano il motore.

L'utente ha approvato 1A/2A/3A/4A/6A e tre annotatori; ha poi confermato che 134/133/133 sono **coppie da giudicare**, non query intere. Non sono autorizzati invio automatico dei pacchetti o run estesi senza revisione del pilot.

## 2. Query di efficacia e ammissibilità

- 30 colonne sorgenti reali da tabelle diverse, usando l'intero insieme di valori della colonna; k=10, quindi 300 coppie sorgente A–candidata B.
- Escludere tutte le colonne della tabella sorgente tramite ID, anche per il conteggio di ammissibilità. Almeno **20 colonne candidate distinte con overlap positivo dopo esclusione**; non richiedere df>=20 a ogni valore della query. Nessun obbligo di colonne con insiemi identici o significato già noto.
- Sorgenti dal campione M1 uniforme di 200 tabelle, già elaborato nei Parquet M2 sample (934 colonne); ricerca delle destinazioni sul full `mentor-m3-full-v1`, 2.355.380 documenti. Questo evita una nuova scansione del corpus completo per scegliere le sorgenti. Non è un campione uniforme delle colonne full: tabelle fuori dal campione M1 non possono essere sorgenti.
- Seed 42. Primo ordinamento round-robin per cardinalità 1–5 / 6–20 / 21+, con SHA-256(seed:column_id) crescente all'interno di ogni classe, scegliendo al massimo una colonna per tabella; fino a 180 sorgenti da controllare. Ammissibilità verificata con count esatto della disgiunzione dei valori e filtro di esclusione della tabella.
- Tra le ammissibili, selezione deterministica round-robin nelle classi cardinalità sopra × candidati 20–99 / 100–999 / 1.000+, con classi vuote dichiarate, senza fingere quote perfettamente bilanciate. Diversificazione strutturale, senza inferenza euristica di tipi semantici. Se non ci sono 30 sorgenti ammissibili, fermarsi e chiedere una revisione; nessun allentamento silenzioso.
- Prima della ricerca verificare ID/valori delle sorgenti contro l'indice full. Per ciascuna selezionata eseguire MergeList completo e confrontare `candidate_count` con il count di ammissibilità, pretendendo dieci vincitori. Il count serve solo alla selezione: non sostituisce MergeList, non usa aggregazioni di scoring o top-k Elasticsearch.
- Salvare ID, valori, esclusioni, classi effettive, seed, W(Q), ranking e telemetria. Il vincolo >=20 esclude i casi più rari: le conclusioni di efficacia si riferiscono a questa popolazione e al pool campionario dichiarato.

## 3. Annotazione: 300 coppie, 400 giudizi iniziali

Giudizio sulla coppia A–B: stesso tipo di entità/attributo e plausibilità di un collegamento basato sui valori. Non è richiesta uguaglianza completa degli insiemi, né disponibilità di un attributo di arricchimento. Etichette:

| Etichetta nel CSV | Significato |
|---|---|
| `compatible` | Il contesto supporta compatibilità di significato e plausibilità del collegamento. |
| `incompatible` | Evidenza di significato incompatibile; l'uguaglianza lessicale da sola è fuorviante. |
| `undetermined` | Contesto insufficiente o ambiguità non risolta. Aggiungere una nota. |

Ogni annotatore riceve solo il proprio CSV e HTML offline: ID opachi delle coppie, header, sorgente e tutti i valori distinti di A e B. Ranking, overlap e coverage non compaiono nel pacchetto. Il coordinatore conserva separatamente i file completi con punteggi. Ordine delle coppie mescolato con seed riproducibile, diverso per annotatore. Si possono consultare le fonti originali per il contesto; nessuna posizione in un'anteprima rende automaticamente irrilevante una coppia. Non si mostrano né si ricostruiscono righe di join in questa versione.

Assegnazione casuale deterministica di **100 coppie doppie** e 200 singole:

| Gruppo | Coppie |
|---|---:|
| Utente + annotatore 2 | 33 |
| Utente + annotatore 3 | 34 |
| Annotatore 2 + annotatore 3 | 33 |
| Solo utente | 67 |
| Solo annotatore 2 | 67 |
| Solo annotatore 3 | 66 |

Totali iniziali: utente **134**, annotatore 2 **133**, annotatore 3 **133** = 400 giudizi su 300 coppie. Non significa duplicare dieci query intere: il doppio giudizio è assegnato alle singole coppie.

I primi giudizi devono essere indipendenti. Su ogni coppia doppia con etichette diverse, comprese le divergenze con `undetermined`, il terzo annotatore riceve uno spareggio aggiuntivo, senza vedere voti precedenti o ranking. Il suo giudizio diventa quello finale, anche se `undetermined`; i carichi di spareggio si aggiungono a 134/133/133. Conservare i giudizi originali, note, conflitti, assegnazioni di spareggio e hash. Riportare l'accordo iniziale sulle 100 doppie prima della risoluzione; non chiamarlo accordo su tutte le 300 coppie. Nessun giudizio viene generato dall'agente.

## 4. Metriche di efficacia

Per ogni query siano C i compatibili certi, U i non determinabili e I gli incompatibili, con C+U+I=10 dopo gli spareggi:

```text
Precision@10 inferiore = C / 10
Precision@10 superiore = (C + U) / 10
```

Riportare le due medie macro sulle 30 query, i conteggi e gli esiti per query. Sono limiti dovuti ai giudizi incerti, **non intervalli di confidenza statistici**. Non eliminare U dal denominatore e non trasformarlo automaticamente in compatibile/incompatibile. Importazione bloccata per righe mancanti, doppioni, coppie non assegnate o etichette invalide. Senza tutti i giudizi e gli spareggi necessari non si produce Precision definitiva.

Coverage = overlap / cardinalità query, riportata separatamente come proprietà matematica, non utilità semantica. Niente recall globale o NDCG senza ground truth/pool appropriati; nessuna variante casefold o nuova normalizzazione in questo run.

## 5. Efficienza E01–E05

E01 riusa tempi storici M2/M3 e misura in sola lettura lo spazio attuale degli indici. **Non ricostruire gli indici** per presentare quei tempi come misure ripetute. Le dimensioni attuali dipendono anche dai merge naturali dei segmenti; nessun force merge. Rilevazione reale del 7 dicembre in `results/benchmarks/m5/e01-inventory-2026-12-07.json`.

E02–E05 usano un piano JSON congelato dopo aver prodotto le query; non sono le stesse unità di annotazione umana:

| Esperimento | Celle pianificate |
|---|---|
| E02 | Tre query intere: minimo, mediana e massimo W full osservato nella preparazione; ciascuna su 10k/100k/full, k=10, confronto BF. Stessa query tra scope; W varia con lo scope. |
| E03 | Tre sorgenti con cardinalità maggiore; sottoinsiemi annidati di 1/3/5/10/20 valori, ove disponibili, ordinati per hash seed:valore; full, k=10. Anche W varia, quindi nessuna attribuzione causale alla sola cardinalità. |
| E04 | Fino a sei sorgenti con almeno tre valori, prese agli estremi del W intero; tre valori per query selezionati per hash, full e k=10. Cardinalità identica; usare il W **realmente misurato del sottoinsieme**, non quello della sorgente intera, e dichiarare se il contrasto di frequenza risulta insufficiente. |
| E05 | Le tre query intere E02, full, k=1/5/10/50. Posting/candidati devono rimanere invariati; possono cambiare heap e metadati. k=50 può restituire meno di 50 risultati. |

Il criterio >=20 candidati riguarda le 30 query intere di efficacia, non i sottoinsiemi E03/E04 o gli scope ridotti E02. Sono previsti fino a 42 celle, con una proposta iniziale di 1 warm-up + 5 ripetizioni: fino a 252 ricerche MergeList e 54 BF. Questi numeri non costituiscono autorizzazione alla campagna; vanno riesaminati dopo il pilot. Non scegliere nuove query in base ai tempi o ai giudizi ottenuti.

Warm-up distinti dalle osservazioni misurate. Ordine delle celle mescolato a ogni ripetizione con seed 42, ordine MergeList/BF mescolato entro le celle E02. Cache OS/Elasticsearch non controllate: nessuna pretesa di cache fredda, nessuno svuotamento automatico. HTTP timeout 60 s per richiesta, retry trasporto disabilitati; non è un limite globale della query o della BF. Registrare errori/timeout, interrompere il run e conservare la riga fallita senza manifest di successo; non eliminare i fallimenti dagli aggregati.

Raccogliere telemetria M3 per le fasi disgiunte, W(Q), candidati, chiamate/pagine, tempi e overhead. Confrontare risultati E02 con BF e fermarsi per discrepanza. Tra ripetizioni della stessa cella, cardinalità/posting/candidati invarianti; l'aggregazione rifiuta conteggi diversi. Riportare mediana, min/max, successi e fallimenti. Con cinque ripetizioni il p95 per cella resta non disponibile: calcolarlo solo con almeno 20 misure, senza mescolare query diverse per aumentare N.

### Baseline Brute Force

La BF M3 sui sottoinsiemi leggeva il Parquet full prima di filtrare: corretta per M4, inadeguata a isolare il costo degli scope in M5. Preparare copie **senza trasformazioni** dei Parquet 10k/100k in una cartella sperimentale, con stessa selezione SHA-256(seed:table_id) M3, schema esplicito e batch 256. Nessuna riscrittura di M2. Verificare hash del full, hash selezioni, conteggi non vuoti contro gli indici e hash delle copie. L'operazione comporta una verifica byte/hash e una passata di decodifica sul Parquet full, più scritture/hash dei sottoinsiemi: è costosa e richiede conferma.

Ogni BF E02 legge soltanto il file dello scope effettivo (full originale per full), includendo I/O, decodifica e intersezioni nel tempo. Preparazione delle copie e verifica degli input sono misurate/documentate separatamente dalla ricerca. Nessun corpus full residente in RAM. L'eventuale rapporto tra mediane BF/MergeList riguarda questo scenario esplicito, non il confronto tra soli cicli algoritmici in RAM, e resta condizionato dalle cache. I costi storici di costruzione Elasticsearch rimangono separati e visibili.

## 6. Pilot, artefatti e passaggi operativi

L'utente ha scelto di eseguire personalmente preparazione e pilot. Comando unico, dopo aver liberato almeno 4 GiB e avviato Docker/Elasticsearch:

```powershell
.\analysis\run_m5_preparation.ps1 -AuthorizeCostly
```

Lo script verifica RAM e prontezza del servizio, prepara pacchetti, congela il piano, copia le baseline e misura **una sola cella E02 sul 10k**, una ripetizione e nessun warm-up. Non avvia la campagna estesa. Cartella predefinita `results/benchmarks/raw/m5/v1/`; se esiste, fermarsi: non sovrascrivere o ripetere un run concluso. In caso di errore conservare tutto e revisionare il punto di arresto; un nuovo `-Root` va usato soltanto quando serve effettivamente una nuova elaborazione.

Comandi separati, utili per eseguire le fasi mancanti dopo revisione senza ripetere quelle concluse:

```powershell
.\.venv\Scripts\python.exe -m experiments.effectiveness prepare --authorize-costly
.\.venv\Scripts\python.exe -m experiments.efficiency plan --queries results/benchmarks/raw/m5/v1/annotations/queries.json --output results/benchmarks/raw/m5/v1/plan.json
.\.venv\Scripts\python.exe -m experiments.efficiency prepare-baselines --output results/benchmarks/raw/m5/v1/baselines --authorize-costly
.\.venv\Scripts\python.exe -m experiments.efficiency run --plan results/benchmarks/raw/m5/v1/plan.json --baselines results/benchmarks/raw/m5/v1/baselines --output results/benchmarks/raw/m5/v1/pilot --pilot --authorize-costly
```

Restituire all'agente il completamento: revisionerà `annotations/manifest.json`, `screening.jsonl`, `queries.json`, `searches.jsonl`, `assignments.json`, manifest baseline e `pilot/{manifest.json,measurements.jsonl}`. Controllare i conteggi, i file e i costi prima di proporre il budget definitivo della campagna. Le query di preparazione sono singoli run di selezione e telemetria, non ripetizioni E02–E05.

Distribuire manualmente solo `annotations/user.{csv,html}`, `annotator_2.{csv,html}` e `annotator_3.{csv,html}` ai rispettivi annotatori. Tenere `pairs.json`, ranking, log e assegnazioni al coordinatore. Compilare copie CSV in una cartella `responses/`; non cambiare gli ID. Nessun invio esterno automatico.

```powershell
# Dopo tutti i giudizi iniziali: crea spareggi se necessari, altrimenti calcola i risultati.
.\.venv\Scripts\python.exe -m experiments.effectiveness finalize --root results/benchmarks/raw/m5/v1/annotations --responses results/benchmarks/raw/m5/v1/responses --output results/benchmarks/raw/m5/v1/review
# Dopo gli eventuali spareggi, compilati dai terzi annotatori nei CSV di review:
.\.venv\Scripts\python.exe -m experiments.effectiveness finalize --root results/benchmarks/raw/m5/v1/annotations --responses results/benchmarks/raw/m5/v1/responses --adjudications results/benchmarks/raw/m5/v1/review --output results/benchmarks/raw/m5/v1/semantic-final
```

Le directory di output nuove proteggono pacchetti e risultati precedenti. File raw, contesti e giudizi restano locali sotto il percorso ignorato da Git. Conservare software/hardware, commit base e working tree, hash di codice/config/input, UUID degli indici e misure grezze. Gli aggregati versionabili e i grafici finali saranno prodotti dopo revisione dei run.

## 7. Figure e criterio di completamento

`experiments.efficiency aggregate` produce aggregati con hash dei JSONL; `experiments.plot_m5` esporta SVG/PNG e manifest delle fonti. E02 latenza/corpus con BF I/O, E03 cardinalità, E04 W(Q), E05 costo totale/heap rispetto a k, E01 tempi storici e spazio attuale. Precision@10 per query come quota compatibile certa più quota incerta solo dopo giudizi finali completi. N indica celle/query effettivamente misurate, non un corpus inventato. Non esportare figure sintetiche come risultati reali.

M5 si chiude solo dopo revisione di selezione, annotazioni/spareggi, campagna autorizzata, aggregati, figure e limiti. Una parte non fattibile va dichiarata aperta o limitata, senza inventare esiti. M6 non è avviata da questo lavoro.
