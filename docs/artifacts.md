# Inventario per una nuova chat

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
