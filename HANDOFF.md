# Store Organizer · 0.1.0

## Stato al 29 dicembre 2026

Il riferimento è [main](https://github.com/desalvo/store-organizer/tree/main). La build **2026122904** prepara i sorgenti di 0.1.0 per l’inserimento assistito. I [sorgenti fa842bd](https://github.com/desalvo/store-organizer/commit/fa842bd09544154e467c3ff93b4d6bf46dc0be43) hanno superato [tutti e sette i job](https://github.com/desalvo/store-organizer/actions/runs/52612405797). Il ciclo successivo riguarda solo la pubblicazione su Docker Hub di `desalvo/store-organizer:0.1.0` e `desalvo/store-organizer:latest`. Sono esclusi tag Git, GitHub Release e deploy.

- Il lettore recupera EAN-13 sfocati, verifica le riletture UPC-E e riprova sui testi poco nitidi. Le alternative restano visibili. Se due proposte hanno pari priorità, occorre scegliere il codice.
- Qwen3-VL è stato provato su CPU con llama.cpp e un endpoint HTTP temporaneo. Le proposte visive possono contenere dati errati anche quando il codice è leggibile. Il servizio è facoltativo e richiede il consenso dell’operatore. Nessun caricamento di dati reali del magazzino durante i test.
- I [risultati e i comandi di prova](docs/RC.md) distinguono letture corrette, errate e assenti. Il campione comprende foto usate nello sviluppo. La precisione nel magazzino di destinazione rimane da misurare.
- La procedura per importare le parti InvenTree inizia a pagina 2 del [manuale utente](docs/user_guide.pdf) e a pagina 3 del [manuale amministratore](docs/admin_guide.pdf). L’importazione riguarda le schede. Le giacenze locali si conservano.

## Pubblicazione su Docker Hub

Il workflow di [Actions](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain) richiede un push esplicito su main con il marcatore `[dockerhub-0.1.0]` nel messaggio. Il codice applicativo deve essere identico a fa842bd. I push ordinari, le pull request e gli avvii manuali della CI non pubblicano. La pubblicazione è autorizzata solo per questo ciclo e questa versione.

- `container` estrae i sorgenti del commit verificato, crea l’immagine Linux amd64 e la prova con Compose, Chromium desktop e mobile e riavvio. Dopo i controlli salva per sette giorni l’immagine e la sua impronta in un artefatto della CI. Volumi e credenziali di esecuzione restano fuori dall’immagine.
- Dopo il successo dei sette job, `dockerhub` verifica impronta, ID, revisione e architettura. Usa il secret Actions `DOCKERHUB_TOKEN` con accesso in scrittura a questo repository Docker. L’utente predefinito è desalvo. Se necessario, configurare `DOCKERHUB_USERNAME` come secret o variabile del repository. Non inserire token nel repository né nei log.
- Il job verifica i tag esistenti, pubblica prima la versione, la rilegge per digest e solo dopo aggiorna `latest`. Controlla che il ramo sia ancora corrente e i digest dei due tag coincidano. Per accertare l’esito verificare il riepilogo del job sul commit del workflow e [i tag di Docker Hub](https://hub.docker.com/r/desalvo/store-organizer/tags). Un job saltato non dimostra l’avvenuta pubblicazione.
- Se mancano le credenziali, configurarle e ripetere il solo job fallito entro la scadenza dell’artefatto. In caso di tag inatteso o di avanzamento del ramo, verificare la nuova situazione prima di procedere. Non sovrascrivere una versione diversa.

## Prova isolata

Dopo la conferma sul registro, usare `docker pull desalvo/store-organizer:0.1.0`. Per una prova su un’installazione nuova usare una cartella separata con il Compose della stessa versione, credenziali nuove, volumi vuoti e una porta libera. Le prove su smartphone effettivi e su una copia recuperabile dell’inventario del sito restano raccomandate prima dell’uso operativo.

Vedi [protocollo](.handoff/PROTOCOL.md), [stato](.handoff/state.json), [attività](.handoff/tasks.json) e [cronologia](.handoff/history.jsonl).
