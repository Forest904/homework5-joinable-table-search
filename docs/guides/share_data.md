# Passare il dataset V2 ai compagni

Distribuire privatamente un archivio con i dati e, separatamente, uno snapshot Elasticsearch. Codice e dipendenze arrivano da Git. Nessun caricamento dei payload su GitHub e nessuna rigenerazione.

## Preparazione sul PC che ha i dati

I quattro Parquet conservati sono già compressi **ZSTD**: il pacchetto per collaborare pesa circa **1,27 GB** prima di aggiungere il contenitore ZIP. Include anche columns e il suo manifest per chi lavora sull'indice o sui confronti scientifici; l'app non legge columns durante l'esecuzione. Un'ulteriore compressione può far risparmiare poco; il risultato esatto si misura dopo la creazione. ZIP serve soprattutto a preservare percorsi e raggruppare tutto in un download.

Dalla root, eseguire personalmente questo comando (copia e verifica circa 1 GB):

```powershell
.\.venv\Scripts\python.exe scripts/package_app_data.py
```

Produce `transfers/mentor-v2-app.zip`, con nove file dati/provenienza nei percorsi pronti per l'estrazione nella root della repository, più guida e checksum. Stampa dimensione e SHA-256 dello ZIP: comunicare anche questo hash ai destinatari. Non include raw, Parquet ritirati, credenziali, giudizi M5 o indice Elasticsearch. Non modifica gli originali, non avvia servizi e non sovrascrive un archivio esistente.

La modalità predefinita archivia senza ricomprimere: i Parquet restano compressi ZSTD. Per provare anche una compressione ZIP veloce, usare un nome diverso:

```powershell
.\.venv\Scripts\python.exe scripts/package_app_data.py --compress --output transfers/mentor-v2-app-compressed.zip
```

I due comandi sono alternative; non occorre eseguirli entrambi. Condividere lo ZIP tramite una cartella cloud privata o un supporto USB. Non inviarlo automaticamente ad altri e non pubblicarlo nella repository.

## Installazione sul PC del compagno

1. Clonare o aggiornare `main`. Seguendo `docs/guides/quickstart.md`, preparare Python 3.12 e `requirements.txt`.
2. Confrontare lo SHA-256 dello ZIP con quello comunicato dal mittente:

   ```powershell
   Get-FileHash C:\percorso\mentor-v2-app.zip -Algorithm SHA256
   ```

3. Estrarre **nella root del clone**, cioè dove si trovano `README.md` e `config/`. Non dentro `data/` e non in una sottocartella aggiuntiva. Se esistono già file negli stessi percorsi, verificarli prima: non sovrascrivere alla cieca artefatti di un altro run.
4. Il risultato deve essere esattamente questo:

   ```text
   repository/
     data/processed/m2/v1/full/
       columns.parquet
       manifest.json
     data/processed/v2/v1/full/
       full_tables.parquet
       catalog.parquet
       manifest.json
       validation.json
     results/statistics/m2/full/
       values.parquet
       summary.json
     results/benchmarks/
       mentor-m3-full-v1-index.json
     transfers/
       LEGGIMI.md
       file-hashes.json
   ```

5. Avviare l'unica app:

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run demo/explorer.py --server.port 8502
   ```

Aprire http://127.0.0.1:8502. Il catalogo e le tabelle sono utilizzabili senza Elasticsearch. L'app verifica gli hash del pacchetto V2 quando lo apre; le frequenze sono verificate al primo avvio della ricerca candidati. Non modificare manifest o hash per far passare una verifica.

## Elasticsearch: pacchetto separato necessario per i candidati

Lo ZIP dei dati **non contiene l'indice**. L'indice full misurato sul PC sorgente occupa **866.183.791 byte**; non è la dimensione di uno snapshot già esportato. Il trasferimento completo è quindi nell'ordine di 2 GB, ma la dimensione dello snapshot deve ancora essere misurata.

Usare snapshot/restore, non una copia della cartella dati o del volume Docker. Prima occorre predisporre un repository snapshot sul server sorgente, esportare il solo `mentor-m3-full-v1`, attendere lo stato `SUCCESS` e trasferire l'intero repository snapshot fermo, senza modificarne i file. Il destinatario dovrà registrarlo in sola lettura e ripristinarlo su un Elasticsearch compatibile (il progetto usa 8.19.0), senza sovrascrivere indici esistenti. Riferimento: https://www.elastic.co/guide/en/elasticsearch/reference/8.19/snapshot-restore.html

**L'export/import Elasticsearch non è eseguito dallo script e richiede una procedura dedicata prima di distribuire il secondo pacchetto.** Dopo il ripristino vanno controllati mapping keyword, conteggio 2.355.380 documenti, provenienza, UUID e blocco scrittura richiesti dal manifest dell'app. Se non coincidono, segnalare l'incompatibilità: non modificare semplicemente il manifest per aggirarla. Un container vuoto e il solo manifest JSON non permettono la ricerca candidati.

Nessun rebuild, reindex o accesso pubblico al servizio è necessario per condividere i dati esistenti. Il pacchetto comprende già columns per i confronti scientifici e l'indicizzazione autorizzata. Il raw serve separatamente solo a chi lavora sul parsing originale. I vecchi builder dipendenti dagli intermedi ritirati non sono più supportati.
