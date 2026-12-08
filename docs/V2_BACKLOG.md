# V2 — questioni da discutere, non implementazioni approvate

La priorità e i criteri di accettazione vanno concordati con l'utente. M5 e materiali M6 ancora aperti sono attività V1, non miglioramenti già conclusi.

| Tema | Domanda/alternative | Impatto e verifica prima di implementare |
|---|---|---|
| Identità sorgente | Input manuale oppure selettore tabella/colonna con ID stabile? | I valori da soli non disambiguano colonne uguali. Definire auto-match ed esclusione tabella; test su colonne identiche. |
| Annotazione | Integrare i pacchetti congelati nell'app o conservare HTML/CSV? | Preservare assegnazioni, cecità di rank/score, etichette, salvataggi e spareggi al terzo; evitare perdita o duplicazione dei giudizi. |
| Arricchimento | Mostrare la tabella originale, poi un'anteprima join? | Recuperare celle e coordinate reali dal raw, senza rigenerare M2. Definire righe duplicate, uno-a-molti, nulli e collisioni; gli insiemi Parquet non consentono il join per posizione. Colonne informative lontane dalla colonna candidata restano nella stessa tabella. |
| Prestazioni UI | Tutti i risultati oppure top-k opzionale? | Distinguere costo del recupero integrale delle posting da ranking, metadati ed export; mai troncare le posting. Misurare memoria e latenza prima di ottimizzare. |
| Distribuzione | Solo locale oppure backend remoto autenticato? | Il localhost del browser cloud non è il PC dell'utente. Definire rete, risorse, segreti e accessi; non esporre Elasticsearch pubblico come scorciatoia. |
| Valutazione | Completare il protocollo V1 oppure progettare anche un campione più ampio? | Le sorgenti M5 derivano dal campione M1 di 200 tabelle. Conservare il confronto storico; non dichiarare recall globale o utilità del join da solo overlap. |
| Varianti semantiche | Mantenere baseline esatta oppure confrontare varianti separate? | Cambiamenti di normalizzazione/ranking richiedono approvazione, versione distinta e misure comparabili; nessuna eliminazione automatica dei frequenti. |

Per ogni scelta approvata registrare: problema concreto, comportamento atteso, opzioni scartate, dati necessari, costi, test e criterio di completamento. Le proposte non autorizzano nuovi servizi, download o operazioni full.
