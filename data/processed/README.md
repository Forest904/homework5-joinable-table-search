# Artefatti elaborati mantenuti

- `m2/v1/full/columns.parquet`: colonne normalizzate che hanno prodotto l'indice; mantenere il manifest originale.
- `v2/v1/full/full_tables.parquet` e `catalog.parquet`: display e catalogo; mantenere manifest e validation.
- Le frequenze sono in `results/statistics/m2/full/values.parquet`, con summary associato.

Gli altri Parquet sono ritirati, incluse copie sample/pilot/fixture e vecchia diagnostica tabelle. Eventuali manifest residui ne documentano soltanto la storia. Non tentare di ripristinarli automaticamente. Gli output temporanei dei test non sono corpus alternativi.

[Trasferimento ai compagni](../../docs/guides/share_data.md).
