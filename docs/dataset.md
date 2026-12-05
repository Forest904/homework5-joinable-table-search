# Dataset — discovery M1
Fonte: https://gitlab.com/Rm3UofA/Mentor/Datasets (Tables). Il README fornito dichiara circa 550.000 tabelle JSONL, con cells, Coordinates, cleanedText, isHeader, maxDimensions (indici zero-based), referenceContext, headersCleaned (ordine lessicografico), keyColumn (euristica).

## Acquisizione e inventario locale

Il gruppo conferma che i dati sono stati scaricati manualmente e inseriti in `data/raw/`. Presenza e dimensioni verificate il **5 dicembre 2026** tramite metadati del filesystem (`Get-ChildItem -LiteralPath data/raw -File`). Questa è la data della verifica, non la data effettiva del download, ancora da registrare. Non serve ripetere il download.

| File locale | Dimensione (byte) | Ruolo nel progetto |
|---|---:|---|
| `data/raw/tables.json` | 15.278.412.180 | Corpus Tables per il progetto |
| `data/raw/bicolumnsAll.json` | 3.549.952.433 | BiColumns, estensione opzionale P2 |
| `data/raw/bicolumnsTyped.json` | 1.693.681.143 | BiColumns, estensione opzionale P2 |

La presenza dei file non attesta completezza o integrità rispetto alla fonte. Il contenuto non è stato ispezionato nell'aggiornamento documentale: estensione `.json`, formato JSON Lines, compressione e numero effettivo di record non sono stati validati. Le circa 550.000 tabelle restano un dato dichiarato dalla fonte, non un conteggio locale.

## Verifiche ancora aperte in M1

- Registrare data effettiva di acquisizione, URL specifici dei file e procedura di eventuale estrazione; calcolare SHA-256 se possibile e verificare integrità rispetto alla fonte quando disponibili riferimenti.
- Allineare `dataset.raw_path` in `config/settings.yaml`: attualmente indica `data/raw/tables.jsonl`, mentre il file presente è `data/raw/tables.json`. Conservare gli originali senza rinominarli o modificarli.
- Verificare formato, compressione, numero di record e schema interno di `Coordinates` e `maxDimensions`; ispezionare header, celle unite/mancanti, nulli e ID tramite lettura streaming e campioni limitati.
- Definire schema Parquet, normalizzazione e denominatori dei conteggi, distinguendo osservazioni da ipotesi. Nessuna statistica sul contenuto del corpus è ancora disponibile.
