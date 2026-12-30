# Store Organizer 0.1.2 · Build 2026123101

## Modello visivo integrato

Checkpoint su [main](https://github.com/desalvo/store-organizer/tree/main) dal [commit bab7fd3](https://github.com/desalvo/store-organizer/commit/bab7fd34d34e5f78c3cdc030960133a2071889f5). Il titolare ha autorizzato commit, push su main, CI completa e pubblicazione Docker Hub di 0.1.2 e latest. Conservare le versioni precedenti. Nessuna migrazione del sito, tag Git, GitHub Release o deploy.

- L’immagine Linux amd64 include llama.cpp. Da Admin → Intelligenza artificiale si installano e gestiscono i pesi Q4 o Q8, i limiti e i profili. Conservare il volume dati e la SECRET_KEY. Vedi [guida amministrativa](docs/admin_guide.md#plugin-ai-e-provider-esterni). I pesi e le credenziali locali restano esclusi dal backup ZIP. Il [manuale utente](docs/user_guide.md) descrive il consenso per singola lettura e l’importazione da InvenTree.
- [Chart](charts/store-organizer/README.md) e [wizard](scripts/helm-wizard.py) supportano motore nello store, servizio indipendente e provider esterno. Il setup esistente può usare il plugin senza migrare. Conservare i manifest HAProxy. Mai pubblicare archivi del sito, credenziali o piani reali.
- Verificati localmente 124 test SQLite, Bandit, Chromium a 1440×900 e 390×844, Helm 3.20.2 e 4.1.1. I test delle API esterne sono simulati. Il collaudo Q4 nell’immagine vera è affidato al [job container](.github/workflows/ci.yml) con due foto, restart e rimozione. Il [registro delle verifiche](docs/RC.md) precisa limiti e procedura. Q8, proxy e storage del sito restano da qualificare nel contesto di utilizzo.
- La [CI precedente](https://github.com/desalvo/store-organizer/actions/runs/52851487343) ha pubblicato 0.1.1 al digest `sha256:9705c7784af9ac9ae258317bc0c639e162525280d002a6d57e8a0b6b460e626f`. Per lo stato finale del nuovo checkpoint consultare [Actions](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain) e verificare il digest sul registro pubblico. Il [publisher](.github/publish-docker.sh) controlla entrambe le vecchie versioni e l’identità dell’immagine testata.

Vedi [protocollo](.handoff/PROTOCOL.md), [stato](.handoff/state.json), [attività](.handoff/tasks.json) e [cronologia](.handoff/history.jsonl).
