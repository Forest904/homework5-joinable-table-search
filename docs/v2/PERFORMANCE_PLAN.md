# Diagnosi prestazioni V2 — opzioni da scegliere

Richiesta del 9 dicembre: apertura candidate confermata funzionante; anticipare le prestazioni e rinviare la pulizia dati. Nessuna misura nuova è stata eseguita per preparare questa proposta. La scelta autorizzerà l'esecuzione autonoma dell'opzione selezionata, anche dei relativi comandi lunghi, come richiesto dall'utente per questa sessione.

## Opzioni cumulative

**Esito successivo:** l'utente ha scelto B; esecuzione conclusa con 55 confronti equivalenti e 252 test offline passati. [Rapporto e compromessi misurati](PERFORMANCE_REPORT.md). Le opzioni sotto conservano il perimetro proposto; C non è stata eseguita.

| Opzione | Lavoro autonomo | Budget massimo delle misure |
|---|---|---|
| A | Diagnosi e rapporto; nessuna ottimizzazione | 30 minuti |
| B (consigliata) | A, correzioni conservative dei colli misurati, confronto prima/dopo e test | 60 minuti |
| C | B, pilot page size e concorrenza limitata delle posting previsto da V2.4 | 120 minuti |

I budget sono limiti operativi, non stime di durata né promesse di miglioramento. Preparazione e test sono separati dalle misure. Al limite conservare i risultati parziali identificandoli e lasciare esplicitamente aperti i confronti incompleti. Nessuna ripetizione infinita in caso di servizio assente o memoria insufficiente.

## Diagnosi comune

| Percorso | Fasi da separare | Domanda |
|---|---|---|
| Primo accesso | import, verifica hash catalogo, prima query, lettura tabella, costruzione viewport | Quanto costa aprire la sessione rispetto a usarla? |
| Catalogo | count, filtro titolo/source/header, ordinamento dei soli ID, caricamento metadati della pagina | Una ricerca vuota, rara o comune cambia il costo? |
| Interazioni UI | cambio pagina, apertura candidata, selezione, rerun e serializzazione viewport | Quali letture o verifiche vengono ripetute senza necessità? |
| Parquet | lookup locator, row group, decodifica singola tabella, preparazione celle | I row group o le tabelle larghe dominano il tempo/RAM? |
| Candidati | identità/provenienza indice, hash delle frequenze, lookup df, PIT/retrieval, conteggio, creazione match, aggregazione, top-k | Il tempo viene speso in I/O, richieste o elaborazione Python? |
| Risorse | RSS del processo, RAM libera, eventuale paging e risorse Elasticsearch disponibili | La pressione memoria spiega la lentezza o è soltanto un'ipotesi? |

Fissare prima un workload piccolo: catalogo vuoto, stringa rara, stringa comune, pagina successiva; tabelle piccola/media/larga con ID conservati; query assente/rara/frequente e multicolonna con valori condivisi. Identificare i casi tramite i metadati esistenti, senza scansione raw. Limitare cardinalità e lavoro delle posting previsto da df; non usare un'intera grande tabella come stress test involontario.

Prima lettura dopo avvio e ripetizioni nello stesso processo vanno registrate separatamente: non chiamarle cache fredda/calda del sistema operativo senza controllo reale. Prevedere tre ripetizioni per caso, riducendole esplicitamente se il budget è insufficiente; riportare campioni grezzi, mediana e intervallo, non un p95 affidabile da tre misure. Registrare commit, diff/hash dei sorgenti modificati, versioni, configurazione, hardware e processi concorrenti osservabili. Non chiudere app dell'utente né cambiare servizi per isolare il sistema.

Il rendering completo richiede osservazione browser: se gli strumenti locali disponibili non lo consentono, dichiararlo non misurato e separare preparazione/serializzazione Python. Il timer motore non rappresenta il tempo completo percepito dall'utente. Il profiler, se usato, produce misure separate con overhead dichiarato.

## Ottimizzazioni ammesse in B

Solo dopo la misura: evitare scansioni o decodifiche ridondanti nei rerun; riuso limitato di risorse immutabili verificate con invalidazione su identità/versione; proiezioni/paginazione del catalogo; verifica delle frequenze distinta dal lookup; riduzione di allocazioni e lavoro ripetuto nel motore. Cache di sole risorse/metadati con limiti espliciti, non cache completa del corpus o delle posting. Non saltare controlli di integrità o provenienza per velocizzare.

Accettare modifiche soltanto con risultati equivalenti e confronto prima/dopo sul medesimo workload. Conservare casi peggiorati e costi di memoria. Niente nuovi servizi, dipendenze sostanziali, rigenerazioni, indici derivati o modifiche della semantica.

## Pilot aggiuntivo C

Confrontare page size 1.000/2.500/5.000/10.000 e concorrenza limitata (prima 1/2, 4 solo se risorse e protocollo PIT lo consentono). Mantenere posting complete e snapshot coerente, controlli df, gestione di errori e chiusura PIT. `_msearch` rimane un'alternativa da valutare, non un obbligo di implementarlo senza beneficio atteso. Verificare determinismo e equivalenza completa sui casi pilot; BF indipendente sulle fixture, nessuna nuova scansione BF full. Nessun troncamento per ottenere tempi migliori; conservare la via sequenziale.

## Consegna

Rapporto con costo per fase, colli dimostrati e ipotesi residue, misure grezze separate, risultati dei test, confronto prima/dopo se applicabile e configurazione motivata. Non presentare il pilot come campagna scientifica M5 o efficacia semantica. Raw, M2, Parquet originali e indice esistente rimangono invariati. Nessun avvio servizio o reindex automatico; se Elasticsearch manca, completare diagnosi locale e documentare il limite. Nessun push aggiuntivo implicito alla sola scelta: resta valida l'autorizzazione già data per la conclusione V2.3.
