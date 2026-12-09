# Il progetto in tre minuti

**Obiettivo:** partire da una tabella, selezionare colonne o celle e trovare altre tabelle che condividono quei valori. Poi confrontarle e, se utile, aggiungere attributi con un left join.

## La pipeline

![Pipeline del progetto](assets/pipeline.svg)

La preparazione dei dati è già stata eseguita: **550.271 tabelle, 2.469.387 colonne**. L'app non rilegge il JSON originale e non ricostruisce l'indice a ogni ricerca.

## Perché queste scelte

- **Elasticsearch:** per ogni valore recupera gli ID delle colonne che lo contengono. Matching esatto; niente ricerca per parole o BM25.
- **MergeList in Python:** legge tutti gli ID, conta le intersezioni e ordina i risultati. La V1 è il riferimento scientifico; la V2 raggruppa per tabella e aggiunge un ranking che pesa di più i valori rari.
- **Quattro Parquet:** columns conserva la sorgente normalizzata dell'indice; full_tables conserva celle e coordinate; catalog permette la navigazione leggera; values conserva le frequenze del ranking. Gli altri intermedi sono ritirati.
- **DuckDB:** cerca titolo e intestazioni nel catalogo; non sostituisce MergeList. **Streamlit:** interfaccia locale, senza infrastruttura web aggiuntiva.
- **Brute Force indipendente:** serve a controllare che score e ranking siano corretti.

## Dove mettere le mani

| Cartella | Responsabilità |
|---|---|
| `src/data/`, `src/index/` | Preparazione e accesso all'indice |
| `src/search/` | Algoritmo e riferimento V1 |
| `src/tables/` | Tabelle Parquet e catalogo |
| `src/query/`, `src/join/` | Selezione, ricerca V2 e arricchimento |
| `demo/` | Interfaccia: `explorer.py` è l'app attuale |
| `tests/`, `config/` | Verifiche e parametri |
| `analysis/`, `experiments/` | Esplorazione/diagnosi e valutazione scientifica |

[Mappa dei dati](../data/README.md) · [Grafici spiegati](../results/figures/overview/index.html) · [Avvio](guides/quickstart.md).

## Cosa funziona e cosa manca

Catalogo, selezione, candidati, confronto e join sono implementati; la correttezza offline e il pilot reale sono verificati. La ricerca di valori frequenti resta lenta soprattutto nel recupero delle posting. Restano prove manuali del workflow, valutazione con giudizi umani e presentazione finale.

**Milestone in pausa durante questo riordino.** Per collaborare possiamo dividerci interfaccia, motore/prestazioni e valutazione/grafici, con modifiche piccole e test prima di integrare. Raw, baseline M2, indici e giudizi originali si conservano; la pulizia semantica dei dati richiederà regole condivise.
