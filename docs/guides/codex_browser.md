# Codex nel browser — discussione V2

**Percorso aggiornato dopo l'approvazione V2:** leggere l'[indice](../README.md), le [regole V2](../v2/AGENTS_V2.md) e l'[incarico corrente](../v2/CODEX_V2.md). Il prompt di sola discussione è stato consolidato e rimosso; handoff e backlog restano nell'archivio. Le sezioni sotto conservano la preparazione M7: le azioni dichiarate allora non eseguite non attestano lo stato dell'account oggi. Non sono state effettuate nuove verifiche cloud in V2.0. Per l'ambiente locale seguire [avvio rapido](quickstart.md); il devcontainer preesistente Python 3.11 non coincide con il workflow Python 3.12 verificato.

## Cosa viene preparato

Il repository offre contesto, backlog, fixture, test offline e uno script Linux ripetibile. Non contiene il corpus, gli indici o i pacchetti locali M5. Non occorre un plugin Streamlit, una chiave OpenAI API o un Elasticsearch remoto per discutere la V2. Non viene distribuita l'app pubblicamente.

La configurazione del tuo account non è stata modificata da questa sessione: qui non è disponibile uno strumento per creare o pubblicare ambienti Codex Cloud. Anche l'installazione Linux deve essere verificata nel nuovo ambiente; il lock esistente è Windows.

## Procedura nel browser

La [guida ufficiale agli ambienti Cloud](https://learn.chatgpt.com/docs/environments/cloud-environments) descrive questo percorso: selezionare **Work in → Cloud**, quindi **Select environment → Create environment**, scegliere il repository (collegando GitHub se richiesto), avviare la preparazione, controllare il rapporto e pubblicare l'ambiente. In alternativa usare **Settings → Codex Cloud → Environments**. L'ambiente pubblicato viene usato dalle nuove attività; modifiche successive richiedono revisione e ripubblicazione.

Passaggi specifici per questo progetto:

1. Pubblicare prima i file M7 sul repository `lucese001/homework5-joinable-table-search`. Questa preparazione non esegue commit o push. Se la branch viene integrata in `main`, usare quella; altrimenti scegliere `m1-dataset-discovery`. Controllare che `docs/archive/HANDOFF.md` esista nel checkout scelto.
2. Nel tuo account autorizzare l'accesso GitHub al repository richiesto. Non inserire token nel prompt o nei file del progetto.
3. Creare un ambiente chiamato, per esempio, `homework5-v2-discussion`. Chiedere di usare Python 3.12 e incollare la richiesta di preparazione sotto. L'installazione necessita dell'accesso ai pacchetti PyPI e agli host da cui vengono scaricati; non occorre aprire servizi del PC.
4. Controllare il rapporto di installazione: versione Python, `pip check`, esito dei test offline. Se fallisce, conservare l'errore e correggere la configurazione; non dichiarare l'ambiente verificato. Non riutilizzare alla cieca `requirements-lock.txt`, che include pacchetti Windows.
5. Pubblicare l'ambiente. Avviare una nuova conversazione nel suo contesto, verificare branch/commit e incollare `docs/v2/CODEX_V2.md`. La richiesta limita esplicitamente la conversazione alla discussione.
6. Dopo aggiornamenti al repository, verificare il commit realmente presente nella nuova attività: le conversazioni esistenti conservano il proprio stato. Ripubblicare se cambia la preparazione dell'ambiente. Non presumere che una chat già aperta acquisisca automaticamente nuovi file.

Richiesta da fornire alla preparazione dell'ambiente:

```text
Prepara questo repository per leggere e discutere la V2 ed eseguire test offline.
Usa Python 3.12. Come Install script esegui dalla root:
  bash scripts/setup_codex.sh
Usa CODEX_PYTHON se l'eseguibile Python 3.12 ha un nome diverso.
Non avviare servizi: non serve uno Start skill applicativo per la discussione.
Non installare Docker, non scaricare dati, non usare il lock Windows,
non eseguire pipeline, indicizzazione, integrazioni o benchmark.
Mostra versione Python, pip check, risultati pytest e commit verificato.
```

## Funzionamento e comandi

`scripts/setup_codex.sh` risolve la root dalla propria posizione, controlla Python 3.12, crea `.venv-codex`, installa le otto dipendenze dirette di `requirements-codex.txt`, verifica la compatibilità e lancia solo test senza marker integration. Si arresta al primo errore; non cancella file, non avvia Docker/app e non tocca dati o indici. La cartella virtuale è ignorata da Git. Le versioni dirette sono quelle verificate su Windows; le dipendenze transitive Linux saranno risolte da pip: questo file non è un lock Linux verificato.

Per comandi successivi usare sempre l'interprete dedicato; non serve affidarsi all'attivazione di una shell:

```bash
git rev-parse --abbrev-ref HEAD
git rev-parse HEAD
git status --short
.venv-codex/bin/python --version
.venv-codex/bin/python -m pip check
.venv-codex/bin/python -m pytest -m 'not integration' --tb=short
```

Le fixture e i test UI Streamlit AppTest funzionano senza corpus e server. I test di integrazione sono esclusi intenzionalmente: ciò non verifica Elasticsearch. Le istruzioni per la demo locale e per la suite completa sono in `docs/guides/demo.md` e README. Il localhost della VM remota non è il localhost Windows dell'utente; non impostare URL del backend sperando di raggiungere automaticamente il PC. Un'eventuale preview web o distribuzione remota sarà un task distinto con configurazione e verifica proprie.

Per un resoconto del funzionamento generale del lavoro remoto vedere anche la [guida ufficiale Codex Cloud](https://learn.chatgpt.com/docs/cloud). Le etichette dell'interfaccia dipendono dalle funzionalità disponibili nell'account; registrare eventuali differenze invece di supporre che l'attivazione sia riuscita.

## Evidenze e punti ancora aperti

- Preparazione locale: documenti, script e dipendenze dedicati; nessuna modifica alle API, a M2 o alla normalizzazione.
- Verifica da checkout separato: vedere la registrazione M7 in ROADMAP e `results/validation/m7-summary.json`.
- Non ancora verificati: installazione su Linux, creazione/pubblicazione dell'ambiente nell'account, accesso GitHub e prima conversazione cloud. Il test locale non sostituisce queste verifiche.
- Prima di dichiarare l'ambiente cloud pronto registrare qui data, branch/commit, Python, esito installazione/test e apertura di HANDOFF nella nuova chat. Mai registrare credenziali.
