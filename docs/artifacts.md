# Inventario per una nuova chat

**Aggiornamento V2.1, pilot 10k e full:** nuovi moduli/configurazione/fixture/test versionati; output sintetici sotto `data/processed/v2/` ignorati da Git. La [guida Explorer](guides/explorer.md) distingue il riferimento M2 sintetico dagli artefatti M2 reali e documenta builder, audit, catalogo e anteprima. Evidenza in [v2-1-fixture-summary.json](../results/validation/v2-1-fixture-summary.json). Pilot 10k reale disponibile localmente e riconciliato senza discrepanze: [rapporto](v2/PILOT_V2_1.md). Full riconciliato in `data/processed/v2/v1/full/`: [rapporto](v2/FULL_V2_1.md). Il run interrotto è conservato in `full-interrupted/`; rendering browser e milestone restano aperti. Lo stato V2.0 sotto conserva la verifica precedente.

**Aggiornamento V2.0, 8 dicembre 2026:** documenti riorganizzati, [baseline effettiva](v2/BASELINE_V1.md) `b0b7efb` su `main`, [evidenza locale](../results/validation/v2-0-summary.json). Raw/Parquet M2 e pacchetti M5 presenti sul PC; hash/schema M2 verificati. Elasticsearch non raggiungibile: la presenza e compatibilità fisica dell'indice non sono riconfermate live. Il nuovo `full_tables.parquet` e il catalogo V2 sono soltanto [progettati](v2/PLAN_V2_1.md), senza artefatti generati. Le disponibilità Git/locali sotto e i report storici restano distinti dalle nuove verifiche.

Inventario logico del 8 dicembre 2026: presenza nel repository e disponibilità locale sono cose diverse. Non calcolare nuovi hash del corpus per aprire la discussione; usare i manifest esistenti. I percorsi sotto sono relativi alla root.

| Artefatto | In Git / browser dopo il push | Uso e fonte |
|---|---|---|
| `src/`, `demo/`, `experiments/`, `analysis/`, `tests/`, `config/` | Sì | Implementazioni, comandi e test; nessuna esecuzione full automatica |
| `data/synthetic/` | Sì | Fixture piccole e ground truth; sufficienti ai test offline |
| `results/statistics/m2-full.json`, figure versionate | Sì | Aggregati e grafici M2, non corpus |
| `results/benchmarks/mentor-m3-*-v1-{index,smoke}.json` | Sì | Provenienza, riconciliazione e misure storiche M3 |
| `results/validation/m4-summary.json`, `m6-summary.json` | Sì | Esiti storici, non nuova esecuzione cloud |
| `results/benchmarks/m5/` | Sì | Inventario e revisione preparazione, non giudizi completi |
| `data/raw/` | No, tranne guida | Originali immutabili, incluso `tables.json` da 15.278.412.180 byte |
| `data/processed/m2/v1/full/` | No | Parquet/manifest M2: 550.271 tabelle, 2.469.387 colonne, 2.355.380 non vuote; dettagli/hash in `docs/v1/processing.md` |
| `results/benchmarks/raw/m5/v1/` | No | Query, coppie, pacchetti HTML/CSV, log, copie BF e pilot; percorsi esatti in `docs/v1/m5_results.md` |
| Indici `mentor-m3-*-v1` | No | Nel volume Docker locale; full 2.355.380 documenti. UUID e blocchi di scrittura nei manifest/guida ricerca |
| `.env`, `.venv`, volumi Docker, materiali locali del corso | No | Configurazione privata/ambiente e materiali non pubblicabili |

Un clone non deve ricostruire gli artefatti mancanti automaticamente. Per analisi che li richiedono, la nuova chat deve dichiarare il limite e proporre un comando locale autorizzabile. Non caricare i CSV del coordinatore agli annotatori: contengono ranking; distribuire solo i rispettivi pacchetti ciechi. Non inventare giudizi se i file locali non sono accessibili.
