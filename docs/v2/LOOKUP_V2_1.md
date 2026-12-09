# V2.1 — Confronto esplorativo lookup

Eseguito l’8 dicembre 2026 con `python -m analysis.v2_lookup_pilot`, sulle tre tabelle del pilot 10k con minima, mediana e massima dimensione `row_count × column_count`, ordinate per ID in caso di parità; tre ripetizioni per tabella. [Misure grezze](../../results/validation/v2-1-lookup-local.json). Cache non controllata; prima lettura e successive sono riportate separatamente.

Lookup Parquet: 25,5–52,2 ms, inclusi ricerca del locator nel catalogo e lettura del row group. Offset raw: 0,12–6,99 ms, inclusi seek, lettura e decodifica JSON. Preparazione viewport Python: 0,028–0,516 ms. I due percorsi non svolgono esattamente lo stesso lavoro: il raw non include la proiezione V2 e il lookup Parquet esclude verifica iniziale degli hash del catalogo. Non si può dedurre uno speedup generale.

La preparazione del viewport non misura il completamento del rendering nel browser. Sono tre casi, non un benchmark rappresentativo; il più largo del full non è nel pilot. Restano aperte prova visuale e misura browser.
