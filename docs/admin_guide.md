# Store Organizer - Documentazione amministrativa

## Scopo amministrativo

La sezione Admin consente di gestire configurazione, utenti, credenziali dei provider e backup completo dell'applicazione.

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

## Configurazione autenticazione

La voce `Admin -> Autenticazione` contiene parametri per:

- autenticazione locale;
- LDAP;
- SSO/OIDC.

Per LDAP configurare server URI, bind DN, bind password, base DN utenti e filtro utente. Per SSO configurare client ID, client secret, authorize URL, token URL, userinfo endpoint e scope.

## Gestione utenti

La voce `Admin -> Utenti` consente di creare utenti locali e preconfigurare identità LDAP/SSO. Gli utenti LDAP/SSO possono essere creati senza password locale.

## Configurazione provider e plugin

La voce `Admin -> Provider lookup` consente di configurare in modo organizzato i provider pubblici/free, i provider opzionali con chiave e i plugin di import. La pagina è divisa in sezioni indipendenti per utilizzo: provider liberi, provider con credenziali, Google Web Search senza CSE, Barcode Lookup API e plugin di import. Le credenziali sono salvate nel database locale dell'applicazione.

Ogni plugin espone un campo `Stato` o una voce di abilitazione dedicata. Per disattivare un plugin, impostarlo a `Disabilitato` e salvare. Le modifiche hanno effetto sulle ricerche successive senza dover ricostruire l'immagine Docker.

Quando il plugin `Import InvenTree` è abilitato, gli utenti Writer e Admin vedono nel menu principale la voce dedicata `Import InvenTree`. Se il plugin viene disabilitato, la voce di menu scompare e l'endpoint di import restituisce errore controllato.

## Backup completo

La voce `Admin -> Backup completo` genera un archivio ZIP contenente:

- database SQLite;
- directory dati applicativa;
- manifest del backup;
- esportazioni JSON di articoli, utenti e configurazione.

Il backup è accessibile solo agli utenti Admin ed è pensato per ripristino o restart successivo dell'applicazione.

## Docker Compose

Configurare `SECRET_KEY`, `ADMIN_USERNAME` e `ADMIN_INITIAL_PASSWORD` in `docker-compose.yml` prima dell'avvio.

```bash
docker compose up --build
```

## Kubernetes

Usare i manifest nella directory `k8s/`. Copiare `secret.example.yaml` in `secret.yaml`, modificare le credenziali e applicare i manifest.




### Plugin DuckDuckGo Instant Answer

Il plugin `DuckDuckGo Instant Answer` usa la Instant Answer API pubblica di DuckDuckGo. Non richiede API key e non effettua scraping.

Configurazione da `Admin -> Provider lookup -> DuckDuckGo Instant Answer`:

- `Stato`: abilita o disabilita il plugin;
- `Template query`: definisce la query con variabili `{raw}`, `{value}`, `{type}`.

La API non restituisce l'intera pagina dei risultati DuckDuckGo: fornisce risposte immediate e dati strutturati quando disponibili. Se il risultato contiene titolo/descrizione/URL, Store Organizer crea e salva un articolo. Se non ci sono dati sufficienti, il plugin restituisce un link di ricerca manuale.

### Plugin Google Web Search senza Custom Search Engine

Il plugin `Google Web Search` sostituisce i precedenti plugin basati su Google Custom Search. Non usa Custom Search Engine, non richiede `Search Engine ID / cx`, non richiede API key Google e non chiama `Custom Search JSON API`.

Per evitare scraping e dipendenze da servizi a pagamento, il plugin genera solo un link di ricerca Google a partire dalla stringa letta da barcode/QR code. Il link è mostrato nei dettagli del lookup quando gli altri provider non trovano l'articolo. L'operatore può aprirlo manualmente in browser e verificare i risultati.

Configurazione da `Admin -> Provider lookup -> Google Web Search`:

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

## Plugin

Le facility di ricerca in rete e import sono organizzate come plugin. La voce `Admin -> Plugin` mostra i plugin disponibili, il tipo e lo stato di abilitazione.

Plugin lookup inclusi:

- Wikidata GTIN;
- Open EAN/GTIN Database;
- Open Food Facts;
- UPCitemdb;
- Barcode Lookup API;
- DuckDuckGo Instant Answer;
- Google Web Search senza CSE.

Plugin import inclusi:

- InvenTree;
- CSV.

L'import InvenTree non è più integrato nella pagina principale degli articoli: quando il plugin è attivo compare una voce di menu dedicata `Import InvenTree`, così la pagina magazzino resta focalizzata su ricerca e quantità.

## Documentazione PDF e online

La documentazione è prodotta in formato PDF nella directory `docs/` ed è consultabile dall'applicazione tramite la voce `Documentazione`. La ricerca online effettua un filtro testuale sui contenuti Markdown delle guide e permette di aprire i PDF corrispondenti.

## Licenza EUPL

La licenza corretta del progetto è European Union Public Licence, versione 1.2, con SPDX identifier `EUPL-1.2`.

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
SO_POSTGRES_URL=postgresql+psycopg://store_organizer:password@postgres:5432/store_organizer
```

In Docker Compose PostgreSQL è incluso come servizio `postgres` ed è attivabile con il profilo `postgres`:

```bash
SO_DATABASE_BACKEND=postgresql docker compose --profile postgres up --build
```

In Kubernetes è disponibile `k8s/postgres.yaml`. Per usare PostgreSQL, applicare anche tale manifest e usare la configurazione di esempio `configmap-postgresql.example.yaml` adattata all'ambiente.

### Note SQLite in container

Quando si usa SQLite in Docker o Kubernetes, il database deve trovarsi in una directory scrivibile dal processo applicativo. L'immagine Docker prepara automaticamente `/app/data`, corregge la ownership del volume montato e poi avvia `gunicorn` con l'utente non privilegiato dell'applicazione. I percorsi relativi, come `data/store_organizer.sqlite3`, vengono risolti rispetto alla root del progetto per evitare errori dovuti alla directory corrente di avvio.


### PostgreSQL 18

L'infrastruttura Docker Compose e Kubernetes usa PostgreSQL 18 (`postgres:18-alpine`). Per PostgreSQL 18 il volume dati viene montato su `/var/lib/postgresql` e `PGDATA` è impostato a `/var/lib/postgresql/18/docker`, in linea con la struttura dei container PostgreSQL 18.

Se si proviene da un volume PostgreSQL 16/17 già inizializzato, non riutilizzarlo direttamente con PostgreSQL 18: effettuare prima un dump logico (`pg_dump`/`pg_dumpall`) e poi ripristinare i dati su un nuovo volume PostgreSQL 18. Il backup applicativo di Store Organizer resta comunque consigliato prima dell'upgrade.

## Percorso di upgrade tra versioni

L'applicazione mantiene una tabella `app_schema_migrations` che registra le migrazioni applicate. A ogni avvio viene eseguita una procedura idempotente che crea le tabelle mancanti, aggiunge le colonne richieste e registra le migrazioni di schema. La pagina `Admin -> Database` mostra backend attivo e migrazioni applicate.

Prima di ogni upgrade è consigliato:

1. effettuare un backup completo da `Admin -> Backup completo`;
2. aggiornare immagine/container o manifest Kubernetes;
3. avviare la nuova versione;
4. verificare `Admin -> Database` e la lista delle migrazioni applicate.

## Gestione categorie magazzino

La pagina principale contiene la sezione `Categorie magazzino`, disponibile agli utenti Writer e Admin. Da qui è possibile:

- creare nuove categorie;
- modificare nome, descrizione e colore descrittivo;
- eliminare categorie non più usate;
- trascinare una categoria su un articolo per associarla.

Una categoria può essere eliminata solo quando non ci sono articoli associati. Se esistono ancora associazioni, l'applicazione blocca l'operazione e richiede di rimuovere prima la categoria dagli articoli.

Ogni articolo può avere più categorie. Gli articoli multi-categoria vengono mostrati in tutti i gruppi corrispondenti, così è possibile classificare uno stesso prodotto sia per famiglia funzionale sia per reparto o ubicazione logica.

## Cancellazione articoli

Gli utenti Writer e Admin possono eliminare articoli dal magazzino. L'eliminazione cancella anche le relazioni articolo-categoria e viene registrata nell'audit log amministrativo. Gli utenti Reader mantengono accesso in sola lettura.

## Ricerca Google per solo nome articolo

Il plugin `Google Web Search` può essere usato anche senza barcode: dalla pagina principale l'utente può inserire il solo nome dell'articolo e generare un link di ricerca Google manuale. La query usa il template configurato in `Admin -> Provider lookup -> Google Web Search`; le variabili `{raw}` e `{value}` corrispondono al nome inserito e `{type}` vale `article_name`.

La funzione continua a non usare Custom Search Engine, API key o scraping. Serve solo come supporto operativo alla verifica manuale.

## Visualizzazione per categorie e filtro quantità

La lista articoli è organizzata in sezioni categoria collassabili, chiuse per default. Questo riduce il rumore visivo in magazzini con molte categorie o articoli multi-categoria.

Il filtro `Quantità maggiore di` consente agli utenti di visualizzare solo gli articoli con giacenza superiore a una soglia numerica. Il filtro è applicato anche al raggruppamento per categoria e alle API di lista articoli tramite parametro `min_qty`.

## Dettagli articolo e produttore

Store Organizer include pagine dedicate per il dettaglio articolo e il dettaglio produttore. Dalla lista articoli:

- il codice e il nome aprono il dettaglio dell'articolo;
- la produttore apre il dettaglio del produttore;
- le immagini prodotto o produttore si aprono in overlay per una visualizzazione più ampia.

Le pagine di dettaglio rispettano i ruoli applicativi: Reader accede in lettura, Writer/Admin possono modificare quantità e classificazioni dalla lista principale.

## Data quantità

La tabella articoli include un campo data associato alla quantità. L'API di aggiornamento quantità accetta anche `quantity_date` in formato `YYYY-MM-DD`. Il dato è memorizzato nella tabella `articles` e incluso nelle pagine di dettaglio e nei backup JSON degli articoli.

## Assegnazione categorie con ricerca assistita

La gestione categorie degli articoli supporta due modalità complementari:

- drag and drop dalla lista categorie verso l'articolo;
- ricerca assistita nella casella `Aggiungi categoria...`, con suggerimenti dinamici basati sulle categorie configurate.

L'applicazione impedisce di lasciare un articolo senza categorie. Se un articolo non ha una categoria esplicita durante l'import o il lookup, viene associato alla categoria predefinita `Senza categoria`. La rimozione dell'ultima categoria associata viene bloccata sia lato interfaccia sia lato API.

## Persistenza Docker Compose

La configurazione Docker Compose usa volumi persistenti dedicati:

- `store-organizer-data` montato in `/app/data`, per database SQLite, cataloghi e dati applicativi;
- `store-organizer-uploads` montato in `/app/uploads`, per dati caricati dall'applicazione;
- `postgres-data` montato in `/var/lib/postgresql`, quando si usa il profilo PostgreSQL.

All'avvio l'entrypoint inizializza il volume dati copiando i file seed mancanti, come `articles.json`, e corregge la ownership dei volumi prima di eseguire gunicorn con utente non privilegiato.

## Paginazione articoli e categorie

La pagina inventario consente di scegliere separatamente il numero di categorie per pagina e il numero di articoli mostrati in ciascuna categoria. I valori rapidi sono 10, 50 e 100, con opzione `Personalizzato` per un valore numerico specifico. La scelta è passata come parametri query e resta compatibile con ricerca testuale e filtro quantità.

I pulsanti di ricerca e paginazione salvano la posizione di scorrimento nel browser e la ripristinano dopo il reload della pagina.

## Database predefinito PostgreSQL in Docker Compose e Kubernetes

Docker Compose e Kubernetes usano PostgreSQL come database predefinito. In Docker Compose il servizio `postgres` viene avviato insieme all'applicazione e usa il volume persistente `postgres-data`. L'applicazione mantiene inoltre i volumi `store-organizer-data` e `store-organizer-uploads` per dati applicativi e file caricati.

Per usare SQLite solo in test locali è possibile impostare `SO_DATABASE_BACKEND=sqlite`. In Kubernetes PostgreSQL è incluso nel `kustomization.yaml` tramite `postgres.yaml`; per test SQLite occorre rimuovere tale manifest e modificare il `ConfigMap`.

## Flusso Google senza Custom Search Engine e inserimento manuale

Il plugin Google Web Search non usa Custom Search Engine e non richiede API key. Serve a creare collegamenti di verifica manuale verso Google e, se abilitato, a rilevare possibili codici EAN/GTIN dai risultati disponibili e dalle pagine candidate.

Quando l'utente cerca il nome di un articolo, Store Organizer analizza la stringa immessa. Se trova un codice EAN/GTIN/UPC/ISBN, tenta automaticamente il lookup tramite i provider automatici abilitati e salva nel database locale il primo articolo valido. Se il tentativo non ha successo, oppure se non è presente alcun codice, l'interfaccia propone una form di inserimento manuale.

La form manuale registra l'articolo nel database locale e include anche una sezione produttore. Prima di completare manualmente i dati del produttore, l'utente può generare un link Google dedicato al produttore e al logo. Questa funzione è assistita e non automatizza l'estrazione dai risultati Google.

## Gestione sottocategorie, batch e documenti

La tabella `categories` include il campo `parent_id`, che permette di creare sottocategorie. La cancellazione di una categoria è bloccata se esistono articoli associati o sottocategorie figlie.

Le quantità sono modellate anche con la tabella `article_batches`: ogni batch contiene articolo, data, quantità, seriali/identificativi e note. Il totale dell’articolo viene sincronizzato come somma dei batch. Gli aggiornamenti legacy della quantità aggiornano il batch più recente o ne creano uno nuovo se non esistono batch.

La tabella `batch_documents` registra i documenti caricati per batch. I file sono salvati sotto `uploads/batches/<batch_id>/` e quindi devono essere inclusi nei backup e mantenuti su volume persistente. Sono accettati PDF, JPG e JPEG. La pagina batch espone anche un QR SVG generato dinamicamente con il valore `STORE-ORGANIZER-BATCH:<ID_BATCH>`.

## Registro produttori e workflow di conferma

La tabella `brands` registra nome produttore, sito, logo e URL sorgente confermata. La form manuale articolo richiama le API interne `/api/brands/assist` e `/api/brands/confirm`: la prima tenta una ricerca Google assistita dei possibili link del produttore, la seconda salva la scelta confermata dall'utente ed estrae un'immagine/logo dal sito selezionato quando possibile.

Se la ricerca non produce candidati oppure l'utente preferisce un inserimento controllato, i dati del produttore possono essere compilati manualmente. Gli articoli restano associati al produttore per nome; la pagina di dettaglio produttore integra i dati registrati nella tabella `brands` con gli articoli presenti nel magazzino.

## Ricerca inventario

La ricerca degli articoli imposta un flag client-side per scorrere automaticamente al primo risultato dopo il reload. Il filtro quantità minima è applicato anche lato browser sui risultati già renderizzati, così l'utente vede subito l'effetto mentre modifica il valore.

## Separazione delle pagine operative

La home dell'applicazione è stata semplificata e mostra solo la lista degli articoli esistenti. La form di lookup e inserimento nuovo articolo è disponibile da “Nuovo articolo”. La gestione delle classificazioni è disponibile da “Classificazioni” e usa una sezione collassabile, così da separare meglio la configurazione tassonomica dall'inventario operativo.

## Estrazione EAN/GTIN nella ricerca Google per nome articolo

Il plugin “Google Web Search” può essere configurato per cercare codici EAN, GTIN, UPC o ISBN quando l'utente cerca un articolo per nome. La configurazione è disponibile in `Admin -> Provider lookup -> Google Web Search`.

Parametri principali:

- `provider.google_web.extract_ean_enabled`: abilita o disabilita il tentativo di estrazione dei codici dai risultati Google e dalle pagine candidate.
- `provider.google_web.max_result_pages`: numero massimo di pagine candidate da aprire per cercare codici EAN/GTIN. Un valore basso, ad esempio 3, riduce tempi e traffico.

Quando viene trovato un codice valido, Store Organizer lo inoltra ai provider barcode già abilitati, come Wikidata GTIN, Open EAN/GTIN Database, UPCitemdb, Open Food Facts o Barcode Lookup API. Il primo risultato valido viene registrato nel database locale. Se nessun provider restituisce dati sufficienti, l'interfaccia richiede l'inserimento manuale dell'articolo e mostra i link di verifica per tutti i plugin abilitati, così l'operatore può controllare manualmente più fonti configurate.

## Opzioni articoli e batch modificabili

La sezione `Admin -> Articoli` contiene le opzioni operative per la gestione delle giacenze. Il parametro `articles.delete_zero_quantity_batches` controlla il comportamento dei batch con quantità 0:

- valore `0`: il batch resta registrato anche con quantità zero;
- valore `1`: salvando un batch con quantità zero il batch viene eliminato automaticamente e la quantità totale dell'articolo viene ricalcolata.

Gli utenti Writer e Admin possono modificare data batch, quantità, note e seriali dalla pagina dettaglio batch. La quantità di un batch può essere modificata anche direttamente dalla pagina “Articoli”.

## Aggiornamento automatico dati del produttore

La pagina di dettaglio produttore include l'azione “Aggiorna dati del produttore da web”. L'applicazione usa il plugin Google Web Search configurato per individuare un candidato di sito ufficiale, poi tenta di estrarre un'immagine/logo dal sito selezionato. I valori vengono salvati nella tabella `brands` come `website_url`, `logo_url` e `source_url`.

## Modifica dati articolo e comportamento scroll

La pagina dettaglio articolo include una form riservata agli utenti Writer e Admin per aggiornare nome, descrizione e URL fotografia prodotto. L'aggiornamento mantiene invariato il codice articolo e aggiorna solo i campi descrittivi.

La modifica delle categorie dalla lista articoli salva la posizione di scroll prima del reload e la ripristina al termine del caricamento, evitando di riportare l'utente in cima alla pagina dopo un'aggiunta o rimozione di categoria.

## Permessi SQLite nei container

Lo startup Docker prepara esplicitamente i percorsi persistenti prima di avviare Gunicorn come utente non privilegiato. L'entrypoint crea `/app/data` e `/app/uploads`, applica ownership e permessi ricorsivi e, quando il backend è SQLite, crea o aggiorna anche il file `SO_DB_PATH` prima del drop dei privilegi.

Se il volume è gestito da filesystem o policy che impediscono `chown`/`chmod`, l'entrypoint emette un messaggio diagnostico e interrompe l'avvio se il file SQLite o la directory non risultano scrivibili dall'utente applicativo. In produzione resta consigliato PostgreSQL, già configurato come default in Docker Compose e Kubernetes.

## Aggiornamento: produttori, tag batch e paginazione semplificata

L'interfaccia usa ora il termine **produttore** al posto di **marca**. Gli utenti Writer e Admin possono gestire i produttori dal menu **Operatori -> Produttori**, aggiungendo o modificando nome, URL ufficiale, logo/immagine e URL sorgente. Un produttore associato ad articoli non viene eliminato finché gli articoli collegati non vengono modificati.

Ogni batch di un articolo è identificato dalla data del batch e, opzionalmente, da un **tag (opzionale)** specificabile in fase di creazione o modifica. I batch possono essere eliminati singolarmente dagli utenti Writer e Admin; dopo l'eliminazione la quantità totale dell'articolo viene ricalcolata automaticamente.

I controlli di paginazione di categorie e articoli per categoria sono stati semplificati: le caselle accettano direttamente un numero da 1 a 100 e propongono i valori 10, 50 e 100 senza una casella separata per il valore personalizzato.

## Aggiornamento: home, import amministrativo e ricerca categorie

La barra di navigazione include ora il menu **Home**. Da questo menu si accede a **Articoli** e, per gli utenti Writer/Admin, a **Nuovo articolo**. La pagina principale non carica più automaticamente gli articoli dimostrativi del catalogo locale: l'eventuale seed dei dati di esempio è disponibile solo impostando esplicitamente `SO_SEED_SAMPLE_ARTICLES=1`.

La ricerca degli articoli considera anche le categorie, le descrizioni delle categorie e la categoria padre delle sottocategorie, così un articolo può essere trovato cercando la classificazione a cui appartiene.

La voce **Import InvenTree** è stata spostata nel menu **Admin** ed è disponibile agli amministratori quando il plugin InvenTree è attivo.

Quando dalla pagina **Articoli** viene modificata la quantità di un batch, Store Organizer salva la posizione di scorrimento e riapre automaticamente la sezione categoria che contiene l'articolo dopo il reload.

## Aggiornamento: modifica manuale URL e logo produttore

Nella pagina di dettaglio di ogni produttore, gli utenti Writer e Admin possono ora aggiornare manualmente la **URL ufficiale**, la **URL sorgente** e la **URL del logo/immagine** del produttore. Il salvataggio aggiorna anche l'immagine del produttore visualizzata nella lista degli articoli collegati. Rimane disponibile anche l'aggiornamento assistito da web tramite il plugin Google Web Search, quando abilitato.

## Aggiornamento: classificazioni nel menu Home e categorie ad albero

La voce **Classificazioni** è stata spostata nel menu **Home**. La pagina di gestione categorie mostra ora una struttura ad albero: le sottocategorie sono visualizzate all'interno della categoria padre, in sezioni collassabili. La pagina include una ricerca dedicata per trovare rapidamente categorie e sottocategorie da aggiornare o eliminare.

L'eliminazione di una categoria richiede sempre conferma. Se viene eliminata una categoria padre, vengono eliminate anche le sottocategorie figlie. Gli articoli non vengono cancellati; vengono rimosse solo le associazioni alle categorie eliminate e, se un articolo resta senza categorie, viene assegnato automaticamente a **Senza categoria**.

## Aggiornamento: tag batch e azioni compatte

Il campo precedentemente usato come identificativo opzionale del batch è ora denominato **tag (opzionale)**. Nella lista degli articoli ogni batch mostra sempre la data e, quando presente, anche il tag. I pulsanti **Salva** ed **Elimina** dei batch sono disposti verticalmente e con altezza ridotta per rendere più compatta la lista.

## Aggiornamento: gestione locale loghi produttori e backup

I loghi dei produttori vengono sempre normalizzati come asset locali quando sono salvati da URL o caricati da file. L'applicazione li memorizza in `uploads/producer_logos` e registra nel database il percorso applicativo locale `/uploads/producer-logos/<file>`.

La directory upload è già inclusa nel backup completo, quindi i loghi produttori vengono preservati insieme a database, documentazione e altri dati applicativi. La cancellazione del logo dalla pagina dettaglio produttore rimuove l'associazione dal produttore e dagli articoli collegati; se il file è un logo locale gestito dall'applicazione viene rimosso anche dagli upload.

Il menu è stato riorganizzato: **Home** apre direttamente la lista Articoli, mentre **Nuovo articolo** e **Classificazioni** sono nel nuovo menu **Articoli**.

## Aggiornamento: conteggio aggregato categorie

La gestione classificazioni calcola ora `article_count` come conteggio aggregato per le categorie padre: articoli diretti più articoli delle sottocategorie discendenti. Il conteggio diretto resta disponibile come `direct_article_count` ed è mostrato quando differisce dal totale.

## Correzione: semantica aggiornamento tag batch

L'aggiornamento batch distingue ora tra campo tag non inviato e campo tag inviato vuoto: se `batch_code` non è presente nella richiesta il valore esistente viene conservato, mentre se è presente come stringa vuota viene rimosso.

## Aggiornamento: prezzo unitario di acquisto batch

Lo schema `article_batches` include ora il campo opzionale `purchase_unit_price`, gestito come testo per evitare vincoli di formato tra valute e separatori locali. Il campo è aggiornabile e cancellabile da interfaccia e API; se assente in una richiesta parziale viene preservato.

## Aggiornamento: provider UPC free aggiuntivi

Sono stati aggiunti provider pubblici/free aggiuntivi per la verifica di codici UPC/EAN/GTIN:

- **BarcodeFinder API**, provider JSON configurabile per lookup automatico quando disponibile.
- **BarcodeFinder Web**, link manuale al motore gratuito BarcodeFinder, senza chiave API.
- **ShoppingScraper GTIN Free**, link manuale al tool free per EAN/UPC/GTIN con quota pubblica limitata.
- **Dynamsoft UPC/EAN Lookup**, link manuale al tool gratuito UPC/EAN.

I provider manuali non fanno scraping e non registrano automaticamente dati: mostrano un link di verifica all'operatore. I provider automatici continuano a essere usati prima dei fallback manuali.

## Fallback manuale e provider Barcode Lookup

La rotta di lookup barcode restituisce `manual_required=true` quando nessun provider web produce un articolo registrabile e l'utente autenticato ha ruolo Writer o Admin. L'interfaccia usa questo segnale per mostrare la form di inserimento manuale nello stesso flusso operativo, precompilata con il codice cercato.

Il provider **Barcode Lookup** è esposto esplicitamente nella pagina `Admin -> Provider lookup`. La sezione permette di abilitarlo o disabilitarlo e di registrare la relativa API key. Se abilitato, il provider partecipa alla catena automatica di lookup UPC/EAN/GTIN insieme agli altri provider configurati.

## Provider EAN free/manuali aggiuntivi

La pagina `Admin -> Provider lookup` include ora ulteriori provider free/manuali per codici EAN/UPC/GTIN:

- **EAN-Search.org** (`provider.eansearch.enabled`, `provider.eansearch.url`);
- **Scanbot EAN/UPC Lookup** (`provider.scanbot.enabled`, `provider.scanbot.url`);
- **Verified by GS1** (`provider.gs1_verified.enabled`, `provider.gs1_verified.url`);
- **Go-UPC Web** (`provider.goupc.enabled`, `provider.goupc.url`).

Sono provider di supporto manuale: non fanno scraping, non salvano automaticamente dati e restituiscono un link apribile dall'operatore quando i provider automatici non producono un risultato registrabile. I template URL accettano le variabili `{barcode}`, `{ean}`, `{upc}` e `{gtin}`.

## Interfaccia mobile

Il foglio stile include regole responsive dedicate a smartphone e tablet. La barra di navigazione passa a layout verticale, i campi di ricerca occupano tutta la larghezza disponibile e la lista articoli viene trasformata da tabella a schede con etichette esplicite per ogni sezione. Questo rende utilizzabili la consultazione, la modifica dei batch e la gestione categorie anche da barcode reader o dispositivi mobili.

## Aggiornamento: immagini articolo locali e verifica web manuale

Quando la ricerca di un articolo tramite nome non produce dati principali sufficienti, l'interfaccia mostra sempre anche il link alla ricerca web proposta, oltre alla form di inserimento manuale. In questo modo l'operatore può verificare manualmente se dai risultati web si ricavano informazioni utili prima di completare la scheda.

Quando un articolo viene registrato nel database locale, l'immagine prodotto indicata tramite URL viene scaricata nello storage dell'applicazione (`uploads/article_images`) e l'articolo punta alla copia locale. L'inserimento manuale permette anche di caricare direttamente un file immagine prodotto; anche in questo caso il file viene salvato nello storage applicativo.
