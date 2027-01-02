# Store Organizer · Manuale amministratore

Versione 0.1.26 · Build 2027010202 · 2 gennaio 2027

La 0.1.26 identifica i sorgenti. Verifica il digest 0.1.26 su Docker Hub prima di aggiornare il server. Controlla la build iOS nel gruppo interno di TestFlight.

Alessandro De Salvo · EUPL-1.2 · https://github.com/desalvo/store-organizer

## Indice

- 01 · Amministrazione e accessi
- 02 · Installazione e aggiornamenti
- 03 · Database e volumi
- 04 · Catalogo, scorte e documenti
- 05 · Etichette e stampa
- 06 · Importazione da InvenTree
- 07 · Plugin e servizi di ricerca
- 08 · Fotografie e analisi locale
- 09 · Servizio visivo su Kubernetes
- 10 · Backup, ripristino e audit
- 11 · Appendice · Rotoli e problemi di stampa
- 12 · Verifica di codici e giacenze
- 13 · Lingue e percorsi di categoria
- 14 · Cataloghi e scarichi
- 15 · Operazioni multiple
- 16 · Strumenti di magazzino
- 17 · Assegnazioni e acquisti
- 18 · Mappe 3D e ripristino
- 19 · Accesso mobile e rilievi
- Appendice · API e applicazioni mobili
- Appendice · Magazzini e assegnazioni
- Appendice · TestFlight interno
- Appendice · Demo e documentazione mobile

## 01 · Amministrazione e accessi

## Scopo amministrativo

La sezione Admin consente di gestire configurazione, utenti, credenziali dei provider e backup completo dell'applicazione.

Apri **Admin**. Le azioni per backup, audit, AI, plugin e importazione sono accessibili dal menu. Per utenti, autenticazione, provider, opzioni degli articoli e database scegli **Pannello Admin**. L’importazione InvenTree richiede il connettore attivo.

## Utente amministratore iniziale

Alla prima inizializzazione viene creato l'utente locale configurato con:

- `ADMIN_USERNAME`, default `admin`;
- `ADMIN_INITIAL_PASSWORD`, obbligatoriamente da impostare in modo sicuro in Docker Compose o Kubernetes;
- `ADMIN_EMAIL`, opzionale.

La password iniziale viene applicata solo se l'utente non esiste ancora nel database.

## Ruoli

- **Reader**: sola lettura del magazzino.
- **Writer**: lettura e scrittura del magazzino.
- **Admin**: amministrazione completa, inclusa gestione utenti, configurazioni e backup.

Solo gli utenti Admin possono gestire altri utenti e le credenziali salvate nell'applicazione.

## Gestione utenti

La voce `Admin → Pannello Admin → Utenti` consente di creare utenti locali e preconfigurare identità LDAP/SSO. Gli utenti LDAP/SSO possono essere creati senza password locale.

## Configurazione autenticazione

La voce `Admin → Pannello Admin → Autenticazione` contiene parametri per:

- autenticazione locale;
- LDAP;
- SSO/OIDC.

Per LDAP inserisci URI, bind DN, password, base DN utenti e filtro. Con LDAPS il server verifica il certificato tramite le autorità attendibili del sistema. Per una CA interna installa la catena di fiducia anche nel container.

Per OpenID Connect registra il percorso di ritorno pubblico `/auth/sso/callback` sul provider. Inserisci client ID, segreto, scope `openid email profile` e l’URL esatto in **Issuer OIDC**. L’app usa i metadati del provider e valida il token firmato. Lasciando vuoto l’issuer rimangono in uso gli endpoint manuali di autorizzazione, token e UserInfo.

Prima di passare dagli endpoint manuali alla modalità issuer conserva un accesso amministrativo locale. Per gli account SSO esistenti verifica con il provider il valore del soggetto e aggiorna **External ID / DN** da `sub` a `issuer|sub`. Riporta il ruolo e lo stato attivo corretti nel modulo utente. Prova il login con un account Reader prima di estendere il cambiamento.

## Come leggere la guida

Cerca una parola da **Manuali** oppure apri il PDF e seleziona un capitolo nell’indice. Nel PDF puoi tornare all’indice dal piè di pagina. In caso di dubbi sulla versione, premi le iniziali del profilo e apri **Informazioni**. Il logo a forma di cassettiera riporta al magazzino.

## 02 · Installazione e aggiornamenti

## Avviare dal registro

Per una nuova installazione scegli prima l’ambiente. Prepara la configurazione protetta del servizio. Imposta SECRET_KEY, ADMIN_INITIAL_PASSWORD e POSTGRES_PASSWORD con valori dedicati. Per la produzione usa HTTPS, SO_PRODUCTION=1, SO_SESSION_COOKIE_SECURE=1 e SO_DISABLE_CSRF=0. Verifica gli altri controlli nella Guida alla produzione AgID.

Per usare in Compose l’immagine di questa edizione aggiungi la riga seguente al file di configurazione .env già predisposto.

```text
STORE_ORGANIZER_IMAGE=desalvo/store-organizer:0.1.26
```

Dalla radice del progetto scarica le immagini ed esamina i servizi dopo l’avvio.

```bash
docker compose pull
docker compose up -d
docker compose ps
```

Controlla la risposta di `/ready` e accedi dal dominio configurato. Apri **Informazioni** e confronta versione e build con la copertina. Per aggiornare un impianto esistente esegui prima una copia verificata e prepara il ripristino.

## Avvio del pod con ubicazioni di versioni precedenti

Se PostgreSQL segnala un errore su location_id o una colonna norm mancante, conserva PVC, Secret e Ingress. Salva un backup ripristinabile del database PostgreSQL completo e dei volumi prima di procedere.

Imposta desalvo/store-organizer:0.1.26 nel gestore già in uso. Con Helm aggiorna il valore image della release esistente. Verifica l’immagine del pod e la risposta HTTP 200 di /ready. Controlla quantità, ubicazioni e lotti senza percorso.

La migrazione importa place, position, notes e qr_code, anche per gli scaffali vuoti. Conserva i numeri dei lotti in legacy_location_id e la tabella originale in legacy_locations. Il backup dell’app include la rubrica attiva, i QR e i numeri storici. Per la tabella originale e i suoi vincoli usa il backup completo PostgreSQL.

## Compilazione locale e manifest Kubernetes

Per collaudare il codice corrente configura le variabili in `.env`, poi esegui il comando seguente dalla radice del progetto.

```bash
docker compose -f docker-compose.yml -f docker-compose.build.yml up --build -d
```

Il solo file di base utilizza l’immagine di registro. In produzione usa una versione verificata, HTTPS, cookie Secure e CSRF. Configura segreti reali al posto degli esempi. La password iniziale non aggiorna un account già esistente.

Per Kubernetes crea il namespace e configura `store-organizer-secret` a partire da `k8s/secret.example.yaml`. Applica il Secret prima di avviare i pod. App e database leggono la stessa variabile `POSTGRES_PASSWORD`. Cambiare il Secret non modifica la password di un database esistente. Configura l’immagine da eseguire in Kustomize, poi applica `kubectl apply -k k8s`. Verifica la disponibilità del database su `/ready`. `/health` controlla solo il processo web.

## Installazione guidata con Helm

La chart 0.1.26 configura PostgreSQL 18, l’applicazione e il modello opzionale. Per un nuovo impianto esegui il wizard senza argomenti. Per passare dai manifest Kustomize standard parti dal tuo archivio oppure dalla cartella che contiene ingress.yaml. Usa Helm 3 o 4, Python 3.9 o successivo e kubectl. Dalla radice del repository esegui i comandi seguenti.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install PyYAML==6.0.3
python scripts/helm-wizard.py --from-archive ~/store-organizer.tar.gz
kubectl config current-context
python scripts/helm-wizard.py --check store-plan
```

La preparazione legge solo l’Ingress. Il piano locale contiene parametri e anteprima, senza password. La verifica successiva legge il cluster. Controlla che l’host corrisponda al certificato del controller e i tre PVC siano Bound. Mantieni il Secret applicativo esistente. Per un database già avviato la rotazione della password va coordinata tra PostgreSQL e Secret.

## Terminazione TLS e passaggio a Helm

Con HAProxy, lasciando vuoto il Secret TLS, il wizard configura tls.hosts senza secretName. Il controller usa il certificato predefinito e inoltra HTTP alla porta 80 del Service. Il redirect HTTPS resta attivo. Per un nuovo sito con AI il timeout proposto è 300 secondi. Nella migrazione il wizard mantiene il timeout esistente. Per un nuovo sito puoi specificare un Secret TLS dedicato.

Fai un backup verificato di database, file e Secret. Sospendi il precedente gestore e programma il riavvio di PostgreSQL e dell’applicazione. Controlla values.yaml e rendered.yaml nella cartella del piano. Per confermare il passaggio digita la frase proposta dal comando seguente.

```bash
python scripts/helm-wizard.py --apply store-plan
```

La migrazione adotta due Deployment, due Service e un Ingress. I PVC e il Secret restano separati. Verifica /ready, login, foto e quantità. Ritira la vecchia ConfigMap quando non serve più. Se conteneva una password, ruotala. Per cambiare la topologia dei servizi genera un altro piano con lo stesso profilo e una nuova destinazione. Controlla la procedura di ripristino in charts/store-organizer/README.md prima del passaggio.

## Percorso di upgrade tra versioni

L'applicazione mantiene una tabella `app_schema_migrations` che registra le migrazioni applicate. A ogni avvio viene eseguita una procedura idempotente che crea le tabelle mancanti, aggiunge le colonne richieste e registra le migrazioni di schema. La pagina `Admin → Pannello Admin → Database` mostra backend attivo e migrazioni applicate.

Prima di ogni upgrade è consigliato:

1. effettuare un backup completo da `Admin → Backup → Scarica ZIP adesso`;
2. aggiornare immagine/container o manifest Kubernetes;
3. avviare la nuova versione;
4. verificare `Admin → Pannello Admin → Database` e la lista delle migrazioni applicate.

## 03 · Database e volumi

## Database SQLite e PostgreSQL

Store Organizer può usare SQLite oppure PostgreSQL. La scelta avviene all'avvio dell'applicazione tramite configurazione Docker Compose o Kubernetes.

Variabili principali:

```bash
SO_DATABASE_BACKEND=sqlite
SO_DB_PATH=/app/data/store_organizer.sqlite3
```

oppure:

```bash
SO_DATABASE_BACKEND=postgresql
POSTGRES_HOST=postgres
```

Fornisci POSTGRES_PASSWORD in modo protetto. Se usi una connessione esplicita, configura SO_POSTGRES_URL. PostgreSQL è incluso in Compose e nei manifest Kubernetes. La configurazione predefinita usa la password del servizio separata dall’host. Un URL esplicito in SO_DATABASE_URL ha precedenza.

## Note SQLite in container

Quando si usa SQLite in Docker o Kubernetes, il database deve trovarsi in una directory scrivibile dal processo applicativo. L'immagine Docker prepara automaticamente `/app/data`, corregge la proprietà del volume montato e poi avvia `gunicorn` con l'utente non privilegiato dell'applicazione. I percorsi relativi, come `data/store_organizer.sqlite3`, vengono risolti rispetto alla root del progetto per evitare errori dovuti alla directory corrente di avvio.

## PostgreSQL 18

L'infrastruttura Docker Compose e Kubernetes usa PostgreSQL 18 (`postgres:18-alpine`). Per PostgreSQL 18 il volume dati viene montato su `/var/lib/postgresql` e `PGDATA` è impostato a `/var/lib/postgresql/18/docker`, in linea con la struttura dei container PostgreSQL 18.

Se si proviene da un volume PostgreSQL 16/17 già inizializzato, non riutilizzarlo direttamente con PostgreSQL 18: effettuare prima un dump logico (`pg_dump`/`pg_dumpall`) e poi ripristinare i dati su un nuovo volume PostgreSQL 18. Il backup applicativo di Store Organizer resta comunque consigliato prima dell'upgrade.

## Persistenza Docker Compose

La configurazione Docker Compose usa volumi persistenti dedicati:

- `store-organizer-data` montato in `/app/data`, per database SQLite, cataloghi e dati applicativi;
- `store-organizer-uploads` montato in `/app/uploads`, per dati caricati dall'applicazione;
- `postgres-data` montato in `/var/lib/postgresql`, quando si usa il profilo PostgreSQL.

All'avvio l'entrypoint inizializza il volume dati copiando i file seed mancanti, come `articles.json`, e corregge la proprietà dei volumi prima di eseguire gunicorn con utente non privilegiato.

## Permessi SQLite nei container

Lo startup Docker prepara esplicitamente i percorsi persistenti prima di avviare Gunicorn come utente non privilegiato. L'entrypoint crea `/app/data` e `/app/uploads`, applica ownership e permessi ricorsivi e, quando il backend è SQLite, crea o aggiorna anche il file `SO_DB_PATH` prima del drop dei privilegi.

Se il volume è gestito da filesystem o policy che impediscono `chown`/`chmod`, l'entrypoint emette un messaggio diagnostico e interrompe l'avvio se il file SQLite o la directory non risultano scrivibili dall'utente applicativo. In produzione resta consigliato PostgreSQL, già configurato come default in Docker Compose e Kubernetes.

## 04 · Catalogo, scorte e documenti

## Magazzino su computer e telefono

In Archivio la barra laterale raccoglie articoli, classificazioni, produttori, amministrazione e manuali in base al ruolo. Sul telefono apri **Menu** nella barra in basso. Il pulsante con le iniziali apre il profilo, le informazioni sulla build e il comando Logout.

- Digita un nome, una marca o un codice nella barra di ricerca e premi Invio. Da tastiera il tasto / porta alla ricerca.
- Scegli una categoria oppure apri **Filtri** per indicare la quantità da superare. **Azzera filtri** torna al catalogo completo.
- L’**Elenco** mostra foto, codice, disponibilità e unità. I totali in alto comprendono tutte le pagine del risultato. Ogni articolo conta una sola volta. Per sfogliare le foto scegli **Griglia**. Sul telefono puoi cambiare vista da **Filtri**.
- Su uno schermo ampio scegli una riga per vedere a destra le unità per ubicazione. Da qui puoi esportare l’etichetta e, se autorizzato, spostare la giacenza. Con più lotti scegli quello di origine.
- Premi la freccia a destra o tocca di nuovo il nome selezionato. Sul telefono e in griglia basta un tocco sul nome. La finestra mostra i lotti e i comandi **Scheda articolo** e, se autorizzato, **Aggiungi lotto**. La foto apre l’ingrandimento.
- In fondo alla pagina apri **Gestione per categoria e lotto** per correggere quantità e classificazioni. La paginazione di questa sezione è indipendente dalle 24 schede per pagina del catalogo.

## Trovare un articolo e correggere la giacenza

In **Categorie** digita una parte del nome o del percorso. I suggerimenti ignorano maiuscole e accenti. Seleziona un risultato oppure usa le frecce e Invio. Il tasto Esc cancella la ricerca. Apri le sottocategorie con la freccia accanto al nome. Selezionando il nome del ramo ottieni anche gli articoli discendenti, conteggiati una volta per codice. Sul telefono puoi usare **Menu** oppure **Filtri** accanto alla ricerca.

In **Produttori** cerca il nome e premi **Vedi articoli**. Con un solo risultato puoi premere Invio. Combina il filtro con una categoria o una ricerca e usa **Rimuovi filtro** per tornare agli altri produttori. Nella ricerca del magazzino puoi digitare anche una posizione, un lotto, un seriale, una descrizione o un codice MPN o SKU importato.

Da **Magazzino** seleziona l’articolo e apri **Modifica giacenza** o **Scheda articolo**. Writer e Admin possono scrivere il valore disponibile e premere **Salva giacenza**. Con più lotti modifica le righe interessate, controlla il nuovo totale e salva. Se un altro operatore ha modificato le quantità, ricontrollale. Per modificare un’ubicazione apri il singolo lotto.

**Elimina articolo** diventa disponibile solo a giacenza zero. Verifica il codice nella richiesta di conferma. Annulla per conservare la scheda. Se confermi, la cancellazione rimuove i lotti vuoti e le associazioni. I documenti restano consultabili in archivio. Il server ricontrolla le quantità di tutti i lotti. Conserva un backup prima di eliminare dati.

## Ubicazioni e trasferimenti

In **Ubicazioni** inserisci nome, posizione facoltativa e note. Cerca per percorso, apri la scheda e controlla i lotti. Puoi scaricare il QR in SVG o stampare l’etichetta. **Lettore** riconosce i QR storici univoci anche dopo la rinomina. Per i duplicati stampa i nuovi QR. Puoi eliminare solo ubicazioni senza lotti.

Nell’inserimento di un lotto scegli dall’elenco o usa **Nuova ubicazione**. La nuova voce resta selezionata e il modulo conserva i dati già digitati. Per una rettifica usa le frecce o digita la quantità e salva. Nelle liste i pulsanti compatti mostrano la spiegazione al passaggio del mouse, con il focus della tastiera o con una pressione prolungata. Lo spazio disponibile determina quando la tabella passa a schede.

Per cambiare scaffale apri **Sposta giacenza** dalla scheda articolo o dal lotto. Scegli l’ubicazione di arrivo o creane una. Tutta la quantità conserva il lotto e il QR originali. Se ne trasferisci solo una parte, seleziona gli eventuali seriali da spostare e conferma. La parte trasferita ha un nuovo ID e QR, lo stesso tag, la stessa data, il costo e lo storico delle offerte alla data della divisione. Il saldo complessivo non cambia. I documenti restano consultabili dall’archivio dei lotti d’origine. Se il saldo di partenza è cambiato ricarica la scheda.

## Lotti a quantità zero

La sezione `Admin → Pannello Admin → Articoli` contiene le opzioni operative per la gestione delle giacenze. Il parametro `articles.delete_zero_quantity_batches` controlla il comportamento dei batch con quantità 0:

- valore `0`: il batch resta registrato anche con quantità zero;
- valore `1`: salvando un batch con quantità zero il batch viene eliminato automaticamente e la quantità totale dell'articolo viene ricalcolata.

Gli utenti Writer e Admin possono modificare data batch, quantità, note e seriali dalla pagina dettaglio batch. La quantità di un batch può essere modificata anche direttamente dalla pagina “Articoli”.

## Gestione categorie

Apri **Gestione categorie** nel menu principale. La pagina di gestione categorie mostra ora una struttura ad albero: le sottocategorie sono visualizzate all'interno della categoria padre, in sezioni collassabili. La pagina include una ricerca dedicata per trovare rapidamente categorie e sottocategorie da aggiornare o eliminare.

L'eliminazione di una categoria richiede sempre conferma. Se viene eliminata una categoria padre, vengono eliminate anche le sottocategorie figlie. Gli articoli non vengono cancellati; vengono rimosse solo le associazioni alle categorie eliminate e, se un articolo resta senza categorie, viene assegnato automaticamente a **Senza categoria**.

## Struttura dei dati e allegati

La tabella `categories` include il campo `parent_id`, che permette di creare sottocategorie. Controlla l’intero ramo prima di confermare la cancellazione.

Le quantità sono modellate anche con la tabella `article_batches`: ogni batch contiene articolo, data, quantità, seriali/identificativi e note. Il totale dell’articolo viene sincronizzato come somma dei batch. Gli aggiornamenti legacy della quantità aggiornano il batch più recente o ne creano uno nuovo se non esistono batch.

La tabella `batch_documents` registra i documenti caricati per batch. I file sono salvati sotto `uploads/batches/<batch_id>/` e quindi devono essere inclusi nei backup e mantenuti su volume persistente. Sono accettati PDF, JPG, JPEG e PNG. La pagina batch espone anche un QR SVG generato dinamicamente con il valore `STORE-ORGANIZER-BATCH:<ID_BATCH>`.

## Aggiornamento del tag

L'aggiornamento batch distingue ora tra campo tag non inviato e campo tag inviato vuoto: se `batch_code` non è presente nella richiesta il valore esistente viene conservato, mentre se è presente come stringa vuota viene rimosso.

## Prezzo unitario di acquisto

Lo schema `article_batches` include ora il campo opzionale `purchase_unit_price`, gestito come testo per evitare vincoli di formato tra valute e separatori locali. Il campo è aggiornabile e cancellabile da interfaccia e API; se assente in una richiesta parziale viene preservato.

## Produttori e dati pubblici

Da **Produttori** cerca nome, contatti, sito o MPN. **Vedi articoli** apre il magazzino filtrato. Apri il nome per la scheda. In **Nuovo produttore** puoi cercare sul web, usare Wikidata o indicare il sito ufficiale e premere **Leggi sito**. Verifica l’identità dell’azienda, il logo e i dati proposti, poi usa **Compila solo i campi vuoti** e salva.

Nella scheda esistente **Completa dal web** esegue un aggiornamento su richiesta. Usa il sito salvato o una corrispondenza univoca. Vengono ricontrollati i dati locali al salvataggio e compilati solo i campi ancora vuoti. In caso di omonimie indica il sito ufficiale. Le funzioni richiedono il provider di ricerca web abilitato.

## Registro dei produttori

La tabella `brands` registra nome produttore, sito, logo e URL sorgente confermata. Il modulo manuale articolo richiama le API interne `/api/brands/assist` e `/api/brands/confirm`: la prima tenta una ricerca Google assistita dei possibili link del produttore, la seconda salva la scelta confermata dall'utente ed estrae un'immagine/logo dal sito selezionato quando possibile.

Se la ricerca non produce candidati oppure l'utente preferisce un inserimento controllato, i dati del produttore possono essere compilati manualmente. Gli articoli restano associati al produttore per nome; la pagina di dettaglio produttore integra i dati registrati nella tabella `brands` con gli articoli presenti nel magazzino.

## Loghi e backup

I loghi dei produttori vengono sempre normalizzati come asset locali quando sono salvati da URL o caricati da file. L'applicazione li memorizza in `uploads/producer_logos` e registra nel database il percorso applicativo locale `/uploads/producer-logos/<file>`.

La directory upload è già inclusa nel backup completo, quindi i loghi produttori vengono preservati insieme a database, documentazione e altri dati applicativi. La cancellazione del logo dalla pagina dettaglio produttore rimuove l'associazione dal produttore e dagli articoli collegati; se il file è un logo locale gestito dall'applicazione viene rimosso anche dagli upload.

## Immagini locali e verifica web

Quando la ricerca di un articolo tramite nome non produce dati principali sufficienti, l'interfaccia mostra sempre anche il link alla ricerca web proposta, oltre alla form di inserimento manuale. In questo modo l'operatore può verificare manualmente se dai risultati web si ricavano informazioni utili prima di completare la scheda.

Quando un articolo viene registrato nel database locale, l'immagine prodotto indicata tramite URL viene scaricata nello storage dell'applicazione (`uploads/article_images`) e l'articolo punta alla copia locale. L'inserimento manuale permette anche di caricare direttamente un file immagine prodotto; anche in questo caso il file viene salvato nello storage applicativo.

## Articoli da link e offerte dei lotti

In **Nuovo articolo** incolla il collegamento condiviso di una pagina prodotto Amazon o di un altro negozio. Se necessario premi **Leggi scheda pubblica**. Verifica codice prodotto, marca, descrizione, foto, prezzo, valuta, disponibilità e venditore quando presenti. Salva per conservare la fonte nella scheda. Usa solo URL pubblici privi di credenziali e dati personali.

Il risultato dipende dai dati pubblici leggibili. Una pagina di ricerca, un accesso obbligatorio, una richiesta di verifica o contenuti caricati solo da script possono impedire l’estrazione. In tal caso usa **Compila dal testo copiato** o il codice prodotto. Il prezzo proposto in catalogo resta distinto dal costo di acquisto.

Nella scheda del lotto, **Offerta del lotto** propone il collegamento dell’articolo. Puoi sostituirlo e scegliere **Salva solo link** oppure **Ricontrolla offerta**. Controlla variante, venditore e prezzo, quindi usa **Conferma rilevazione** entro 15 minuti. Le rilevazioni precedenti restano consultabili nel lotto. **Usa link articolo** ripristina la fonte comune. La verifica avviene su richiesta e lascia invariati giacenza e costo di acquisto.

## Inventario e disponibilità

Apri **Inventario** dal menu. Ogni apertura o pressione di **Aggiorna** rileva la situazione in un unico istante, indicato in UTC. La vista include gli articoli esauriti. Mostra 40 articoli per pagina e calcola i totali su tutti i risultati. Apri **Filtra inventario** per cercare nome, codice, produttore, categoria e sottocategorie, ubicazione o disponibilità. Puoi cambiare la soglia di scorta bassa, inizialmente cinque unità.

Seleziona le barre per vedere gli articoli di una fascia di disponibilità o delle sei ubicazioni principali. Con un filtro di ubicazione la quantità di ciascun articolo comprende i soli lotti di quella sede. Il valore di acquisto somma il costo unitario di ogni lotto per la sua quantità. Le valute restano separate. Se manca la valuta del lotto si usa quella dell’articolo. Le unità non valorizzate sono indicate a parte.

Apri il nome per la scheda articolo o il singolo lotto per gestirlo. **Esporta tutti i risultati in CSV** produce una riga per lotto e include gli articoli senza lotto. L’esportazione effettua una nuova rilevazione con gli stessi filtri. Usa **Statistiche** per lo storico.

## Statistiche e report

Per sapere cosa riordinare, apri **Statistiche** e imposta la soglia. Se vuoi limitare la ricerca, digita il codice o il produttore e scegli un suggerimento. Una categoria include i rami sottostanti. Premi **Applica**. Per seguire un solo prodotto parti dalla sua scheda e seleziona **Andamento giacenze e prezzi**.

La situazione attuale mostra articoli, unità, lotti, esauriti, articoli con scorta bassa, schede prive di foto, copertura prezzi e valore stimato. Le classifiche mostrano fino a sei voci per articolo, ubicazione, produttore principale e prima categoria in ordine alfabetico. Un articolo con più categorie entra una volta nei totali.

**Come leggere il periodo.** Le date incluse nel filtro limitano i grafici e i movimenti in UTC. I saldi attuali e i report Articoli e Giacenze mantengono i valori di oggi. All’aggiornamento il sistema registra il saldo di apertura. Non ricostruisce operazioni precedenti alle rilevazioni. Una rettifica e un carico da InvenTree sono variazioni, non necessariamente vendite o acquisti.

Il primo grafico somma le quantità. Il secondo calcola la media dei prezzi disponibili, un voto per articolo nella valuta selezionata. Il prezzo di riferimento è quello del lotto con prezzo più recente per data e poi ID, altrimenti quello di catalogo. Il valore stimato applica quel prezzo alla quantità corrente. Il grafico degli acquisti usa le date effettive dei lotti ancora presenti, quando disponibili. I punti seguono l’ordine delle rilevazioni a distanza uniforme. Per leggere ogni valore usa il CSV. Le righe di articoli eliminati rimangono nello storico globale e sono ricercabili per codice. I filtri produttore e categoria usano le associazioni attuali.

**Esportazione.** Applica i filtri, poi usa **Articoli CSV** per l’anagrafica, **Giacenze CSV** per ogni lotto, ubicazione, quantità, prezzo e seriali oppure **Movimenti CSV** per le rilevazioni del periodo. Importa come UTF-8 con separatore punto e virgola e codici come testo, per preservare gli zeri iniziali. **Stampa / PDF** apre la stampa del browser. Il riepilogo include fino a 30 rilevazioni recenti. I CSV coprono tutte le righe filtrate.

## Archivio dei documenti

1. Apri un articolo, seleziona la data del lotto e vai ad **Allegati del lotto**. Writer e Admin possono caricare un PDF, un JPEG o un PNG. Scegli DDT, bolla di consegna, scontrino, fattura, ordine o altro. Ripeti per ogni file. Il limite predefinito della richiesta è 16 MiB, salvo limiti inferiori del proxy.
2. Scegli **Documenti** nel menu. Cerca nome del file, codice, nome articolo, riferimento o ID del lotto. Il riferimento storico resta disponibile anche quando il lotto o la scheda sono stati rimossi. I Reader non possono scaricare gli allegati.
3. La scadenza è facoltativa e riservata all’Admin. In **Conservazione e cancellazione** seleziona una data futura e conferma **Salva scadenza**. La prima manutenzione dal giorno indicato in UTC elimina il documento. Prima di tale giorno puoi svuotare il campo e salvare per revocare la scadenza.
4. Per rimuoverlo subito verifica il file, spunta la conferma e premi **Elimina documento**. L’eliminazione riguarda l’archivio attivo. Le copie di sicurezza precedenti seguono il loro ciclo di conservazione.

## 05 · Etichette e stampa

## Prima prova su un articolo

Sul telefono l’anteprima viene prima dei comandi. Tocca il riepilogo della stampante o del codice per raggiungere le impostazioni. Regola le copie con **+** e **−**, poi usa **Torna all’anteprima**. Seleziona un’altra scheda in **Selezione** per controllare la sua etichetta.

Apri una scheda esistente e scegli **Esporta etichetta**. Per la prima prova lascia una sola copia. Per esempio, una scheda con codice CUS6204 genera un QR con valore `SOA:CUS6204`. Dopo avere stampato la prova, scegli **Lettore → Cerca in magazzino** e controlla che si apra la stessa scheda. Esegui la prova nel magazzino di origine.

## Esportare etichette per articoli, ubicazioni e lotti

Apri **Etichette** dal menu oppure scegli **Esporta etichetta** in una scheda. L’operazione è disponibile anche in sola lettura. Non cambia la quantità in magazzino.

1. Premi **Aggiungi**, scegli il tipo e cerca per nome, codice, percorso o tag. Con molti risultati restringi la ricerca. Seleziona le schede e premi **Fine**. Tocca una riga della selezione per vederne l’anteprima. La croce la toglie solo dalla stampa.
2. Scegli stampante e rotolo. La prima proposta è **NIIMBOT B3S, 50 × 30 mm, 203 dpi**. Per altri rotoli scegli il formato oppure modifica direttamente le misure. La prima misura è la larghezza trasversale. La seconda è la lunghezza lungo l’avanzamento della carta, senza lo spazio fra le etichette. Su carta continua indica la lunghezza desiderata per il taglio.
3. Controlla margini e orientamento. Il testo si dispone lungo il lato maggiore. Per invertire il verso usa **Ruota di 180°**. Il browser ricorda l’ultimo formato valido sul dispositivo. Ricontrollalo quando cambi rotolo. Selezione e numero di copie sono temporanei.
4. Scegli **QR** o **Data Matrix** per uno scanner 2D. Per uno scanner lineare usa **Code 128**. I codici lunghi possono richiedere più spazio, soprattutto per le ubicazioni. Se il simbolo è troppo fitto, scegli Data Matrix o un formato più grande. I testi vanno a capo su più righe. Il carattere si riduce solo se serve.
5. Seleziona le copie per ciascuna scheda. Una sola etichetta produce un PNG, più etichette producono uno ZIP di PNG numerati. Il PDF contiene una pagina per copia, nelle misure impostate. Ogni richiesta può comprendere al massimo 50 etichette e 40 megapixel alla risoluzione di stampa. Dividi i lavori più grandi.

## Sulla NIIMBOT B3S

Con 50 × 30 mm e testina da 203 dpi il PNG misura 1200 × 720 pixel a 609 dpi. Premi **Scarica PNG** o, se il telefono lo offre, **Condividi PNG**. Salva l’immagine nella galleria se necessario. Apri l’app NIIMBOT, collega la B3S via Bluetooth, scegli lo stesso rotolo e inserisci il PNG come immagine. Mantieni le proporzioni e il bordo bianco. Evita filtri, ritagli e schermate dell’anteprima. Prova una copia prima della serie.

## Su altre stampanti

- **Brother QL e DYMO LabelWriter**. Seleziona il formato presente sulla confezione. Per esempio, DK-11201 è 29 × 90 mm e DK-11202 è 62 × 100 mm. Con DK-22205 imposta la lunghezza sulla larghezza fissa di 62 mm. Controlla i formati accettati dal modello. Apri il PDF e stampa con il driver al 100%, disattivando l’adattamento alla pagina.
- **Zebra e compatibili ZPL**. Seleziona la risoluzione della testina. Usa il PDF con il driver o invia il file ZPL con l’utilità della postazione configurata per il linguaggio ZPL. Controlla prima la calibrazione del supporto. Se hai richiesto più copie, la quantità è già nel file.
- **Universale**. Scegli un rotolo standard o inserisci le misure in millimetri. I formati 100 × 150 mm e 4 × 6 pollici (101,6 × 152,4 mm) sono distinti. Per rotoli continui da 58 o 80 mm considera la larghezza effettivamente stampabile e aumenta i margini se il driver taglia i bordi.

Verifica una prova con **Lettore** in consultazione locale. Deve aprirsi la scheda attesa. I simboli esportati identificano record di questo archivio. Per aprire direttamente la pagina di un’ubicazione con la fotocamera del telefono rimane disponibile **Scarica QR in SVG** nella sua scheda.

## Configurazione e limiti della stampa

La stampa non richiede volumi aggiuntivi. L’immagine include Cairo e DejaVu Sans. In un’installazione Python su Debian installa anche libcairo2 e fonts-dejavu-core e aggiorna le dipendenze da requirements.txt. Il server prepara i file in memoria. Non richiede accesso a USB, Bluetooth, CUPS o porte di stampa. Non collegare la stampante al pod. Il dispositivo dell’operatore gestisce i driver, l’app e il collegamento fisico.

Le route di stampa richiedono il login. POST /api/print-labels richiede anche il token CSRF. Le schede vengono rilette dal database per ciascuna richiesta. I file possono contenere nomi, identificativi, marca e ubicazione. Tratta le copie salvate, condivise o importate in altre app secondo le regole del sito. La selezione non è salvata nel profilo utente. Le preferenze di formato sono locali al browser.

I profili indicano misure per la preparazione dei file. Non rilevano il rotolo, il sensore, la superficie utile o il supporto proprietario. Verifica una prova con il supporto montato, controllando margini, densità, orientamento e rilettura. Il formato ZPL usa grafica monocromatica e non configura il sensore o la taglierina. Nessuna prova fisica è inclusa nei test automatici.

## 06 · Importazione da InvenTree

## Importare le parti da InvenTree

In modalità **Inventario completo** abilita sul token la lettura delle aziende, delle ubicazioni e dei relativi media. La procedura importa anche le ubicazioni vuote e i produttori senza articoli collegati. Le schede possono includere sito, logo, descrizione, recapiti, indirizzo, identificativo fiscale, ruoli, valuta, stato, parametri e note. I loghi devono essere raggiungibili sull’istanza InvenTree. I campi già compilati localmente sono protetti. Controlla in anteprima i conteggi e gli avvisi di accesso per ciascuna risorsa.

L’importazione REST è riservata al ruolo **Admin**. Gli altri utenti possono controllare le schede importate dalla pagina Articoli. La modalità completa acquisisce anagrafiche, foto accessibili, produttori, fornitori, ubicazioni, lotti e giacenze correnti. Lo storico delle transazioni e gli allegati amministrativi di InvenTree restano nel sistema di origine.

1. Prima di aggiornare un catalogo esistente, scarica un backup da **Admin → Backup → Scarica ZIP adesso**. Per la prima prova usa un ambiente di collaudo.
2. In InvenTree accedi con un utente autorizzato a leggere le parti. Apri le impostazioni utente, quindi **Security → Access Tokens**. Crea un token dedicato, con una scadenza adatta all’importazione. Copialo in un luogo protetto.
3. In Store Organizer apri **Admin → Plugin**. Tra i connettori inclusi espandi **inventree**. Se necessario premi **Installa** e poi **Abilita**.
4. Apri **Admin → Import InvenTree**. Inserisci l’URL base raggiungibile dal server, per esempio `https://inventree.example.org`. Conserva l’eventuale sottopercorso dell’installazione. Ometti `/api/part/`, che l’app aggiunge automaticamente. Incolla il solo valore del token, senza prefisso e senza password.
5. Scegli **Inventario completo**. Per recuperare una vecchia importazione lascia **Completa le precedenti importazioni InvenTree e crea le nuove schede**. Usa lo stesso URL di origine. Questa scelta completa le schede InvenTree senza sostituire i campi locali compilati e lascia intatte le altre schede. Puoi scegliere di creare solo i nuovi articoli oppure aggiornare anche i dati descrittivi delle schede esistenti. Usa **Solo catalogo** per la precedente lettura delle sole parti.
6. Lascia attivi **Carica giacenze** e **Copia foto e loghi dei produttori** se vuoi recuperare anche questi dati. Concedi al token i permessi di lettura su parti, aziende, parti produttore e fornitore, scorte e ubicazioni. Verifica che lo store raggiunga le immagini protette sullo stesso server.
7. Premi **Mostra anteprima**. Controlla i codici da sostituire, i codici provvisori, i produttori, i fornitori, le unità, i lotti, le ubicazioni e le foto previste. Se manca un permesso controlla gli avvisi e ripeti la prova dopo averlo abilitato. In assenza di modifiche applicabili il pulsante di conferma resta nascosto.
8. Premi **Conferma importazione**. Store Organizer rilegge l’origine e verifica le schede e i lotti locali prima di scrivere. Se qualcosa cambia, ripeti l’anteprima. Le foto JPEG, PNG o WebP fino a 5 MiB e 20 megapixel vengono copiate negli upload. La foto locale resta prioritaria. Se una foto fallisce, controlla il riepilogo e la raggiungibilità del percorso media. Puoi ripetere il completamento.
9. Cerca un codice in **Magazzino** e controlla **Scheda articolo**. Verifica marca, MPN, fornitori, SKU, ubicazioni, prezzi di acquisto, quantità e seriali disponibili. Revoca il token quando hai terminato.

**Come vengono caricate le scorte.** Per una parte senza lotti e con quantità zero, ogni riga fisicamente in giacenza diventa un lotto con ubicazione. I carichi già importati rimangono protetti anche dopo l’esaurimento. I lotti locali non vengono sommati o azzerati. La sezione InvenTree della scheda conserva le ultime quantità di origine lette. L’importazione è puntuale. Eventuali movimenti successivi vanno verificati prima di rettificare le giacenze. Se un lotto ha quantità frazionaria, l’intera parte resta esclusa dal carico in unità intere e il valore originale resta consultabile.

**Come interpretare i codici.** La scheda mostra il codice prodotto con i separatori originali, ad esempio XR-42.7. L’ordine di scelta è codice interno IPN, codice produttore MPN, codice fornitore SKU e infine codice a barre commerciale. In assenza di questi dati vedrai ad esempio INV-42 per la parte 42. Solo la modalità completa interroga anche le tabelle separate di produttori e fornitori.

**Correggere le schede già importate.** Usa lo stesso URL, **Inventario completo** e **Completa le precedenti importazioni**. Per correggere solo anagrafiche e foto deseleziona **Carica giacenze**. Controlla il numero di sostituzioni prima di confermare. Quando identifica la parte, lo store sostituisce la chiave tecnica barcode_hash e conserva lotti, documenti collegati, categorie e storico. Il vecchio codice continua a trovare la scheda se univoco. Le chiavi interne conservano solo lettere e cifre. Se due parti diventano lo stesso codice, ad esempio AB-12 e AB12, l’operazione si interrompe. Correggi l’origine prima di riprovare.

**Recuperare le immagini.** Attiva **Copia foto e loghi dei produttori** anche in **Solo catalogo**. L’importatore prova l’immagine principale e la miniatura. Riconosce inoltre i collegamenti JPEG, PNG e WebP nella descrizione verso i percorsi media della stessa istanza. Con la foto locale disponibile rimuove il collegamento dalla descrizione e conserva il testo. Se il download fallisce, verifica il riepilogo, i permessi e il percorso /media/ dietro il proxy. I collegamenti esterni e i reindirizzamenti non ricevono il token.

**Problemi frequenti.** Per accesso negato controlla scadenza, permessi ed eventuale MFA richiesta da InvenTree. Per endpoint non trovato verifica l’URL base. In caso di reindirizzamento usa l’URL finale HTTPS. Per una connessione fallita verifica DNS, certificato TLS e raggiungibilità dal container. La paginazione deve restare sulla stessa origine e terminare entro 1000 pagine.

Riferimenti ufficiali per [autenticazione e token](https://docs.inventree.org/en/stable/api/) e [API delle parti](https://docs.inventree.org/en/latest/api/schema/part/).

## 07 · Plugin e servizi di ricerca

## Configurazione provider e plugin

La voce `Admin → Pannello Admin → Provider e plugin` consente di configurare in modo organizzato i provider pubblici, i provider opzionali con chiave e i plugin di import. La pagina è divisa in sezioni indipendenti per utilizzo: provider liberi, provider con credenziali, Google Web Search senza CSE, Barcode Lookup API e plugin di import. I campi segreti salvati nel database restano vuoti nel modulo. Per cancellarli seleziona la casella di rimozione. Il token temporaneo per InvenTree viene usato solo per la richiesta corrente.

Ogni plugin espone un campo `Stato` o una voce di abilitazione dedicata. Per disattivare un plugin, impostarlo a `Disabilitato` e salvare. Le modifiche hanno effetto sulle ricerche successive senza dover ricostruire l'immagine Docker.

## Plugin e catalogo GitHub

L’amministratore apre **Admin → Plugin**. Il catalogo si aggiorna all’apertura quando l’ultima verifica risale a oltre un’ora prima. **Aggiorna catalogo** forza una nuova lettura. Controlla la versione, premi **Installa** e poi **Abilita**. Nella pagina Statistiche vedrai i nuovi report CSV. Per rimuovere un report dalla pagina usa **Disabilita**. Per cancellare il pacchetto scegli **Disinstalla** e conferma.

- **Lista di riordino** comprende anche gli articoli esauriti e applica la soglia scelta.
- **Inventario fisico** ordina i lotti per ubicazione e aggiunge due colonne vuote per la conta e le note.
- **Lotti senza costo** evidenzia dati da completare.
- **Riduzioni di scorta** seleziona le variazioni negative nel periodo.

I connettori di ricerca e import inclusi nell’immagine si rimuovono dal registro applicativo e si possono reinstallare dalla stessa schermata. La configurazione e gli articoli rimangono disponibili. Per il modello AI apri **Gestisci il plugin AI visivo**.

## Pubblicare un plugin compatibile

Il catalogo pubblico è `plugins/catalog.json` su main nel repository desalvo/store-organizer. Consenti l’uscita HTTPS a raw.githubusercontent.com. L’API 1 accetta report dichiarativi JSON con origine, selezione di colonne e regole ammesse. Non esegue codice remoto. Un pacchetto deve corrispondere a identificativo, versione, SHA-256 e intervallo di release del catalogo. Il controllo di integrità ha come fonte di fiducia il repository. Quando GitHub è irraggiungibile restano l’ultima lista valida e le versioni già incluse o installate. Per una nuova versione compatibile usa **Aggiorna**. L’aggiornamento conserva lo stato di attivazione. Le estensioni incompatibili sono escluse dai report. Per i criteri di pubblicazione vedi `plugins/README.md`.

## Configurazione dei cataloghi e degli scanner

I connettori facoltativi sono inclusi nella versione del server. In **Admin → Plugin** controlla installazione e abilitazione. In **Provider e plugin** attiva solo i servizi necessari e salva le credenziali richieste. Se disinstalli un connettore, reinstallalo prima di usarlo. Per la lettura locale di barcode, QR e seriali non occorrono credenziali di terzi.

- Per l’elettronica inizia da Icecat. Inserisci il nome utente Open Icecat oppure il token API Full Icecat. Prova con un GTIN valido o marca e codice produttore. La copertura dipende dal catalogo disponibile per l’account.
- Open Products Facts, Open Beauty Facts e Open Pet Food Facts sono servizi sperimentali. Open Library cerca ISBN-13. Go-UPC API usa una chiave e può consumare credito.
- **Amazon.it** consente la ricerca nel browser e l’importazione dal Lettore. Puoi anche incollare il link di condivisione senza chiavi. Il server non esegue script, non usa una sessione Amazon e non supera verifiche o blocchi. Il riconoscimento del solo ASIN non garantisce prezzo, venditore o foto.
- Per interrogazioni di catalogo su Amazon Italia, SP-API richiede l’accesso autorizzato del partner, ruolo Product Listing, Client ID e secret LWA e refresh token. Keepa usa la chiave del piano API e consuma token. Una ricerca senza corrispondenza univoca richiede una verifica.
- Il completamento produttori è controllato dal plugin Google Web Search. Puoi usare anche Wikidata o il sito ufficiale direttamente. Limita la ricerca ai dati che puoi trattare. Per foto e loghi verifica autorizzazioni e spazio disponibile negli upload. La lettura delle pagine richiede DNS e accesso in uscita verso gli host pubblici, compresi quelli delle immagini.
- Gli scanner Wi-Fi devono emulare una tastiera tramite ricevitore o applicazione locale. Un dispositivo che invia solo pacchetti TCP, UDP o un protocollo proprietario richiede un adattatore lato postazione. Un client integrato con sessione autenticata può usare POST /api/reader con token CSRF, campo code e modalità local, place, batch o intake. Le modalità intake e importazione da catalogo possono creare articoli e richiedono permessi di scrittura. Evita credenziali o token stabili nei QR.
- Dopo il cambio immagine mantieni il dominio, i volumi, le variabili e i Secret. La migrazione 0.1.5-001 collega i percorsi esistenti alle ubicazioni. Per i QR controlla che HAProxy inoltri il nome host pubblico e X-Forwarded-Proto https, sostituendo intestazioni in ingresso non attendibili. Puoi mantenere la terminazione TLS con certificato predefinito. Il ripristino di un archivio va provato su una nuova istanza isolata.

Riferimenti tecnici per gli amministratori

- [Open Icecat](https://icecat.biz/) e [Open Library](https://openlibrary.org/dev/docs/api/books)
- [Open Food Facts API](https://openfoodfacts.github.io/openfoodfacts-server/api/) e [Go-UPC](https://go-upc.com/api)
- [Amazon Catalog Items](https://developer-docs.amazon.com/sp-api/docs/catalog-items-api-v2022-04-01-reference) e [Keepa API](https://keepa.com/#!api)

## Plugin DuckDuckGo Instant Answer

Il plugin `DuckDuckGo Instant Answer` usa la Instant Answer API pubblica di DuckDuckGo. Non richiede API key e non effettua scraping.

Configurazione da `Admin → Pannello Admin → Provider e plugin -> DuckDuckGo Instant Answer`:

- `Stato`: abilita o disabilita il plugin;
- `Template query`: definisce la query con variabili `{raw}`, `{value}`, `{type}`.

L’API non restituisce l'intera pagina dei risultati DuckDuckGo: fornisce risposte immediate e dati strutturati quando disponibili. Se il risultato contiene titolo/descrizione/URL, Store Organizer crea e salva un articolo. Se non ci sono dati sufficienti, il plugin restituisce un link di ricerca manuale.

## Plugin Google Web Search senza Custom Search Engine

Il plugin `Google Web Search` sostituisce i precedenti plugin basati su Google Custom Search. Non usa Custom Search Engine, non richiede `Search Engine ID / cx`, non richiede API key Google e non chiama `Custom Search JSON API`.

Per evitare scraping e dipendenze da servizi a pagamento, il plugin genera solo un link di ricerca Google a partire dalla stringa letta da barcode/QR code. Il link è mostrato nei dettagli del lookup quando gli altri provider non trovano l'articolo. L'operatore può aprirlo manualmente in browser e verificare i risultati.

Configurazione da `Admin → Pannello Admin → Provider e plugin -> Google Web Search`:

- `Stato`: abilita o disabilita il plugin;
- `Template query`: definisce la query, con variabili `{raw}`, `{value}`, `{type}`;
- `URL ricerca`: template dell'URL, default `https://www.google.com/search?q={query}`.

Esempi di template query:

```text
{raw} product barcode
{value} GTIN product
{raw} scheda tecnica prodotto
{raw} elettronica specifiche prodotto
```

Nota operativa: il plugin non usa Custom Search Engine e non richiede credenziali Google. Per la ricerca per nome può tentare il rilevamento di codici EAN/GTIN nei risultati disponibili e in pagine candidate; l'eventuale salvataggio automatico avviene solo usando quel codice con i provider barcode configurati.

## Estrazione di codici dai risultati

Il plugin “Google Web Search” può essere configurato per cercare codici EAN, GTIN, UPC o ISBN quando l'utente cerca un articolo per nome. La configurazione è disponibile in `Admin → Pannello Admin → Provider e plugin -> Google Web Search`.

Parametri principali:

- `provider.google_web.extract_ean_enabled`: abilita o disabilita il tentativo di estrazione dei codici dai risultati Google e dalle pagine candidate.
- `provider.google_web.max_result_pages`: numero massimo di pagine candidate da aprire per cercare codici EAN/GTIN. Un valore basso, ad esempio 3, riduce tempi e traffico.

Quando viene trovato un codice valido, Store Organizer lo inoltra ai provider barcode già abilitati, come Wikidata GTIN, Open EAN/GTIN Database, UPCitemdb, Open Food Facts o Barcode Lookup API. Il primo risultato valido viene registrato nel database locale. Se nessun provider restituisce dati sufficienti, l'interfaccia richiede l'inserimento manuale dell'articolo e mostra i link di verifica per tutti i plugin abilitati, così l'operatore può controllare manualmente più fonti configurate.

## Verifica UPC

Sono stati aggiunti provider pubblici aggiuntivi per la verifica di codici UPC/EAN/GTIN:

- **BarcodeFinder API**, provider JSON configurabile per lookup automatico quando disponibile.
- **BarcodeFinder Web**, link manuale al motore gratuito BarcodeFinder, senza chiave API.
- **ShoppingScraper GTIN Free**, link manuale al tool free per EAN/UPC/GTIN con quota pubblica limitata.
- **Dynamsoft UPC/EAN Lookup**, link manuale al tool gratuito UPC/EAN.

I provider manuali non fanno scraping e non registrano automaticamente dati: mostrano un link di verifica all'operatore. I provider automatici continuano a essere usati prima dei fallback manuali.

## Compilazione manuale e Barcode Lookup

La rotta di lookup barcode restituisce `manual_required=true` quando nessun provider web produce un articolo registrabile e l'utente autenticato ha ruolo Writer o Admin. L'interfaccia usa questo segnale per mostrare la form di inserimento manuale nello stesso flusso operativo, precompilata con il codice cercato.

Il provider **Barcode Lookup** è esposto esplicitamente nella pagina `Admin → Pannello Admin → Provider e plugin`. La sezione permette di abilitarlo o disabilitarlo e di registrare la relativa API key. Se abilitato, il provider partecipa alla catena automatica di lookup UPC/EAN/GTIN insieme agli altri provider configurati.

## Altri provider EAN

La pagina `Admin → Pannello Admin → Provider e plugin` include ora ulteriori provider gratuiti o manuali per codici EAN/UPC/GTIN:

- **EAN-Search.org** (`provider.eansearch.enabled`, `provider.eansearch.url`);
- **Scanbot EAN/UPC Lookup** (`provider.scanbot.enabled`, `provider.scanbot.url`);
- **Verified by GS1** (`provider.gs1_verified.enabled`, `provider.gs1_verified.url`);
- **Go-UPC Web** (`provider.goupc.enabled`, `provider.goupc.url`).

Sono provider di supporto manuale: non fanno scraping, non salvano automaticamente dati e restituiscono un link apribile dall'operatore quando i provider automatici non producono un risultato registrabile. I template URL accettano le variabili `{barcode}`, `{ean}`, `{upc}` e `{gtin}`.

## Lettore esterno, fotocamera e galleria

1. Collega un lettore USB o associa il dispositivo Bluetooth in modalità tastiera HID. Per il Wi-Fi usa un ricevitore o il software del lettore che scrive i caratteri nel campo attivo. Allinea la lingua della tastiera su entrambi i dispositivi, soprattutto per i simboli degli URL.
2. Scegli **Lettore**. Seleziona l’operazione, porta il cursore su **Codice** e leggi l’etichetta. Configura il suffisso Invio. Se il dispositivo usa Tab attiva la casella corrispondente. In assenza di suffisso premi **Leggi codice**.
3. **Cerca in magazzino** apre la scheda locale. I QR di lotto e ubicazione aprono direttamente le rispettive schede. Puoi cercare un lotto per ID o tag univoco e un’ubicazione per nome univoco, percorso o identificativo. Per tornare alla lettura usa Indietro.
4. Con permessi di scrittura, **Cerca e inserisci articolo** controlla prima il magazzino e poi i provider abilitati. Salva il prodotto se la ricerca ha esito positivo. In caso contrario completa la scheda proposta.
5. Puoi anche scegliere **Scatta foto** o **Scegli dalla galleria**. Seleziona il simbolo corretto se ne compare più di uno. Per leggere anche il testo e combinare fino a quattro foto usa il collegamento in fondo al lettore. I codici QR generici non aprono automaticamente siti esterni.

## 08 · Fotografie e analisi locale

## Configurare il riconoscimento delle etichette

L’immagine Docker costruita da questa versione include Tesseract con italiano e inglese. In un ambiente Python locale installa anche `tesseract-ocr`, `tesseract-ocr-ita` e `tesseract-ocr-eng` con il gestore pacchetti del sistema. Verifica le lingue con `tesseract --list-langs`. La variabile `SO_OCR_LANG` vale `ita+eng` per impostazione predefinita. Il lettore locale di codici rimane disponibile se l’OCR fallisce.

Il browser ridimensiona le foto fino a 2200 pixel sul lato lungo. Per le richieste API il limite è di quattro foto JPEG, PNG o WebP, massimo 5 MiB e 20 megapixel per foto. Il limite complessivo predefinito della richiesta è 16 MiB, inclusa la codifica multipart. In un reverse proxy adegua il limite del corpo richiesta e il timeout.

Per il profilo Server del deployment imposta `SO_LABEL_VISION_URL` con l’URL completo di un servizio compatibile con Chat Completions multimodale, ad esempio `https://vision.example.org/v1/chat/completions`. In `SO_LABEL_VISION_MODEL` inserisci l’identificativo del modello visivo disponibile. Se necessario, fornisci `SO_LABEL_VISION_API_KEY` tramite una variabile protetta o un Secret. Riavvia l’applicazione. Il modello deve accettare più immagini JPEG in formato data URL e restituire testo JSON.

Per le CPU lente regola `SO_LABEL_VISION_TIMEOUT` in secondi. Il valore predefinito è 120, con limiti da 5 a 180. La connessione ha un limite separato di 3 secondi. Il tempo di lettura misura l’attesa dei dati dal servizio. Configura il proxy considerando anche il tempo di upload e di OCR, soprattutto con quattro immagini.

Per collaudare un servizio reale su Linux x86_64 usa `bash scripts/check_vision.sh` dalla radice del progetto in un ambiente di prova con Python 3.12, requirements.txt, curl, OpenSSL e Tesseract italiano e inglese. Lo script scarica circa 1,6 GB, controlla le impronte e avvia llama.cpp con Qwen3-VL su 127.0.0.1 alla porta 18088. Due etichette di prova passano attraverso l’API dell’applicazione. Al termine vengono rimossi i file temporanei e il processo si chiude. La configurazione dello store rimane invariata.

Usa un servizio autorizzato a trattare etichette e seriali. Il profilo del deployment resta disattivato finché mancano URL o modello e richiede la selezione esplicita dell’operatore per inviare le immagini. Se il servizio non risponde, restano disponibili i risultati locali. Verifica conservazione e registri del servizio prima di abilitarlo.

## Plugin AI e provider esterni

**Aggiornare il server.** Conserva i manifest, la SECRET_KEY, i dati e l’Ingress esistenti. Fai una copia verificata di database, file, Secret e volumi. Aggiorna l’immagine dello store a `desalvo/store-organizer:0.1.26` dal gestore abituale. Attendi il rollout e controlla login, articoli, quantità e foto. Per l’AI integrata serve il normale avvio Gunicorn dell’immagine Linux amd64 con una replica. Evita due processi supervisori sullo stesso volume. Il runtime llama.cpp è incluso. I pesi si installano dalla GUI.

## Installare e provare il plugin locale

1. Apri **Admin → Intelligenza artificiale**. Il riquadro Motore locale indica percorso e spazio libero. Con il setup standard il modello risiede in `/app/data/.vision/models`. Per un volume dedicato imposta `SO_VISION_MODELS_DIR` su una cartella scrivibile dall’utente 10001.
2. Scegli Qwen3-VL-2B Q4 per iniziare. Con il proiettore richiede circa 1,45 GiB. La variante Q8 usa circa 2,12 GiB. Il programma riserva altri 384 MiB. Per la prima installazione prevedi almeno 1,83 GiB liberi per Q4 o 2,50 GiB per Q8. Durante il cambio di variante le due versioni possono occupare insieme circa 3,16 GiB. Prevedi almeno 4 GiB per i modelli, oltre ai dati del sito se condividono il volume. Con il provider esterno non servono pesi.
3. Controlla CPU e RAM disponibili. Come punto di partenza usa tre thread, 600 secondi di inattività e limite memoria virtuale 0. Prevedi margine per i worker web e l’OCR. Il profilo Helm integrato richiede 3 GiB e limita il container a 6 GiB. Il limite facoltativo del motore riguarda lo spazio di indirizzamento virtuale. Il limite Kubernetes copre tutto il container. Con inattività 0 il modello resta caricato.
4. Premi **Installa e attiva**. Consenti il download HTTPS da Hugging Face e relativi redirect. Lo store verifica dimensioni e SHA-256 prima di attivare i file. Il processo privato ascolta su 127.0.0.1 nel container con token temporaneo. Solo OCR e codici restano disponibili durante l’avvio.
5. Con lo stato Motore disponibile su CPU premi **Prova il motore attivo**. Il test usa una finta etichetta con codice SO457. Verifica infine due foto dello stesso prodotto con *Leggi etichetta*. La lettura non modifica le giacenze.

## Aggiornamento, arresto e rimozione

**Ferma** libera il motore mantenendo i pesi. **Avvia** riutilizza i file verificati. **Verifica e aggiorna** controlla le impronte della versione installata del server e ripristina i file mancanti o danneggiati. Per una nuova versione del runtime o del catalogo aggiorna prima l’immagine. Durante il cambio di variante il file precedente viene rimosso dopo l’avvio della nuova. Se manca spazio, torna alla variante precedente oppure rimuovi i pesi e installa solo quella desiderata.

Apri **Rimuovi il plugin locale**, seleziona la conferma e premi **Rimuovi i pesi**. Rimangono il runtime nell’immagine, i profili, le foto e gli articoli. Lo ZIP include il profilo cifrato di visione e il catalogo dei pesi presenti. Conserva a parte la SECRET_KEY. Al ripristino il server riscarica e verifica i pesi. Evita di copiare lo stato temporaneo del processo.

## Scegliere un server esterno

Nel riquadro Provider scegli un profilo, inserisci l’ID di un modello visivo abilitato e premi **Attiva**. Ollama accetta l’URL base raggiungibile dal pod, ad esempio `http://ollama:11434`. StratoTensor e gli altri servizi compatibili richiedono l’URL completo che termina in `/v1/chat/completions` e supporto multimodale. Per OpenAI e Anthropic Claude usa la chiave API del fornitore e controlla costi e trattamento delle foto. La prova sintetica contatta il provider selezionato.

Le chiavi della GUI richiedono HTTPS e una SECRET_KEY stabile di almeno 32 caratteri. Le chiavi sono cifrate su disco. La rotazione del segreto richiede il reinserimento delle chiavi. Lascia vuota la chiave per riusarla sullo stesso endpoint. Se cambi indirizzo, inseriscila di nuovo. **Elimina profilo** rimuove le credenziali salvate.

La scelta dell’amministratore persiste nei riavvii. **Server del deployment** riprende le variabili SO_LABEL_VISION_* già configurate. **Solo OCR e codici** esclude i provider. Per l’avvio automatico su volume nuovo imposta SO_VISION_MODE=embedded. Il wizard propone il plugin con `--vision`, un server separato con `--vision-mode service` o il provider remoto con `--vision-mode external`.

## Inserire un articolo da una o più foto

Per aggiungere articoli serve il ruolo Writer o Admin. Nella pagina Magazzino premi **Leggi etichetta**. Puoi anche aprire **Nuovo articolo → Leggi l’etichetta**.

1. Premi **Scatta foto** su uno smartphone oppure **Scegli foto** per usare la galleria o un file. Puoi aggiungere fino a quattro foto dello stesso articolo. Per ciascuna foto confronta lo scatto e la proposta automatica. Premi **Usa anteprima** oppure **Usa originale**. Una foto frontale e un primo piano nitido della targhetta sono un buon punto di partenza.
2. Inquadra il testo diritto, riduci i riflessi e lascia un bordo libero attorno ai codici. Se la foto è di lato, premi la freccia curva sotto la miniatura per ruotarla di 90 gradi. Se il formato non si apre, usa JPEG o PNG.
3. Premi **Leggi foto**. Il server combina il testo OCR con i barcode e i codici QR. Se l’amministratore ha configurato un modello visivo, la casella facoltativa consente di inviare al servizio copie ridotte delle foto per riconoscere anche l’oggetto. Lasciala vuota per usare soltanto il riconoscimento locale.
4. Premi **Confronta foto** e poi **Ingrandisci** per controllare le cifre. Con **Adatta** rivedi la foto intera. Premi **Chiudi** per tornare alla scheda senza perdere le correzioni. Apri **Testo e codici letti** per risalire alla foto di origine. Verifica le proposte per nome, marca, modello, codice articolo, lotto e seriali. Per scegliere una lettura alternativa premi il suggerimento sotto il campo. Correggi a mano cifre ambigue e caratteri simili, per esempio O e 0.
5. Controlla la quantità iniziale proposta di una unità. Per registrare un lotto o un seriale serve una quantità positiva. Il codice del prodotto identifica la scheda, il seriale identifica l’esemplare. Per esempio, un prodotto con SKU ZX-457 e seriale S001 avrà codice interno ZX457 e seriale S001 nel lotto.
6. Se il codice letto è già presente, controlla il nome e la giacenza. Correggi quantità, data, lotto e seriali, uno per riga. Premi **Carica nuovo lotto** e controlla il totale prima di confermare. La scheda e la foto restano invariate. Se la giacenza è cambiata, ripeti la lettura. Se un seriale è già registrato, verifica i lotti con **Apri articolo**.
7. Per un nuovo articolo scegli eventualmente una foto da conservare e premi **Conferma e salva articolo**. Con **Annulla** scarti la proposta. Se correggi a mano un codice e scopri un duplicato al salvataggio, usa **Apri articolo**.

Se il codice rimane vuoto, scegli una proposta solo dopo averla confrontata con l’etichetta. Il lettore cerca la targhetta chiara, ingrandisce il testo piccolo e confronta i codici con il seriale indicato da S/N. Se due codici non hanno una dicitura che li distingua, controlla il riferimento P/N o SKU e lascia il seriale nel lotto. Un modello normativo può identificare più varianti commerciali. Se manca una parte del modello, verifica il suffisso con un secondo scatto.

Se compare **EAN recuperato da un’immagine poco nitida**, confronta tutte le cifre con l’etichetta. Il lettore cerca almeno tre sezioni concordanti e verifica la cifra di controllo. Se due codici di pari priorità sono in conflitto, il campo resta vuoto. Seleziona un’alternativa solo se riesci a verificarla oppure scatta un altro primo piano.

Per alcune targhette sfocate senza simboli leggibili compare **OCR con nitidezza aumentata**. Seleziona un suggerimento solo dopo avere confrontato le lettere e le cifre, soprattutto nei campi SKU e modello.

Con l’analisi facoltativa, apri **Modello visivo** per confrontare i suggerimenti con le foto. L’AI può scambiare indirizzi, riferimenti normativi e numeri di serie per dati del prodotto. Controlla il nome proposto. Per usare marca, modello, descrizione, codici, lotto o seriali indicati solo dall’AI, premi il suggerimento sotto il rispettivo campo. Prima di aggiungere un lotto controlla l’articolo trovato e la sua giacenza.

I QR in formato JSON possono contenere nome, produttore, modello, codice articolo, lotto e seriale. Per i simboli GS1 supportati, verifica il GTIN a 14 cifre (01), il lotto (10) e il seriale (21). Il lettore riconosce questi campi nei codici GS1 DataMatrix e GS1-128 e nei percorsi QR Digital Link. Conserva gli zeri iniziali. In caso di foto sfocate o parziali, scatta un altro primo piano.

Il codice interno conserva lettere e cifre. La descrizione riporta il codice originale quando contiene separatori rimossi e include il modello confermato. Nessuna foto viene conservata automaticamente sulla scheda. Puoi scegliere una sola immagine da salvare, convertita in JPEG. La lettura non visita gli indirizzi presenti nei QR.

## Ingrandire e appiattire una foto

Tocca la foto in Magazzino o nella scheda. Usa **+** e **−** per cambiare ingrandimento, fino a 5×. Scorri per leggere i dettagli e premi **Adatta** per rivedere la foto intera. Chiudi con la croce o con Esc.

Per raddrizzare la faccia di una scatola o una targhetta fotografata di sbieco, apri **Modifica foto attuale** nella scheda. Puoi anche partire da **Scatta** o **Galleria**. La modifica richiede il permesso di scrittura.

1. Attiva **Appiattisci**. Il programma cerca un rettangolo e propone quattro punti. Se non riconosce i bordi, parte da una cornice interna allo scatto.
2. Trascina ciascun punto sullo spigolo corrispondente. Con la tastiera seleziona il punto con Tab e usa le frecce. Evita di incrociare i lati. Controlla l’anteprima dopo ogni spostamento.
3. Per confermare premi **Usa anteprima** e poi **Salva dati articolo**. Fino al salvataggio puoi usare **Ripristina**. Conserva una copia dello scatto se ti serve in seguito.

La correzione riguarda una sola superficie piana. Su oggetti curvi scegli un’altra inquadratura. **Scontorna** si sospende finché è attiva la correzione. **Migliora** rimane disponibile.

## Preparare la foto del prodotto

Scatta con uno sfondo uniforme e lascia un po’ di spazio intorno all’articolo. Puoi usare la fotocamera o la galleria anche durante l’inserimento manuale e dalla sezione **Modifica articolo** di una scheda esistente.

1. Alla selezione, il browser invia una copia ridotta al server Store Organizer. L’anteprima temporanea usa la CPU del server. Non richiede plugin, pesi AI o servizi esterni.
2. Confronta le immagini. **Scontorna** isola il soggetto e lo centra su bianco. **Migliora** regola contrasto e nitidezza. Puoi disattivare ciascuna opzione separatamente. Tocca l’oggetto nell’originale per indicare il soggetto quando ce ne sono diversi.
3. Controlla riflessi, connettori, parti trasparenti e cavi. Se lo sfondo si confonde con il prodotto, il ritaglio può essere impreciso o l’app può mantenere l’intera inquadratura. Premi **Sostituisci** per un altro scatto, **Usa originale** per mantenere l’inquadratura senza effetti oppure **Annulla** per scartare la nuova proposta. La foto viene comunque ridimensionata e ricodificata in JPEG senza i metadati dello scatto.
4. **Usa anteprima** sceglie la proposta. Per una scheda esistente verifica la miniatura e premi **Salva dati articolo**. Fino a quel momento **Ripristina** annulla la sostituzione. Per una nuova scheda da etichetta, indica la foto nel campo **Foto da conservare sulla scheda** prima della conferma finale. Lascia **Nessuna foto** se vuoi solo leggere l’etichetta.

Il lettore usa sempre lo scatto completo per testo, barcode e QR. La scelta della foto di copertina è separata dall’eventuale invio al provider visivo, che richiede l’apposita autorizzazione. L’aggiunta di un lotto conserva la copertina esistente.

## 09 · Servizio visivo su Kubernetes

## Quando separare il modello

Per eseguire il modello fuori dal processo web usa un servizio separato. Mantieni disponibile la lettura locale durante il collaudo.

## Aggiungere il modello a un’installazione esistente

I comandi partono dalla radice del repository aggiornato. Controlla prima il contesto kubectl. L’esempio usa il namespace store-organizer. Se è diverso, cambia solo la variabile NS. Occorrono Bash, kubectl e OpenSSL. Il Deployment e il container dell’app devono chiamarsi store-organizer e il pod avere la label app=store-organizer. Conserva la configurazione esistente se avevi già impostato un servizio visivo personalizzato.

Riserva un nodo Linux amd64 con almeno una CPU e 3 GiB di RAM allocabili in più per il pod. I limiti sono 4 CPU e 6 GiB. Il PVC dedicato richiede 4 GiB ReadWriteOnce e una StorageClass predefinita. Se manca, specifica storageClassName nel PVC di k8s/vision/model.yaml. Il primo avvio scarica circa 1,6 GB da Hugging Face. Servono accesso HTTPS ai file e ai relativi redirect, DNS e accesso dei nodi ai registri Docker Hub e GHCR.

```bash
NS=store-organizer
kubectl config current-context
kubectl -n "$NS" get deployment store-organizer
kubectl get storageclass
bash scripts/vision-k8s.sh enable "$NS"
bash scripts/vision-k8s.sh status "$NS"
```

Lo script genera il Secret store-organizer-vision-auth se manca. Installa il servizio interno, un Deployment e un volume separati e una NetworkPolicy. L’inizializzazione controlla le impronte SHA-256 dei due file, anche al riavvio. Dopo la disponibilità del server, lo script imposta le quattro variabili SO_LABEL_VISION_* nel container web e ne attende il riavvio. Con una replica e volumi RWO programma una breve finestra di manutenzione. Non viene sostituita l’immagine dello store. Il comando non modifica PostgreSQL, i volumi applicativi o l’Ingress.

Il server usa llama.cpp su CPU e Qwen3-VL-2B-Instruct Q4_K_M con proiettore Q8_0. Il nome esposto è Qwen3VL-2B. L’endpoint è http://store-organizer-vision:8080/v1/chat/completions. Il traffico interno usa HTTP con chiave Bearer. Il criterio di rete limita l’ingresso ai pod dello store nello stesso namespace se il plugin di rete applica le NetworkPolicy. Se il cluster richiede cifratura in transito, configura mTLS o un endpoint HTTPS. In presenza di proxy escludi il nome del Service da NO_PROXY.

## Controllo e ritorno alla sola lettura locale

Attendi 1/1 su entrambi i Deployment. Accedi con ruolo Writer o Admin e apri Leggi etichetta. Seleziona due foto di prova, autorizza la copia ridotta, premi Leggi foto e verifica il riquadro Modello visivo. Annulla prima del salvataggio. La presenza della casella indica che URL e modello sono configurati. Soltanto la prova con una risposta valida conferma la comunicazione.

Se il pod rimane in Pending controlla risorse e PVC. Se l’inizializzazione si interrompe controlla l’uscita HTTPS e i log. Se il servizio non diventa pronto, correggi il problema e ripeti enable. Con immagini multiple o una CPU lenta configura il timeout di lettura dell’Ingress a 300 secondi e il limite delle richieste a 16 MiB. Adatta le annotazioni in k8s/ingress.example.yaml al tuo controller. Il timeout dell’AI è 180 secondi, cui si aggiungono OCR e trasferimento.

```bash
kubectl -n "$NS" describe pvc store-organizer-vision-models
kubectl -n "$NS" logs deployment/store-organizer-vision -c weights
```

Per rimuovere il collegamento e fermare il modello, esegui il comando seguente. I pesi e il Secret restano disponibili. Le impostazioni eventualmente ereditate da ConfigMap o Secret dello store tornano attive. Verifica che siano vuote per la sola lettura locale.

```bash
bash scripts/vision-k8s.sh disable "$NS"
```

## Installazione dichiarativa

Per un impianto nuovo con namespace standard, crea prima il namespace e il Secret applicativo indicati nella sezione Kubernetes. Esegui `bash scripts/vision-k8s.sh secret` e applica `kubectl apply -k k8s/overlays/vision` al posto di k8s. Il solo k8s conserva OCR e codici locali. Per GitOps aggiungi la risorsa k8s/vision e la patch k8s/overlays/vision/enable.yaml al tuo overlay, gestendo separatamente il Secret con chiave token. Per disattivare il modello rimuovi la patch e porta le repliche del servizio visivo a zero nella sorgente GitOps. Conserva il PVC.

## 10 · Backup, ripristino e audit

## Backup immediato e pianificato

In **Admin → Backup** scegli **Scarica ZIP adesso** per trasferire la copia al browser. Per una copia sul server seleziona **Volume** o **S3 compatibile**, quindi **Esegui ora**. La richiesta è in coda finché la prende il processo di manutenzione. Controlla **Aggiorna stato** ed esito in Audit. Un errore richiede di verificare allegati, spazio, accessi e configurazione e riprovare.

Per una copia periodica scegli la destinazione, ogni giorno o ogni settimana, l’eventuale giorno e l’ora UTC. Salva la pianificazione. La prima copia è al prossimo orario utile. Se il server era spento, al riavvio recupera l’ultima esecuzione dovuta. Per fermare le copie automatiche salva **Disattivata**. La stessa manutenzione controlla le scadenze dei documenti e la conservazione audit. Il container Gunicorn ufficiale la esegue circa ogni minuto. Con avvio WSGI autonomo esegui ogni minuto, come utente dell’app e con le stesse variabili e volumi, `python -m app.maintenance`.

- **Locale o NAS.** Senza configurazione la destinazione è la sottocartella `.backups` dei dati, normalmente `/app/data/.backups`. Su Kubernetes monta preferibilmente un PVC dedicato in `/app/backups` e imposta `SO_BACKUP_DIR=/app/backups`. Con Helm usa `backupExistingClaim` oppure `--backup-claim` nel wizard dopo la migrazione. Il PVC deve essere già pronto e scrivibile da UID/GID 10001. Funzionano anche volumi NFS e SMB montati dal sistema. Evita la cartella degli upload. La copia sullo stesso volume non protegge dal guasto del volume.
- **S3, MinIO o Ceph RGW.** Nel Secret caricato dal server imposta `SO_BACKUP_S3_BUCKET`, `AWS_DEFAULT_REGION` e, se necessario, `SO_BACKUP_S3_ENDPOINT` con URL HTTPS e `SO_BACKUP_S3_PREFIX` (predefinito store-organizer). Usa un’identità di servizio supportata dall’SDK oppure `AWS_ACCESS_KEY_ID` e `AWS_SECRET_ACCESS_KEY` nel Secret. Concedi accesso al solo prefisso, incluse scrittura, multipart e lettura dei metadati con HeadObject. Dopo il rinnovo delle variabili riavvia il pod. Verifica una prima copia, riscaricala e prova il ripristino in isolamento.
- **Capacità.** Prevedi spazio temporaneo per lo ZIP, per la copia SQLite quando applicabile e per ogni copia salvata. Gli ZIP non vengono eliminati dall’app. Imposta il ciclo di vita del bucket o del NAS. Verifica il consumo effettivo dopo la prima copia e calcola il fabbisogno moltiplicando la dimensione per le copie da conservare, con margine per la crescita. Gli allegati e le foto risiedono sul PVC uploads, i report installati e lo storico nel database.
- **Perimetro.** La copia comprende tutte le tabelle, i file locali, le immagini, i documenti anche storici, le estensioni installate e il profilo AI con le chiavi cifrate. Conserva separatamente SECRET_KEY, Secret e manifest. Sono inclusi mappe e dati dei plugin. Restano esclusi pesi scaricabili, file temporanei, altri backup e contenuti raggiunti solo via URL. Proteggi il file ZIP con la cifratura del supporto. Durante un ripristino isolato verifica le scadenze e la pianificazione prima di riattivare la manutenzione e l’accesso S3.

## Backup e ripristino

**Admin → Backup → Scarica ZIP adesso** produce uno ZIP riservato. Contiene configurazioni, hash delle password, credenziali applicative e file caricati. Proteggilo con cifratura e accessi limitati. Sospendi le modifiche a file e allegati durante la copia per mantenerli allineati allo snapshot del database. Conserva separatamente le variabili d’ambiente e i Secret del deployment.

Per verificare lo ZIP prima del ripristino usa una directory nuova, con spazio sufficiente per i file estratti. Dalla radice del progetto esegui il comando seguente su una copia fidata del backup.

```bash
python -m app.restore_files backup.zip recupero
```

La procedura verifica archivio, fotografie degli articoli, allegati dei lotti e impronte SHA-256 dei file presenti dalla build 2026122902. Estrae `data` e `uploads` nella cartella richiesta. Se la destinazione esiste, si ferma. Per SQLite estrae e controlla anche il database. Per PostgreSQL prosegui con il secondo comando indicato sotto. L’inventario interno rileva danni accidentali e non certifica l’origine del backup.

- **SQLite**. A servizio fermo, ripristina `database/store_organizer.sqlite3` su un nuovo percorso configurato con `SO_DB_PATH`. La copia online comprende anche le pagine WAL già confermate. Usa una cartella vuota per evitare file WAL di installazioni precedenti.
- **PostgreSQL 18**. Predisponi un nuovo database con schema vuoto. Prima di avviare il server web, configura `SO_DATABASE_URL` per questa destinazione ed esegui `python -m app.restore_postgres backup.zip` dalla radice della stessa versione del progetto. Il comando usa i CSV in `database/postgresql/`, verifica intestazioni e conteggi e riallinea le sequenze. Rifiuta uno schema che contiene tabelle. Usa solo archivi fidati. Per ruoli, estensioni e oggetti estranei all’applicazione mantieni anche i backup nativi PostgreSQL.
- **File**. Ripristina il contenuto delle cartelle `data/` e `uploads/` nei volumi corrispondenti. Verifica permessi e proprietario. Avvia il servizio, controlla `/ready` e prova accesso, ricerca, batch e allegati prima di riaprire le scritture.

Gli ZIP PostgreSQL precedenti alla build 2026122901 non contengono le dieci tabelle complete. Prima di aggiornare da una versione precedente effettua un dump nativo PostgreSQL.

## Audit e protezione dei dati

Apri **Admin → Audit**. Filtra per operatore esatto, tipo di evento, testo o intervallo UTC. Usa **CSV** per le sole righe filtrate. Limita la distribuzione degli estratti. Il registro conserva l’identificativo dell’operatore, l’azione, l’oggetto, l’ora e dettagli mirati. Le nuove registrazioni applicative omettono indirizzo IP, user agent, valori dei moduli di accesso, credenziali e nomi dei file. Gli eventi già presenti possono contenere dati precedentemente raccolti. Controlla separatamente i log del proxy e del sistema.

Per la pulizia automatica imposta i giorni da conservare, conferma e salva. Zero disattiva la pulizia e mantiene gli eventi esistenti. Per la cancellazione manuale scegli una data, verifica e conferma. Sono rimossi gli eventi precedenti alla mezzanotte UTC indicata, su tutto il registro anche con filtri attivi. L’operazione lascia un nuovo evento con il conteggio.

I controlli supportano minimizzazione e limitazione della conservazione. Il titolare deve valutare finalità, accessi, informative, tempi per ciascuna classe documentale e gestione dei diritti, comprese copie ed esportazioni. Non è una certificazione di conformità. Riferimento al regolamento UE 2016/679, articoli 5, 25 e 32, https://eur-lex.europa.eu/eli/reg/2016/679/oj/ita.

## Licenza EUPL

La licenza corretta del progetto è European Union Public Licence, versione 1.2, con SPDX identifier `EUPL-1.2`.

## 11 · Appendice · Rotoli e problemi di stampa

## Formati selezionabili

Le misure sono in millimetri, larghezza per lunghezza. La larghezza indica il lato trasversale del rotolo. Verifica il modello e la carta effettivamente installata. I valori sono quelli proposti dal programma per preparare i file.
- **NIIMBOT B3S** · 203 dpi · larghezza 25–75 mm. 50 × 30, 30 × 20, 40 × 20, 40 × 30, 40 × 40, 50 × 20, 50 × 40, 50 × 50, 60 × 30, 60 × 40, 70 × 40, 70 × 50.
- **NIIMBOT · altri modelli** · 203, 300 dpi · larghezza 12–108 mm. 40 × 30, 12 × 40, 14 × 30, 14 × 40, 15 × 50, 30 × 20, 40 × 20, 50 × 30, 50 × 50, 60 × 40.
- **Brother QL · serie DK** · 300 dpi · larghezza 12–102 mm. DK-11201 29 × 90, DK-11202 62 × 100, DK-11208 38 × 90, DK-11209 29 × 62, DK-11221 23 × 23, DK-11241 102 × 152, DK-22205 · continuo 62 × 40.
- **DYMO LabelWriter** · 300 dpi · larghezza 12–102 mm. 28 × 89, 36 × 89, 25 × 54, 32 × 57, 54 × 101, 102 × 210.
- **Zebra e compatibili ZPL** · 203, 300, 600 dpi · larghezza 12–112 mm. 50 × 30, 32 × 19, 40 × 20, 40 × 30, 50 × 25, 50 × 40, 58 × 40, 60 × 40, 70 × 50, 80 × 50, 100 × 50, 100 × 100, 100 × 150, 4 × 6 pollici (101,6 × 152,4).
- **Universale · rotoli e driver** · 203, 300, 600, 180 dpi · larghezza 12–160 mm. formati Zebra e rotoli continui 58 × 60 e 80 × 80.

## Come scegliere il simbolo

Per un articolo come CUS6204, QR e Data Matrix codificano SOA:CUS6204. Con Code 128 il codice articolo ASCII resta CUS6204. Per un lettore lineare usa Code 128. Verifica che il lettore 2D sia abilitato alla simbologia scelta.

## Formato personalizzato

Scegli **Personalizzato**. Inserisci una lunghezza da 12 a 220 mm e un margine da 0,5 a 10 mm. Devono restare almeno 9 mm utili sul lato più corto dopo i due margini. Con un rotolo stretto prova prima un codice breve.

## Controllare il rotolo

**Esempio.** Un rotolo da 50 mm con etichette da 30 mm e uno spazio di 2 mm tra etichette usa il formato 50 × 30 mm. Inserendo 32 mm nel file si includerebbe per errore anche lo spazio. Il PNG a 609 dpi misura 1200 × 720 pixel.

## Correzioni prima di stampare in serie

- **Il bordo è tagliato.** Misura il supporto escludendo l’intervallo tra due etichette. Verifica nel driver la superficie stampabile, seleziona il formato corretto e imposta il PDF al 100%.
- **Il simbolo è troppo fitto.** Mantieni il bordo bianco. Per codici lunghi scegli un supporto più ampio oppure Data Matrix se il lettore lo accetta.
- **La carta avanza nel verso sbagliato.** Controlla quale lato attraversa la testina. Se il testo risulta capovolto, prova la rotazione di 180°.
- **Il telefono non propone la condivisione.** Scarica il PNG e aprilo dall’app della stampante. Per più immagini estrai prima lo ZIP.
- **La richiesta supera il limite.** Suddividi le selezioni. Considera sia il numero di copie sia la risoluzione e la superficie di ogni etichetta.
- **Il lettore non trova la scheda.** Prova il codice in consultazione locale nello stesso archivio. Verifica che articolo, lotto o ubicazione esistano ancora.

## 12 · Verifica di codici e giacenze

### Prima e dopo l’aggiornamento

Esegui un backup completo e verificane il ripristino in un ambiente separato. Avvia la versione 0.1.26 e controlla la disponibilità del servizio. Verifica gli stessi articoli prima e dopo il riavvio, confrontando quantità, seriali e percorsi delle ubicazioni.

### Identificativi e conflitti

I due barcode facoltativi sono campi di testo. Prova a registrare 00042 come Barcode articolo e lo stesso Barcode PN su due articoli di prova. Il Lettore deve conservare gli zeri e, per il PN condiviso, offrire entrambe le schede senza registrare movimenti.

### Categorie e permessi

Un utente abilitato alla scrittura può creare una categoria durante l’inserimento. Verifica il percorso in Gestione categorie. Eliminando una categoria si rimuove anche il suo sottoalbero. Gli articoli rimangono nelle altre categorie o passano a Senza categoria.

### Controlla i lotti esistenti

Il percorso deriva dalla rubrica delle ubicazioni. Il numero di lotto non identifica uno scaffale. Per lotti privi di posizione verifica il posto fisico e usa Assegna ubicazione. Il programma non deduce il collegamento dalla quantità, dalla data o dal numero del lotto.

### Prova un carico e uno scarico

Su un articolo senza lotti apri Modifica giacenza. Crea un’ubicazione, registra due unità con seriali diversi e riapri la scheda. Scarica una sola unità per seriale. Verifica che il secondo seriale resti nel lotto e che la quantità totale diminuisca di uno.

### Modifiche simultanee e cancellazioni

Se un altro operatore ha già aggiornato il lotto, ricarica la scheda e controlla i seriali prima di ripetere il movimento. Un seriale già presente sullo stesso articolo viene rifiutato. Prima di eliminare un’ubicazione sposta o riassegna tutti i lotti collegati.

## 13 · Lingue e percorsi di categoria

### Controlla la migrazione

Prima di aggiornare salva database e volumi e prova il ripristino. La migrazione 0.1.11-001 rimuove il vincolo globale sul nome e rende unica la coppia categoria superiore e nome. Verifica gli identificativi e i collegamenti degli articoli in due rami distinti.

### Configura le lingue

In Admin apri Plugin e cerca Lingue dell’interfaccia. Italiano, inglese, francese e tedesco sono inclusi e attivi al primo avvio. In Lingua predefinita scegli una lingua attiva o Auto e premi Salva lingua. Auto segue le preferenze del browser, incluse le varianti regionali.

### Verifica la precedenza

La scelta personale nella barra laterale precede la regola del sito. Per provarla usa un altro browser senza preferenze salvate. Se Auto non trova corrispondenze usa l’italiano, se attivo, o la prima lingua disponibile. Il selettore scompare con una sola lingua attiva.

### Amministra i plugin

Con Disabilita sospendi la lingua. Disinstalla la rimuove dal registro attivo. Per ripristinarla premi Installa e poi Abilita. Almeno una lingua deve restare attiva. Se disattivi quella predefinita, la regola passa ad Auto. Le traduzioni dell’interfaccia sono locali.

### Verifica le assegnazioni

Da una scheda articolo scegli Modifica categorie e poi + Nuova categoria. Controlla che Categoria superiore mostri tutti i percorsi anche con il filtro attivo. Crea due categorie Relè sotto radici diverse e salva entrambe. Verifica che il sistema rifiuti un duplicato nello stesso ramo. La modifica richiede il ruolo Writer o Admin.

### Confronta i totali

Confronta la Panoramica con Inventario senza filtri. Un articolo in più categorie conta una volta. Provane lo scarico e verifica l’uscita nel giorno UTC corretto. Le aperture storiche sono escluse e gli importi in valute diverse restano separati.

## 14 · Cataloghi e scarichi

### Abilita solo i cataloghi necessari

In Admin, Plugin, abilita amazon_it per Amazon.it, eprice per ePRICE, aliexpress per AliExpress, rs_online per RS Online, farnell per Farnell, mouser per Mouser o ebay per eBay. I nuovi plugin sono disattivati inizialmente. Dopo la disinstallazione seleziona Installa e poi Abilita. Controlla il menu Operazione del Lettore con un profilo di scrittura.

### Verifica il traffico in uscita

La foto resta sul server. Il Lettore invia il PN solo al negozio scelto. Per i PN Amazon richiede amazon_it. Le API SP-API e Keepa restano disponibili per GTIN e ASIN. Keepa può consumare token. La ricerca ordinaria propone collegamenti ai negozi senza interrogarli in serie.

### Prova la corrispondenza

Prova un GTIN noto, uno assente e il PN 32013-003500-100-RS. Un GTIN verificato può creare la scheda direttamente. I PN richiedono sempre conferma. Un MPN discordante blocca l’importazione. Se il sito richiede JavaScript o limita le richieste, apri la ricerca nel browser e incolla il link della scheda. Se resta inaccessibile, inserisci l’articolo a mano.

### Controlla lo scarico

Con un account di scrittura prepara due lotti e seleziona i seriali in uscita. Annulla e verifica i saldi. Conferma la seconda prova e controlla la voce reader_dispatch nel registro. Se uno dei lotti è cambiato, l’intera operazione viene annullata. Un account di sola lettura non deve poter eseguire lo scarico.

### Controlla lo spostamento

Prova il Code 128 e il QR dell’ubicazione. Il lettore risolve il codice sul server locale. Un codice assente, ambiguo o uguale all’origine non seleziona la destinazione. Conferma un trasferimento parziale e verifica il totale invariato.

### Aggiorna e verifica gli URL

Prima dell’aggiornamento salva database e volumi e prova il ripristino. La migrazione 0.1.12-001 aggiunge purchase_url ai lotti. Solo chi può scrivere vede i collegamenti e può cercare tra gli otto suggerimenti più usati. Il server non apre questi URL. Usa percorsi senza credenziali o token. Verifica i collegamenti dopo un ripristino e dopo la divisione di un lotto.

## 15 · Operazioni multiple

### Autorizzazioni e selezione

Le operazioni multiple sono disponibili ai ruoli Writer e Admin. Reader conserva la consultazione. In Articoli usa “categoria:Ricambi/Relè” o “ubicazione:Deposito/A3” per distinguere i percorsi. Seleziona pagina riguarda solo le righe visibili. Elabora al massimo 200 voci per operazione, considerando anche i lotti dei prodotti selezionati.

### Assegnazioni multiple

Con Modifica categorie, Aggiungi conserva le altre associazioni, Sostituisci imposta uno o più percorsi comuni e Rimuovi toglie solo le voci indicate. L’ultima rimozione lascia Senza categoria. Controlla Prima e Dopo per ogni articolo prima di salvare. I percorsi creati con + Nuova categoria sono registrati subito.

### Trasferimenti e seriali

Apri Sposta giacenze da Articoli, Inventario, una scheda articolo o un’ubicazione. La selezione di un prodotto propone tutti i suoi lotti disponibili. Scegli la destinazione manualmente o leggine il codice. Deseleziona i lotti da escludere e riduci le quantità per i trasferimenti parziali. Indica i seriali da spostare per ogni lotto diviso.

### Verifica una divisione

In un ambiente di prova sposta una delle tre unità serializzate del primo lotto e tutte le tre unità del secondo. Nel riepilogo attendi quattro unità in movimento e due residue. Dopo la conferma verifica il percorso, la ripartizione dei seriali, gli importi, l’URL di acquisto e i collegamenti ai documenti d’origine.

### Concorrenza e audit

La conferma verifica il riepilogo dell’operatore e rilegge i dati nella transazione. Una modifica concorrente interrompe l’intera operazione. Riparti dai dati aggiornati. In Audit controlla article_categories_update per gli articoli modificati e batch_transfer per ogni lotto trasferito. I movimenti interni mantengono il totale del magazzino.

### Controllo dell’interfaccia

Su telefono e desktop abilita Ricerca vocale. Verifica che il microfono resti nel campo di ricerca. Seleziona una riga e controlla che Seleziona pagina mostri il trattino. Verifica che Scatta foto sia leggibile sul verde e che il pulsante accanto apra la galleria. La versione delle risorse web cambia con la build. Nei Plugin attiva e disattiva un modulo. La scheda resta in posizione e riporta il risultato sotto i comandi.

## 16 · Strumenti di magazzino

### Aggiorna e abilita i moduli

Prova il ripristino di un backup completo prima dell’aggiornamento. La migrazione 0.1.15-001 crea la tabella work_records. In Admin → Plugin → Strumenti di magazzino abilita solo i moduli necessari. Sono inclusi e inizialmente disattivati. Installazione e rimozione riguardano il catalogo locale. Le registrazioni persistono. Controlla le autorizzazioni con un utente in sola lettura.

### Installa la trascrizione locale

Abilita Ricerca vocale e premi Apri. Nel riquadro Whisper · CPU scegli Installa accanto a Base, circa 148 MB. Il primo download richiede accesso a Hugging Face. L’app controlla dimensione e impronta SHA-256 prima di attivare i pesi. Conserva la cartella .voice sul volume dati. Il server recupera i pesi originali dopo il ripristino. Verifica lo stato in Admin → Backup.

### Verifica l’audio

Apri la ricerca tramite HTTPS, autorizza il microfono e prova una domanda breve nella lingua della sessione. L’app elabora l’audio temporaneamente. SO_VOICE_URL ha precedenza sul modello locale e invia le registrazioni al servizio configurato. Verifica le sue regole di conservazione. Abilita separatamente Risposta parlata e prova Ascolta con una voce locale del dispositivo.

### Configura la ricerca

Aggiungi le abbreviazioni nel Dizionario locale. In Ricerca parametrica definisci campi e unità per categoria. Prova due relè da 12 e 24 V, poi una scheda con dati mancanti. La ricerca semantica può usare un servizio privato impostato con SO_EMBED_URL. In tal caso la domanda e i testi del catalogo vengono inviati al servizio.

### Verifica una conta

Controlla un cassetto con due lotti e un seriale. Salva e sospendi, poi riprendi con lo stesso operatore. Verifica la distinzione tra zero e campo vuoto. In un ambiente di prova modifica il lotto in parallelo e controlla che la rettifica superata venga respinta.

### Verifica gli aggiornamenti

L’avviso in alto appare agli amministratori sul server e nelle app collegate. Aprilo per confrontare versione attuale e proposta. In **Admin → Plugin → Catalogo GitHub** premi **Aggiorna catalogo** per forzare il controllo. Di norma il server riutilizza il catalogo per un’ora. In assenza di rete considera la data dell’ultima verifica.

Usa **Aggiorna alla** per un pacchetto compatibile. Il server controlla versione e integrità del pacchetto dichiarativo, conserva la versione precedente per il recupero e mantiene lo stato di attivazione. I moduli integrati e gli aggiornamenti incompatibili richiedono una versione del server adatta. Per questi segui la procedura di aggiornamento del server.

## 17 · Assegnazioni e acquisti

### Controlla il totale posseduto

Prova In uso con un lotto di dieci unità. Assegna un seriale a un impianto e verifica che la quantità a magazzino scenda a nove. Cercalo nella scheda e prova un secondo prelievo dello stesso seriale. Registra il rientro in un’altra ubicazione. Controlla anche un prestito con rientro parziale. Chiudi le assegnazioni prima di disattivare il relativo plugin.

### Verifica le prenotazioni

Importa una distinta CSV con colonne MPN e Qty. Prenota un kit, verifica che uno scarico concorrente rispetti la riserva e controlla i seriali al consumo. Rilascia tutte le prenotazioni residue prima di disattivare il modulo. I componenti alternativi inseriti dall’operatore richiedono una verifica tecnica.

### Controlla la ricezione

Documenti di acquisto propone le righe leggibili da testo, PDF o foto. Prova un documento con codice, quantità, prezzo unitario e lotto. Verifica il risultato prima di confermare. Riprova lo stesso riferimento per controllare la protezione dai duplicati. Registra la fine della garanzia per lotto, indipendentemente dal periodo di conservazione del documento.

### Collega i servizi

Configura i servizi facoltativi tramite variabili di ambiente e proteggi le credenziali con un Secret. SO_PRICE_URL riceve i codici e restituisce offerte per confronto manuale o aggiornamento giornaliero. SO_ALERT_URL riceve le variazioni degli avvisi attivi per riordini, prestiti e garanzie. Consulta il README per formati e autorizzazioni.

### Prova la segnalazione luminosa

Configura SO_HA_URL e SO_HA_TOKEN per Home Assistant. In Trova il cassetto associa un’entità light oppure un canale MQTT preceduto da mqtt: alla sua ubicazione. Verifica la luce e lo spegnimento dopo circa trenta secondi più il tempo del controllo periodico. In caso di connessione interrotta verifica lo spegnimento anche sul dispositivo.

### Cerca un articolo e registra un destinatario

Digita una parte del nome o del codice nel campo Articolo. Tocca il suggerimento o usa le frecce e Invio. Verifica codice e lotto prima di confermare. In **In uso**, **Prestiti e rientri** e **Kit e progetti** comincia a scrivere il nome o il riferimento del destinatario. Seleziona la scheda corretta. Se manca, inserisci il nome e apri **Nuova anagrafica** nello stesso modulo. Per distinguere due omonimi usa **Crea un omonimo** e indica un riferimento univoco.

Da **Anagrafica destinatari** puoi rivedere lo storico anche dopo il rientro, modificare i recapiti, caricare o rimuovere allegati PDF, JPG e PNG. Ogni scheda ammette 20 file da 5 MiB. Usa **Collega storico** per recuperare una vecchia denominazione dopo aver verificato che appartenga a una sola destinazione. L’amministratore può cancellare la scheda su richiesta. I movimenti restano registrati senza il collegamento al destinatario.

## 18 · Mappe 3D e ripristino

### Riordina gli strumenti

Apri **Strumenti di magazzino** e trascina la maniglia accanto all’icona. Con la tastiera porta il fuoco sulla maniglia e usa le frecce. Attendi **Ordine salvato**. Ogni utente ha il proprio ordine per ciascun magazzino, anche accedendo da un altro dispositivo. **Ordine originale** ripristina la disposizione iniziale.

### Abilita gli strumenti

In Admin → Plugin abilita Magazzino AR e 3D Mapper anche separatamente. La fotocamera richiede HTTPS, permesso del browser e una pagina AR aperta. Se un proxy blocca la fotocamera controlla Permissions-Policy. Abilita Worker 3D integrato per esportare GLB o convertire la Mappa del magazzino 2D. Il processo usa il container del server su richiesta, senza nuovi pod, porte o volumi.

### Organizza i piani

Inserisci edificio, nome del piano e quota in metri rispetto allo zero comune. Ogni piano ha una sola quota. Indica per ciascuna stanza origine X e Z, larghezza, profondità e altezza. La griglia 2D genera una bozza con celle di un metro. Controlla misure e posizioni prima di confermare. Solo gli amministratori possono sostituire la mappa. Se la revisione cambia, esporta la bozza JSON prima di ricaricare.

### Collega client e scanner

Le API /api/spatial/v1 usano sessione, ruoli e CSRF. Per una scansione nativa normalizza stanze, scaffali e punti in metri. Verifica la bozza con preview prima di inviarla con revisione e conferma. Consulta docs/spatial-api.md per il contratto. La versione web stima i punti dei QR su una superficie nota. La scansione LiDAR richiede un client compatibile.

### Ripristina dati e plugin

Verifica lo ZIP con python -m app.restore_files archivio.zip destinazione. Usa una cartella nuova. Conserva application come copia dei sorgenti e dei manuali. Segui il capitolo 10 per ripristinare database, data e uploads. Controlla exports/plugins.json, spatial.json e models.json. Verifica anche le memorie locali in data/knowledge e le estensioni disattivate. Conserva a parte Secret, chiave originale, manifest e servizi esterni.

### Verifica i modelli

Dopo il ripristino riavvia l’immagine ufficiale con il volume data recuperato. Il supervisore riscarica i pesi originali e verifica dimensione e SHA-256. Se mancano rete, spazio o modello, apri Admin → Backup. Riprova oppure scegli esplicitamente un sostituto nelle impostazioni di visione o ricerca vocale. Non è necessario scaricare pesi per usare i QR.

### Imposta il limite della cronologia

In **Admin → 3D Mapper** indica quante revisioni precedenti conservare per ciascun magazzino. Il valore iniziale è 10 oltre alla mappa attiva. Sono ammessi valori da 0 a 100. Con 0 disattivi lo storico. Abbassare il limite elimina subito le versioni eccedenti in tutti i magazzini dopo la conferma. Prima della riduzione esegui un backup completo.

Il backup completo include la mappa, lo storico, le assegnazioni, le anagrafiche, i documenti, i campioni fotografici e i rilievi originali di ciascun magazzino, anche con plugin disabilitati. Ripristina la copia in un ambiente separato e verifica una revisione, una foto e una scheda con allegato. I file GLB e JSON della vista corrente servono per lo scambio. Il limite per richiesta della mappa è 512 KiB. Ogni magazzino conserva fino a 100 rilievi originali, rimovibili singolarmente. La cancellazione dalla mappa non elimina le copie nei rilievi, nello storico o nei backup.

### Modifica una stanza

Seleziona la vista **Pianta**. Scegli un elemento, poi trascina **＋ Trascina** sulla mappa. Un tocco lo aggiunge al centro. Trascina l’elemento per spostarlo e il quadratino ambra per cambiare larghezza e profondità. Per impostare altezza, angolo, colore o misure esatte apri **Mobili, porte e finestre**. X e Z individuano il centro e Y la quota della base. Per gli scaffali usa **Scaffali** e specifica i ripiani. Tocca **Elimina** per rimuovere l’elemento. **Annulla modifica** riguarda la bozza corrente.

Scegli un’ubicazione e trascina il mirino. In alternativa tocca il punto sulla pianta, scegli l’ubicazione, imposta Y e applica. Trascina un punto esistente per spostarlo. Toccalo e premi **Scollega** per lasciare libera la posizione. Articoli e giacenze restano invariati. Premi **Salva mappa** per condividere la revisione.

### Trasforma un mobile in scaffale

In **Pianta** tocca il mobile oppure selezionalo in **Mobili, porte e finestre**. Scegli **Tipo → Scaffale**, indica da 1 a 16 ripiani e verifica dimensioni, quota e rotazione. Con **Applica alla bozza** l’elemento passa a **Scaffali**. Per convertirlo di nuovo scegli lo scaffale, premi **Cambia tipo** e seleziona per esempio **Banco da lavoro**. Una conversione manuale protegge la geometria dalle scansioni successive.

Se vuoi soltanto cambiare il nome di un oggetto rilevato usa **Rinomina elemento**. Quando il rilievo successivo riconosce lo stesso oggetto aggiorna le misure e conserva il nome. Controlla la bozza prima di salvare.

Per aggiungere un elemento scegli la voce sopra la pianta, poi trascina **＋ Trascina**. Trovi anche scrivanie, divani, monitor, pallet, carrelli, banconi, casse e vetrine.

### Continua dal computer

Sul telefono premi **Salva mappa** dopo avere applicato le modifiche alla bozza. Sul computer apri lo stesso server e lo stesso magazzino. In **Strumenti di magazzino → 3D Mapper** seleziona edificio, piano e stanza. Puoi consultare le misure e, con i permessi di amministratore, modificare la mappa. Per visualizzare una stanza salvata non serve un sensore sul computer. Un rilievo solo archiviato deve prima essere unito alla stanza.

### Aggiorna il rilievo

Conferma la misurazione per salvare il rilievo originale in **Rilievi salvati**. Scegli **Nuova stanza** oppure seleziona la stanza esistente. Correggi l’orientamento con la rotazione e allinea l’origine con X e Z. Usa **Unisci alla stanza in bozza**. Il confronto usa identificativi e vicinanza geometrica. Mantiene gli elementi non rilevati di nuovo e le correzioni manuali. Controlla in pianta eventuali doppioni e rimuovi ciò che non è più presente. Se il salvataggio del rilievo fallisce, riprova prima di chiudere la pagina.

### Esplora la stanza

Con le quattro frecce a schermo sposti la vista. Attiva **Trasla** per trascinare anche sopra un mobile senza spostarlo. Puoi anche trascinare con due dita o tenendo premuto Maiusc. **Centra** torna alla vista iniziale. Nella vista realistica **+** e **−** regolano il campo visivo. Per camminare usa **Avanti** e **Indietro**.

In **Nomi** lascia la scelta automatica, mostra tutti i nomi, nascondili o limita la vista alle ubicazioni posizionate. Con **Selezione personalizzata** cerca e spunta i singoli elementi. Il filtro vale per la vista aperta. Le quantità della mappa di calore si comandano separatamente.

In **Realistica · Ray tracing** trascina per guardarti attorno. Usa le frecce o W, A, S, D e i comandi sullo schermo per muoverti. **Schermo intero** amplia la vista, **Esci** riporta agli strumenti. Il dettaglio aumenta a camera ferma. Le dimensioni rilevate, i colori e le foto applicate alle superfici determinano l’aspetto. La luce e le parti non fotografate sono simulate. Per le giacenze usa i punti nelle viste schematiche.

### Torna a una versione precedente

Apri **Cronologia delle mappe**. **Anteprima** carica la revisione nella bozza. **Ripristina** sostituisce la bozza e salva una nuova revisione condivisa. La versione sostituita entra nello storico se la conservazione è attiva. Le ubicazioni eliminate nel frattempo non vengono ricreate. **Azzera cronologia** elimina le revisioni precedenti del magazzino attivo. Conserva mappa corrente e rilievi originali.

## 19 · Accesso mobile e rilievi

### Prepara il server

Usa un’origine HTTPS con certificato attendibile e SO_SESSION_COOKIE_SECURE=1, anche con TLS terminato su HAProxy. Mantieni attivo il CSRF. Con SO_DEVICE_LOGIN=0 disabiliti gli accessi persistenti. Il client richiede la rete. Non serve un secondo database o un nuovo pod.

### Installa una build di prova

Da GitHub Actions scarica gli artefatti della revisione verificata. Per Android usa l’APK di debug. La chiave temporanea può cambiare. Per iPhone e iPad estrai il progetto Xcode e scegli team e identificatore per la firma. La build per dispositivo è priva di firma di distribuzione. Il pacchetto del simulatore ha un uso separato.

### Controlla le autorizzazioni

Con il modulo locale o LDAP, Ricorda questo dispositivo emette un cookie Secure e HttpOnly. La durata è assoluta. In Profilo si revoca il singolo accesso. Logout, modifica della password locale e disabilitazione dell’utente invalidano i relativi token. Le copie escludono le autorizzazioni persistenti. Verifica il nuovo login dopo un ripristino.

### Valida le misure

RoomPlan stima l’ingombro rettangolare dalle pareti. ARCore usa piani o punti di profondità. Confronta le misure reali prima di confermare. Per stanze irregolari separa le zone. Il modello XR è una miniatura. I volumi sono geometrici e le quantità includono solo i punti mappati nella vista.

### Verifica il worker

Attiva 3D Mapper e Worker 3D integrato. La stima stereoscopica invia due fotogrammi grigi ridotti. Servono fotografie parallele di una parete con dettagli e campo visivo noto. Il processo dura al massimo 9 secondi con limite di memoria virtuale di 1 GiB. Le immagini non sono archiviate. Se la stima fallisce, riprova o inserisci le misure a mano.

## Appendice · API e applicazioni mobili

### Attiva un catalogo alla volta

In Admin, Plugin, abilita il negozio. In Provider lookup attiva Ricerca PN tramite API e salva le credenziali autorizzate. La funzione è disattivata inizialmente. Proteggi database e backup completi, che comprendono la configurazione dei provider.

### Imposta le credenziali

Per eBay Browse usa App ID e Cert ID di produzione. Per AliExpress Affiliate usa App Key e App Secret. Mouser Search ed element14 per Farnell usano la rispettiva API key. Per Amazon.it abilita amazon_it e amazon_sp e configura le credenziali LWA in Amazon.it SP-API.

### Verifica il risultato

Cerca un PN noto nel Lettore. Solo il fornitore selezionato riceve il codice. La conferma è legata a utente, negozio, PN e scheda e scade dopo dieci minuti. Se la richiesta fallisce o non restituisce proposte, il Lettore prova la ricerca pubblica. RS Online ed ePRICE usano il percorso pubblico.

### Prepara una build firmata

Segui mobile/README.md nel repository. Android richiede un keystore esistente. Su Mac installa il certificato Apple Distribution con chiave privata e il profilo corretto. Gli script verificano i file firmati e generano i relativi SHA-256. Nessun caricamento sugli store.

### Controlla i rilievi

Con il worker attivo inserisci una larghezza nota per calibrare la scala stereo. Verifica il campo visivo, lo spostamento e la distanza sul posto. Punti instabili, pareti poco riconoscibili e altezze incoerenti possono richiedere un nuovo rilievo o misure manuali.

## Appendice · Magazzini e assegnazioni

### Aggiorna con una copia verificata

Prima di aggiornare arresta le scritture e verifica il ripristino di database e upload. Evita l’esecuzione contemporanea di versioni diverse. Al primo avvio i dati e gli utenti esistenti confluiscono in Default. Confronta gli elenchi, le quantità e gli allegati con il backup.

### Organizza gli spazi

Apri Admin, Pannello Admin, Magazzini. Per cambiare Default modifica il nome e premi Rinomina. Per aggiungere una sede inserisci un nome univoco e premi Crea. Aprila dal menu e configura le ubicazioni. Mantieni almeno un magazzino attivo.

### Assegna l’accesso

Gli admin hanno accesso completo. Per ogni writer o reader seleziona i magazzini in Assegnazioni e premi Salva sulla riga. I nuovi account locali, LDAP e SSO iniziano senza accesso. I reader consultano, i writer operano sui dati secondo il proprio ruolo. Per revocare tutto, deseleziona ogni casella e salva.

### Controlla le condivisioni

Un codice principale uguale, senza separatori e senza distinzione di maiuscole, propone la scheda comune. I writer possono conoscere nome e produttore e riusare i dati descrittivi anche senza accesso al magazzino di origine. Non inserire dati riservati in nome, produttore, descrizione o foto principale.

### Archivia e ripristina

Archivia conserva il contenuto e rimuove le assegnazioni. Dopo Ripristina assegna di nuovo i permessi. I backup completi comprendono anche i magazzini archiviati, i collegamenti al catalogo e i documenti. Per tornare alla versione precedente ripristina il backup eseguito prima della migrazione.

## Appendice · TestFlight interno

### Separa la beta dal server

La versione 0.1.26 identifica i sorgenti. Verifica il digest 0.1.26 su Docker Hub prima di aggiornare il server. Controlla la build iOS nel gruppo interno di TestFlight. La demo usa esclusivamente dati di esempio in memoria.

### Prepara Apple

Registra eu.desalvo.storeorganizer e crea una scheda iOS per iPhone e iPad. In TestFlight crea un gruppo interno con distribuzione automatica. Aggiungi solo le persone abilitate. Controlla eventuali richieste sulla conformità delle esportazioni.

### Proteggi l’ambiente GitHub

In Settings apri Environments e scegli apple-testflight. Imposta desalvo come unico revisore e main come unico ramo consentito. Disabilita il bypass amministrativo. Salva e verifica le regole prima di aggiungere la chiave.

### Configura l’accesso

Imposta APPLE_TEAM_ID, ASC_KEY_ID e ASC_ISSUER_ID come variabili dell’ambiente. Salva il file .p8 codificato in Base64 nel secret ASC_PRIVATE_KEY_BASE64. Una chiave Admin del team ha accesso a tutte le app. Revocala subito in caso di esposizione.

### Controlla la build

In Actions avvia Store Organizer CI su main con TestFlight selezionato. Dopo gli undici controlli verifica commit e build prima di approvare. Controlla elaborazione e gruppo in App Store Connect. La pubblicazione pubblica richiede una nuova build separata.

## Appendice · Demo e documentazione mobile

### Verifica l’isolamento

In modalità aereo apri Server Setup, scegli la lingua e avvia Prova la demo. Passa da Default a Laboratorio, modifica L-201, tocca Salva giacenza e chiudi con Fine. Riapri e verifica che le unità in Laboratorio siano di nuovo 23. La prova non cambia i dati reali.

### Controlla versione e assistenza

Apri Manuali e informazioni dalla richiesta del server. Verifica creatore, progetto e build installata. Il numero della beta TestFlight può differire dalla build del server e da quella del simulatore. Per una segnalazione annota separatamente le versioni coinvolte.

### Prepara GitHub Pages

In Settings → Pages del repository scegli GitHub Actions come origine. I quattro manuali sono generati dai sorgenti Markdown pubblici. La CI verifica la navigazione a due larghezze e pubblica su main dopo il superamento degli undici controlli.

### Controlla le pagine

Apri https://desalvo.github.io/store-organizer/manuali/ senza autenticarti. Controlla indice, ricerca e PDF di ciascuna guida. In caso di indisponibilità scegli Leggi i manuali su GitHub nell’app. Conserva una copia dei PDF per la consultazione senza rete.

### Verifica i dati per TestFlight

Copia Issuer ID da Chiavi del team in App Store Connect. È un identificatore di 36 caratteri con quattro trattini. Salvalo in ASC_ISSUER_ID nell’ambiente apple-testflight. Tieni separati nome del titolare, Team ID, Key ID e chiave privata. Verifica ogni richiesta di firma prima di approvarla.
