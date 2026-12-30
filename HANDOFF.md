# Store Organizer 0.1.1 · Build 2026123002

## Helm e distribuzione di Archivio

Checkpoint su [main](https://github.com/desalvo/store-organizer/tree/main) dal [commit 918ca46](https://github.com/desalvo/store-organizer/commit/918ca462787d8c8e257d38ccb4868649d9845072). Il 30 dicembre 2026 il titolare ha autorizzato commit, push su main, CI completa e pubblicazione su Docker Hub di 0.1.1 e latest a verifiche superate. Preservare il tag Docker 0.1.0. Nessun tag Git, GitHub Release o intervento sul cluster.

- La [chart e guida operativa](charts/store-organizer/README.md) includono PostgreSQL 18, tre PVC, TLS su HAProxy Ingress con certificato predefinito o dedicato, servizio AI interno facoltativo e supporto al profilo Kustomize standard.
- Il [wizard](scripts/helm-wizard.py) genera un piano locale. La verifica in sola lettura precede il passaggio con conferma esplicita. La migrazione adotta solo due Deployment, due Service e un Ingress verificati. Non pubblicare mai i piani del sito, gli archivi o le credenziali. Il Secret e i tre PVC restano esterni a Helm. Verificare backup, rotazione delle credenziali precedentemente esposte e sospensione del gestore precedente.
- Archivio unisce il modello fotografico C alla vista operativa B. L’invio di copie ridotte al modello visivo richiede una scelta dell’operatore. La guida alla migrazione è a pagina 17 del [manuale amministratore](docs/admin_guide.pdf). InvenTree resta a pagina 3 del [manuale utente](docs/user_guide.pdf) e a pagina 4 di quello amministratore.

## Evidenze e prossimi controlli

La [CI del commit precedente](https://github.com/desalvo/store-organizer/actions/runs/52833216752) ha superato i sette job dopo la ripetizione del job SQLite per un limite di Maven. La prova a due foto con server nativo e con il container è passata. Il [registro delle verifiche](docs/RC.md) distingue le letture corrette, assenti ed errate.

Sul checkout 0.1.1 sono passati 116 test SQLite e i controlli del [pacchetto e del wizard](scripts/check_helm.py) con Helm 3.20.2 e 4.1.1. Kubeconform ha convalidato 48 oggetti in cinque profili su Kubernetes 1.34. L’API isolata 1.34.1 con etcd ha accettato installazione, migrazione, spegnimento e riattivazione AI. I test API hanno simulato PVC Bound e omesso l’attesa dei pod. Restano da verificare il controller HAProxy, storage, rete, dispositivo e database del sito.

Il [workflow](.github/workflows/ci.yml) aggiunge il controllo Helm ai sette precedenti. Richiede il marcatore di pubblicazione nel push e usa l’immagine esatta verificata in Chromium. Il [publisher](.github/publish-docker.sh) controlla che il digest precedente sia invariato, rifiuta sovrascritture inattese e verifica il digest dopo il push. La [pubblicazione precedente](https://github.com/desalvo/store-organizer/actions/runs/52619346610) di 0.1.0 ha digest `sha256:8e1445a33a8d35cca4b8387099ab7a02735e1b1de94d85a18b17cd49e1033a93`. Per lo stato finale di 0.1.1 consultare [Actions sul commit del checkpoint](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain) e il registro pubblico prima di suggerire l’aggiornamento.

Vedi [protocollo](.handoff/PROTOCOL.md), [stato](.handoff/state.json), [attività](.handoff/tasks.json) e [cronologia](.handoff/history.jsonl).
