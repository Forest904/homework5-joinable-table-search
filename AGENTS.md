# Regole operative del repository

## Contesto minimo

All’inizio di un task leggere soltanto questo file e [STATE](docs/v2/STATE.md). Verificare `git status` e i file che si intendono modificare; preservare il lavoro locale. Proseguendo lo stesso task, rileggere i documenti solo se cambiano o manca una decisione necessaria. Non leggere integralmente V1, PRD, roadmap, decisioni o archivio per impostazione predefinita.

STATE è l’unico riepilogo operativo corrente; aggiornarlo a fine task con esiti verificati, blocchi e prossima azione. Non accumularvi cronologie o comandi. Roadmap conserva i criteri di accettazione; le guide contengono i comandi canonici; i rapporti conservano le evidenze. Registrare decisioni significative nel registro, senza duplicarle negli altri punti di ingresso.

## Regole permanenti

**Avvio applicazione: solo V2.** L'unico entrypoint Streamlit è `demo/explorer.py`, porta 8502, scope full. Seguire esclusivamente `docs/guides/quickstart.md` per avvio e trasferimento dati. `demo/app.py` e il selettore fixture V1 sono stati rimossi. `columns.parquet` e `tables.parquet` M2 NON permettono di visualizzare le tabelle complete: occorre il pacchetto `data/processed/v2/v1/full/` con `full_tables.parquet`, `catalog.parquet`, `manifest.json`, `validation.json`. Per cercare candidati servono anche frequenze full e indice Elasticsearch esistente compatibile. Se mancano artefatti, elencarli e chiedere al gruppo quelli già prodotti; non scaricare solo M2, non rigenerare, non reindicizzare e non ripiegare sulla V1 o su fixture. Le guide V1 descrivono esperimenti storici, non il setup corrente.

La consegna del docente prevale; la V1 è la baseline scientifica. Implementare solo il task autorizzato. Chiedere una decisione umana se una variazione non approvata cambia semantica, backend o risultati scientifici. Backlog, vecchi prompt e documenti archiviati sono contesto storico, non autorizzazioni.

Conservare i quattro Parquet canonici: full V2, catalogo V2, columns M2 full e values full. Gli altri Parquet e i vecchi grafici full/sample sono stati ritirati su richiesta dell'utente; non ricrearli automaticamente. `results/figures/overview/` è immutabile in ogni suo file. Preservare raw, indici compatibili, manifest, query e giudizi originali; i riferimenti a output ritirati nei manifest descrivono run storici e non vanno riscritti. Non rigenerare M2, riscaricare il corpus, reindicizzare, cancellare indici, avviare campagne costose o servizi senza autorizzazione pertinente. Nessun fallback silenzioso a raw, fixture o scope ridotti. Non pubblicare dati privati o segreti.

Matching esatto su distinti normalizzati V1, testo `cleanedText`, coordinate originali e flag header per cella. Nessuna tokenizzazione, BM25, embedding, inferenza di chiavi o pulizia semantica automatica. MergeList legge posting complete e coerenti, conta in Python e applica il ranking deterministico; k non limita le posting. PIT/cursori, errori e retry devono impedire duplicati e risultati parziali. Brute Force resta indipendente. DuckDB serve a catalogo, frequenze e analisi; non sostituisce il conteggio MergeList. Consultare i contratti pertinenti prima di modificarli.

Elaborare in streaming e batch, con schemi espliciti e risorse configurabili; non caricare il corpus intero in RAM. UI sparsa e testo escapato; servizi soltanto localhost. Logica riutilizzabile in `src/`, UI in `demo/`, nessuna nuova dipendenza sostanziale senza motivazione e approvazione.

Verificare modifiche funzionali con Pytest e fixture attese; usare confronti differenziali quando cambia la ricerca. Separare integrazioni live e test offline; nessuna modifica della ground truth per far passare i test. Dichiarare esecuzioni, fallimenti, esclusioni e limiti reali; nessun risultato o giudizio umano inventato. L’utente esegue personalmente i comandi lunghi: prepararli nella guida pertinente, consegnarli e revisionarne poi gli esiti. Non ripeterli automaticamente.

Lavorare su `main` secondo l’incarico corrente. Commit/push richiedono autorizzazione già presente nella sessione o in STATE; non richiederla di nuovo. Nessun force-push, reset distruttivo, merge o tag implicito.

## Consultazione mirata

| Task | Leggere soltanto le parti pertinenti |
|---|---|
| Milestone corrente | Sezione corrispondente della [roadmap V2](docs/v2/ROADMAP_V2.md) e guida indicata in STATE |
| Dati / catalogo / UI | [PRD V2](docs/v2/PRD_V2.md) §2–3; [schema](docs/v2/PLAN_V2_1.md) se cambia la persistenza |
| Ranking / posting | PRD V2 §4; [contratti V1](docs/v1/search.md) se toccati snapshot, backend o baseline |
| Join | PRD V2 §6 e guida risultati/join |
| Performance / valutazione | PRD V2 §5/7; [protocollo M5](docs/v1/experimental_protocol.md) solo se coinvolto |

L’[indice](docs/README.md) offre gli altri riferimenti su richiesta. Archivio e V1 conservano le informazioni complete e non aggiungono obblighi di lettura universali.
