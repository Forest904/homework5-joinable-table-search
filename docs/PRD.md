# PRD · Source Discovery

## Problema e obiettivo

Chi esplora un argomento vuole trovare tabelle pertinenti anche senza conoscerne i titoli o il lessico. Chi lavora su un dataset vuole anche capire quali fonti possono arricchirlo. Source Discovery permette di trovare una tabella dalla home, cercare a partire da una sua colonna e verificare un join con una o più chiavi confermate. Il nucleo da dimostrare comprende ranking esatto con MergeList, recupero semantico oltre l'overlap letterale e anteprima corretta del join composto.

Il catalogo deriva da Mentor Tables. Tutte le tabelle di partenza e candidate provengono dal corpus preprocessato. Il flusso termina con un'anteprima. La union resta un'estensione fuori dal nucleo da dimostrare. Import CSV, cataloghi personali, servizi esterni, download CSV e produzione della tabella integrata completa sono fuori perimetro.

## Requisiti funzionali

### Avviare il sito e capire cosa manca

- **OPS-1 · Avvio riproducibile.** Da un checkout Windows con i prerequisiti dichiarati, un comando prepara ambiente, corpus, artefatti e indici, avvia il sito e mostra URL ed esito. Un secondo avvio con stato compatibile riusa la generazione validata. L'operatore può rigenerare dal raw e riattivare una generazione precedente.
- **OPS-2 · Checklist.** Il sito mostra distintamente lo stato di catalogo, ricerca ibrida, ricerca esatta, ricerca semantica e anteprima. Per ogni problema indica il prerequisito mancante, incompatibile o temporaneamente indisponibile e l'azione di ripristino. Se l'indice di ricerca manca e il catalogo è disponibile, l'analista può comunque sfogliare le tabelle.

### Trovare una tabella dalla home

- **CAT-1 · Scorciatoie.** La home mostra una selezione di tabelle con titolo, intestazioni selezionabili e accesso a un campione di righe. Selezionare una colonna da una scorciatoia apre lo stesso flusso di join disponibile dai risultati di ricerca.
- **CAT-2 · Ricerca in linguaggio naturale.** Una richiesta come «tabelle sui comuni con dati di popolazione» restituisce tabelle reali del catalogo. I risultati mostrano gli indizi disponibili, come titoli, intestazioni o descrizioni pertinenti. Ogni risultato consente di aprire la tabella, vedere intestazioni ed esempi e selezionare una colonna.
- **CAT-3 · Stati della ricerca.** Una query vuota mostra le scorciatoie. Per una query senza risultati, la pagina esplicita l'esito e consente di riformularla. Se la ricerca fallisce, mostra un errore distinto e permette di riprovare con la stessa richiesta.
- **CAT-4 · Reranking tramite metadati.** La home permette di confrontare l'ordine lessicale con quello riordinato dal grafo. Per i risultati che ricevono un bonus, mostra il rango lessicale e le evidenze di collegamento a una tabella di riferimento: link verso un articolo, articolo condiviso o intestazione condivisa. Se il grafo è indisponibile, la home restituisce l'ordine lessicale e indica lo stato del grafo.

### Esplorare tabelle a partire da una colonna

- **NAV-1 · Due azioni dalla colonna.** «Esplora tabelle simili» apre un elenco di tabelle con le colonne affini. «Trova colonne per un join» permette di scegliere tra ricerca esatta e semantica. La home offre esempi cliccabili che portano a entrambi i percorsi.
- **NAV-2 · Evidenze leggibili.** Ogni scheda distingue il significato della colonna, il motivo di un eventuale legame tra fonti e i valori effettivamente condivisi quando verificati. L'esplorazione resta utile con zero match. Da una lista di paesi si può trovare una colonna di codici paese e aprire la relativa fonte.

Il recupero semantico individua candidati affini per significato, anche con poco overlap. Il KG della home riordina candidati lessicali già recuperati sulla base delle relazioni osservate. L'estensione del grafo ai flussi da colonna richiede una valutazione dedicata.

### Aggiungere attributi con un join

- **JOIN-1 · Modalità esatta.** Dalla colonna selezionata l'analista ottiene il top-k delle colonne con overlap positivo, in ordine di overlap decrescente e ID in caso di parità. La colonna interrogata è esclusa. Ogni candidato identifica tabella e colonna e mostra overlap, numero di distinti nella query ed esempi di valori condivisi e assenti. Se la colonna non ha valori validi, spiega perché la ricerca non parte. Una ricerca interrotta è un errore, distinto dall'esito senza candidati.
- **JOIN-1b · Ricerca per tabella.** L'Explorer consente una query con colonne di più fonti, anche selezionando una tabella intera. Ordina le candidate per copertura media dei valori distinti esatti sulle colonne sorgenti. Mostra la query per fonte, posizione, totale, durata e abbinamenti per colonna. Il limite interattivo è di 32 colonne con valori validi.
- **JOIN-2 · Modalità semantica.** L'analista può scegliere la ricerca per significato, per trovare colonne compatibili anche con overlap basso. Il risultato spiega la proposta con segnali consultabili, come intestazioni, tipi o descrizioni. Mostra separatamente l'evidenza sui valori effettivamente corrispondenti. L'analista conferma la coppia di colonne prima di costruire il join.
- **JOIN-3 · Anteprima.** L'analista conferma o modifica chiavi e attributi. L'anteprima del left join mostra lo schema risultante e, quando osservabili, esempi con match singolo, senza match e con corrispondenze multiple. Spiega l'effetto delle chiavi ripetute sulla cardinalità. Dichiara la regola di uguaglianza sui valori e distingue una proposta semantica dai match effettivi, anche quando sono zero.

La ricerca semantica può suggerire la coppia paesi e codici paese. L'anteprima usa la regola di uguaglianza dichiarata. La conversione automatica tra codici e nomi è fuori perimetro.

- **JOIN-4 · Chiave composta.** Dopo aver scelto una tabella candidata, l'analista aggiunge e conferma coppie di colonne, per esempio città e provincia. Una riga corrisponde solo se tutte le componenti coincidono nella stessa coppia di righe. Una componente mancante o vuota impedisce l'abbinamento. Le righe sorgente senza match restano visibili nel left join. La ricerca di partenza ordina colonne singole. La scelta delle coppie aggiuntive spetta all'analista.

Mostrare i limiti raggiunti e distinguere conteggio completo, stima e osservazione sul campione. Quando la verifica è incompleta, indicare ciò che resta indeterminato. Modificare le chiavi o gli attributi richiede una nuova anteprima. Se cambia lo snapshot, chiedere di ricaricare e riconfermare la selezione.

### Capire il dataset

- **DATA-1 · Dentro il dataset.** Una pagina interattiva spiega forma e qualità del corpus, caratteristiche di colonne e valori, costo della ricerca ed effetto del join. Ogni grafico risponde a una domanda e dichiara popolazione e origine della misura.
- **DATA-2 · Esplorazione guidata.** L'utente filtra segmenti già disponibili, vede conteggi e percentuali e può aprire le tabelle o colonne dei probe. La pagina distingue descrittive full, probe ed esempi illustrativi e indica come produrre gli aggregati mancanti. [Metriche e grafici](DATA_ANALYSIS.md)

## Come valutiamo il prodotto

| Flusso | Evidenza di accettazione |
|---|---|
| Catalogo | Richieste con e senza corrispondenze, incluse parafrasi dei metadati. Verificare che ogni risultato esista nel corpus, riporti un indizio pertinente e permetta di selezionare una colonna. Misurare pertinenza e latenza. |
| Esplorazione | Dalla stessa colonna provare entrambe le azioni. Verificare che un risultato affine con zero match sia esplorabile e che i legami tra fonti siano distinguibili dai valori condivisi. |
| Avvio e ripristino | Verificare avvio da checkout pulito, riuso, errori di archivio e di spazio, indicizzazione interrotta e ripristino. Il comando indica la fase e l'azione utile. La checklist riflette le capacità effettivamente disponibili. |
| Join esatto | Verificare il top-k contro Brute Force, inclusi i pari merito. Provare chiavi duplicate, zero match e limiti raggiunti. Verificare esempi, schema e perimetro dichiarato dei conteggi. |
| Join semantico | Coppie annotate con overlap basso e coppie con valori simili ma significati diversi. Valutare suggerimenti pertinenti e falsi positivi, verificare che la spiegazione sia ispezionabile e che i match effettivi restino distinguibili. |
| Join composto | Confrontare l'anteprima a chiave singola e composta su un caso con omonimi. Verificare che match su righe diverse non formino una coppia valida. Coprire chiavi incomplete, duplicati e righe senza match. |

Registrare le misure con corpus, configurazione e modalità di ricerca dichiarati. Le soglie quantitative si stabiliscono quando esistono misure di riferimento o vincoli espliciti. [Protocollo di validazione](VALIDATION.md)

## Requisiti accademici

L'Homework 5 richiede MergeList per Joinable Table Search con Apache Lucene, verifica su tabelle costruite appositamente e valutazione di efficacia ed efficienza su Mentor Tables (slide 2). La presentazione di circa 20 minuti e la demo live illustrano corpus, scelte tecniche e metodologiche, obiettivi e metriche degli esperimenti (slide 3). Le statistiche includono conteggi, medie, valori nulli e distribuzioni di righe, colonne e distinti per colonna (slide 4). La relazione è prevista per il **13 dicembre 2026 alle 18:00** secondo le istruzioni della slide 5.

Il flusso esatto è quello di riferimento per la valutazione di MergeList. La ricerca semantica e l'anteprima composta hanno prove e criteri propri. [Fonti didattiche](SOURCE_DISCOVERY.md) · [Architettura](ARCHITECTURE.md)
