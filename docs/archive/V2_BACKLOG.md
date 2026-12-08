# V2 — questioni da discutere, non implementazioni approvate

**Backlog storico, superato per le scelte approvate l'8 dicembre 2026.** Conservato come provenienza, non come elenco eseguibile. Il [PRD V2](../v2/PRD_V2.md) prevale sulle alternative sotto. Mappatura:

| Tema storico | Decisione corrente nel PRD V2 |
|---|---|
| Identità sorgente | §3.2–3.3: selezione per ID/coordinate ed esclusione dell'intera tabella |
| Annotazione | §7: M5 preservata; nuovi pacchetti offline e due giudizi distinti nella fase finale |
| Arricchimento | §2.2 e §6: nuova persistenza completa, left join esplicito, nulli e duplicati preservati |
| Prestazioni UI | §3.3 e §5: top-k tabelle o tutti, posting complete e ottimizzazioni misurate |
| Distribuzione | §2 e §9: localhost; hosting pubblico fuori scope |
| Valutazione | §7: V1/V2 confrontate con unità e protocolli distinti |
| Varianti semantiche | §4 e §9: due ranking esatti V2; normalizzazione V1 preservata, semantica dei metadati rinviata a V3 |

Le proposte tecniche e le date non sono risultati o autorizzazioni operative. La [roadmap V2](../v2/ROADMAP_V2.md) governa gli incarichi per gate.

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
