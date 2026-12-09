# V2.3 — Risultati e join

La cache del catalogo include il codice del reader e rifiuta oggetti legacy senza `describe_tables`; un import legacy viene ricaricato prima della costruzione. Correzione verificata con tre test mirati, incluso il percorso risultato/join. Dopo un aggiornamento dell'app ricaricare la pagina.

Implementazione locale, milestone ancora in verifica manuale. Il catalogo mostra risultati cliccabili; aprire una tabella abilita la selezione diretta di colonne o celle e il tasto **Seleziona tutta la tabella**. **Avvia ricerca** avvia il matching: le selezioni e i filtri da soli non eseguono ricerche Elasticsearch. Entrambe le ricerche offrono **Top 10 / Top 20 / Personalizzato / Tutti**; tutti rimane paginato (25 risultati per pagina), senza caricare insieme l'intero catalogo.

La UI conserva titolo, dimensioni fisiche (incluse le righe header), **Tempo di ricerca** e azioni essenziali. Il tempo del catalogo misura la query metadati; quello dei candidati misura motore e verifiche, senza rendering browser. L'ID appare come **id**: al clic si rivela e tenta la copia negli appunti, con fallback per browser che negano Clipboard API. Il browser può comunque negare la copia: questo va verificato manualmente.

I candidati mostrano titolo e dimensioni lette con una proiezione scalare del catalogo; le celle vengono caricate solo aprendo il candidato. **Apri** mostra sorgente e candidata affiancate, colonne sorgenti selezionate in blu e valori condivisi con `✓`. Tutte le corrispondenze rimangono nel pannello chiuso **Corrispondenze**; telemetria nel pannello **Dettagli della ricerca**. La nuova query apre la candidata come sorgente.

Il pannello join richiede esplicitamente una colonna sorgente, una candidata e almeno un attributo. Usa tutte le righe dati sorgenti e normalizzazione V1, conserva testo originale e duplicati, lascia senza match le chiavi nulle e mostra il numero previsto di righe prima dell’export. Le righe esclusivamente header non partecipano; celle header in righe miste non diventano dati. Per limitare l’uso memoria l’anteprima è di 50 righe e al massimo 100.000 celle; l’export ammette fino a 100.000 righe, un milione di celle e 16 Mi caratteri. Oltre i limiti mostra errore senza troncamento. Le intestazioni CSV includono indice e provenienza per distinguere nomi ripetuti. Il CSV non modifica le sorgenti.

Test mirati eseguiti: `python -m pytest tests/test_v2_join.py tests/test_table_catalog.py::test_result_details_and_join_ui -q --tb=short`, 4 superati. Test su fixture, non prova del rendering o delle prestazioni reali. Regressione offline eseguita dall’utente: **240 test superati, zero fallimenti/errori/saltati, 273,04 s**; le integrazioni sono escluse dal comando. Report JUnit locale `results/validation/v2-3-offline.xml`. Comando usato:

```powershell
.\analysis\check_v2_3.ps1
```

Il controllo live full è documentato nella [guida query](query_builder.md); la prova visuale V2.3 resta da eseguire; Il successivo smoke full dell’utente è riuscito: entrambe le modalità, zero discrepanze; [review](../../results/validation/v2-2-live-summary.json). Nessuna rigenerazione M2, reindicizzazione o pulizia dei dati. La successiva milestone V2.3.1 riguarda la proposta di pulizia, dopo navigazione dei risultati.

Verifica dopo la semplificazione UI: `python -m pytest tests/test_table_catalog.py tests/test_v2_join.py -q --tb=short`, **18 superati in 22,58 s**. Coperti selezione parziale e colonna intera, ricerca solo al clic, limiti 10/20/custom/tutti, metadati scalari limitati, apertura del confronto, nuova query e join. Il test del controllo id verifica il codice HTML/JS e il testo iniziale; non prova i permessi clipboard del browser. La regressione completa precedente resta storica, non ripetuta per questo task.
