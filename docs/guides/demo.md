# M6 — App locale di ricerca

**App implementata e verificata il 7 dicembre 2026**, con Streamlit 1.68.0 già installato. Nessun plugin, nuovo servizio esterno o nuova dipendenza. L'app cerca tutti i risultati positivi; M5 conserva la valutazione top-10 già congelata e i suoi pacchetti originali. Query dimostrative, integrazione delle annotazioni, slide e prova di presentazione restano attività successive: M6 non è chiusa integralmente.

## Avvio e uso

Dalla root del repository:

```powershell
.\.venv\Scripts\python.exe -m streamlit run demo/app.py
```

Aprire <http://127.0.0.1:8501>. `.streamlit/config.toml` imposta ascolto su **127.0.0.1**, senza condivisione in rete, e disabilita la telemetria d'uso Streamlit. Server avviato anche durante questa verifica, con HTTP 200 e health `ok`; se non è più attivo, usare il comando sopra. Non avviare una seconda istanza sulla stessa porta. L'app non avvia Docker né crea indici.

1. Inserire un valore per riga: `Roma`, `Milano`, `Torino` su tre righe sono tre valori; `New York` sulla stessa riga è un unico valore. Una stringa `Roma Milano Torino` su una sola riga è un valore unico.
2. Premere **Cerca**. Il full è predefinito; scope alternativi disponibili nelle impostazioni avanzate. Prima della prima ricerca non viene contattato Elasticsearch.
3. Consultare il numero totale, il tempo di ricerca e la tabella, navigando tutte le pagine. 25/50/100/200 è la dimensione di visualizzazione, non un limite al ranking.
4. Selezionare una candidata della pagina e premere **Mostra valori**: intestazione, provenienza, valori condivisi e tutti i distinti sono consultabili. Anche i valori hanno filtro e paginazione di visualizzazione; il filtro non modifica matching o punteggi.
5. Esportare CSV o JSON se necessario. L'esportazione avviene al clic e include **tutto il ranking**, non soltanto la pagina o la top-10.

La query usa esattamente il preprocessing esistente: trim, deduplicazione, maiuscole conservate, nessuna tokenizzazione, filtro di frequenza o conversione dei letterali. Valori oltre 32.766 byte UTF-8 causano un messaggio esplicito, mai troncamento. Con un input vuoto l'app chiede almeno un valore e non avvia una ricerca. L'input per righe non rappresenta una singola cella contenente interruzioni di riga interne; non è stato aggiunto un formato JSON di input o un selettore di sorgenti.

Input manuale non identifica una colonna sorgente: nessuna tabella viene dedotta dai valori o esclusa automaticamente. La scelta di escludere l'intera tabella sarà applicabile quando si integrerà una sorgente identificata per ID; resta già applicata nei pacchetti M5, che questa app non modifica. Non sono ancora integrati i 30 casi di annotazione o un pannello di giudizio umano.

## Tutti i risultati e metadati progressivi

Per rispettare la richiesta di tutti i match senza scaricare milioni di testi:

- `src.search.mergelist.rank_all` recupera tutte le posting tramite PIT e usa lo stesso ciclo di conteggio della ricerca top-k. Ordina tutte le coppie `(column_id, overlap)` con `heapq.nsmallest(C, ...)`, C = numero di candidate. Pareggi per ID crescente; solo overlap positivi. Quando k=C, heapq può usare internamente il sort completo: non si dichiara il costo O(C log 10) della top-10.
- `search(..., k)` conserva firma, risultati e semantica. Il suo ciclo è stato estratto in `_count_matches`, condiviso dai due entrypoint, per evitare una seconda implementazione di MergeList nell'interfaccia. Brute Force resta indipendente. PIT chiuso anche in caso di errore; nessun ranking parziale mostrato.
- Il ranking completo conserva ID/punteggi in sessione. Ogni pagina carica soltanto i metadati dei suoi ID; i valori completi vengono richiesti soltanto per la candidata selezionata. Le pagine/dettagli già letti sono conservati nella sessione e non rilanciano la ricerca.
- Dopo la chiusura del PIT, i dettagli sono letti dallo stesso **indice fisico immutabile**. UUID e blocco scrittura sono verificati prima/dopo le letture; indici sostituiti, scrivibili o documenti mancanti/incoerenti producono errore. Non è previsto il supporto a indici aggiornati in concorrenza durante la consultazione. Nessuna query SQL o aggregazione Elasticsearch sostituisce il conteggio Python.

Memoria e ordinamento rimangono proporzionali al numero delle candidate. Paginare il browser evita di trasferire tutti i metadati, ma non elimina il costo del ranking completo. Query frequenti possono essere più costose della selezione top-10; esportazioni grandi richiedono memoria aggiuntiva quando richieste dall'utente. Non viene introdotto alcun limite nascosto al numero dei risultati.

## Metriche, errori ed esportazioni

Tempo principale: normalizzazione, apertura/chiusura PIT, recupero completo, conteggio e ordinamento. Non include le letture successive delle pagine/valori, rendering o esportazione. Per `rank_all` i metadati non sono recuperati nella ricerca: `metadata_time_ms`/`metadata_requests` restano zero. I costi UI successivi sono separati; il contatore UI dei documenti conta le chiamate mget, non le chiamate amministrative di verifica UUID. Questi tempi interattivi non sono nuovi benchmark M5 o direttamente confrontabili con la top-10 comprensiva dei metadati dei vincitori.

Errori di connessione, indice incompatibile o ricerca incompleta sono visibili. Non avvengono avvio Docker, ricostruzione dell'indice o passaggio automatico ai dati sintetici. La modalità **Fixture sintetica (offline)** va selezionata esplicitamente ed è sempre etichettata; usa cinque colonne manuali M3 e non richiede Elasticsearch. È possibile provare `Roma` e `Milano` come due valori. Non è una query reale già scelta per la presentazione.

Il CSV contiene posizione, ID colonna/tabella, overlap, coverage, scope e UUID. Il table_id viene decodificato soltanto dal formato di ID stabile documentato. Il JSON aggiunge valori query, esclusioni, origine reale/sintetica, timestamp e metriche. Header e testi completi delle candidate non vengono recuperati in massa per l'export. Le fonti diventano link solo se HTTP/HTTPS; nessun HTML dei dati viene eseguito.

L'app conserva i risultati dell'ultima ricerca. Modificare testo, scope, pagina, dettagli o filtri non avvia un nuovo conteggio: occorre premere Cerca. Scope e origine dei risultati salvati restano visibili anche se i controlli sono cambiati. Un errore in una nuova ricerca rimuove i precedenti risultati per non presentarli come nuovi.

## Configurazione e verifiche effettive

`config/demo.yaml`: manifest degli scope esistenti, full predefinito, fixture, dimensioni di pagina e timeout. URL e page size delle posting riusati da `config/settings.yaml`; nessuna modifica a mapping, indici, raw, Parquet, normalizzazione o query/giudizi M5. `requirements.txt` richiede ora Streamlit >=1.68 per le API di download differito effettivamente verificate; il lock Windows già contiene 1.68.0. `pip check` riuscito.

Nuovi test `tests/test_demo.py`: 18 offline e una integrazione read-only sulla fixture M3 esistente. Confronti full ranking/top-k/Brute Force anche oltre 10k, input esatto, export completo, fonti non sicure, UUID e metadati mancanti, caricamento differito, navigazione fino alla sessantesima riga, submit e rerun senza ricerche implicite. Streamlit AppTest esegue le interazioni dell'app; non si tratta di una revisione visiva tramite screenshot.

Prime prove AppTest: due fallimenti per path relativo dello script nel test; poi un fallimento per simulazione incompleta del submit del form. Corretti percorsi assoluti e payload di submit nel test, senza indebolire gli attesi. Ultima suite completa:

```powershell
$env:M3_INTEGRATION_URL = 'http://localhost:9200'
.\.venv\Scripts\python.exe -m pytest --tb=short --junitxml=results/validation/m6-pytest.xml
# 168 superati, zero falliti/errori/saltati, in 57,81 s.
```

Incluse sei integrazioni: cinque preesistenti e la nuova M6 su indice fixture esistente. Le vecchie integrazioni creano solo propri indici sintetici isolati, conservati; non ricaricano il corpus. Evidenza compatta in `results/validation/m6-summary.json`; XML grezzo locale escluso da Git. Nessuna ricerca full costosa, campagna M5, commit o push avviati dall'agente in questo task.

La condivisione del ciclo di conteggio cambia l'hash del modulo `mergelist.py`: i manifest e le misure M3/M4/M5 precedenti rimangono evidenze del codice allora eseguito, non vengono riscritti o riattribuiti al codice nuovo. Per eventuali nuove misure registrare i fingerprint correnti. I test verificano il contratto invariato della top-k e il prefisso equivalente del ranking completo; non occorre ricreare gli indici.
