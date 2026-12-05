# Architettura — baseline da validare
Fonte dei requisiti: PRD.md. Utilizzo di Elasticsearch confermato dal gruppo il 5 dicembre 2026 (vedere `docs/decisions.md`).

```mermaid
flowchart TD
  A[Mentor JSONL] --> B[Python streaming e preprocessing]
  B --> C[Parquet]
  C --> D[DuckDB]
  D --> E[Matplotlib / Jupyter]
  C --> F[Elasticsearch]
  F --> G[MergeList Python]
  C --> H[Brute Force Python]
  G --> I[Pytest / esperimenti]
  H --> I
  G --> J[Streamlit]
```

Un documento = una colonna; `values` è keyword. Recuperare tutti i match per ciascun valore distinto; contare in Python, senza BM25. L'interfaccia backend per le posting list è indipendente dall'algoritmo. Il mapping è provvisorio; verificare limiti dei termini e ID, paginazione, coerenza dell'indice e contratti dopo M1. Nessuna implementazione definitiva è presente.
