# V2.0 — Baseline V1 e stato verificato

**8 dicembre 2026 · Gate documentale e offline completato.** Ambito: riordino, integrazione V2 e [piano V2.1](PLAN_V2_1.md). Nessuna implementazione V2.1, nessun pilot/full e nessuna nuova ricerca sul corpus. Evidenza strutturata: [v2-0-summary.json](../../results/validation/v2-0-summary.json). I report M2–M7 originali restano immutati.

## Baseline e conservazione

- Branch scelto dall'utente: `main`. Baseline pre-intervento **`b0b7efbd7a7e4529e517053c8084be00d6768045`**, identica al remoto al controllo iniziale. Working tree iniziale pulita. Il commit M7 storico `d8e5bce` è un riferimento precedente, non il checkout corrente.
- Primo commit di riordino/integrazione: **`afed78abe26ccb79ea1ae555ba2558c1ab81f481`**. Rapporto e piano sono separati nel commit successivo; entrambi destinati al push ordinario autorizzato. Il confronto HEAD/remoto a pubblicazione conclusa è riportato nel resoconto di consegna, senza inserire hash autoreferenziali nel report.
- Nessuna modifica a `src/`, test, configurazioni, demo, dipendenze o algoritmi V1. Fuori dai Markdown sono stati corretti soltanto riferimenti documentali in due celle Markdown dei notebook, un commento di `experiments/correctness.py` e il percorso nella stringa del gate PowerShell M3. Nessun notebook o script di pipeline eseguito.
- Audit dei 14 documenti spostati: sezioni ed evidenze originali conservate, con correzione dei riferimenti e note esplicite a handoff, backlog e guida browser. La revisione finale ha precisato tre righe di navigazione/contesto in architettura, ricerca e roadmap V1, mantenendo lo storico dei nomi PRD/ROADMAP nella root. Il README è consolidato nelle guide e nell'indice. Rimosso soltanto il prompt di discussione superato, con i vincoli ancora validi mantenuti. Nessun Markdown identico byte per byte individuato prima del riordino.

## Artefatti locali e provenienza M2

Verificati da `verify_m2`: SHA-256 di `columns.parquet`, `tables.parquet`, `rejections.jsonl`, schema Arrow, normalizzazione, completezza/provenienza e coerenza con il riepilogo statistico. Durata di controllo circa **0,73 s**, senza rilettura completa del raw; non è un benchmark.

| Artefatto | Esito corrente |
|---|---|
| `data/raw/tables.json` | Presente, 15.278.412.180 byte; size/mtime corrispondenti al manifest |
| `columns.parquet` full | 308.107.298 byte, 2.469.387 righe, 2.470 row group; hash e schema verificati |
| `tables.parquet` full | 34.855.384 byte, 550.271 righe, 551 row group; hash e schema verificati |
| `values.parquet` full | Presente, 167.294.195 byte, 9.357.185 righe; footer e schema letti, df non ricalcolate |
| Sample M1/M2 | Presenti; ispezione metadati V2.1 descritta sotto |
| Pacchetti/copie BF/pilot M5 | Presenti nella directory originale, nessuna ricostruzione |
| Nuovo `full_tables.parquet` | Non costruito; V2.1 resta pianificata |

Manifest M2 full SHA-256: `cef64b73a10ba598b12f52d3d97adbfef858e228613b9e68858693832a6362ef`. SHA raw **registrato** e non ricalcolato nel controllo: `7cab75eee7a298e18fd9c64cd6f8f041d0f7969cd2f7e23d94890a9328433800`.

Totali M2 riconciliati: 550.271 tabelle accettate, 2.469.387 colonne, 2.355.380 non vuote, 25.174.440 appartenenze distinte; zero ID tabella duplicati, esclusioni o violazioni. Queste sono evidenze del processing precedente, confermate nei file esistenti, non un nuovo preprocessing.

### Fine riga e fingerprint del codice

I cinque sorgenti M2 nel checkout usano CRLF (`core.autocrlf=true`). I loro hash byte differiscono dagli hash storici, ma **tutti e cinque i blob Git LF e i testi normalizzati LF coincidono con gli hash registrati**. Verifica esplicita per `pipeline`, `dataset_reader`, `column_extractor`, `preprocessing`, `discovery` nell'evidenza JSON.

Non sono stati normalizzati i file di lavoro o riscritti i manifest per ottenere una corrispondenza artificiale. Le future misure registreranno fingerprint esatti dei byte eseguiti e provenienza Git/LF distintamente. La variazione di `mergelist.py` introdotta in M6 resta già documentata nella [guida demo](../guides/demo.md); i risultati storici non sono riattribuiti al codice corrente.

## Elasticsearch, M5 e M6

Il probe GET a `http://localhost:9200/` ha restituito connessione rifiutata, WinError 10061. Non è stato avviato Docker/Elasticsearch. **Non verificati live** UUID, numero documenti, mapping, blocco scrittura o presenza fisica nel volume corrente.

Il manifest storico dell'indice `mentor-m3-full-v1` registra UUID `GoI5XKbnRo2BtcI9vI1S5A`, 2.355.380 documenti e blocco scrittura. Non confondere questi dati con un controllo live odierno. Il gate V2.0 ammette la dichiarazione del servizio non accessibile; nessuna integrazione è stata rieseguita. La conferma live in sola lettura resta un prerequisito prima del successivo lavoro che utilizzi l'indice, senza reindex automatico.

M5: i CSV originali hanno 134/133/133 righe e tutte le **400 label vuote**. Directory `responses` e `semantic-final` non presenti al controllo. Preparazione di 30 query/300 coppie e pilot restano evidenze originali; nessun giudizio completo, spareggio, Precision@10 definitiva o campagna estesa viene attestato. Il pilot 10k senza match non misura una ricerca positiva/frequente. M5 rimane aperta.

M6: demo manuale V1 implementata; nessun nuovo avvio o prova browser in questo incarico. Query dimostrative, slide e prova di presentazione rimangono aperte. La suite offline comprende AppTest ma non sostituisce una verifica live dell'app sul full.

## Evidenze per il piano V2.1

Durante la pianificazione sono stati ispezionati i 200 record M1 già disponibili e tre righe raw tramite offset (11.806, 16.799 e 22.825), con SHA di riga coincidenti con M2. Nessuna scansione completa. Il caso reale alla riga 16.799 conferma 22 righe, 28.999 colonne e i diagnostici M2; non appartiene alla selezione M3 10k.

Osservati `className`, `type`, `classe`, `beginIndex/endIndex` stringa; `headersCleaned` presente in 181/200 record. Sulle 13.312 celle, `Rows` è una lista opzionale con 6.970 elementi osservati, ciascuno con `Href`/`Title` stringa e `LinkBlue` booleano. Queste forme fondano lo schema esteso approvato, senza garantire uniformità globale dei metadati.

Il `BatchWriter` M2 assume liste di stringhe: un nuovo writer annidato sarà necessario. Non è stato modificato. La ridondanza futura fra colonne distinte M2 e celle complete V2 è intenzionale.

Risorse al controllo di questa esecuzione: circa **2,53 GiB di RAM libera**, inferiori al preflight progettato di 4 GiB; circa 622 GiB di disco libero. Snapshot, non garanzie per run futuri. Nessun tentativo di liberare memoria, cambiare heap o avviare servizi. La configurazione devcontainer preesistente usa Python 3.11 e avvio automatico Streamlit con opzioni diverse dal workflow verificato Python 3.12: segnalata nella [guida locale](../guides/quickstart.md), non modificata o eseguita.

## Comandi e limiti delle verifiche

```powershell
git status --short
git rev-parse HEAD
git ls-remote origin refs/heads/main
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -m 'not integration' --tb=short --junitxml=results/validation/v2-0-pytest.xml
```

Ultima esecuzione dopo il riordino: **162 superati, 6 integrazioni deselezionate, zero fallimenti/errori/saltati, 15,95 s**. `pip check`: nessuna incompatibilità. Versioni: Python 3.12.10, Pytest 9.2.0, PyArrow 23.0.1, DuckDB 1.5.6, client Elasticsearch 8.19.3, Streamlit 1.68.0. Il JUnit è locale e ignorato da Git; hash e timer interno nel riepilogo compatto.

Eseguiti inoltre controllo dei collegamenti locali, audit di preservazione e `git diff --check`. Nessun nuovo test aggiunto per questo riordino documentale; test algoritmici e ground truth originali non modificati. Le letture di verifica sono state script Python diretti su manifest/footer/hash e probe HTTP, non invocazioni delle pipeline M2/M3/M5.

Prossimo gate: incarico esplicito per **implementazione V2.1 su fixture**, secondo [PLAN_V2_1.md](PLAN_V2_1.md); poi review e autorizzazione distinta per il pilot 10k, e successiva autorizzazione full. I gate D01/U01 e tutte le fasi V2.1–V2.6 restano aperti.
