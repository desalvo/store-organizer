# Store Organizer - Skill di progetto per evoluzione ChatGPT

## Identità progetto

- Nome applicazione: Store Organizer
- Versione corrente: 0.1.26
- Build: 2027010202
- Creatore: Alessandro De Salvo
- Licenza: EUPL-1.2

## Descrizione sintetica

Store Organizer è una web application Flask + gunicorn per organizzare articoli di magazzino. Supporta ricerca manuale, barcode monodimensionali, QR code con GTIN/EAN/UPC/ISBN, provider web pubblici/free, import da InvenTree, autenticazione locale/LDAP/SSO e ruoli Reader/Writer/Admin.

## Architettura

- Backend: Flask.
- WSGI server: gunicorn.
- Database locale: SQLite in `data/store_organizer.sqlite3`.
- Frontend: template Jinja2, CSS e JavaScript statici.
- Deploy: Docker Compose e Kubernetes.

## Moduli principali

- `app/db.py`: schema database, utenti, ruoli, configurazioni, articoli, quantità.
- `app/auth.py`: login locale, LDAP, SSO/OIDC e modello utente.
- `app/routes.py`: UI, API, admin, backup, import.
- `app/external_services.py`: lookup provider esterni.
- `app/inventree_import.py`: import articoli da InvenTree e CSV.
- `app/code_utils.py`: parsing barcode/QR/URL con GTIN/EAN/UPC/ISBN.
- `app/backup.py`: backup completo amministrativo.
- `app/metadata.py`: metadati applicazione.

## Ruoli

- Reader: sola lettura degli elementi del magazzino.
- Writer: lettura e scrittura degli elementi del magazzino; può aggiornare quantità, importare CSV e registrare lookup web o schede da foto.
- Admin: amministrazione completa; può gestire utenti, configurazioni, credenziali e backup.

## Requisiti funzionali già implementati

- Login locale con admin iniziale configurabile.
- Configurazione LDAP e SSO da menu Admin.
- Gestione utenti locali, LDAP e SSO.
- Configurazione provider da menu Admin.
- Lookup articoli tramite barcode, QR o URL che contengono GTIN/EAN/UPC/ISBN.
- Salvataggio automatico nel database locale dei risultati recuperati dal web.
- Articoli con nome, produttore, provenienza, immagine prodotto, immagine/logo del produttore opzionale e quantità.
- Ricerca articoli.
- Import da InvenTree via REST API e CSV.
- Backup ZIP completo solo per Admin.
- Menu Informazioni visibile a tutti gli utenti autenticati.
- Docker Compose e Kubernetes.

## Vincoli importanti

- Non usare scraping di siti e non usare credenziali consumer; i lookup devono restare plugin/API configurabili.
- Usare solo provider ufficiali o configurabili tramite API.
- Conservare dati applicativi in `data/`.
- Mantenere l'admin iniziale configurabile tramite Docker/Kubernetes.
- Le credenziali dei provider e dell'autenticazione devono essere gestibili solo da Admin.

## Aggiornamento plugin e documentazione

- La licenza del progetto è EUPL-1.2.
- Le facility di ricerca in rete sono plugin in `app/plugins/lookup_plugins.py`.
- La facility di import da InvenTree è un plugin in `app/plugins/import_plugins.py`.
- La documentazione è disponibile come Markdown e PDF in `docs/`.
- L'app espone documentazione online ricercabile con route `/docs`, `/docs/<slug>` e PDF `/docs/<slug>.pdf`.
- Il logo SVG è in `app/static/img/logo.svg` e viene mostrato nella barra di navigazione.

## Database e upgrade

- Database selezionabile all'avvio: SQLite o PostgreSQL.
- Configurazione tramite `SO_DATABASE_BACKEND`, `SO_DATABASE_URL`, `SO_POSTGRES_URL` e `SO_DB_PATH`.
- Layer database basato su SQLAlchemy in `app/database.py` e API applicativa in `app/db.py`.
- PostgreSQL è incluso in Docker Compose per default e in Kubernetes con `k8s/base/postgres.yaml`.
- Percorso di upgrade: backup completo, avvio nuova versione, migrazioni idempotenti automatiche, verifica in `Admin -> Database`.
- Tabella migrazioni: `app_schema_migrations`.


### PostgreSQL 18

L'infrastruttura Docker Compose e Kubernetes usa PostgreSQL 18 (`postgres:18-alpine`). Per PostgreSQL 18 il volume dati viene montato su `/var/lib/postgresql` e `PGDATA` è impostato a `/var/lib/postgresql/18/docker`, in linea con la struttura dei container PostgreSQL 18.

Se si proviene da un volume PostgreSQL 16/17 già inizializzato, non riutilizzarlo direttamente con PostgreSQL 18: effettuare prima un dump logico (`pg_dump`/`pg_dumpall`) e poi ripristinare i dati su un nuovo volume PostgreSQL 18. Il backup applicativo di Store Organizer resta comunque consigliato prima dell'upgrade.



### DuckDuckGo Instant Answer plugin

Aggiunto plugin `duckduckgo_instant_answer`, configurabile con `provider.duckduckgo.enabled` e `provider.duckduckgo.query_template`. Usa `https://api.duckduckgo.com/` con `format=json`, `no_redirect=1`, `no_html=1`, `skip_disambig=1`. Non richiede API key e non effettua scraping. La API non è una full search API: crea articoli solo se ci sono Instant Answer/RelatedTopics utili, altrimenti restituisce un link manuale DuckDuckGo.

### Google Web Search senza CSE

Il plugin Google non deve usare Custom Search Engine. I precedenti plugin `google_search` e `google_free_search` basati su Custom Search JSON API non devono essere reintrodotti. Il plugin attuale è `google_web_search`: genera un link di ricerca Google con `provider.google_web.query_template` e `provider.google_web.base_url`, senza API key, senza `cx` e senza scraping. Non crea articoli automaticamente; per l'estrazione automatica si usano gli altri provider lookup.

## Produzione / AGID

Il progetto include hardening di produzione coerente con le linee guida AgID sullo sviluppo sicuro: `SO_PRODUCTION=1`, validazione di `SECRET_KEY` e `ADMIN_INITIAL_PASSWORD`, CSRF, security headers, cookie sicuri, audit log, container non privilegiato/read-only, Docker Compose/Kubernetes hardening, `SECURITY.md`, `.env.production.example`, `requirements-dev.txt`, script `scripts/agid_security_check.sh` e guida `docs/agid_production_guide.md`. Le evidenze AGID non vanno generate/salvate automaticamente; eseguire e conservare evidenze solo su richiesta esplicita dell'utente.

## Categorie e gestione articoli

- Gli articoli sono raggruppati per categoria nella pagina principale.
- Ogni articolo può avere più categorie specifiche.
- Le categorie sono gestibili dagli utenti Writer/Admin: aggiunta, modifica, cancellazione.
- Le categorie si assegnano agli articoli con drag and drop dalla lista categorie alla dropzone dell'articolo.
- La rimozione di una categoria da un articolo avviene dal badge categoria dell'articolo.
- Una categoria può essere eliminata solo se non ha articoli associati.
- Gli utenti Writer/Admin possono cancellare articoli; l'operazione rimuove anche le associazioni con categorie ed è auditata.

## Ricerca nome e vista articoli

- Il plugin Google Web Search può generare un link di ricerca Google anche dal solo nome articolo.
- Quando un lookup web registra un nuovo articolo nel database locale, la pagina principale viene ricaricata automaticamente.
- Le categorie nella lista articoli sono sezioni separate collassabili, chiuse per default.
- La lista articoli accetta il filtro `min_qty`, esposto in UI come `Quantità maggiore di`, per mostrare solo articoli con quantità superiore a una soglia.

## Dettagli e quantità datata

- Click sull'immagine articolo o produttore: mostra l'immagine in overlay.
- Click su codice o nome articolo: apre la pagina di dettaglio articolo.
- Click sulla produttore: apre la pagina di dettaglio produttore con articoli collegati, quantità totale e logo se disponibile.
- Ogni quantità può avere una data di riferimento `quantity_date` in formato `YYYY-MM-DD`.

## Categorie assistite

- Ogni riga articolo ha una casella `Aggiungi categoria...` con suggerimenti dinamici delle categorie disponibili.
- L'assegnazione categoria resta possibile anche via drag and drop.
- L'API di assegnazione categorie rifiuta liste vuote: ogni articolo deve conservare almeno una categoria.
- Gli articoli importati o creati senza categoria ricevono la categoria predefinita `Senza categoria`.

## Persistenza e paginazione

- Docker Compose usa volumi nominati persistenti: `store-organizer-data`, `store-organizer-uploads` e `postgres-data`.
- L'entrypoint copia i seed mancanti nel volume dati e corregge ownership dei volumi prima di avviare gunicorn.
- La vista inventario supporta paginazione categorie con `category_page`, `category_page_size_mode`, `category_page_size_custom`.
- La vista inventario limita gli articoli per categoria con `article_page_size_mode` e `article_page_size_custom`.
- I valori rapidi sono 10, 50, 100; il modo `custom` usa input numerico.
- Search, lookup e paginazione memorizzano e ripristinano la posizione di scroll dopo il reload.

## Stato recente da mantenere

- Docker Compose e Kubernetes usano PostgreSQL 18 come database predefinito, con persistenza tramite volumi/PVC. SQLite resta disponibile solo come backend opzionale per test locali (`SO_DATABASE_BACKEND=sqlite`).
- Il plugin Google non usa Custom Search Engine, non richiede API key e non fa scraping. Genera link Google assistiti.
- La ricerca per nome tramite Google analizza la stringa inserita: se contiene un EAN/GTIN/UPC/ISBN, prova automaticamente a registrare l'articolo tramite i provider automatici abilitati; se fallisce mostra la form manuale.
- La form manuale nuovo articolo include codice/SKU, nome, categoria, provenienza, quantità, data quantità, prezzo, descrizione, immagine prodotto e sezione produttore. La sezione produttore genera prima un link Google di supporto e poi permette inserimento manuale di nome produttore e immagine/logo.

## Aggiornamento batch e sottocategorie

- Categorie con `parent_id`: supporto sottocategorie; cancellazione bloccata se esistono articoli o sottocategorie figlie.
- Quantità gestite tramite `article_batches`: ogni batch ha ID, data, quantità, seriali/identificativi e note. Il totale articolo è la somma dei batch.
- Documenti batch in `batch_documents`, file PDF/JPG/JPEG salvati in `uploads/batches/<batch_id>/`.
- Pagina batch raggiungibile dalla data del batch nella lista o dal dettaglio articolo; mostra riepilogo, seriali, QR SVG e documenti.
- QR batch contiene `STORE-ORGANIZER-BATCH:<ID_BATCH>`.

## Aggiornamento produttori e ricerca UI

- Nuova tabella `brands`: nome, website_url, logo_url, source_url, raw_payload.
- API `/api/brands/assist`: ricerca assistita Google dei candidati per un nuovo produttore; se non trova nulla si passa a inserimento manuale.
- API `/api/brands/confirm`: salva la produttore confermata e prova a estrarre logo/immagine dal sito scelto.
- Form manuale articolo aggiornata con sito del produttore e logo del produttore; la scelta confermata viene usata per salvare la produttore e associarla all'articolo per nome.
- Ricerca articoli: dopo submit scorre al primo risultato; filtro quantità minima applicato immediatamente lato pagina.

## Aggiornamento UI navigazione

- Home/Articoli: mostra solo inventario articoli esistenti.
- Menu “Nuovo articolo”: contiene lookup barcode/QR, ricerca nome Google e form manuale nuovo articolo.
- Menu “Classificazioni”: contiene gestione categorie/sottocategorie in sezione collassabile.
- La typeahead delle categorie nella lista articoli usa le opzioni del datalist anche se i chip di gestione sono su pagina separata.

### Ricerca per nome con estrazione EAN/GTIN
- La ricerca per nome articolo usa il plugin Google Web Search per costruire la query e, se `provider.google_web.extract_ean_enabled=1`, tenta di rilevare codici EAN/GTIN/UPC/ISBN nei risultati Google e nelle pagine candidate.
- `provider.google_web.max_result_pages` limita il numero di pagine candidate da analizzare.
- Quando trova un codice valido, l'app lo inoltra ai provider barcode attivi e registra il primo articolo valido nel database locale.
- Se non trova dati sufficienti, mostra la form di inserimento manuale articolo/produttore.

### Batch modificabili e aggiornamento produttori
- Ogni batch supporta modifica di data, quantità, note e seriali/identificativi.
- La quantità del batch è modificabile anche dalla pagina principale “Articoli”.
- `articles.delete_zero_quantity_batches=1` elimina automaticamente un batch salvato con giacenza 0; default 0.
- La pagina produttore include refresh web assistito: sceglie un candidato Google Web Search, estrae logo/immagine e salva `website_url`, `logo_url`, `source_url` nella tabella `brands`.
- La pagina principale è rinominata da “Articoli esistenti” a “Articoli”.

### Modifica descrittiva articolo e scroll categorie
- La modifica categorie articolo richiama `rememberScroll()` prima del reload, così lo scroll torna alla posizione precedente.
- Nel dettaglio articolo Writer/Admin possono aggiornare nome, descrizione e `image_url` tramite `/articles/<barcode>/update`.

### Fix permessi SQLite container
- `docker-entrypoint.py` crea `/app/data`, `/app/uploads` e il file SQLite `SO_DB_PATH` quando il backend è SQLite.
- Applica `chown` a `APP_UID:APP_GID` e permessi `770` sulle directory, `660` sui file.
- Dopo il drop dei privilegi verifica che directory/file siano scrivibili e produce errore diagnostico se il volume non è correggibile.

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


## Aggiornamento: loghi produttori locali, upload file e menu Articoli

- Quando un logo produttore viene salvato da URL, l'app lo scarica sempre in `uploads/producer_logos` e salva nel database l'URL locale `/uploads/producer-logos/<file>`.
- I backup completi includono gli upload, quindi includono anche i loghi produttori locali.
- Da dettaglio produttore e gestione produttori è possibile caricare direttamente immagini PNG/JPG/SVG/WebP/GIF fino a 5 MB.
- Da dettaglio produttore è possibile eliminare il logo; l'associazione viene rimossa anche dagli articoli collegati e, se locale, viene cancellato il file.
- La navigazione ora ha **Home** come link diretto alla lista Articoli; **Nuovo articolo** e **Classificazioni** sono nel menu **Articoli**.


## Aggiornamento: conteggio aggregato nelle classificazioni

- Le categorie padre mostrano il totale degli articoli associati direttamente e nelle sottocategorie figlie.
- Il database/listing mantiene anche `direct_article_count` per distinguere il conteggio diretto dal totale aggregato.


## Correzione: tag batch eliminabile

- Il campo **Tag (opzionale)** dei batch può essere svuotato da dettaglio batch o dettaglio articolo.
- Gli aggiornamenti rapidi della sola quantità preservano il tag esistente perché non inviano `batch_code`.


## Aggiornamento: prezzo unitario di acquisto batch

- Ogni batch supporta `purchase_unit_price`, etichettato in UI come **Prezzo unitario di acquisto**.
- Il campo è opzionale, modificabile e cancellabile salvandolo vuoto.
- La migrazione `0.1.0-019` aggiunge la colonna a SQLite/PostgreSQL.


## Aggiornamento: provider UPC free aggiuntivi

- Aggiunti plugin lookup `barcodefinder_api`, `barcodefinder_web`, `shoppingscraper_gtin_free`, `dynamsoft_upc_lookup`.
- `barcodefinder_api` prova mapping JSON automatico verso `Article` con endpoint configurabile `provider.barcodefinder.endpoint`.
- Gli altri plugin sono fallback manuali link-only, senza scraping e senza API key.
- Nuove configurazioni in `providers`: `provider.barcodefinder.*`, `provider.barcodefinder_web.*`, `provider.shoppingscraper.*`, `provider.dynamsoft.*`.

## Aggiornamento: fallback manuale lookup e Barcode Lookup

- Quando il lookup web di barcode/QR/nome non trova un articolo, l'API restituisce `manual_required=true` per utenti Writer/Admin e la UI mostra la form manuale precompilata.
- Il provider **Barcode Lookup** è visibile da `Admin -> Provider lookup`, configurabile con `provider.barcodelookup.enabled` e `provider.barcodelookup.api_key`, e partecipa alla catena UPC/EAN/GTIN.

## Aggiornamento: provider EAN aggiuntivi e mobile UI

- Aggiunti plugin manuali `eansearch_web`, `scanbot_ean_lookup`, `gs1_verified`, `goupc_web`.
- Configurazioni: `provider.eansearch.*`, `provider.scanbot.*`, `provider.gs1_verified.*`, `provider.goupc.*`.
- I plugin non fanno scraping: producono link di verifica manuale con URL template configurabili.
- Interfaccia mobile aggiornata con navigazione verticale, input full-width e lista articoli trasformata in schede responsive.

## Aggiornamento: immagini articolo locali e verifica web manuale

Quando la ricerca di un articolo tramite nome non produce dati principali sufficienti, l'interfaccia mostra sempre anche il link alla ricerca web proposta, oltre alla form di inserimento manuale. In questo modo l'operatore può verificare manualmente se dai risultati web si ricavano informazioni utili prima di completare la scheda.

Quando un articolo viene registrato nel database locale, l'immagine prodotto indicata tramite URL viene scaricata nello storage dell'applicazione (`uploads/article_images`) e l'articolo punta alla copia locale. L'inserimento manuale permette anche di caricare direttamente un file immagine prodotto; anche in questo caso il file viene salvato nello storage applicativo.


## Build 2026122901

- La lettura di foto è disponibile ai ruoli Writer e Admin. Le proposte OCR, barcode, QR e del modello visivo facoltativo restano in attesa di conferma.
- Solo Admin può importare da InvenTree via REST. I manuali utente e amministratore descrivono anteprima, conferma e verifiche.
- SQLite e PostgreSQL 18 hanno prove separate di backup e ripristino. La procedura PostgreSQL è in app/restore_postgres.py.
- I controlli di CI includono test sui due database e avvio Compose con browser desktop e mobile. La CI non pubblica immagini.


## Build 2026122902

- Il lettore GS1 distingue GTIN, lotto e seriale. Il carico da etichetta su una scheda esistente richiede una conferma separata e verifica giacenza e seriali.
- La pagina InvenTree propone la sola creazione. L’aggiornamento delle schede esistenti è selezionabile. Per compatibilità il client REST senza mode mantiene il comportamento precedente.
- L’issuer OIDC abilita il rilevamento dei metadati. Verificare il formato dell’identità esterna nel manuale prima di migrare utenti SSO.
- Il ripristino in una directory nuova si esegue con app.restore_files. I dati PostgreSQL richiedono anche app.restore_postgres. Prove e limiti sono in docs/RC.md.

## Build 2026122903

- RC1 tecnica sul ramo main. La CI verifica l’applicazione su SQLite e PostgreSQL 18, il browser, l’import da InvenTree 1.8.0 e il campione EAN di ZXing.
- Le indicazioni incerte restano selezionabili. Il seriale letto insieme a S/N viene separato dai codici articolo. I risultati e i limiti delle prove su immagini pubbliche sono in docs/RC.md.
- Il database temporaneo di InvenTree usa PostgreSQL 17 per compatibilità con pg_dump incluso nella sua immagine.

## Build 2026122904

- Preparazione di 0.1.0 su main. La cronologia operativa è in HANDOFF.md e .handoff/.
- Recupero EAN-13 sfocati tramite confronto di più sezioni, verifica UPC-E e selezione delle letture discordanti.
- Modello visivo facoltativo con conferma dei dati identificativi. Collaudo ripetibile con un servizio Qwen3-VL temporaneo in CI, senza immagini del magazzino.
- Manuali utente e amministratore aggiornati, incluse le istruzioni per la prova locale. Vedi docs/RC.md per le misure e i limiti.

## Build 2026123001

- Archivio riusa l'inventario per griglia e vista compatta. Ricerca e filtri sono lato server, il conteggio è per articolo. I lotti restano modificabili nella sezione per categoria.
- Il lettore in Magazzino e in Nuovo articolo usa lo stesso modulo protetto e lo stesso consenso esplicito. Le immagini del catalogo provengono dalle schede. Nessun esempio viene caricato in produzione.
- Il servizio CPU opzionale è in k8s/vision. Vedi la guida per enable, status, disable e l'overlay dichiarativo. La 0.1.0 pubblicata supporta l'endpoint. La grafica richiede una nuova build applicativa.


## Build 2026123002 · Helm e immagine Archivio

- Chart in charts/store-organizer, wizard in scripts/helm-wizard.py. Confrontare il profilo Kustomize e il riconoscimento CPU tramite scripts/check_helm.py. Per la migrazione preservare nomi e UID dei tre PVC e del Secret. Mai aggiungere a Git valori del sito, hostname del cliente, piani generati o archivi di configurazione.
- L’Ingress HAProxy usa TLS sul controller senza secretName in modalità predefinita. Il servizio AI è interno e facoltativo. La CI verifica la chart su Helm 3 e 4 oltre ai sette controlli applicativi. La pubblicazione 0.1.1 usa l’immagine della revisione effettivamente collaudata e protegge il digest della 0.1.0.

## Build 2026123101 · AI integrata

Gestire il plugin da Admin → Intelligenza artificiale. Processo CPU singolo nel container amd64, pesi Q4 o Q8 verificati e persistenti, profili esterni cifrati con SECRET_KEY e consenso per singola lettura. Nessuna migrazione Helm obbligatoria. La chart conserva il comportamento service dei vecchi valori e il wizard usa embedded con --vision. In CI controllare il test dell’immagine con riavvio e due foto. Le API esterne sono simulate nei test unitari. Non archiviare credenziali, pesi o foto reali nel repository.

## Build 2026123102 · InvenTree e controllo del magazzino

Import completo opzionale via API, predefinito da GUI. La modalità fill completa gli import precedenti alla 0.1.3, protegge le schede locali e carica le giacenze una sola volta su articoli senza quantità né lotti. Si registrano fotografie locali, ubicazioni, produttori, fornitori, parametri e dati identificativi. Mantenere i test sul servizio InvenTree reale e la verifica delle due fasi prima delle scritture. Le quantità frazionarie restano visibili nel riepilogo di origine.

Sidebar e selettore mobile usano un albero con ricerca. I conteggi per ramo includono una sola volta ogni codice. Il filtro produttore è esatto e include i produttori alternativi. Writer e Admin possono modificare le quantità per lotto e cancellare dopo conferma soltanto articoli senza giacenza. L’API DELETE richiede l’intestazione X-Confirm-Delete con il codice articolo codificato per URL. I backup PostgreSQL 0.1.2 restano ripristinabili con le nuove colonne a valore predefinito.
## Operazioni, storico e plugin · 0.1.3

In app/db.py il saldo iniziale parte alla migrazione. Ogni variazione dei lotti registra il nuovo saldo nella stessa transazione. app/reports.py aggrega con Decimal e separa valute, saldo e prezzo per lotto. Una cancellazione lascia lo storico, le identità dei documenti e i file al loro posto. Dopo il ripristino PostgreSQL la sequenza dei lotti deve superare anche gli ID dei documenti storici.

app/maintenance.py gestisce scadenze, purge e una coda di backup con pianificazione UTC. Nel container il supervisore la avvia una volta. Per avvii autonomi usare un timer esterno. Testare ZIP, storage montato, backend S3, restore isolato e controlli di accesso. Configurazioni e credenziali reali restano fuori da Git. Aggiornare sempre guide e brochure Markdown/PDF, HANDOFF.md, stato, attività e cronologia.

Il catalogo plugins/catalog.json su GitHub pubblica estensioni dichiarative API 1. Verificare hash e compatibilità in app/plugins/registry.py, senza eseguire codice remoto. Verificare downgrade, modalità offline, rimozione dal registro e conservazione dei dati. Le chiavi delle installazioni S3, il cluster, le retention e la valutazione GDPR restano di competenza del sito.

## Build 2026123103 · 0.1.4

- Le due modalità InvenTree condividono app/inventree_inventory.py. La modalità completa carica le relazioni. Ordine IPN, MPN, SKU, barcode commerciale, INV con numero parte. Conservare identificatori e punteggiatura. La conferma è vincolata all’anteprima. Una chiave tecnica riconosciuta può essere sostituita nella transazione di import. Non unire schede per nome o sovrascrivere una chiave occupata.
- Gli upload delle foto avvengono alla conferma. Nessun token su host esterno o redirect. Il recupero dei media dalla descrizione deve lasciare intatti testo e collegamento se manca una foto locale.
- app/product_photo.py e app/static/js/product_photo.js gestiscono l’anteprima temporanea su CPU, anche senza pesi. Conservare lo scatto intero per OCR e consenso visivo separato. La copertina richiede scelta e salvataggio. Verificare anche la modifica da scheda e il form manuale generato in JavaScript.
- Seguire docs/RC.md. Il digest 0.1.3 è il riferimento di rollback applicativo. Eseguire prima un backup comprensivo di database, file e configurazione. Il cambio di immagine da solo non annulla le importazioni già confermate.

## 0.1.4 · Correzione del confronto fotografico

Sul commit [0543181](https://github.com/desalvo/store-organizer/actions/runs/52878833039) sono passati sette controlli, compreso InvenTree con 102 parti. La prova del container si è fermata sulla sostituzione rapida della foto. Nessuna pubblicazione da quel tentativo. La finestra ora annulla la richiesta e scollega i comandi prima di chiudersi. Il test aggiuntivo simula tre selezioni consecutive e un evento di chiusura tardivo, poi verifica che la scelta sia confermabile e reversibile. Verificare tutti i job del nuovo commit e il digest sul registro pubblico.

## 0.1.5 · 2026123104

Inventario istantaneo, lettore HID o foto, trasferimenti parziali con seriali e documenti originari, ubicazioni con QR, anagrafiche da InvenTree e web, nove plugin di ricerca, link pubblici e offerte per lotto. Preservare il saldo nei trasferimenti e mantenere distinti prezzo di acquisto e rilevazioni. Controllare le tabelle da 320 a 1920 px, i QR dietro HAProxy, l’anteprima di importazione e i permessi di sola lettura. Vedere docs/RC.md e HANDOFF.md.

## 0.1.6 · 2026123105

Etichette e relative anteprime usano app/label_print.py e app/label_routes.py. Conservare il profilo B3S 50 × 30 a 203 dpi e la compatibilità con i QR precedenti. Il lettore risolve localmente articoli, lotti e UID delle ubicazioni. Una stampa deve essere di sola lettura. Provare le immagini generate, il PDF in millimetri e i blocchi ZPL con tests/test_print_labels.py e scripts/browser_smoke.py. Prima della prova sul dispositivo controllare la corrispondenza tra supporto fisico, margine, risoluzione e driver. Il server non effettua pairing Bluetooth.

## 0.1.7 · 2026123106

Il Magazzino apre l’elenco, mostra i totali sull’intera ricerca e offre la selezione con anteprima su schermi ampi. Conservare la griglia, la gestione per categoria e lotto, la barra mobile e il pulsante di ingrandimento sulle immagini. Su Etichette verificare selezione, codice, rotolo, copie, condivisione condizionata alla compatibilità del browser e misure effettive dell’anteprima.

La correzione prospettica si applica alla copertina. Validare il quadrilatero sul server e limitare l’uscita a 1600 px. L’OCR legge lo scatto completo. Controllare le selezioni rapide, il ripristino e la conferma nella scheda prima di ogni scrittura. Mantenere aggiornati i tre manuali illustrati, i corrispondenti Markdown, le copertine fotografiche con i dati di versione e l’indice navigabile.

## 0.1.8 · 2026123107

Avvio su PostgreSQL con article_batches.location_id intero. Il blocco consultivo serializza i worker durante il cambio di colonna e il collegamento dei percorsi. Conservare legacy_location_id nel backup e nel ripristino. Provare due avvii, la chiave esterna numerica, le ubicazioni mancanti e il rollback su schema in conflitto con tests/test_location_upgrade.py. Verificare che il tag effettivo sia quello aggiornato anche con IfNotPresent. Conservare Secret, PVC e Ingress.

## 0.1.9 · 2026123108

PostgreSQL può contenere sia una chiave numerica sui lotti sia una rubrica precedente priva di norm. Verificare insieme le due tabelle. La migrazione condizionale 0.1.9-001 conserva legacy_locations e i vincoli storici, importa le ubicazioni e ricollega i lotti prima del recupero per percorso. Provare due avvii dell’immagine con il database temporaneo di CI. Verificare anche la rubrica senza lotti e gli UID già distribuiti. Per le colonne storiche usare un backup PostgreSQL completo.

Per verificare le tabelle storiche usare tests/fixtures/legacy_places.sql su uno schema temporaneo. La rubrica usa place come nome e conserva position, notes e il codice storico in legacy_qr. Ricontrollare il lettore dopo una rinomina e un ripristino. Un QR duplicato deve risultare ambiguo. I precedenti ID numerici sono riservati alla ricerca esplicita di ubicazioni e ai relativi collegamenti.

## 0.1.10 · 2026123109

Verificare il primo carico da Modifica giacenza oltre all’inserimento da Aggiungi batch. Il lotto ha il proprio numero. Per l’ubicazione leggere il percorso dalla rubrica tramite UID. Assegnare manualmente i lotti privi di collegamento certo. Il lettore risolve barcode articolo, PN, codici importati, lotti e seriali. Per più proprietari chiedere la selezione. Lo scarico usa la revisione letta e conserva i seriali rimanenti nella stessa transazione della quantità. Gestione categorie supporta anche la creazione in linea. Prove riproducibili in docs/RC.md.

## 0.1.11 · 2026123110

- L’accesso apre la Panoramica. Usare `/articles` per il catalogo. I grafici contano una volta ciascun articolo e separano gli importi per valuta.
- Le categorie sono univoche sotto la stessa categoria superiore. Usare gli ID e mostrare i percorsi interi. Nella scheda aprire Modifica categorie per sostituire o aggiungere percorsi, anche creandoli sul momento. Verificare le assegnazioni prima di salvare.
- I plugin linguistici inclusi sono cataloghi JSON locali. Tradurre le voci web con `tr` e mantenere intatti identificativi, valori dei moduli e dati del magazzino. La scelta individuale prevale sulla lingua del sito. Impostare Auto da Admin → Plugin per seguire le preferenze del browser.
- Verificare gli aggiornamenti su un ripristino isolato e controllare che le associazioni precedenti sopravvivano alla migrazione 0.1.11-001.

## 0.1.12 · 2027010101

- Importazione esplicita da Lettore con Amazon.it e sei plugin facoltativi. Il server riconosce le foto localmente. Ricerca e importazione usano solo il catalogo scelto, con identificativi verificati o scelta dell’operatore. Prove ripetibili con pagine sintetiche. Le pagine reali possono cambiare o richiedere l’intervento dell’utente.
- Scarico di più articoli e lotti in un’unica transazione dopo conferma. Selettore dei seriali e conteggio separato dei pezzi privi di seriale. Le rettifiche manuali in diminuzione richiedono conferma. Trasferimento con destinazione da QR, Code 128 o elenco.
- La migrazione 0.1.12-001 aggiunge purchase_url alle giacenze. I suggerimenti considerano la frequenza e sono riservati a chi può scrivere. I lotti divisi conservano il riferimento. Verificare sempre il ripristino su un ambiente separato.

## 0.1.13 · 2027010102

- Le etichette distribuiscono nome, riferimento e dettagli su più righe. Se lo spazio è insufficiente anche con la dimensione minima, suggeriscono di aumentare il formato o ridurre i margini.
- PNG e anteprima usano almeno 600 dpi con antialiasing sui caratteri. Sulla B3S da 203 dpi un rotolo da 50 × 30 mm produce 1200 × 720 px a 609 dpi. PDF e ZPL mantengono la griglia della stampante. Verificare sempre una prova fisica sul rotolo effettivo.

## 0.1.14 · 2027010103

- Da Articoli si selezionano più schede per aggiungere, sostituire o rimuovere categorie. Ricerca estesa ai percorsi, con prefissi categoria: e ubicazione: e varianti nelle quattro lingue.
- Sposta giacenze accetta più lotti anche con quantità parziali e seriali. Le selezioni sono limitate alla pagina e a 200 voci per operazione. Verificare sempre destinazione e residui. La conferma è vincolata al riepilogo dello stesso operatore.
- Il Lettore evidenzia Scatta foto. Le risorse CSS e JavaScript includono la build. Verificare con tests/test_bulk.py e scripts/browser_bulk.py su un ambiente isolato.

## 0.1.15 · 2027010104

- In Admin → Plugin → Strumenti di magazzino gestire separatamente i 14 moduli. La migrazione 0.1.15-001 introduce work_records. Includere il database nel backup e verificare il ripristino isolato. I pesi in .voice richiedono reinstallazione su volume nuovo.
- Per la dettatura abilitare Ricerca vocale e installare Base da Apri → Whisper · CPU. Controllare HTTPS e permesso del microfono. L’eventuale SO_VOICE_URL ha precedenza. Per leggere le disponibilità usare Risposta parlata e una voce locale. Controllare la trascrizione e confermare manualmente ogni operazione.
- La quantità posseduta è la somma di magazzino, uso e prestito. I pezzi prenotati per i kit sono già in magazzino. Registrare rientri, scarichi e assegnazioni per lotto e seriale. Controllare le rettifiche della conta prima della conferma.
- Verificare anche la ricerca parametrica e semantica, i promemoria, la mappa, le luci e la proposta da documento con dati di prova. Contratti dei servizi nel README. Casi riproducibili in tests/test_workshop.py e scripts/browser_workshop.py.

## 0.1.16 · 2027010105

- Da una scheda articolo aprire Modifica categorie e poi + Nuova categoria. In Categoria superiore scegliere il percorso completo oppure lasciare Nessuna per creare una categoria principale. Premere Crea e seleziona e poi Salva categorie.
- Il filtro delle caselle non limita il menu delle categorie superiori. Riutilizzare _category_options.html nella scheda, nella modifica multipla e nell’inserimento. Verificare anche i nomi uguali sotto radici diverse con tests/test_overview_languages.py e scripts/browser_bulk.py. Nessuna nuova migrazione.

## 0.1.17 · 2027010106

- In elenco e griglia selezionare la casella o il bordo della sua etichetta. Il trattino su Seleziona pagina indica una selezione parziale. Il microfono apre Ricerca vocale e resta nel campo di ricerca anche su telefono. La dettatura si avvia nella pagina dedicata.
- Nei Plugin verificare che la scheda appena aggiornata mantenga la posizione e riporti la risposta del server. Verificare anche sezioni espandibili e salvataggio dei provider. Il ripristino usa la memoria di sessione della scheda e non salva il contenuto dei campi. Con sessionStorage bloccato resta la navigazione standard del browser. Verifiche in scripts/browser_bulk.py e scripts/browser_workshop.py.

## 0.1.18 · 2027010107

Magazzino AR e 3D Mapper sono moduli indipendenti in Admin → Plugin. Il primo legge QR nel browser con consenso, risolve anche codici da lettore e mostra dati per ubicazione. Il secondo gestisce edifici, piani a quota reale, stanze, scaffali e punti. La mappa condivisa è un record con revisione. Solo gli amministratori possono salvarla. Il worker integrato converte la griglia ed esporta GLB nello stesso container. Il contratto per futuri client nativi è in docs/spatial-api.md. La foto stima i punti solo su un fronte di misure note.

I backup comprendono sorgenti applicativi, plugin e pacchetti dichiarativi conservati, documenti, mappe e dati locali di conoscenza. I pesi ufficiali sono identificati da catalogo e impronta. Dopo lo staging il supervisore dell’immagine li recupera senza bloccare il web. Verificare Admin → Backup per eventuali sostituzioni. Conservare separatamente chiave principale, manifest, sistemi esterni e segreti. Nessuna nuova tabella o modifica ai PVC.

## 0.1.19 · 2027010108

- App con interfaccia server su HTTPS per Android, iPhone e iPad. I client aggiungono lettore nativo e misure con RoomPlan o ARCore. Servono connessione e test fisici per qualificare gli apparati. Le prove CI producono APK, AAB e build iOS con progetto Xcode. Nessuna firma di distribuzione.
- Login locale e LDAP con consenso facoltativo per 7, 30 o 90 giorni su cookie Secure. Verifica del token per richiesta e revoca in Profilo. Evitare di esportare autorizzazioni e sessioni nei backup. Mantenere i test su entrambi i database, lingue e browser.
- Modello XR su browser compatibili, volumi, quantità mappate e stima stereo assistita. Fotogrammi ridotti solo con consenso, niente salvataggio automatico. Worker condiviso nello stesso pod. Vedi docs/spatial-api.md e docs/RC.md.

## 0.1.20 · 2027010109

- Il Lettore accetta PN compatti da 3 a 80 caratteri con almeno una cifra su eBay, AliExpress, ePRICE, RS Online, Mouser, Farnell e Amazon.it. Per Amazon è necessario amazon_it. Le API GTIN non ricevono il PN.
- Una ricerca interroga solo il negozio scelto. Cambiando negozio si conserva il codice. Mostrare l’esito vicino al comando di lettura e offrire la ricerca nel browser con verifica della scheda.
- Confermare ogni importazione PN. Rifiutare MPN discordanti e conservare l’originale insieme all’eventuale GTIN. Evitare duplicati e modifiche a giacenze preesistenti. Le prove con risposte simulate non certificano la disponibilità dei cataloghi.

## 0.1.21 · 2027010110

- Abilitazione API distinta dal plugin. Credenziali in Provider lookup per eBay, AliExpress, Mouser, Farnell e Amazon SP-API. Solo per PN nel catalogo scelto. Non registrare segreti o URL API con chiavi. Ogni anteprima richiede conferma entro dieci minuti.
- Il Lettore prova i profili EAN dopo il fallimento dei simboli e richiede conferma. La stima stereo accetta known_width e indica dispersione in pixel. ARCore usa più fotogrammi e RoomPlan considera l’orientamento di tutte le pareti.
- Per la firma locale consultare mobile/README.md. Le chiavi reali restano esterne. Mantenere separati prove CI, verifiche fisiche, pubblicazione Docker Hub e invii agli store.

## 0.1.22 · 2027010111

- Migrazione transazionale del magazzino esistente in Default, rinominabile, con assegnazioni iniziali per i soli utenti preesistenti. Nuovi reader e writer senza accesso fino all’assegnazione esplicita. Revoca verificata su ogni richiesta anche da dispositivo.
- Selettore per sessione e controllo delle schede aperte. Ubicazioni con edificio, piano, stanza e posizione. Archiviazione reversibile con rimozione delle assegnazioni.
- Identificazione esatta tramite codice principale normalizzato. Riutilizzo esplicito di nome, produttore, descrizione e foto principale, copia locale alla modifica. Nessuna copia di lotti, prezzi, documenti o ubicazioni esterni. Controllare i campi condivisibili prima della migrazione.
- Backup e ripristino comprendono tutti i magazzini. Non eseguire contemporaneamente worker precedenti e nuovi. Prima di tornare alla 0.1.21 ripristinare insieme database e upload dalla copia precedente.

## 0.1.23 · 2027010112

- Demo iOS isolata in memoria. Il server reale richiede sempre HTTPS e credenziali valide.
- Job iOS senza credenziali. Il job protetto TestFlight accetta solo main approvato dal proprietario, con archivio verificato e profilo automatico. Seguire mobile/ios/TESTFLIGHT.md. Confermare a parte l’elaborazione Apple e l’accesso del gruppo.
- Nessun invio pubblico o aggiornamento del cluster. Il riferimento server pubblicato rimane 0.1.22 fino a verifica di un nuovo rilascio Docker Hub.

## 0.1.24 · 2027010113

- Su Android, iPhone e iPad mantenere disponibili Prova la demo e Manuali e informazioni alla richiesta del server, senza autenticazione. La demo conserva soltanto in memoria gli esempi dei due magazzini. Versione e build provengono dal pacchetto installato.
- Manuali pubblici in italiano per app, utente, amministratore e produzione AgID. Aggiornare insieme Markdown e PDF. Generare le pagine con scripts/build_manuals.py, eseguire i controlli in docs/RC.md e verificare la navigazione a 360 e 1280 pixel.
- La pubblicazione GitHub Pages richiede undici controlli superati su main. La beta interna è soggetta ad approvazione separata su apple-testflight. La 0.1.24 (69.1) è stata caricata su TestFlight interno. Per la pubblicazione Docker seguire docs/RC.md e verificare il digest di 0.1.24 e latest. Confermata la stampa dei PNG su B3S. Dopo la 69.1 usare Xcode e SDK iOS 27 o successivi per compilazione e invio, mantenendo la compatibilità da iOS 16. Il client delega HTTPS a iOS. Ricontrollare la dichiarazione di conformità in Info.plist quando cambiano funzioni crittografiche o dipendenze.

## Interfaccia mobile e documentazione illustrata

- Server Setup consente la scelta della lingua anche prima del login. La demo dei due client usa i template del catalogo, dell’inventario e della panoramica della stessa revisione. Rigenerare le risorse con mobile/text.py e provare i totali con scripts/browser_offline.py.
- Ricontrollare il simbolo dei cassetti in PNG e nelle icone iOS compilate. Su Android verificare l’icona adattiva e il livello monocromatico.
- Mantenere le immagini pubbliche dei manuali prive di dati personali. Le schermate mobili si rigenerano nella CI con dati di esempio. Le altre figure derivano dai PDF di progetto.


## 0.1.25 · 2027010201

### Imposta il limite della cronologia

In **Admin → 3D Mapper** indica quante revisioni precedenti conservare per ciascun magazzino. Il valore iniziale è 10 oltre alla mappa attiva. Sono ammessi valori da 0 a 100. Con 0 disattivi lo storico. Abbassare il limite elimina subito le versioni eccedenti in tutti i magazzini dopo la conferma. Prima della riduzione esegui un backup completo.

Il backup completo include la mappa, lo storico, le assegnazioni, le anagrafiche, i documenti, i campioni fotografici e i rilievi originali di ciascun magazzino, anche con plugin disabilitati. Ripristina la copia in un ambiente separato e verifica una revisione, una foto e una scheda con allegato. I file GLB e JSON della vista corrente servono per lo scambio. Il limite per richiesta della mappa è 512 KiB. Ogni magazzino conserva fino a 100 rilievi originali, rimovibili singolarmente. La cancellazione dalla mappa non elimina le copie nei rilievi, nello storico o nei backup.

### Cerca un articolo e registra un destinatario

Digita una parte del nome o del codice nel campo Articolo. Tocca il suggerimento o usa le frecce e Invio. Verifica codice e lotto prima di confermare. In **In uso**, **Prestiti e rientri** e **Kit e progetti** comincia a scrivere il nome o il riferimento del destinatario. Seleziona la scheda corretta. Se manca, inserisci il nome e apri **Nuova anagrafica** nello stesso modulo. Per distinguere due omonimi usa **Crea un omonimo** e indica un riferimento univoco.

Da **Anagrafica destinatari** puoi rivedere lo storico anche dopo il rientro, modificare i recapiti, caricare o rimuovere allegati PDF, JPG e PNG. Ogni scheda ammette 20 file da 5 MiB. Usa **Collega storico** per recuperare una vecchia denominazione dopo aver verificato che appartenga a una sola destinazione. L’amministratore può cancellare la scheda su richiesta. I movimenti restano registrati senza il collegamento al destinatario.

### Verifica gli aggiornamenti

L’avviso in alto appare agli amministratori sul server e nelle app collegate. Aprilo per confrontare versione attuale e proposta. In **Admin → Plugin → Catalogo GitHub** premi **Aggiorna catalogo** per forzare il controllo. Di norma il server riutilizza il catalogo per un’ora. In assenza di rete considera la data dell’ultima verifica.

Usa **Aggiorna alla** per un pacchetto compatibile. Il server controlla versione e integrità del pacchetto dichiarativo, conserva la versione precedente per il recupero e mantiene lo stato di attivazione. I moduli integrati e gli aggiornamenti incompatibili richiedono una versione del server adatta. Per questi segui la procedura di aggiornamento del server.

## 0.1.26 · 2027010202

Verificare la stessa mappa prima dal telefono e poi in una seconda sessione desktop. Controllare che la rinomina conservi il nome al nuovo rilievo e che la conversione in scaffale mantenga posa, quote e ripiani. Provare traslazione, selezione dei nomi e zoom ottico anche in modalità realistica. Controllare il riordino per utente e per magazzino e il doppio tocco nel client collegato. Conservare separati i controlli in browser e quelli su sensori fisici.
