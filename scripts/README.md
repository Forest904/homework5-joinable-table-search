# Comandi operativi

| Percorso | Scopo |
|---|---|
| `check.ps1` | Unico controllo corrente: test offline + dipendenze; nessun servizio o rebuild |
| `data/run_m2_full.ps1` | Preparazione M2 storica, costosa: non rilanciare su artefatti validi |
| `index/run_m3_scope.ps1` | Indicizzazione esplicitamente autorizzata per uno scope |
| `evaluation/run_m5_preparation.ps1` | Preparazione esperimenti; richiede autorizzazione |
| `setup_codex.sh` | Ambiente offline Linux/Codex |

I vecchi `analysis/check_v2_2.ps1` e `check_v2_3.ps1` sono stati consolidati in `check.ps1`. I report storici mantengono il comando realmente eseguito. Le guide attive usano i nuovi percorsi.
