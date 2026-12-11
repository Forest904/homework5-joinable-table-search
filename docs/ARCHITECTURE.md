# Architettura · Source Discovery

## Struttura obiettivo

| Componente | Responsabilità |
|---|---|
| Streamlit | Navigazione, stato della sessione, input e presentazione. Interagisce con il backend tramite HTTP locale. |
| Backend Python | Processo separato con API tipizzata per stato, catalogo, ricerca e anteprima. Valida le richieste e traduce indisponibilità, input non valido e snapshot superato in errori distinguibili. |
| Casi d'uso | Consultazione del catalogo, scoperta di candidati e anteprima dell'integrazione. Dipendono da contratti per dati, posting, ricerca semantica e stato delle generazioni. |
| Adattatori | DuckDB legge Parquet per catalogo, celle e frequenze. Elasticsearch fornisce indici distinti per catalogo ibrido e ricerca esatta. L'inferenza opera in locale. Il backend collega gli adattatori e valida la configurazione all'avvio. |
| Bootstrap e build | Comando e processo distinti dal sito. Preparano i servizi e producono, validano e attivano le generazioni consumate dal backend. |

Le risposte di catalogo e ricerca identificano lo snapshot usato. Il backend controlla lo snapshot ricevuto nelle operazioni successive. Se è cambiato, restituisce un errore dedicato e la UI chiede di ricaricare e riconfermare la selezione. [Requisiti di prodotto](PRD.md)

## Bootstrap e ciclo di vita delle generazioni

Il comando unico per Windows parte da un checkout con Python 3.12, Git LFS e un runtime Docker compatibile. Controlla questi prerequisiti, crea o riusa `.venv` e installa le dipendenze fissate. L'input previsto è `tables.tar.gz` (1.037.351.407 byte), distribuito tramite Git LFS previa verifica di supporto e quote del remoto. Il comando accetta anche il percorso di una copia locale. Entrambi gli ingressi richiedono un archivio materializzato e il confronto con lo SHA-256 versionato.

1. Verificare hash e spazio per estrazione, build, indici e conservazione della generazione attiva. Estrarre solo `tables.json` in un file temporaneo e pubblicarlo in `data/raw/` a estrazione completata. Rifiutare membri ambigui e preservare un raw esistente di provenienza diversa.
2. Avviare Elasticsearch locale e attendere che sia disponibile. Riutilizzare la generazione attiva se compatibile. Per una build esplicita, produrre Parquet, frequenze e indici con nomi isolati per generazione. Registrare hash del raw, revisione del codice, configurazione, versione degli schemi e identità degli indici.
3. Validare artefatti e indici prima della pubblicazione. Cambiare atomicamente il riferimento alla generazione attiva solo a verifiche concluse. Una build interrotta lascia attivo il riferimento precedente. Il ripristino seleziona una generazione conservata e ne verifica la disponibilità prima di riattivarla.
4. Avviare backend e Streamlit, controllarne la disponibilità e mostrare URL e stato. All'avvio ordinario verificare manifest, presenza e identità degli artefatti. Riservare ricalcolo degli hash dei file grandi e riconciliazione completa alla build o a un controllo esplicito.

Il backend espone per ogni capacità i prerequisiti e il relativo esito: soddisfatto, mancante, incompatibile o indisponibile. La UI presenta la checklist per catalogo, ricerca ibrida, ricerca esatta, ricerca semantica e anteprima, con l'azione correttiva. Se il backend è irraggiungibile mostra uno stato dedicato per la connessione. Il comando riporta fase, errore e azione di ripristino anche quando il sito non è raggiungibile.

## Dati e identità

La pipeline legge Mentor Tables in streaming e scrive Parquet in batch con schemi espliciti. Il catalogo conserva ID stabili di tabelle e colonne, intestazioni, metadati disponibili e riferimenti alle celle. Le celle conservano `cleanedText`, coordinate originali e flag header per cella. Le anteprime leggono solo i dati richiesti e la UI mantiene la griglia sparsa e rende il testo come dato.

Il pacchetto del catalogo e delle celle è distinto dagli artefatti per gli esperimenti. Manifest e validazioni dichiarano snapshot, provenienza e compatibilità di catalogo, frequenze e indici. Ogni servizio risolve gli ID sullo snapshot cui appartiene il risultato. Se un artefatto è assente o incompatibile, la UI segnala quale operazione è indisponibile. [Avvio e artefatti](README.md) · [Inventario raw](../data/raw/README.md)

Il corpus elaborato registra 550.271 tabelle e 2.469.387 colonne, di cui 2.355.380 con almeno un valore. [Scansione](../results/statistics/discovery-full.json) · [Elaborazione](../results/statistics/m2-full.json) · [Riconciliazione](../results/validation/v2-1-full-summary.json) · [Grafici](../results/figures/overview/index.html)

### Contratto dal raw all'indice

1. Identificare ogni record tramite posizione nel raw e, quando leggibile, ID della tabella. Scartare record non decodificabili o incompatibili con lo schema e tabelle con coordinate duplicate o fuori dimensione. Escludere tutti i record che condividono un ID duplicato, come nella pipeline di riferimento. Ogni scarto riporta posizione, ID disponibile e motivo. Conservare il raw immutato e mantenere sparse le celle mancanti.
2. Derivare per ogni colonna l'insieme dei distinti dalle sole celle dati. Escludere header, testo mancante o nullo e stringhe vuote dopo il trim. Confrontare i valori rimanenti come stringhe sensibili alle maiuscole, senza conversioni numeriche o semantiche. Eventuali varianti di pulizia hanno manifest, indice e risultati distinti.
3. Riconciliare record letti con accettati e scartati, tabelle accettate con righe del catalogo, colonne fisiche con il totale nei Parquet e colonne non vuote con i documenti del full esatto. Per ogni valore, la frequenza conta le colonne distinte che lo contengono. La somma delle frequenze deve coincidere con la somma delle cardinalità distinte delle colonne. Verificare anche la corrispondenza tra frequenze e posting. Un'incoerenza blocca l'attivazione.

Il report del corpus indica perimetro e denominatore di ogni statistica. Riporta distribuzioni e percentili di righe, colonne, null, vuoti e distinti, frequenze per valore, lunghezze delle posting e chiavi ripetute. Distingue misure complete da stime campionarie. Le code delle distribuzioni guidano la scelta di query costose e di casi in cui il join può moltiplicare le righe. [Protocollo](VALIDATION.md)

### Preprocessing e schemi logici dei Parquet

Il lettore scansiona il JSONL in streaming e registra la posizione di origine. Dopo la validazione della struttura, conserva testo osservato, coordinate e stato delle celle, poi deriva i valori di ricerca con la normalizzazione della baseline. I writer lavorano per batch con limiti configurabili di righe e byte. Il manifest registra anche memoria assegnata e spazio temporaneo. Il pilot guida i limiti e la disposizione fisica dei Parquet. Gli schemi logici sono comuni a tutti gli ingressi.

| Artefatto | Unità e contenuto |
|---|---|
| Catalogo | Una voce per tabella accettata con ID, provenienza, dimensioni dichiarate e osservate e riferimento ai dati della tabella. |
| Tabelle sparse | Colonne e celle osservate con coordinate originali, `cleanedText`, stato del testo e flag header. Le posizioni assenti restano rappresentate dall'assenza di una cella. |
| Vista di colonna | Una voce per colonna fisica con ID stabile, tabella e posizione, intestazione, conteggi, distinti normalizzati e indicatori derivati. Conserva i distinti originali per il confronto esatto anche se l'indice usa una codifica diversa. |
| Frequenze globali | Una voce per valore normalizzato con numero di colonne distinte che lo contengono nello scope. |
| Derivati di scoperta | Profili di tabella e colonna e archi di provenienza, riferiti agli ID e allo snapshot. |

Testo osservato e valore normalizzato hanno ruoli distinti. I letterali validi come `0`, `NA` e `null` restano stringhe. Tipi inferiti, sinonimi e conversioni sono segnali separati. Per stimare l'unicità bastano i conteggi della colonna. Per spiegare la cardinalità di un join, calcolare le frequenze di riga per valore o tupla sulle colonne delle coppie selezionate, a partire dalle celle. Il limite di scansione determina il perimetro della misura. La build iniziale non materializza conteggi di riga per ogni coppia valore–colonna. [Definizioni per l'atlante](DATA_ANALYSIS.md)

### Ingressi della pipeline e isolamento

La pipeline accetta tre livelli espliciti: corpus sintetico, campione Mentor e corpus full. Il livello campione ha due ingressi distinti, pool uniforme e casi mirati. Tutti usano lo schema JSONL Mentor e lo stesso percorso di parsing, normalizzazione, produzione dei Parquet, indicizzazione e verifica. Ogni ingresso ha una generazione, manifest, directory di output e indici propri. La selezione è esplicita e il nome della generazione identifica anche il perimetro dei risultati.

Il corpus sintetico manuale è versionato con i suoi attesi. I casi di stress si generano in uno spazio di test. Il campione reale viene estratto in streaming dal raw, conservando record e posizione di origine, e resta un artefatto locale. Il manifest del campione lega selezione e contenuto al raw originale. L'applicazione consuma la generazione selezionata e il contratto di snapshot vale anche per le prove ridotte.

La scansione del raw necessaria al campionamento è distinta dalla build full. Il full viene costruito in una nuova generazione dopo i controlli previsti sui livelli ridotti. L'attivazione avviene solo dopo la riconciliazione di artefatti e indici. [Criteri di passaggio](VALIDATION.md) · [Dati sintetici](../data/synthetic/README.md)

## Aggregati per l'atlante

Un comando di analisi offline legge uno snapshot validato e produce aggregati con manifest, schema, perimetro e versione delle metriche. Le descrittive full e i probe con seed rimangono distinguibili. Per i probe si registrano selezione e configurazione sperimentale. Il backend verifica la compatibilità con lo snapshot, espone KPI, distribuzioni, segmenti e probe e distingue artefatti mancanti da incompatibili. La pagina filtra segmenti precalcolati. Le figure statiche leggono gli stessi aggregati. Il backend serve questi risultati senza interrogare il raw o rilanciare gli esperimenti durante la navigazione. [Specifica dell'atlante](DATA_ANALYSIS.md)

## Indici per scopo

Il [mapping esatto attuale](../config/mapping.json) usa un documento per colonna, valori `keyword` e campi accessori come intestazione e conteggi. Il disegno obiettivo separa le appartenenze valore–colonna dagli indici di scoperta. Tutti gli indici identificano la generazione da cui derivano.

| Indice | Documenti e campi | Utilizzo |
|---|---|---|
| Esatto per colonna | Un documento per colonna indicizzabile con ID stabile, ID tabella, posizione e termini distinti per l'uguaglianza esatta, in un campo `keyword` senza tokenizzazione. | Ogni posting rappresenta appartenenza. MergeList conta al massimo un contributo per valore e colonna. Intestazione, conteggi ed esempi si risolvono per ID dopo il ranking. |
| Catalogo per tabella | Un documento per tabella con titolo, intestazioni, metadati disponibili e profilo, con campi lessicali e vettoriali. ID articolo e vicini risolti sono campi esatti. | Recupero ibrido dalla home e lookup dei legami. La provenienza del legame si verifica negli archi dello snapshot. |
| Scoperta per colonna | ID di colonna e tabella, intestazione, profilo, vettore, indicatori di tipo e copertura. | Recupero semantico ed evidenze. Il grafo può ampliare o riordinare questo insieme. |

### Valori esatti oltre il limite del termine

Misurare in byte UTF-8 il termine effettivamente inviato. Usare uno spazio di chiavi distinto per termini diretti e digest, per esempio prefissi riservati dalla codifica `v1:` e `sha256:`. In indicizzazione e query, se il termine diretto codificato supera il limite del campo, usare SHA-256 dei byte UTF-8 del valore normalizzato. Conservare il valore integrale nel Parquet. La posting del digest contiene candidati. Prima di ogni incremento, verificare l'appartenenza del valore originale nei distinti della colonna dello stesso snapshot. Una collisione aggiunge al più lavoro di verifica. Se manca il Parquet compatibile o la verifica fallisce, interrompere la ricerca con errore. Registrare versione della codifica e numero di valori e appartenenze instradati al percorso digest.

### Build e pubblicazione

La build procede da validazione raw a scrittura e riconciliazione dei Parquet, poi carica gli indici in bulk con ID deterministici, mapping espliciti e limiti per documenti e byte. Verificare anche gli esiti per singolo documento. Uno snapshot con errori di bulk irrisolti o riconciliazioni incomplete resta inattivo.

Registrare hash di input e Parquet, versioni di schema, normalizzazione, mapping e codifica, identità degli indici e conteggi per scope. Prima dell'attivazione, verificare la corrispondenza tra documenti esatti e colonne indicizzabili e riconciliare la somma delle frequenze con la somma dei distinti per colonna. Nei controlli sul percorso digest, confrontare con le frequenze solo le appartenenze confermate. [Verifiche e misure](VALIDATION.md)

## Servizi di scoperta

| Servizio | Ingresso | Risultato e responsabilità |
|---|---|---|
| Catalogo ibrido | Richiesta testuale | ID di tabelle ordinati, punteggi e segnali di pertinenza. Elasticsearch combina segnali lessicali e rappresentazioni semantiche calcolate in locale su titoli, intestazioni e descrizioni disponibili. Le citazioni dei metadati derivano dalle tabelle reali. |
| Join esatto | Snapshot, ID della tabella e della colonna, k | ID di colonne diverse dalla colonna interrogata, overlap positivo, denominatore della copertura ed esempi. MergeList legge le posting complete e incrementa una volta per valore distinto condiviso. Ordina per overlap decrescente e ID in caso di parità. k limita solo il risultato finale. |
| Join semantico | ID della tabella e della colonna | Coppie di colonne candidate, segnali semantici ispezionabili ed evidenza distinta sui match effettivi. La compatibilità suggerita resta una decisione da confermare nell'interfaccia. |
| Esplorazione semantica | ID della tabella e della colonna | Tabelle ordinate con colonne affini, evidenze di contenuto e relazioni di provenienza. Il recupero ammette candidati senza overlap. |

Il punteggio di navigazione del catalogo resta separato da quello di join. La ricerca esatta usa Elasticsearch per le posting logiche con query esatte paginate in una vista coerente. Verifica l'identità di indice e artefatti. Retry e cursori preservano completezza e unicità. Brute Force resta un oracolo indipendente. Le eventuali viste aggregate per tabella dichiarano il proprio ordinamento separatamente. [Manifest dell'indice](../results/benchmarks/mentor-m3-full-v1-index.json)

Una query senza distinti validi viene rifiutata prima del recupero delle posting. Una ricerca completa può restituire zero risultati. Se un timeout o una pagina incompleta impedisce il conteggio completo, il backend restituisce un errore e scarta il ranking parziale.

Per la consegna il gruppo ha confermato il 5 dicembre 2026 l'uso di Elasticsearch, che incorpora Lucene. La scelta del modello semantico e il modo di combinare i segnali del catalogo si validano su richieste e coppie annotate, con misure di pertinenza, latenza e risorse.

## Profili semantici e recupero

### Profilazione offline con Qwen

Il worker offline legge il pacchetto Parquet V2 validato e chiama l'API locale di Ollama su una rete Docker dedicata in WSL 2. Il server ha due Xeon Gold da 32 core ciascuno, 100 GB di RAM dichiarati e una RTX 5000 Ada. La variante desktop ha 32 GB di VRAM. Il preflight rileva le risorse visibili e verifica la residenza del modello in GPU. Il candidato iniziale è Qwen2.5 1.5B Instruct Q4_K_M. Il confronto usa Qwen3 4B Instruct 2507 Q4_K_M, pubblicato nel catalogo Ollama. [Specifiche NVIDIA](https://www.nvidia.com/en-us/products/workstations/rtx-5000/) · [Ollama su Docker](https://docs.ollama.com/docker)

Prima dell'inferenza, il worker misura la copertura sull'intera griglia dichiarata, escludendo le posizioni di intestazione. Conta come mancanti le celle assenti, nulle, senza testo o vuote. Salta le tabelle senza dati e quelle con più del 50% di posizioni mancanti. Per le altre, ricava il tipo dai valori presenti, conserva l'indicazione di chiave dichiarata dalla fonte e calcola minimo e massimo sulle colonne di date o timestamp ISO omogenei. Normalizza in UTC i timestamp con offset. Identificatori numerici con zeri iniziali e date ambigue sono trattati come testo.

Il prompt usa contesto, intestazioni, tipi, flag di chiave, estremi temporali e fino a cinque righe d'esempio. Raggruppa al massimo quattro colonne per richiesta e limita il payload dei dati a 650 byte e l'output del modello a 96 token. Il worker associa il JSON restituito agli ID originali, aggiunge «chiave dichiarata» alle etichette pertinenti e integra nella descrizione le date o gli intervalli verificati di tutti i blocchi. Il Parquet `mentor-ollama-profile-v2` conserva questi attributi per colonna.

Il launcher avvia un worker Docker remoto via SSH. SQLite conserva i checkpoint per tabella. Il Parquet dei profili LLM viene pubblicato con rinomina atomica e comprende le sole descrizioni validate. Il report conserva identità, hash e conteggi distinti per descritte, saltate e pendenti. Per le saltate conserva anche il motivo e la misura di copertura. Una run è completa quando tutte le candidate sono descritte oppure saltate per copertura. Per gli embedding registrare anche l'identità dell'encoder e il fingerprint del profilo. Se l'indice usa profili da metadati, registrarli con origine esplicita.

Il manifest di selezione congela il full oppure il campione rappresentativo dimensionato dalla calibrazione e stratificato per righe, colonne e presenza di contesto. Nello sviluppo dell'indice semantico, usare gli ID di questa generazione come perimetro dei candidati e mostrarlo nella UI. Applicare lo stesso perimetro all'espansione semantica via grafo. [Procedura operativa](README.md#5-generare-le-descrizioni-con-ollama) · [Protocollo di validazione](VALIDATION.md#pilot-ollama-e-budget)

### Encoder e recupero ibrido

Il generatore e l'encoder sono modelli separati. Il pilot confronta un checkpoint Qwen generativo piccolo e uno più capace ammesso dal budget del server. Per gli embedding il riferimento iniziale è Qwen3-Embedding-0.6B. Confrontare il 4B solo se le risorse lo consentono. Scegliere la configurazione meno costosa che soddisfa i criteri di fedeltà e recupero fissati sul pilot. [Qwen3 Embedding](https://arxiv.org/abs/2506.05176)

Elasticsearch indicizza profili ed embedding di tabelle e colonne in indici separati con ID riferiti allo snapshot. La home interroga l'indice delle tabelle. La ricerca da colonna usa il profilo della colonna e il contesto della tabella. Entrambe fondono liste lessicali e vettoriali limitate con *Reciprocal Rank Fusion* (RRF). Il ranking online usa encoding della query, lookup indicizzati e combinazione di punteggi. La UI mostra i profili e le evidenze recuperati. Per la progettazione delle rappresentazioni di colonna si vedano [DeepJoin](https://www.vldb.org/pvldb/vol16/p2458-dong.pdf) e [WarpGate](https://www.vldb.org/cidrdb/papers/2023/p75-cong.pdf).

## Grafo delle fonti e ranking

### Grafo osservato e proiezione di ricerca

Ogni snapshot conserva in Parquet nodi tabella e articolo, archi diretti per i link espliciti risolti e archi di appartenenza all'articolo. Registrare direzione, fonte, identificatori e motivo di mancata risoluzione. Un articolo condiviso si rappresenta con il nodo articolo e i suoi archi di appartenenza. L'idea di navigare tra fonti tramite relazioni si rifà ad [Aurum](https://dspace.mit.edu/entities/publication/95356453-b1c6-45cf-8909-655696b90479).

La build conserva il grafo osservato e produce una proiezione distinta per il ranking. Ogni arco osservato ha un esito di selezione e un motivo. La proiezione esclude link ambigui e archi deboli identificati sul pilot. Limita la visibilità degli articoli ad alto grado con penalità e tetti per fonte. Rimuove i nodi isolati dopo pruning e inferenza. Il catalogo continua a contenere le relative tabelle. Vicini ammessi e ID articolo sono disponibili per lookup esatti.

### Inferenza e audit offline

Generare un insieme limitato di coppie per tabella usando vicinato indicizzato e recupero semantico. Un arco inferito richiede affinità semantica e almeno un riscontro indipendente, per esempio compatibilità strutturale o overlap informativo. Una seconda misura sullo stesso embedding non soddisfa il requisito. Stimare la confidenza con un modello leggero calibrato su coppie annotate del pilot, incluse coppie simili ma irrilevanti. Fissare sul pilot le soglie per ammettere un arco inferito ed escludere dalla proiezione un arco osservato fuorviante. Salvare confidenza, evidenze, versione del modello e motivo della decisione. Se la calibrazione è insufficiente, pubblicare la proiezione dei soli archi osservati verificabili e dichiarare l'inferenza indisponibile.

### Espansione e ranking online

1. Dalla colonna unire ai candidati ibridi una quota limitata di colonne delle tabelle vicine. Consultare link diretti, partenze da articolo condiviso e archi inferiti ammessi. Il passaggio via articolo vale come una sola relazione di provenienza. Applicare tetti per fonte, senza espansioni ricorsive.
2. Calcolare anche per i candidati aggiunti i segnali lessicali e vettoriali. Sulla lista unita assegnare i ranghi per ciascun segnale, con ID come spareggio e contributo nullo per un segnale assente. Calcolare RRF come somma dei reciproci di rango traslato e normalizzare rispetto al massimo teorico per due liste. Applicare la soglia minima di contenuto prima del contributo del grafo.
3. Usare `score finale = score contenuto normalizzato + λ × bonus grafo`. Per ogni relazione usare un peso per tipo, ridotto per il grado della fonte quando applicabile. Moltiplicare il contributo inferito per la sua confidenza. Sommare contributi distinti con tetto a 1. Il link diretto verificato pesa più dell'articolo condiviso. Congelare sul pilot offset RRF, soglia, pesi, penalità, λ e budget. Risolvere i pari merito finali per ID.
4. Registrare per ogni candidato canale di ingresso, rango prima del bonus e relazione che ha contribuito. La UI distingue link diretto, articolo condiviso e relazione inferita. Quando il grafo è indisponibile, restituire risultati ibridi con stato dichiarato. Le posting e il ranking di MergeList restano separati. [Confronti sperimentali](VALIDATION.md)

## Contratto di anteprima

La richiesta contiene un piano tipizzato con snapshot, ID delle due tabelle, coppie ordinate di colonne chiave e attributi confermati. Il servizio valida che gli ID appartengano alle tabelle e allo snapshot richiesto. Per una chiave composta, costruisce per ogni riga una tupla di componenti normalizzate secondo la baseline. Confronta tuple complete nello stesso ordine. Una componente mancante o vuota rende la chiave non abbinabile. Il left join conserva queste righe a sinistra e produce una riga di output per ogni abbinamento valido. Coppie aggiuntive sono scelte dall'utente dopo la ricerca a colonna singola.

La risposta contiene schema ordinato, righe esemplificative e diagnostica riferite al piano richiesto. Cercare esempi senza match, con match singolo e multiplo entro limiti di scansione, righe e celle restituite. Dichiarare ogni misura come completa, stimata, relativa al campione o indeterminata. Modificare le coppie o gli attributi invalida l'anteprima. Un nuovo snapshot richiede di ricaricare e riconfermare il piano.

## Baseline V1 e V2 nelle prove storiche

| Area | Base esistente |
|---|---|
| Interfaccia e catalogo | L’[Explorer V2](../demo/explorer.py) usa direttamente il [lettore Parquet](../src/tables/table_catalog.py). |
| Build | Il [builder Parquet V2](../src/tables/full_tables.py) e l’[indicizzazione M3](../src/index/m3.py) hanno ingressi separati. |
| Ricerca esatta | [Servizio di query](../src/query/service.py), [MergeList](../src/search/mergelist.py) e [Brute Force](../src/search/brute_force.py). I profili semantici e il grafo appartengono al sistema obiettivo. |
| Integrazione | [Piano left join](../src/join/left_join.py) a chiave singola con iterazione, anteprima ed export CSV nel codice attuale. L'obiettivo è la sola anteprima con chiave singola o composta. |

Verificare offline con una fixture dichiarata: avvio da checkout pulito, riuso, archivio assente o corrotto, spazio insufficiente, indicizzazione interrotta e ripristino. Provare una ricerca seguita da un cambio di snapshot prima dell'anteprima. Verificare anche la navigazione con indice indisponibile e i casi di anteprima definiti nel PRD. Separare la prova sul full con servizi reali e misurare tempi, risorse e copertura. Conservare generazioni e configurazioni di riferimento per confrontare qualità, copertura e prestazioni delle rigenerazioni.

Verificare il ranking esatto con attesi manuali, pari merito e posting multipagina, confrontando le liste ordinate con l'oracolo. Eseguire i controlli live separatamente su un indice esplicitamente autorizzato. Nei confronti di efficienza usare le stesse query, corpus, k e ranking, dichiarare warm-up, ripetizioni, cache e ambiente e registrare latenza, volumi letti, memoria ed errori. Per l'efficacia fissare il protocollo prima della campagna e documentare giudizi mancanti e copertura delle annotazioni. [Verifica MergeList](../results/validation/m4-summary.json) · [Preparazione campagna](../results/validation/m5-preparation-summary.json)

## Implementazione della pipeline lessicale

La [build lessicale](../src/lexical/generation.py) usa una lettura del JSONL per
produrre registro, catalogo, celle e distinti. La compattazione in DuckDB esclude
gli ID duplicati e calcola le frequenze nello stesso scope. Il registro conserva
linea, offset, digest e cause di scarto. Le celle sono ordinate per tabella
e blocchi di colonne e righe. SQLite contiene metadati scalari, locator dei
row group e frequenze. Parquet conserva la rappresentazione autorevole e il testo
integrale. L’audit opzionale confronta le celle persistite con i distinti derivati.
L’archivio, quando usato, richiede l’hash atteso esplicito.

La stessa generazione alimenta due [indici fisici](../src/lexical/indexes.py).
L’indice esatto codifica i termini e usa il digest per quelli sovralimite, con
verifica di appartenenza sui distinti integrali. Durante la build si riconciliano
tutti i documenti caricati, il mapping e probe di posting per fasce di frequenza.
A runtime ogni posting richiesta si riconcilia con la frequenza della generazione.
L’indice della home usa BM25 sui campi testuali con indizi per campo. Mentor
fornisce contesto e fonte come descrittori quando manca un titolo esplicito.
L’indice lessicale copre il ramo testuale del recupero ibrido previsto dal PRD.

Il [backend](../src/lexical/api.py) legge il riferimento atomico alla generazione
attiva. Espone `GET /status`, `/home`, `/table` e `/viewport` e
`POST /exact` e `/preview`. Le richieste successive alla home portano
lo snapshot. Una selezione superata restituisce HTTP 409. JOIN-1 parte da una
colonna fisica e restituisce colonne ordinate per overlap con esempi verificati.
L’anteprima riceve ID delle tabelle, coppie di indici fisici di colonna e attributi,
conta tuple complete sulle righe e dichiara i limiti di scansione. Nella pagina
lessicale Streamlit chiama queste API. Il flusso V2 sopra descritto resta accessibile
per confronti e dimostrazioni. [Avvio e ripristino](README.md#7-avviare-la-pipeline-lessicale-e-lexplorer-via-http)

### Derivato per le descrizioni Ollama

`description_inputs.parquet` è il sesto Parquet disponibile per uno snapshot
lessicale. Si genera su richiesta da catalogo, colonne e celle, in una directory
con manifest proprio. Ogni tabella ha un esito di copertura, un profilo tipizzato
per colonna e, quando idonea, esempi selezionati per blocco. Gli esempi conservano
la coordinata originale. Il riepilogo delle intestazioni copre l’intero schema.
Il worker serializza il prompt dal derivato e verifica snapshot e hash prima
dell’inferenza. I checkpoint sono legati al derivato e alla modalità di input.
La build lessicale ordinaria e il worker V2 restano utilizzabili indipendentemente.
