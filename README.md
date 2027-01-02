# Store Organizer

Store Organizer **0.1.26** (build **2027010202**) manages inventory with Flask and Gunicorn. Open **Admin → Intelligenza artificiale** to install an optional CPU vision model in the existing Linux amd64 container or configure a remote provider. The embedded runtime ships in the image. Verified model files download separately to persistent storage. OCR, barcode and QR recognition work offline without weights.

## Maps and workshop tools in 0.1.26

Save the map after merging a phone scan. Open the same warehouse in a desktop browser to view it or continue editing as an administrator. In plan view pick a type and drag it onto the floor. Convert a detection to a rack with 1–16 levels or back to furniture. Rename without locking its measurements. Pan with two fingers, Shift-drag or the on-screen arrows. Use Names for individual labels. Ray tracing now zooms optically and has separate controls for moving through the room.

Reorder the photographic workshop tiles with their handles or the keyboard. The server remembers each user's order per warehouse.

## Room scans and assignments

Use 3D Mapper to capture, merge, edit and navigate measured rooms. The default history keeps ten previous maps per warehouse. Admin → 3D Mapper changes retention. See the [API](docs/spatial-api.md) and [mobile guide](docs/mobile_guide.md) for capture, photo consent and accuracy limits. Full backups include scans, material samples, history and destination records with attachments.

Search by name or code in workshop forms. Use the shared destination directory for loans, equipment and kits. Administrators can remove identifying details while preserving quantities and movements. Connected administrators see compatible GitHub plugin updates and server requirements. Confirm installations in Admin → Plugins.

The [approved application icon](app/static/img/store.jpg) is the common source for native apps, web, offline mode, manuals and future desktop clients. The small web rendition is store.webp.

## Android, iPhone and iPad in 0.1.26

At the HTTPS prompt choose **Try demo** for an offline, disposable inventory. Filter by USB-C-2M, change warehouses and adjust lot quantities. The real server settings stay unchanged. Choose **Manuals and info** for the installed version and build, author, GitHub project and four guides before signing in. The links open in the system browser.

[Mobile guide](https://desalvo.github.io/store-organizer/manuali/app/) · [All HTML manuals](https://desalvo.github.io/store-organizer/manuali/) · [Mobile PDF](docs/mobile_guide.pdf) · [Build and test](mobile/README.md)

## Internal iPhone and iPad beta in 0.1.26

Choose **Try demo** from **Server Setup** to search two sample warehouses and adjust lot quantities in memory. Exit to discard the sample. Live data still requires a trusted server. The [TestFlight guide](mobile/ios/TESTFLIGHT.md) covers the protected environment, credential handling and explicit approval for each internal build. No App Store review request is made.

## Docker Hub

The [image tags](https://hub.docker.com/r/desalvo/store-organizer/tags) for the 0.1.26 server are `desalvo/store-organizer:0.1.26` and `latest` on Linux amd64. Verify the [publication job](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml) and both digests before upgrading. The chart and Kustomize pin 0.1.26.

## Multiple warehouses in 0.1.22

Back up the database and uploaded files together before upgrading. Keep older workers stopped during migration. The first inventory becomes **Default**, including existing users, locations, printed shelf IDs and lots. Use **Admin → Warehouses** to rename it, add warehouses or archive and restore them. Archiving revokes assignments. At least one warehouse must stay active. Restore the pre-upgrade backup before running an older server.

Admins manage all warehouses. New readers and writers, including LDAP and OIDC accounts, need an explicit assignment under **Warehouses → Assignments**. Save each user's row separately. Clear all boxes to revoke access. Readers retain read-only access. Writers retain the usual operational permissions. The server verifies assignments on every request. Choose a warehouse and press **Open** before scanning, importing or reporting. Reopen stale forms after switching. Each location can have a building, floor, room and position.

Entering an exact primary code already in another active warehouse prompts a writer to reuse the existing card or create an independent item. The comparison ignores separators and case. A match exposes the name and manufacturer, without identifying the source warehouse. Reuse shares only name, manufacturer, description and main image. Treat these fields as a common catalogue across warehouses. Local edits detach the card. Inventory changes keep the link. Prices, notes on lots, serials, quantities, locations, history, maps, documents and access remain separate. Complete backups include all warehouses, including archived ones.

## Catalogue APIs and measurement in 0.1.21

Under **Admin → Provider lookup**, enable PN lookup separately for a configured, enabled shop. Supported adapters include [eBay Browse](https://developer.ebay.com/api-docs/buy/browse/resources/item_summary/methods/search), [AliExpress Affiliate](https://open.aliexpress.com/), [Mouser Search](https://www.mouser.com/api-search/), [Farnell element14](https://partner.element14.com/search_api/Request_URL) and [Amazon SP-API](https://developer-docs.amazon.com/sp-api/reference/searchcatalogitems). Each service needs its own authorized account and may charge for use. Protect the configuration database and its backups. No API credentials ship with the application. Public search remains available on all seven shops when API access is absent or fails.

Each API preview expires in ten minutes. Check the listing, variant, packaging and observed price before importing. A keyword match alone cannot validate a part. An EAN recovered from a defocused photo also requires review. The [stereo worker](docs/spatial-api.md) accepts an optional measured wall width and checks correspondence in both directions. See [mobile builds and local signing](mobile/README.md).

## Reading part numbers in 0.1.20

Enable a shop in **Admin → Plugins**. In **Reader**, choose **Import from** eBay, AliExpress, RS Online, ePRICE, Mouser, Farnell or Amazon.it. Type a part number such as `32013-003500-100-RS` or scan it, then read the code. Switching shops keeps the code. Only the selected shop is queried. Review the listing before confirming. The reader rejects conflicting manufacturer numbers, stores the PN with its punctuation and opens an existing article instead of creating a duplicate. New articles start with zero stock.

If a site requires JavaScript, blocks automated requests or returns no usable result, open the catalogue search in your browser and paste a public product URL for verification. A page that still cannot be read requires manual entry. Amazon PN searches require `amazon_it`. Only the separate SP-API option in 0.1.22 enables keyword queries. Keepa receives no PN. Plain numeric GTINs still require a valid check digit.

## Server-backed mobile clients in 0.1.19

Enter your HTTPS server origin on [Android, iPhone or iPad](mobile/README.md). Sign in to the server and choose a session or an optional 7, 30 or 90 day device login on the local/LDAP form with secure cookies. Revoke a lost device in **Profile → Authorized devices**. Logout ends the device grant. Credentials are excluded from backups. Keep the regular web interface for desktop and browser use. The mobile clients use the same live site and add native barcode scanning, RoomPlan on supported Apple hardware and guided ARCore measurements on supported Android devices. There is no offline replica.

3D Mapper adds mapped inventory counts, gross volume, shelf dimensions and an immersive miniature on compatible WebXR browsers. Enable the integrated worker to estimate a rectangular room from two parallel photos with known camera shift and field of view. Review and correct dimensions before applying and saving. See [measurements and API limits](docs/spatial-api.md). The optional worker shares the existing app container.

## Spatial tools and recovery in 0.1.18

Under **Admin → Plugins → Warehouse tools** enable Warehouse AR and 3D Mapper independently. Use HTTPS for live QR overlays. Only marker text leaves the browser. Choose a location manually or search for an item to see where it is stocked. In Mapper select a building, floor and room. Place shelving and QR points, review the draft, then save. Floor elevations are in metres, including basements. Mesh-free rectangular plans and front-on QR estimates need measurements. Native clients can submit normalized geometry through the [v1 API](docs/spatial-api.md).

Enable **Embedded 3D worker** for on-demand GLB export or a draft from the existing 2D grid. One bounded process runs inside the existing Linux application container. No new service, PVC, network port or GPU is required. The image also includes jsQR 1.4.0 from npm, with [Apache 2.0 license](app/static/vendor/jsqr/LICENSE) and trailing whitespace removed. No CDN is used.

The same ZIP format covers manual, scheduled, volume and S3 backups. It adds application sources, plugin packages, maps, model identities and local knowledge stores. Restore into an empty staging directory, then recover the database and volumes as documented in the [administrator guide](docs/admin_guide.md). Keep the original application secret, infrastructure configuration and external databases separately. Official weights are fetched again from the pinned catalog. Check **Admin → Backups** if retrieval fails. Pre-upgrade packages and files previously deleted cannot be recovered retrospectively.

## Selection and search in 0.1.17

In the item list, tap the space around a checkbox to select that row. A dash in the page checkbox means only some items are selected. When voice search is enabled, use the microphone at the right end of the search field. The shortcut stays inside the field on phones and desktops.

When a save returns to the same page, Store Organizer keeps the current section and scroll position in the browser tab. In Admin → Plugins the status message appears beside the updated plugin. Searches and links to a different destination keep their normal navigation.

## Parent categories in 0.1.16

In **Items → Edit categories → New category**, choose a parent by its full path or leave the first option selected to create a top-level category. Item details, bulk editing and new items share the same list. Searching the checkboxes leaves all parent paths available. Creating a category saves it immediately. Save the item selection to apply it.

## Workshop plugins in 0.1.15

Back up and test restore before upgrading. Migration `0.1.15-001` creates `work_records` on both database engines. In **Admin → Plugins → Warehouse tools** enable any of 14 bundled modules. All start disabled. Removing a module hides its controls and preserves its data. Close outstanding assignments and release reservations before disabling the corresponding plugin. See the [user guide](docs/user_guide.pdf#page=26) and [administrator guide](docs/admin_guide.pdf#page=43).

- **Voice search and spoken results** are separate. Open voice search as admin, scroll to Whisper · CPU and install Base (148 MB) for local transcription. Downloading Tiny, Base or Small verifies size and SHA-256. Backups record pinned model identities. The image supervisor restores the original weights after recovery. Use HTTPS, give the browser microphone permission and tap to record for up to 15 seconds. Edit the transcription or type instead. Spoken results use an installed local voice. A movement request opens a draft for manual review.
- **Parametric and semantic search** support category and location filters, named fields and units, missing specifications, local vocabulary and optional semantic ranking. Try “condensatori 100 µF almeno 25 V”. Define category fields as `C = µF` and item values as `C = 100 µF`. Administrators can add aliases, one pair per line, in voice search.
- **Guided counting** reads a location label and counts each lot. Leave unchecked lots blank, enter confirmed zeros explicitly and mark missing serials. Save and resume as the same operator. Clear a line to restart its serial scans. Recheck out-of-place items and stale quantities before applying corrections.
- **In use** keeps installed components in the owned total. **Loans and returns** also track a due date. Assign a lot, quantity, person or installation and serials. Return part or all to a chosen location. The same serial cannot be issued again while away. **Kits and projects** accept text or CSV (including KiCad MPN and Qty), calculate capacity, cost estimates and shortages, reserve and then consume selected stock. Verify proposed alternatives yourself.
- **Purchase documents** extract structured lines from CSV, text, text PDFs (first five pages) and photos. Review every proposed row and use an unambiguous product code, quantity, unit price and optional lot separated by semicolons. **Warranties** and **smart restocking** provide reminders. Set on-order quantities, minimum, target, lead time and pack size. **Price comparison** retains offers per currency. Purchases remain manual.
- **Warehouse maps** place locations on a 12 × 12 grid per room. **Find the drawer** triggers a light or MQTT topic through Home Assistant. The maintenance service attempts switch-off after 30 seconds and retries on failure. Configure an independent timeout at the device where required.

### Optional private services

All integrations below use POST. Leave URLs empty for local operation. Configure endpoints through Compose or the application Secret (`existingSecret` in Helm). Use private HTTPS endpoints, restrict egress, and supply corresponding `SO_*_TOKEN` bearer credentials only through protected configuration. Verify the receiving service’s retention policy before activation.

| Setting | Contract |
|---|---|
| `SO_VOICE_URL` | Overrides local transcription. Multipart `file`, `language` and `model` (`SO_VOICE_MODEL`, default `whisper-1`). Returns `{"text":"..."}`. Audio stays transient in Store Organizer. |
| `SO_EMBED_URL` | Semantic search sends the query and candidate texts as `input` lists with `model` (`SO_EMBED_MODEL`). Return `data` entries with `index` and `embedding`. |
| `SO_PRICE_URL` | Manual or daily refresh sends `{"codes":["RL012"]}`. Return `{"offers":[{"code":"RL012","price":"1.20","supplier":"A","currency":"EUR","url":"https://example.org/RL012"}]}`. |
| `SO_ALERT_URL` | Changed, nonempty summaries send `{"alerts":[["orders","RL012",5,""]]}` with type, code, amount and optional date. Include loans due within seven days and warranties within thirty. |
| `SO_HA_URL` | Home Assistant base URL. Configure a `light.*` entity or `mqtt:topic` in the plugin. Uses light services or MQTT publish with `ON` and `OFF`. |

## Bulk inventory changes in 0.1.14

Writers and admins can select items in list or grid view and add, replace or remove multiple category paths. Search by a name or path, or use `category:` and `location:` to narrow results. The Italian equivalents are `categoria:` and `ubicazione:`. The page selector only includes visible items.

Move selected batches from inventory, item or location details, or expand a selection of products into available batches. Review all source locations, select one destination manually or by scanning its label, and adjust quantities and serial numbers per batch. Confirmation rechecks the reviewed data and saves the group in one transaction. Partial moves preserve purchase details and link to source documents. The reader camera action has a white caption and camera icon.

## Readable labels in 0.1.13

Names, reference codes and details wrap over as many lines as needed. The layout fits the largest text it can and warns when the complete text would be too small. Preview, sharing, PNG downloads and ZIP files use the same anti-aliased lettering with solid barcode modules. Each printer dot spans an integer number of pixels at 600 dpi or above. On the B3S select 203 dpi and a 50 × 30 mm roll for a 1200 × 720 PNG at 609 dpi. PDF and ZPL retain native printer resolution and use the same wrapping rules.

## Barcode intake and stock movements in 0.1.12

Enable individual catalogues in **Admin → Plugins**. In the scanner, choose Amazon.it, ePRICE, AliExpress, RS Online, Farnell, Mouser or eBay and scan a valid GTIN with a keyboard reader or photo. The server decodes the photo locally and checks existing items first. A verified match creates an item with zero stock and a product link. Multiple or unverifiable candidates require review. Public sites can limit access. Use the browser search and a shared product link if necessary.

Use **Scarica giacenze** to scan multiple products, select lots and serial numbers and confirm the entire stock issue. In **Sposta giacenza**, scan the destination Code 128 or QR, check the selected path and confirm. Purchase documentation links are optional per lot. Suggestions rank matching URLs by frequency. Back up the database and volumes before upgrading.

## Panoramica, categorie e lingue nella 0.1.11

- Dopo l’accesso trovi disponibilità, movimenti degli ultimi sette giorni, ubicazioni, riordini e valori per valuta. Apri **Articoli** per il catalogo.
- La scheda di un articolo già salvato offre **Categorie → Modifica categorie**. Scegli i percorsi, crea le categorie mancanti e premi **Salva categorie**. Due rami possono avere lo stesso nome finale. Per le API usa gli identificativi delle categorie.
- **Admin → Plugin** gestisce italiano, inglese, francese e tedesco. **Auto** segue il browser. Con più lingue attive la scelta nella barra laterale vale per il singolo browser.
- Vedi il [manuale utente](docs/user_guide.pdf#page=23) e il [manuale amministratore](docs/admin_guide.pdf#page=40). Prima di aggiornare conserva e verifica un backup completo.

The new landing page shows stock, movements, locations and reorder priorities. Open **Items** to edit category assignments by full path. Manage the four bundled language packs and the default language under **Admin → Plugins**. Auto follows the browser. The sidebar selection overrides the default in that browser.

## Codici e giacenze nella 0.1.10

- Il codice principale rimane sulla scheda. **Barcode articolo** e **Barcode PN** sono facoltativi. Il Lettore riconosce anche lotti e seriali e propone le schede corrispondenti se un codice è condiviso.
- In **Modifica giacenza** puoi scegliere o creare l’ubicazione del primo lotto. Per un lotto senza posizione usa **Assegna ubicazione** e poi **Salva dati batch**. Il numero del lotto resta distinto dal percorso.
- Per lo scarico seleziona i seriali in uscita, controlla il residuo e salva. Per creare una categoria durante l’inserimento premi **+ Nuova categoria**. Puoi poi modificarla da **Gestione categorie**.
- Vedi il [manuale utente](docs/user_guide.pdf#page=22) e il [manuale amministratore](docs/admin_guide.pdf#page=39).

## Roll labels and printer profiles

Open **Etichette** or **Esporta etichetta** on an item, location or batch. Select a roll, check the preview and scan a proof in **Lettore**. The default is NIIMBOT B3S at 50 × 30 mm and 203 dpi. Import the high-resolution grayscale PNG into the NIIMBOT app and connect over Bluetooth from the phone. For Brother QL, DYMO LabelWriter and other printers use the actual-size PDF with the matching driver. Zebra-compatible printers can also use the raster ZPL download. Multiple images download as a numbered ZIP.

Choose QR, Data Matrix or Code 128. Custom dimensions use roll width then feed length, excluding any gap. The read-only workflow does not contact a printer or change stock. Confirm media and margins on the actual device. Native Python installs require Cairo and DejaVu Sans (Debian packages `libcairo2` and `fonts-dejavu-core`), included in the Docker image. See the [operator guide](docs/user_guide.md) for a step-by-step test.

## Live inventory, scanning and storage locations

Open **Inventario** for a filtered, timestamped count of items, batches and units, charted availability, cost by currency and a full CSV. **Lettore** supports USB, Bluetooth and Wi-Fi keyboard wedges with Enter or optional Tab, plus camera and gallery. Scan a local product, batch or shelf QR without invoking external providers. Intake is a separate writer action. Use **Sposta giacenza** to move an entire lot or select units and serials. Split lots preserve provenance and link to the original document archive.

**Ubicazioni** manages shelf identities, notes and printable SVG QR labels. **Produttori** searches profiles and can fill missing data from public sources. Full InvenTree import includes empty locations, manufacturer profiles and logos. Under **Nuovo articolo**, paste a public product link, review codes, price and images and save the source. Save a separate URL and record a new offer for each batch without changing its purchase cost. Login walls and dynamic pages can limit extraction. Nine optional integrations include Icecat, Open Library, three Open Facts catalogues, Go-UPC API, Amazon.it search, Amazon SP-API and Keepa.

## Recover existing InvenTree imports

Back up your database and volumes, then upgrade the server with the same mounts. In **Admin → Import InvenTree** choose **Inventario completo** and **Completa le precedenti importazioni**. Preview the stock units, locations, photo count and warnings. Confirm once. Existing lots, local product photos and previously received stock are protected. The full import also reads manufacturers, suppliers and technical parameters. The catalog-only API remains available.

The preview lists technical codes to replace. Product codes retain punctuation and use IPN, manufacturer MPN, supplier SKU, then commercial barcode, with INV followed by the part number as fallback. Both modes can copy same-origin images to local storage, including media references found in descriptions. Disable stock import to repair only product details and images.

## Product photographs

Click an item photo to enlarge it, then use the zoom buttons or **Adatta**. On a saved item, select **Modifica foto attuale** to reuse its local photo. Choose **Appiattisci** to correct perspective on one flat face. Adjust the four suggested corners with touch, mouse or arrow keys. This suspends the cutout. Choose **Usa anteprima**, then **Salva dati articolo**.

Camera and gallery open a side-by-side preview on mobile and desktop. Tap the product, toggle cutout or enhancement, choose the original or replace the shot. Save the article to keep the chosen JPEG. The label reader always sees the full frame. Preview processing runs on the application CPU without a vision provider or model download.

## Recover a PostgreSQL pod during a location upgrade

If startup fails on an integer `location_id` or a missing `locations.norm`, back up the full PostgreSQL database and persistent files first. Keep the existing volumes and settings. Set the image to `desalvo/store-organizer:0.1.26` in the existing deployment manager. Verify the running image, `/ready`, stock balances and shelf links.

The upgrade preserves the earlier directory as `legacy_locations` and integer batch keys in `legacy_location_id`. It imports `place`, `position`, `notes` and `qr_code`, including empty shelves. The reader resolves unambiguous old QR values locally. Batch links use the shelf number or the recorded path when a reference is missing or inconsistent. Review any unresolved assignments. The application archive restores the active directory and historical batch numbers. Keep a database backup for the original table and constraints.

## Aggiornamento dell’applicazione

Conserva i volumi, il Secret applicativo e l’Ingress. Dopo un backup verificato aggiorna l’immagine a `desalvo/store-organizer:0.1.26` con il gestore già in uso. Per il plugin interno controlla lo spazio su `/app/data` e la RAM del pod. Da **Admin → Intelligenza artificiale** scegli Q4 e premi **Installa e attiva**. Quando il motore è pronto usa **Prova il motore attivo**. Il [manuale amministratore](docs/admin_guide.md#plugin-ai-e-provider-esterni) spiega aggiornamento, rimozione e credenziali.

## Operations and reporting

Open **Statistiche** for dated stock and price charts, printable reports and CSV. **Documenti** keeps batch files independently of the original stock records. Admins can manage expiry, query and purge audit events, and schedule complete backups to mounted storage or S3. Open **Admin → Plugin** for the [GitHub catalogue](plugins/README.md) and four optional reports. Extensions are declarative and run only on compatible releases.

See the [brochure](docs/brochure.pdf), [operator guide](docs/user_guide.pdf) and [administrator guide](docs/admin_guide.pdf) for setup, retention and restore steps.

## Novità e documentazione

- **Magazzino** offre galleria fotografica, elenco compatto, filtri, schede con quantità per lotto e gestione per categoria. Foto e caratteri della grafica Archivio sono locali. I caratteri includono le rispettive licenze OFL in app/static/fonts.
- In **Magazzino → Leggi etichetta** aggiungi fino a quattro foto. Controlla testo OCR, barcode, QR, proposte e duplicati prima della conferma. La lettura distingue i seriali contrassegnati dal codice articolo e lascia le identificazioni incerte alla scelta dell’operatore. Ruota le foto, verifica GTIN, lotto e seriale GS1 oppure aggiungi un lotto a un articolo già presente. La foto della scheda si conserva solo su scelta esplicita.
- Per le foto sfocate il lettore cerca lo stesso EAN-13 in più sezioni e controlla la cifra finale. Quando compare l’avviso di recupero, confronta tutte le cifre con l’etichetta. In caso di letture discordanti di pari priorità seleziona il codice.
- Per l’analisi visiva facoltativa scegli il plugin CPU o un servizio esterno come Ollama, OpenAI, Claude o un endpoint multimodale compatibile. Per impostazione predefinita il server esegue soltanto la lettura locale. Il modello può proporre un nome. I codici, la marca, il modello, il lotto, i seriali e la descrizione ricavati solo dall’AI richiedono selezione esplicita.
- **Admin → Import InvenTree** recupera schede e immagini mancanti, ubicazioni, lotti e seriali. L’anteprima segnala le giacenze locali protette e i dati non disponibili. Conserva lo stesso URL di origine fra le importazioni.
- Cerca nelle categorie per percorso o nel registro dei produttori per nome. Apri **Vedi articoli** per filtrare il magazzino. Dalla scheda puoi rettificare la giacenza o eliminare con conferma un articolo esaurito.
- [Manuale utente](docs/user_guide.pdf) e [manuale amministratore](docs/admin_guide.pdf) includono la procedura InvenTree, la verifica delle etichette e i limiti dell’importazione. Il manuale amministratore descrive anche come ripristinare il database.
- Per verificare ed estrarre un backup fidato in un percorso nuovo esegui `python -m app.restore_files backup.zip recupero`. Su PostgreSQL usa poi il comando dedicato descritto nel manuale.
- [Verifiche per 0.1.0](docs/RC.md) riporta i risultati sulle fotografie pubbliche e la procedura di prova con Qwen3-VL. Per riprendere lo sviluppo consulta [HANDOFF.md](HANDOFF.md).
- Prima di aggiornare un’installazione PostgreSQL precedente esegui un dump nativo. Il vecchio backup ZIP non conteneva il database PostgreSQL completo.

## Funzionalità

- Interfaccia web responsive.
- Campo unico per inserimento manuale o scansione barcode.
- Supporto ai barcode reader che funzionano come tastiera e inviano `Enter` a fine lettura.
- API REST per ricerca articolo, lista articoli, health check e reload catalogo.
- Catalogo locale in formato JSON o CSV.
- Esecuzione locale con gunicorn.
- Dockerfile e docker-compose inclusi.

## Avvio locale

Usa Python 3.12. Installa Tesseract con le lingue italiana e inglese. Su Debian e Ubuntu i pacchetti sono `tesseract-ocr`, `tesseract-ocr-ita` e `tesseract-ocr-eng`. L’immagine Docker li include. Per i test locali protetti usa credenziali iniziali uniche tramite le variabili d’ambiente.


```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
gunicorn -b 0.0.0.0:8000 wsgi:app
```

Aprire `http://localhost:8000`.

## Avvio con Docker Compose

```bash
docker compose -f docker-compose.yml -f docker-compose.build.yml up --build
```

L'applicazione sarà disponibile su `http://localhost:8000`.

## Configurazione catalogo

Per impostazione predefinita viene usato `data/articles.json`.

È possibile indicare un catalogo diverso con la variabile:

```bash
SO_CATALOG_PATH=/percorso/catalogo.csv
```

Campi supportati:

- `barcode`
- `name`
- `produttore`
- `category`
- `price`
- `currency`
- `description`

## API

Gli endpoint applicativi richiedono la sessione. Per le scritture usa il token CSRF della pagina autenticata nell’header X-CSRFToken. La ricerca GET restituisce un’anteprima. Per registrare un risultato esterno usa POST allo stesso percorso. Anche il logout richiede POST.

- GET /ready verifica l’accesso al database.
- POST /api/articles/recognize accetta il campo multipart photos ripetuto e, facoltativamente, vision=1.
- POST /api/articles/from-label crea una scheda verificata. Un codice esistente restituisce HTTP 409.
- POST /api/import/inventree accetta base_url, token e preview=1. Alla conferma invia revision ricevuta nell’anteprima al posto di preview. Usa lo stesso mode in entrambe le richieste. Con mode=new vengono create solo le schede nuove. I client esistenti conservano la modalità update e la possibilità di import diretto.
- Un aggiornamento della quantità su un articolo con più batch restituisce HTTP 409. Aggiorna il singolo lotto.


### Health check

```bash
GET /health
```

### Lista articoli

```bash
GET /api/articles
```

### Ricerca articolo

```bash
GET /api/articles/<barcode>
```

### Ricarica catalogo

```bash
POST /api/reload
```

## Test rapido

Barcode dimostrativi inclusi:

- `8000500310427`
- `1234567890128`
- `9780201379624`

## Aggiornamento: sottocategorie e batch di giacenza

Le categorie supportano ora una relazione padre/figlio: una categoria può avere sottocategorie e può essere eliminata solo quando non contiene articoli associati e non contiene sottocategorie. Gli articoli possono continuare ad avere più categorie.

La quantità di ogni articolo è gestita tramite batch. Ogni batch ha un ID generato, una data, una quantità, eventuali seriali o identificativi degli articoli in giacenza e note. La pagina articolo mostra il totale dei batch e il dettaglio di ogni batch. Cliccando sulla data del batch si apre la pagina di dettaglio batch.

La pagina batch mostra riepilogo, seriali, QR code del batch e documenti associati. I documenti caricabili sono PDF, JPG, JPEG e PNG e vengono salvati nel volume persistente degli upload. Il QR contiene il valore `STORE-ORGANIZER-BATCH:<ID_BATCH>`.

## Aggiornamento: conferma assistita produttore e ricerca più fluida

Quando si inserisce una nuova produttore dalla form manuale articolo, Store Organizer può avviare una ricerca assistita su Google per individuare possibili URL della produttore. Se vengono trovati candidati, l'utente sceglie quale link confermare; l'applicazione registra nel database la URL confermata e prova a estrarre automaticamente un logo/immagine dal sito selezionato. Se non ci sono risultati o l'utente preferisce non usare un candidato, è possibile compilare manualmente URL produttore e URL logo.

In **Filtri** inserisci il valore in **Quantità maggiore di**. Il conteggio di anteprima riguarda la pagina corrente. Premi **Applica filtri** per interrogare l’intero inventario.

## Aggiornamento: pagine dedicate per ricerca e classificazioni

La pagina principale ora mostra direttamente solo l'inventario degli articoli esistenti. La ricerca/registrazione di nuovi articoli è stata spostata nella voce di menu “Nuovo articolo”. La gestione delle categorie e sottocategorie è stata spostata nella voce “Classificazioni”, dove la sezione di classificazione è collassabile.

### Ricerca per nome con rilevamento EAN/GTIN

Nella pagina `Nuovo articolo`, la ricerca per nome può tentare di individuare codici EAN, GTIN, UPC o ISBN nella pagina risultati Google e, se abilitato, in un numero limitato di pagine candidate. Quando viene trovato un codice valido, Store Organizer lo usa automaticamente con i provider barcode abilitati e salva l'articolo nel database locale se il lookup ha successo.

La funzione è configurabile da `Admin -> Provider lookup -> Google Web Search` tramite:

- `provider.google_web.extract_ean_enabled`
- `provider.google_web.max_result_pages`

### Batch modificabili e dati del produttore

I batch di giacenza sono modificabili da dettaglio batch; la quantità è modificabile anche dalla lista `Articoli`. In `Admin -> Articoli` è disponibile l'opzione `articles.delete_zero_quantity_batches` per eliminare automaticamente i batch salvati con quantità 0.

La pagina di dettaglio produttore permette agli utenti con permessi di scrittura di aggiornare URL ufficiale e logo della produttore tramite ricerca web assistita.

### Modifica descrittiva articoli e scroll categorie

Dal dettaglio articolo è possibile aggiornare nome, descrizione e fotografia/URL immagine del prodotto. Le modifiche alle categorie dalla lista articoli preservano la posizione di scroll dopo il reload.

### Permessi SQLite in Docker

L'entrypoint Docker prepara `/app/data`, `/app/uploads` e, se si usa SQLite, il file `SO_DB_PATH` prima di avviare l'applicazione come utente non privilegiato. Questo evita errori come `permission denied: /app/data/store_organizer.sqlite3` su volumi appena creati o inizializzati con ownership non corretta.

## Aggiornamento: produttori, tag batch e paginazione semplificata

L'interfaccia usa ora il termine **produttore** al posto di **marca**. Gli utenti Writer e Admin possono gestire i produttori dal menu **Produttori**, aggiungendo o modificando nome, URL ufficiale, logo/immagine e URL sorgente. Un produttore associato ad articoli non viene eliminato finché gli articoli collegati non vengono modificati.

Ogni batch di un articolo è identificato dalla data del batch e, opzionalmente, da un **tag (opzionale)** specificabile in fase di creazione o modifica. I batch possono essere eliminati singolarmente dagli utenti Writer e Admin; dopo l'eliminazione la quantità totale dell'articolo viene ricalcolata automaticamente.

I controlli di paginazione di categorie e articoli per categoria sono stati semplificati: le caselle accettano direttamente un numero da 1 a 100 e propongono i valori 10, 50 e 100 senza una casella separata per il valore personalizzato.

## Aggiornamento: home, import amministrativo e ricerca categorie

Il logo riporta al magazzino. Gli utenti Writer e Admin possono premere **Nuovo articolo** per cercare un codice.

La ricerca degli articoli considera anche le categorie, le descrizioni delle categorie e la categoria padre delle sottocategorie, così un articolo può essere trovato cercando la classificazione a cui appartiene.

La voce **Import InvenTree** è stata spostata nel menu **Admin** ed è disponibile agli amministratori quando il plugin InvenTree è attivo.

Quando dalla pagina **Articoli** viene modificata la quantità di un batch, Store Organizer salva la posizione di scorrimento e riapre automaticamente la sezione categoria che contiene l'articolo dopo il reload.

## Aggiornamento: modifica manuale URL e logo produttore

Nella pagina di dettaglio di ogni produttore, gli utenti Writer e Admin possono ora aggiornare manualmente la **URL ufficiale**, la **URL sorgente** e la **URL del logo/immagine** del produttore. Il salvataggio aggiorna anche l'immagine del produttore visualizzata nella lista degli articoli collegati. Rimane disponibile anche l'aggiornamento assistito da web tramite il plugin Google Web Search, quando abilitato.

## Aggiornamento: classificazioni nel menu principale e categorie ad albero

Apri **Gestione categorie** nel menu principale. La pagina di gestione categorie mostra ora una struttura ad albero: le sottocategorie sono visualizzate all'interno della categoria padre, in sezioni collassabili. La pagina include una ricerca dedicata per trovare rapidamente categorie e sottocategorie da aggiornare o eliminare.

L'eliminazione di una categoria richiede sempre conferma. Se viene eliminata una categoria padre, vengono eliminate anche le sottocategorie figlie. Gli articoli non vengono cancellati; vengono rimosse solo le associazioni alle categorie eliminate e, se un articolo resta senza categorie, viene assegnato automaticamente a **Senza categoria**.

## Aggiornamento: tag batch e azioni compatte

Il campo precedentemente usato come identificativo opzionale del batch è ora denominato **tag (opzionale)**. Nella lista degli articoli ogni batch mostra sempre la data e, quando presente, anche il tag. I pulsanti **Salva** ed **Elimina** dei batch sono disposti verticalmente e con altezza ridotta per rendere più compatta la lista.

## Aggiornamento: loghi produttori locali e menu Articoli

Quando si salva o aggiorna il logo di un produttore tramite URL, Store Organizer scarica sempre l'immagine nell'area upload locale dell'applicazione (`uploads/producer_logos`) e registra nel database l'URL locale servito dall'app. I backup completi includono l'intera directory degli upload, quindi includono anche i loghi produttore copiati localmente.

Nelle pagine dei produttori e nella pagina dettaglio produttore è possibile anche caricare direttamente un file immagine logo (PNG, JPG/JPEG, SVG, WebP o GIF, massimo 5 MB). Dalla pagina dettaglio produttore è disponibile il comando per eliminare il logo del singolo produttore; l'associazione viene rimossa dagli articoli collegati e il file locale viene eliminato quando è un logo gestito dall'applicazione.

Il logo riporta al magazzino. Apri **Gestione categorie** dal menu principale.

## Aggiornamento: conteggi categoria padre

Nella pagina **Gestione categorie**, le categorie padre mostrano ora il numero totale di articoli associati direttamente alla categoria e a tutte le sottocategorie figlie. Quando utile, la pagina distingue anche gli articoli associati direttamente alla sola categoria padre.

## Correzione: rimozione tag batch

Il campo **Tag (opzionale)** dei batch può ora essere svuotato e salvato correttamente. L'aggiornamento della sola quantità del batch dalla lista articoli mantiene invece invariato il tag esistente.

## Aggiornamento: prezzo unitario di acquisto batch

Ogni batch può ora registrare un campo opzionale **Prezzo unitario di acquisto**. Il valore può essere inserito, modificato o rimosso lasciando vuoto il campo nella gestione del batch.

## Aggiornamento: provider UPC free aggiuntivi

Sono stati aggiunti provider pubblici/free aggiuntivi per la verifica di codici UPC/EAN/GTIN:

- **BarcodeFinder API**, provider JSON configurabile per lookup automatico quando disponibile.
- **BarcodeFinder Web**, link manuale al motore gratuito BarcodeFinder, senza chiave API.
- **ShoppingScraper GTIN Free**, link manuale al tool free per EAN/UPC/GTIN con quota pubblica limitata.
- **Dynamsoft UPC/EAN Lookup**, link manuale al tool gratuito UPC/EAN.

I provider manuali non fanno scraping e non registrano automaticamente dati: mostrano un link di verifica all'operatore. I provider automatici continuano a essere usati prima dei fallback manuali.

## Aggiornamento: fallback manuale e Barcode Lookup

Quando la ricerca web di un nuovo articolo tramite barcode, QR code o nome non restituisce dati sufficienti, gli utenti Writer/Admin vedono automaticamente la form di inserimento manuale del nuovo articolo. La form viene precompilata con il codice o il nome cercato e permette di registrare articolo, produttore, quantità iniziale e dati descrittivi senza cambiare pagina.

Il provider **Barcode Lookup** è visibile e configurabile da `Admin -> Provider lookup`. È un provider opzionale con chiave: può essere abilitato insieme agli altri provider UPC/EAN/GTIN e partecipa al lookup automatico quando l'utente cerca un codice.

## Aggiornamento: provider EAN aggiuntivi e interfaccia mobile

Sono stati aggiunti provider free/manuali aggiuntivi per codici EAN/UPC/GTIN:

- **EAN-Search.org**, link manuale al database EAN/GTIN/UPC/ISBN.
- **Scanbot EAN/UPC Lookup**, link manuale al tool gratuito per nome prodotto, produttore e immagine.
- **Verified by GS1**, link manuale al servizio GS1 per verifica GTIN/EAN/UPC.
- **Go-UPC Web**, link manuale di ricerca prodotto per EAN/UPC/ISBN.

Questi provider non fanno scraping e restituiscono link di verifica manuale quando non è disponibile una API automatica libera senza chiave.

L'interfaccia è stata ottimizzata per dispositivi mobili: menu più leggibile, controlli a larghezza piena, lista articoli visualizzata come schede invece che come tabella larga e gestione più comoda di batch, categorie e azioni su smartphone.


## Produzione e controlli di sicurezza

Per un deployment production-ready usare `.env.production.example` come base, impostare `SO_PRODUCTION=1`, generare un `SECRET_KEY` casuale di almeno 32 caratteri, impostare password robuste e mantenere CSRF attivo (`SO_DISABLE_CSRF=0`). In produzione l'applicazione rifiuta configurazioni con secret o password admin deboli.

Prima del rilascio eseguire:

```bash
pip install -r requirements.txt -r requirements-dev.txt
scripts/agid_security_check.sh
```

Lo script esegue compilazione Python, test applicativi, Bandit e `pip-audit`. `pip-audit` richiede accesso di rete verso gli indici/vulnerability database Python.

Gli upload dei loghi produttore sono limitati a immagini entro 5 MB; gli SVG vengono analizzati con parser XML sicuro e rifiutati se contengono doctype, entity, script, handler evento o URL attivi.


## Docker Compose: Docker Hub o build locale

Per default Docker Compose usa l'immagine pubblicata su Docker Hub:

```bash
docker compose up -d
```

L'immagine predefinita è `desalvo/store-organizer:latest` e può essere cambiata con `STORE_ORGANIZER_IMAGE`, ad esempio per usare un tag versionato o un registry privato.

Per costruire localmente l'immagine e usarla con la stessa configurazione:

```bash
docker compose -f docker-compose.yml -f docker-compose.build.yml up --build -d
```

Il file `docker-compose.build.yml` è un override dedicato: aggiunge la sezione `build` e tagga l'immagine come `${STORE_ORGANIZER_IMAGE:-desalvo/store-organizer:local}`.

## Helm · new installs and migration

The [Helm chart and wizard](charts/store-organizer/README.md) support fresh installations and migration from the standard Kustomize layout. The controller handles HTTPS and supplies the default certificate. Vision is optional. The wizard prepares an offline preview, then checks the selected cluster with read-only requests. Changes require explicit confirmation via `--apply`. Never add credentials to Helm values.

Con Python 3.9+, PyYAML e Helm puoi preparare una nuova installazione con `python3 scripts/helm-wizard.py`. Per migrare il profilo esistente segui la [guida operativa](charts/store-organizer/README.md) e prepara il piano in locale.

```bash
python3 scripts/helm-wizard.py --from-archive ~/store-organizer.tar.gz
python3 scripts/helm-wizard.py --check store-plan
```

La chart usa l’immagine 0.1.26. Con il wizard, `--vision` installa il modello nel pod dello store, `--vision-mode service` usa il servizio separato e `--vision-mode external` consente di scegliere il provider dalla GUI. Controlla la pubblicazione su Docker Hub prima del passaggio. Il wizard mantiene i PVC e il Secret precedenti. Usa un solo gestore per le stesse risorse.

## Kubernetes · Servizio AI separato facoltativo

Per aggiungere Qwen3-VL al Deployment esistente, leggi [requisiti e istruzioni](k8s/vision/README.md). Dal checkout aggiornato, dopo aver verificato il contesto:

```bash
kubectl config current-context
bash scripts/vision-k8s.sh enable store-organizer
bash scripts/vision-k8s.sh status store-organizer
```

Questa procedura mantiene l'immagine applicativa e i dati. Per tornare alla modalità locale esegui `bash scripts/vision-k8s.sh disable store-organizer`. L'overlay dichiarativo completo è `k8s/overlays/vision`.

## Kubernetes: Docker Hub o immagine locale

I manifest Kubernetes in `k8s/base/deployment.yaml` e `k8s/kustomization.yaml` usano `desalvo/store-organizer:0.1.26`. Per una nuova installazione esegui questi passaggi.

```bash
# Configurare prima il Secret a partire da k8s/secret.example.yaml
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -f k8s/secret.yaml
kubectl apply -k k8s
```

Per usare un tag diverso pubblicato su Docker Hub o su un registry privato:

```bash
cd k8s
kustomize edit set image desalvo/store-organizer=desalvo/store-organizer:<tag>
kubectl apply -k .
```

Per sviluppo locale con un'immagine costruita sul nodo/cluster locale:

```bash
docker build -t store-organizer:local .
kubectl apply -k k8s/overlays/local-build
```

Con cluster locali come kind o minikube, caricare prima l'immagine nel cluster se necessario. L'overlay `k8s/overlays/local-build` imposta `imagePullPolicy: Never` per evitare il pull dal registry.

## Aggiornamento: immagini articolo locali e verifica web manuale

Quando la ricerca di un articolo tramite nome non produce dati principali sufficienti, l'interfaccia mostra sempre i link di verifica per tutti i plugin di lookup abilitati, non solo Google, oltre alla form di inserimento manuale. In questo modo l'operatore può confrontare rapidamente i risultati dei provider configurati e verificare se dal web si ricavano informazioni utili prima di completare la scheda.

Quando un articolo viene registrato nel database locale, l'immagine prodotto indicata tramite URL viene scaricata nello storage dell'applicazione (`uploads/article_images`) e l'articolo punta alla copia locale. L'inserimento manuale permette anche di caricare direttamente un file immagine prodotto; anche in questo caso il file viene salvato nello storage applicativo.
