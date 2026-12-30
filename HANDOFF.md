# Store Organizer · build 2026123001

## Archivio e riconoscimento su Kubernetes

Aggiornamento del 30 dicembre 2026 su [main](https://github.com/desalvo/store-organizer/tree/main). Il codice di partenza è [5717fc3](https://github.com/desalvo/store-organizer/commit/5717fc34e53271bd72f231e85e6c750dbaaa36d4). Il ciclo autorizza commit, push su main e CI completa. Nessun tag, nuova pubblicazione o intervento sul cluster.

- Archivio riprende la proposta C con la vista compatta di B. Il catalogo ha ricerca, filtri, 24 schede per pagina, conteggi senza duplicati, giacenze per lotto e una sezione per la gestione delle categorie. Il menu e le schede si adattano al telefono.
- La lettura rapida da Magazzino riusa lo stesso modulo di Nuovo articolo. L’operatore sceglie se inviare copie ridotte al modello visivo e conferma i dati. Nessuna foto di esempio viene inserita nel database.
- Il [componente Kubernetes](k8s/vision/README.md) aggiunge un servizio CPU Qwen3-VL con autenticazione, PVC dedicato e accesso interno. Per un’installazione esistente usare lo script documentato. Non riapplicare l’intera base a un cluster personalizzato. Prima dell’uso verificare il contesto, le risorse e i timeout.
- I [risultati storici delle foto e i comandi](docs/RC.md) distinguono letture corrette, errate e assenti. La procedura InvenTree è a pagina 3 del [manuale utente](docs/user_guide.pdf) e a pagina 4 del [manuale amministratore](docs/admin_guide.pdf). L’attivazione del modello è a pagina 6 del manuale amministratore.

## Stato delle verifiche

Sul checkout di sviluppo sono stati eseguiti i test SQLite, le 21 etichette sintetiche, Chromium desktop e smartphone, il rendering dei quattro assetti Kustomize e il confronto della patch dell’app. La CI verifica anche PostgreSQL, integrazioni, fotografie pubbliche, la lettura delle due foto con server nativo e con le immagini del manifest. Verificare [Actions sul commit del checkpoint](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain) prima di considerare concluso il ciclo. Restano da provare la fotocamera fisica, la rete, il volume e l’Ingress del sito.

## Correzione del collaudo Docker

La [prima esecuzione](https://github.com/desalvo/store-organizer/actions/runs/52831424075) su [d4ff433](https://github.com/desalvo/store-organizer/commit/d4ff4338ed92385ed9e4f1d89e8b3ffe4f4cbab5) ha superato la prova nativa con due foto. Il secondo controllo si è interrotto per una connessione chiusa sulla porta appena esposta da Docker durante l’avvio del modello. Sono passati i job labels, postgres, container, sqlite. La correzione limita a 180 secondi l’attesa di disponibilità e mantiene vincolanti autenticazione, esito HTTP e lettura delle due foto. Interrompe subito la prova se il container termina o rifiuta l’autenticazione sul controllo di stato. Nessuna modifica applicativa o ai manifest.

In locale il binario b13810 estratto dal digest del manifest con i due file convalidati ha superato il test delle due foto in 18,3 secondi. La chiamata anonima è stata respinta con HTTP 401. Kubeconform ha validato 39 risorse renderizzate, incluse le varianti. Per l’esito Docker definitivo consultare la CI dell’ultimo commit.

## Versione disponibile

La [CI del 29 dicembre](https://github.com/desalvo/store-organizer/actions/runs/52619346610) ha pubblicato per Linux amd64 la 0.1.0, build 2026122904, dai [sorgenti fa842bd](https://github.com/desalvo/store-organizer/commit/fa842bd09544154e467c3ff93b4d6bf46dc0be43). Il digest verificato è `desalvo/store-organizer@sha256:8e1445a33a8d35cca4b8387099ab7a02735e1b1de94d85a18b17cd49e1033a93`. Supporta il servizio visivo. Per Archivio serve un’immagine della nuova build. Il workflow di pubblicazione precedente è vincolato alla vecchia revisione e richiede un ciclo separato, con nuova autorizzazione.

Vedi [protocollo](.handoff/PROTOCOL.md), [stato](.handoff/state.json), [attività](.handoff/tasks.json) e [cronologia](.handoff/history.jsonl).
