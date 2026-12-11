# Generare le descrizioni delle tabelle

1. Estrarre lo ZIP e copiare la cartella `Mentor-Descrizioni` sulla chiavetta. Dal PC del collega, aprire un terminale PowerShell nella cartella ed eseguire `Avvia.cmd`. Al primo avvio viene creato `server.json`.
2. Compilare `server.json` con il proprio accesso SSH, porta e percorsi assoluti nella distribuzione WSL. Docker Compose e il pacchetto Parquet Mentor V2 devono essere disponibili sul server. L'output deve trovarsi fuori dalla directory del pacchetto Parquet. Per la RTX 5000 Ada lasciare `gpu` a `true`.
3. Eseguire di nuovo il comando.

```powershell
.\Avvia.cmd
```

Il launcher usa OpenSSH sul PC, controlla Docker nel server WSL e avvia Ollama. I pesi vengono scaricati sul server al primo utilizzo e riusati dalla cache. La cartella sulla chiavetta contiene i programmi e la configurazione di esempio. Dataset, pesi e risultati risiedono sul server. Il terminale mostra il perimetro scelto e il percorso dei risultati nel filesystem WSL. In caso di connessione interrotta o run incompleta, rilanciare lo stesso comando.

Il modello predefinito è Qwen2.5 1.5B Q4_K_M. Per provare Qwen3 4B, impostare `model` a `qwen3:4b-instruct-2507-q4_K_M`, `modelDigest` a `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0` e scegliere un altro percorso `output`. Usare `Avvia.cmd -Pilot` per il campione di prova. Anche uno snapshot diverso richiede un output distinto.

`profiles.parquet` contiene le descrizioni validate e `report.json` distingue tabelle descritte, saltate per copertura e pendenti. Il processo termina con codice zero quando tutte le tabelle di `selection.json` sono state descritte oppure saltate perché senza dati o con più del 50% delle posizioni dati mancanti. Usare una directory distinta per il nuovo formato dei profili.
