# Stato operativo — 9 dicembre 2026

## Incarico e autorizzazioni

**Opzione B conclusa:** diagnosi completa e ottimizzazioni conservative, scelte dall'utente con esecuzione autonoma anche dei comandi lunghi entro 60 minuti di misure. Due run principali 480,95 s, probe supplementari sotto un minuto. Prestazioni prima della pulizia dati, rinviata dopo V2.4. C (page size/concorrenza), pulizia e campagne M5 non autorizzate da questa scelta: non avviarle automaticamente.

Lavorare su main. L'utente ha richiesto esplicitamente il push dello snapshot corrente V2.1–V2.4, anche con gate manuali aperti: questa pubblicazione non implica la chiusura di V2.3. Nessun force-push/tag. Il riordino documentale approvato è completato; ingresso minimo AGENTS + questo file, archivio e V1 su richiesta.

## Stato verificato

- V1 immutata: M0–M4 concluse; giudizi/campagna M5 e presentazione M6 aperti.
- V2.0 conclusa; V2.1 pilot/full riconciliati senza discrepanze. Full valido in `data/processed/v2/v1/full/`; tentativo incompleto conservato in `full-interrupted/`. [Rapporto full](FULL_V2_1.md).
- V2.2/V2.3 locali: solo full, Parquet per display, selezione di celle/colonne o tutta tabella, ricerca esplicita, filtri 10/20/custom/tutti, ID rivelato/copiato al clic, confronto affiancato, nuova query e left join limitato. L'utente conferma ora l'apertura delle candidate. CSV join reale, due ranking e caso sparso conservano le prove browser ancora da completare; clipboard/rendering non misurati automaticamente.
- B: catalogo temporaneo compatto (nessuna riscrittura originali), filtro unico, riuso footer, frequenze limitate con invalidazione e hash sulle nuove versioni, connessione IPv4, fan-out delle posting condivise senza cache posting. Metadati confrontati integralmente su 550.271 righe; 55 confronti prima/dopo equivalenti. [Rapporto](PERFORMANCE_REPORT.md), [evidenza](../../results/validation/v2-4-summary.json).
- **252 test offline passati, 6 integrazioni deselezionate, zero errori/fallimenti/saltati, 37,71 s; pip check riuscito.** Pilot full live distinto dai test d'integrazione esclusi, indice immutabile verificato a ogni ricerca. Nessun servizio avviato, M2/raw/indici modificati o ricostruiti.
- Catalogo e query successive migliorati; query frequenti ancora circa 8–10 s, retrieval dominante. Primo AppTest 3,38→3,91 s e picco processo 775→851 MB: compromessi dichiarati, non presentare una riduzione RAM o un miglioramento del primo avvio. Cache OS/carico concorrente non controllati; rendering browser non misurato.

## Prossima azione

Revisionare il rapporto B e decidere se autorizzare il pilot posting C rimasto nella [roadmap V2.4](ROADMAP_V2.md). Non ripetere i run già validi né lo smoke V2.2 precedente. Per chiudere V2.3 rimane la prova manuale del CSV join e del workflow completo: [guida](../guides/results_join.md). La cache reader dipende dal codice e ricarica moduli obsoleti; ricaricare l'app dopo gli aggiornamenti, riavviando Streamlit se il processo conserva versioni precedenti.
