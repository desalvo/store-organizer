# Store Organizer · Verifiche prima della pubblicazione

## 0.1.26 · build 2027010202

- Merge a phone scan, rename a detection, rescan, convert it into a rotated rack and check its levels on desktop. Drag furniture into the plan. Check label filters, directional controls, ray zoom out, undo and rollback.
- Verify tool icons and order across reloads, users and warehouses. Try two quick taps in the connected client and test intentional pinch on the map. Include physical iOS and Android checks.
- Retain the 0.1.25 image and every older tag. Compare 0.1.26, latest and the tested main commit after all mandatory checks. Verify Pages and the separately protected internal TestFlight request. Leave the cluster untouched.

## 0.1.25 · build 2027010201

- Verify stock and contact permissions, serial returns, assignment editing and anonymisation. Use synthetic attachments. Check an update against a newer compatible GitHub catalogue fixture, including stale revisions.
- Run the workshop and spatial browser suites. Compare appearance and placement after two scans, edit handles, history restore and reset. Restore a complete backup including scans and photographs on SQLite and PostgreSQL.
- Test RoomPlan dimensions, capture opt-in, material registration, ARCore planes and full-screen exit on physical devices before relying on measurements. Check the drawer photograph on both launchers and in all guides.
- Preserve all historical Docker Hub tags. Before publication latest must match 0.1.24. After all eleven jobs pass, compare 0.1.25 and latest, the tested commit and OCI labels. Review the separate protected TestFlight request. No cluster deployment.

## 0.1.24 · build 2027010113

- Follow the [mobile guide](mobile_guide.md). On a clean launch check both entries without entering a server. Verify that L-201 edits affect only the second sample warehouse, closing the demo discards them, and the server field stays unchanged. Check creator, repository, version and build number on each platform. The Xcode simulator uses build 24. A TestFlight candidate uses the CI build number.
- Run the Android unit tests and API 35 emulator in the Android job. Run the iOS simulator checks and all existing archive, consent and signing safeguards. Verify camera and measurement behaviour separately on real hardware.
- For a local Pages build use Pandoc, Python 3.12 and Playwright with Chromium. From the repository root run the following in a shell.

```bash
python3 -m pip install -r mobile/offline/requirements.txt
python3 mobile/text.py
python3 scripts/browser_offline.py
site=$(mktemp -d)
python3 scripts/build_manuals.py "$site"
python3 scripts/check_manuals.py "$site"
python3 scripts/browser_manuals.py "$site"
```

- In repository Settings → Pages select GitHub Actions. Only a push to main of this repository can deploy. The site contains four complete manuals from public Markdown, the matching PDFs, reader assets, public photographs, screenshots, diagrams, tables and two indexes. The sample screenshots are regenerated from packaged HTML, with all external requests blocked. Run the browser script after changing the templates, CSS, translations or demo. Check the [live site](https://desalvo.github.io/store-organizer/manuali/) without login after all eleven required jobs. Apple approval is separate. A main push with `[dockerhub-0.1.24]` also requests publication of the tested server image after the eleven checks.
- Use the xcode-27 runner for the iOS job and protected export. Verify Xcode and iPhoneOS SDK 27 or later, inspect DTSDKName and DTXcode on the device app and archived candidate, and keep MinimumOSVersion at 16.0. Check the owner-approved internal upload independently of Docker Hub.
- Verify the boolean false for ITSAppUsesNonExemptEncryption in the built client and in the candidate archive. Re-evaluate the declaration when encryption usage changes. See [TestFlight](../mobile/ios/TESTFLIGHT.md).
- Before and after publishing, compare the numbered tags through 0.1.22 against their original digests. Check that 0.1.24 and latest resolve to the same image, with the tested Git revision, Linux amd64 and version 0.1.24. There was no Docker release of 0.1.23.
- The operator confirmed that PNG exports print correctly on a NIIMBOT B3S. Exact stock dimensions and a scan of the printed code remain separate field checks.
- The [0.1.23 baseline](https://github.com/desalvo/store-organizer/actions/runs/53207030042) passed ten required checks. Compare 278 SQLite tests, 293 PostgreSQL tests and all five reader sets against the scores below, including skipped and unread cases.

## 0.1.23 · build 2027010112

- In mobile/ios run `python3 check_release.py` and `python3 -m unittest -v check_testflight`. Synthetic tests cover the signed export policy, changed source, approvals, branch restrictions, malicious archive paths, versioning, manifest validation, missing credentials and simulated success and failure with key cleanup.
- On macOS generate the project and run the iOS job, including the device archive checks and XCUITest for HTTPS and sample warehouse isolation. Compare the candidate SHA-256 to the upstream job before any internal upload. No Apple account is needed to exercise these checks.
- Follow the [TestFlight runbook](../mobile/ios/TESTFLIGHT.md) for a separate, owner-approved internal test. Record the upload, Apple processing and installation separately. The preparation push reserves an empty environment and never uploads to Apple.
- The [0.1.22 baseline](https://github.com/desalvo/store-organizer/actions/runs/53168022688) passed all ten checks and Docker Hub. Compare 278 SQLite and 293 PostgreSQL tests, seven public catalogue probes and the five reader sets (199/0/15, 142/0/71, 138/0/27, 127/0/40, 46/0/9). Keep every labelled case. There is no scanner or database change in this cycle.

## 0.1.22 · build 2027010111

The [Android correction](https://github.com/desalvo/store-organizer/actions/runs/53163885598) passed the emulator and all server checks. Two queued macOS 15 jobs ended as cancelled with no executed steps. Docker Hub was skipped. The iOS job now selects a [standard macOS 26 runner](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) with the Intel pool on attempt two. The parsed workflow differs only in the runner selector. The deployment target, build flags, simulator test and all publication prerequisites remain unchanged.

The [initial run](https://github.com/desalvo/store-organizer/actions/runs/53163187577) passed all eight server checks. The APK launched but the emulator test failed to find the HTTPS input. The updated smoke test checks fresh XML for the exact app, control class, enabled state and initial HTTPS text. It checks crash logs and recovers foreground focus during system startup. Locally, seven synthetic UI fixtures and shell syntax passed. Require the complete new run before publication.

- Run `python -m pytest -q tests/test_warehouses.py tests/test_recovery.py tests/test_location_upgrade.py` on SQLite and with the CI PostgreSQL and legacy fixtures. Cover the initial Default inventory, stable shelf IDs, explicit grants, revocation on live sessions, stale forms, access to photos, local lots and documents, exact-code choices, CSV cancellation, shared storage, local edits and full restore.
- Run `python scripts/browser_warehouses.py` only on the disposable test installation after stock migration checks. It adds inventories at desktop and phone widths, cancels and then confirms reuse or an independent item. The previous version’s QR, reader and mapper suites remain enabled.
- Local sample upgrade from the previous release uses a named shelf, one seven-unit batch, a producer and a local writer. Verify both direct startup and staged backup recovery before use. Run Helm validation and review the new appendices in both manuals.
- The 0.1.21 baseline on [9005eb8](https://github.com/desalvo/store-organizer/actions/runs/53158171588) passed 273 SQLite and 288 PostgreSQL tests. Correct, wrong and empty primary fields on the same fixtures were 199/0/15 and 142/0/71 for ArteLab, 138/0/27 for ZXing EAN, 127/0/40 for UPC-A and 46/0/9 for UPC-E. Total 652/0/162. Seven catalogues received the complete sample PN. None returned a verified product from that unauthenticated runner. Check the new run independently.

## 0.1.21 · build 2027010110

- `python -m pytest -q tests/test_reader_workflows.py tests/test_labels.py tests/test_stereo.py` covers signed review, cross-PN and URL substitution, deactivation, API fallback, blur in all four orientations, two-pass strip consensus, reciprocal matching, inconsistent scales and mixed planes. Catalogue API payloads are fixtures. The optional public probes use no keys. Confirm real account results separately.
- On the five deterministic stereo pairs in test_subpixel_stereo, compare absolute width error to 56 divided by the shift. Baseline c99f826 accepted four, mean 0.052854 m, rejecting 16.4 px. The new fit accepted five with mean 0.000313 m. These are linearly interpolated synthetic images with exact camera parameters, not a physical accuracy target.
- Compare the GitHub Actions labels and autofocus jobs on this commit against [the 0.1.20 run](https://github.com/desalvo/store-organizer/actions/runs/53150597320). In order correct / wrong / unread, Dataset1 was 198 / 0 / 16 and Dataset2 139 / 0 / 74, ZXing EAN 137 / 0 / 28, UPC-A 126 / 0 / 41 and UPC-E 46 / 0 / 9. Total 646 / 0 / 168 across 814 labelled images. Keep all inputs including those without usable reference labels. Both ArteLab floors now match the previous scores and all five series require zero wrong. A wider perspective grid recovered four previous misses in local development checks. Only the complete jobs determine the comparison. The corpus was used for development and is not an independent field sample.
- Browser checks exercise signed preview submission and visible stereo spread. Android runs a disposable signing test verifying the APK and AAB against the same certificate. Apple checks export policy independently of the Xcode simulator and unsigned device builds. See [mobile](../mobile/README.md) for private signing and field checks.

## Lettore 0.1.20 · build 2027010109

Esegui `python -m pytest -q tests/test_reader_workflows.py` con le dipendenze di sviluppo. I 24 casi comprendono un PN con zeri e trattini sui sette cataloghi, scansione Code 128, plugin disabilitati, risultati ordinati, pagine strutturate, GTIN incorporato, annullamento, MPN discordanti e rilettura di un articolo già presente. Le risposte sono simulate. Solo la conferma di un PN crea un articolo e la giacenza iniziale è zero.

Su un server di prova vuoto in ascolto su 127.0.0.1, porta 8000, con ADMIN_INITIAL_PASSWORD impostata, esegui `python scripts/browser_reader.py`. Imposta READER_BROWSER=webkit per la seconda prova. Lo script abilita due plugin. Controlla l’errore di formato del server, poi simula le risposte per eBay e AliExpress, con Invio e Tab a 390 e 1440 pixel. Non usare dati di produzione.

Per provare una ricerca pubblica di 32013-003500-100-RS sui sette siti esegui `python -m scripts.check_marketplaces`. La CI esegue la prova solo su push esplicito con il marcatore `[check-catalogues]` su main. Non legge l’inventario e non salva articoli. Un codice modificato o respinto dall’applicazione fa fallire la prova. Il rapporto distingue titoli trovati, pagine prive di risultati utilizzabili e siti non raggiungibili. Un risultato non certifica la corrispondenza del prodotto. Se il sito richiede JavaScript o blocca l’accesso, verifica il collegamento nel browser.

## Build 2026122904 del 29 dicembre 2026

Il riferimento precedente è la [RC1](https://github.com/desalvo/store-organizer/commit/6c1cee9f8bc72ea2b5da200bbecade61f715c124), con [cinque job superati](https://github.com/desalvo/store-organizer/actions/runs/52604984717). Il workflow ora esegue sette job. Le serie UPC affiancano quelle EAN. Due job dedicati controllano le fotografie con e senza autofocus e il servizio visivo reale. Verificare [Actions](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain) sulla specifica revisione. Il push non pubblica immagini né esegue deploy.

## Prove di laboratorio

| Area | Risultato e limiti |
| --- | --- |
| Suite applicativa | La suite comprende 113 test su SQLite e 114 su PostgreSQL con la copia di giugno. Le suite condividono la maggior parte dei casi. I due avvisi di deprecazione provengono da ldap3 e pyasn1. |
| InvenTree 1.8.0 | Istanza locale da sorgente 73d4162 e container in CI. Il database del servizio InvenTree usa PostgreSQL 17 per il client pg_dump incluso. Store Organizer è collaudato su PostgreSQL 18. Importate via API 101 parti di prova su due pagine. La prima conferma crea 100 articoli e mantiene una scheda locale. La seconda aggiorna 101 schede. Restano 12 pezzi e la marca locale sulla scheda preesistente. Verifiche aggiuntive tramite Chromium a 390 × 844 con entrambe le modalità e i due manuali online. |
| Fotografie | Chromium desktop e mobile verificano caricamento multiplo, rotazione, ingrandimento, salvataggio della foto, annullamento e conferma di un nuovo lotto sulla scheda riconosciuta. La quantità finale dei due percorsi è di 20 pezzi complessivi. Un secondo avvio applicativo sullo stesso schema PostgreSQL ha confermato 5 articoli, 20 pezzi e 2 lotti da etichetta. |
| Lettura dei codici | 21 codici primari corretti su 21 immagini sintetiche. Tre test aggiuntivi leggono GTIN, lotto e seriale GS1 tramite DataMatrix, Code 128 e QR Digital Link. |
| Accesso | LDAP su directory temporanea UnboundID con ricerca e bind. Provider OIDC di laboratorio con discovery, scambio HTTP del codice e firma RS256. Verificati utente disattivato, nonce errato, riuso della risposta e modifica delle credenziali del client. |
| Recupero | Da ciascun database di giugno si confrontano 25 articoli, 50 lotti, 250 pezzi, due utenti, 25 foto JPEG e 25 documenti PDF dopo il ripristino in una nuova destinazione. I file vengono confrontati byte per byte. |
| Modello visivo | Qwen3-VL su un server HTTP locale con due immagini nella stessa richiesta. Le prove isolate coprono anche errori, assenza di dati e modalità senza consenso. La funzione è facoltativa e disattivata all’origine. |

La CI esegue Bandit, pip-audit e il rendering delle configurazioni Kubernetes. Per i risultati del singolo commit fanno fede i log dei job.

## Foto sfocate e dati da confermare

Se manca il codice commerciale, il lettore cerca le barre in entrambi gli orientamenti, compensa la rotazione e confronta i profili con i moduli EAN-13 sfocati. Occorrono almeno tre strisce concordanti su tredici, parità valida e cifra di controllo corretta. Non corregge cifre per far tornare il controllo. Una seconda lettura di un UPC-E piccolo sostituisce la prima soltanto se tre diversi ingrandimenti concordano sulla stessa zona. A parità di priorità, due codici diversi lasciano il campo vuoto. Le alternative restano disponibili per la scelta.

Su targhette a basso dettaglio senza simboli decodificati, un secondo passaggio OCR aumenta la nitidezza a due scale. Propone solo dati accompagnati da una dicitura esplicita, senza precompilare campi. La prova sintetica con sfocatura gaussiana di 4,2 pixel ha recuperato SKU ZX457 e modello AX700. Non è una misura generale di accuratezza OCR.

## Prova visiva reale

Il servizio locale usa [llama.cpp b13805](https://github.com/ggml-org/llama.cpp/releases/tag/b13805) con [Qwen3-VL-2B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/tree/52d6c8ffea26cc873ac5ad116f8631268d7eb503), pesi Q4_K_M e proiettore Q8_0. Le tre impronte sono in [scripts/check_vision.sh](../scripts/check_vision.sh). Solo il banco di prova scarica questi file. L’applicazione usa l’endpoint autorizzato dall’amministratore e richiede il consenso dell’operatore per le immagini.

- **Prova ripetibile**. Con login e CSRF, la route Flask riceve due etichette di prova prima in modalità locale, poi con consenso. Il controllo interroga il servizio HTTP sulla macchina di test e verifica separatamente la marca della prima foto e almeno un identificativo della seconda nella risposta del modello. Controlla anche il codice locale, la cache e l’assenza di scritture di articoli o foto. Tempo osservato su CPU condivisa con chiave temporanea, 79,6 secondi per la richiesta completa.
- **Alimentatore HP**. Sulla foto Wikimedia citata sotto il modello ha proposto AC POWER ADAPTER, hp e 0957-2271 in 79,7 secondi. Ha anche indicato CM-1 come lotto senza una conferma sufficiente.
- **Foto(716).jpg di ArteLab, Dataset2**. In 87,6 secondi il modello ha letto 8002330051617 con spazi. La lettura locale ha recuperato lo stesso EAN. Il modello ha attribuito parti dell’indirizzo a marca e modello e ha ripetuto una parte dell’EAN come lotto.
- **Prove negative**. Il limite precedente di 18 secondi era insufficiente per questa CPU. Durante lo sviluppo una variante del prompt ha raggiunto il limite di generazione restituendo una risposta inutilizzabile. L’app ha mantenuto i dati locali. Con il prompt breve entrambe le immagini hanno prodotto dati leggibili.

Queste due foto pubbliche sono prove qualitative di laboratorio. La CI ripete la prova con due etichette sintetiche. Nome e suggerimenti richiedono controllo. L’app esclude dalla precompilazione codici, seriali, lotto, marca, modello e descrizione ricavati solo dal servizio. Per ripetere la prova su Linux x86_64 eseguire `bash scripts/check_vision.sh` dalla radice dopo avere installato i requisiti e Tesseract. Servono circa 1,6 GB di download. Il processo ascolta su loopback e termina a fine prova.

## Prova del lettore su immagini pubbliche

Per ogni fotografia il controllo valuta il **codice articolo precompilato**, prima di qualsiasi correzione. Un campo vuoto conta come astensione anche quando ci sono alternative selezionabili. Una lettura diversa da quella attesa conta come errore. Più fotografie possono mostrare lo stesso prodotto. Le percentuali descrivono questi campioni, senza stimare l’accuratezza su un magazzino diverso.

Il confronto tra RC1 e 0.1.0 usa gli stessi **814 riferimenti** e la sola lettura locale. Tre immagini ArteLab senza annotazione e cinque esempi di dispositivi sono fuori dal totale. Le foto usate per la diagnosi sono comprese nel confronto.

| Serie | Corrette RC1 | Corrette 0.1.0 | Errate RC1 | Errate 0.1.0 | Vuote 0.1.0 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ArteLab con autofocus | 192 | 198 | 1 | 0 | 16 |
| ArteLab senza autofocus | 47 | 139 | 0 | 0 | 74 |
| ZXing EAN | 137 | 137 | 0 | 0 | 28 |
| ZXing UPC-A | 123 | 126 | 1 | 0 | 41 |
| ZXing UPC-E | 45 | 46 | 1 | 0 | 9 |
| **Totale** | **544** | **646** | **3** | **0** | **168** |

### ArteLab

Sono state elaborate tutte le 430 fotografie del [Medium Barcode 1D](https://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.html). Dopo aver ordinato i percorsi dello ZIP, una foto ogni cinque a partire dalla prima è stata riservata allo sviluppo, per un totale di 86. Su queste le letture corrette sono passate da 43 a 48, con zero errori e 38 astensioni dopo la prima modifica.

La prima prova sulle altre 344 immagini ha trovato tre annotazioni vuote, escluse dai conteggi di correttezza. Su 341 immagini valutabili ha prodotto **202 letture corrette, 5 errate e 134 astensioni**. Quattro errori riguardavano simboli letti su strisce sottili. Il quinto era una sequenza numerica ricavata dall’OCR in una riga con altre cifre. Ora il lettore scarta quei rilevamenti troppo stretti e lascia i frammenti numerici fra le alternative da verificare.

Con la build 2026122904 il gruppo senza autofocus passa da 47/213 a 139/213. Il controllo completo usa `--split all --check` e richiede zero errori e almeno 195 e 135 letture corrette nei due gruppi rispettivamente. Le tre immagini prive di riferimento sono elaborate e riportate separatamente.

Fonte e attribuzione per i dati ArteLab, licenza CC BY 3.0. Alessandro Zamberletti, Ignazio Gallo, Moreno Carullo ed Elisabetta Binaghi, *Neural Image Restoration For Decoding 1-D Barcodes Using Common Camera Phones*, Computer Vision, Imaging and Computer Graphics. Theory and Applications, Springer Berlin Heidelberg, 2011.

### ZXing

Le [immagini e annotazioni ZXing](https://github.com/zxing/zxing/tree/9ffe6068c4d625d43d137f3dbac864336a472a02/core/src/test/resources/blackbox) provengono da una revisione fissata. Le sei serie EAN e le nove serie UPC sono controlli di regressione. Il confronto UPC usa la forma GTIN a 14 cifre ed espande UPC-E in UPC-A senza alterare la scheda. Gli script richiedono zero errori e almeno 137, 126 e 46 letture corrette rispettivamente per EAN, UPC-A e UPC-E.

Nella serie ean13-5 tutte le 18 immagini restano senza proposta. La CI verifica tutte le 165 immagini EAN e blocca una regressione rispetto alla soglia riportata in scripts/check_ean.py.

### Targhette di dispositivi

Prova qualitativa nel browser Chromium a 390 × 844 sulle anteprime di Wikimedia Commons. Le fotografie vengono ricodificate dal browser. La lettura non usa il modello visivo facoltativo. Questi esempi hanno guidato lo sviluppo e non entrano nelle percentuali dei codici.

- [Alimentatore HP](https://commons.wikimedia.org/wiki/File:Hp_officejet_6500a_par_details.jpg), Rjluna2. Il codice 0957-2271 è separato dal seriale. Il nome ricavato dal testo può richiedere la correzione degli spazi.
- [Disco da 8 TB](https://commons.wikimedia.org/wiki/File:Hard_drive_label_side.jpg), Anselm Schüler. Il simbolo del seriale è associato al lotto. WD80EDAZ è un modello da verificare.
- [Disco da 2 TB](https://commons.wikimedia.org/wiki/File:Western_digital_2tb.png), Darxus. Dopo la rotazione il lettore riconosce il modello base WD20EADS. Il suffisso resta da controllare.
- [Stampante HP](https://commons.wikimedia.org/wiki/File:Hp_officejet_6500a_label1.jpg), Rjluna2. Il codice normativo resta una proposta da verificare. Non identifica da solo il modello commerciale.
- [Ritaglio del disco](https://commons.wikimedia.org/wiki/File:Western_digital_2tb_crop.png), Darxus. Il frammento di logo e la capacità sono insufficienti a ricostruire il codice.

Per un primo piano sfocato conviene scattare un’altra foto con autofocus e illuminazione uniforme. Prima della conferma verificare codice, nome, lotto, variante e seriali. Le foto di prova e i seriali dei dispositivi non sono distribuiti con l’applicazione.

## Ripetere le verifiche

1. Installa Python 3.12, Tesseract italiano e inglese e i pacchetti dei due file requirements in un ambiente isolato. Esegui `python -m pytest -q --cov=app`. Per includere l’aggiornamento di giugno imposta `SO_LEGACY_ROOT` sulla copia del commit fe43838 estratta in una directory separata come nel workflow.
2. Imposta `SO_TEST_POSTGRES_URL` su PostgreSQL 18 di laboratorio con driver psycopg e permessi per creare schemi. Ripeti il comando. Ogni test usa uno schema temporaneo.
3. Per la lettura locale esegui `python -m scripts.check_labels`. Con una copia locale del corpus alla revisione indicata esegui `python -m scripts.check_ean /percorso/zxing/core/src/test/resources/blackbox`.
4. Sulla stessa copia di ZXing esegui `python -m scripts.check_upc /percorso/zxing/core/src/test/resources/blackbox`. Per ArteLab scarica lo [ZIP originale](https://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.zip) ed esegui `python -m scripts.check_artelab /percorso/medium_barcode_1d.zip --split all --check`. Il programma verifica l’impronta dell’archivio. I gruppi originari si selezionano con `--split dev` e `--split test`.
5. Usa gli ambienti usa e getta descritti nel workflow per InvenTree, LDAP, OIDC e il browser. I programmi di prova scrivono dati di laboratorio. Non collegarli a istanze operative.
6. Per il recupero segui il manuale amministratore. La verifica dello ZIP con `python -m app.restore_files backup.zip recupero` crea una nuova cartella. Per PostgreSQL ripristina anche le tabelle nello schema vuoto con `python -m app.restore_postgres backup.zip`.

## Ambito di 0.1.0

Il flusso di inserimento è assistito. Serve la verifica dell’operatore prima di registrare una scheda o caricare un lotto. I risultati dei codici non misurano il riconoscimento del nome o dell’oggetto.

Prima di adottarla in un magazzino operativo, provare gli smartphone, un campione di etichette del sito e una copia del proprio inventario. Verificare anche gli eventuali servizi esterni abilitati sul sito. La qualifica tecnica è separata da tag, pubblicazione e deploy.

## Build 2026123001 · Archivio e Kubernetes

- Il test browser a 1440×900 e 390×844 attraversa scheda, elenco, ricerca, filtri, modifica lotto e lettura da foto. Verifica che la pagina non ecceda la larghezza dello schermo. L’acquisizione tramite fotocamera fisica richiede ancora una prova sul dispositivo.
- La CI genera i manifest base, immagine locale, componente visivo autonomo e overlay completo. Prova la patch in locale. CHECK_VISION_POD=1 con Docker, kubectl e PyYAML ripete la prova delle due foto sulle immagini e con gli argomenti del manifest. Verifica che il container iniziale riconosca la cache, il server richieda la chiave e la richiesta autorizzata raggiunga il modello.
- I dati di laboratorio non certificano la rete, il controller Ingress, le risorse o la classe storage del cluster di destinazione.


## 0.1.1 · Build 2026123002

La CI esegue otto controlli prima della pubblicazione richiesta su Docker Hub. Il job Helm prova i due rami 3 e 4, il pacchetto, gli errori di validazione, la migrazione, il TLS di default e dedicato e la parità del server AI con Kustomize. Esegui `python scripts/check_helm.py` con Helm nel PATH e PyYAML 6.0.3 installato. Per la verifica sul sito segui la [guida](../charts/store-organizer/README.md).

L’API Kubernetes 1.34.1 di laboratorio ha ricevuto i manifest con dati dimostrativi, ha mantenuto gli UID di tre PVC e Secret nella migrazione e ha accettato la disattivazione e riattivazione del modello. Lo stato Bound era simulato. La prova API non include processi nei pod, storage fisico, controller Ingress o attesa di disponibilità. Il wizard operativo usa --wait. La CI Docker prova a parte PostgreSQL, la persistenza e l’interfaccia in Chromium. Il workflow con marcatore di pubblicazione 0.1.1 verifica l’ID dell’immagine, il commit, i due tag pubblici e la conservazione del tag 0.1.0. Non esegue deploy.

## 0.1.2 · Build 2026123101

Il job container avvia l’immagine esatta anche su volumi Docker temporanei, con login e CSRF. Esegue `python -m scripts.check_embedded install` solo sullo store di prova. Dopo il riavvio esegue `python -m scripts.check_embedded restart`. Verifica installazione Q4 dalla pagina amministrativa, token, due foto, persistenza, arresto, riavvio e rimozione. Questi comandi modificano i pesi e vanno usati esclusivamente nel test isolato del workflow. Il job vision continua a provare anche il servizio separato.

Le prove `python -m pytest -q tests/test_vision_plugin.py` simulano le API dei provider e i download interrotti o corrotti. Non misurano precisione o prestazioni del Q8 e non usano credenziali cloud. Le prove Helm 3 e 4 coprono i tre profili e il timeout HAProxy in migrazione. Resta necessario controllare RAM, CPU, permessi, spazio e uscita HTTPS sul sito.

## 0.1.3 · Build 2026123102

Eseguire la suite SQLite e PostgreSQL, incluse le prove in tests/test_inventory_013.py. I test combinano permessi, revisione dell’anteprima, protezione delle quantità, immagini autenticate, percorsi e produttori multipli, stock frazionario e rollback. Il collaudo browser copre sidebar, ricerca, percorso produttore, rettifica ed eliminazione confermata o annullata a 1440×900 e 390×844.

Il job InvenTree usa un servizio 1.8.0 isolato con immagini di prova e 101 parti. In questa sola istanza temporanea il server Django rende disponibili i media per la prova HTTP. La verifica aggiunge una fotografia, relazioni produttore e fornitore, due ubicazioni e due lotti. Ripete l’import su schede già presenti e verifica che la quantità non sia duplicata. Sono escluse prove sul database del titolare.
La suite tests/test_operations.py verifica grafici e report, filtri, più valute, scadenze, accessi, rimozione di schede e lotti, recupero dei file, eliminazione audit, pianificazione, interfaccia S3 simulata e catalogo compatibile. Le prove browser comprendono anche Statistiche, Documenti, Audit, Backup e Plugin. Il collaudo di un bucket del sito e la verifica della sua politica di conservazione richiedono un ambiente separato. Non sono inclusi nella CI.

## Verification update · f9e7837

Seven checks passed on f9e7837. InvenTree 1.8.0 returned a blank thumbnail for parts without images. The photo assertion stopped Docker Hub publication. Exclude InvenTree static placeholders from previews, imports and legacy entries. Keep real image failures visible and allow more time for the GitHub plugin catalogue on slow connections. [Run 52874159393](https://github.com/desalvo/store-organizer/actions/runs/52874159393). Check the new SHA before reporting publication.

## 0.1.4 · Build 2026123103

La [CI 0.1.3](https://github.com/desalvo/store-organizer/actions/runs/52875117847) ha chiuso anche il controllo delle miniature vuote. Per la nuova build eseguire le suite SQLite e PostgreSQL, scripts/check_inventree.py con un’istanza 1.8.0 vuota e scripts/browser_smoke.py nel container di prova.

- L’integrazione crea 101 parti con IPN su due pagine e una parte aggiuntiva con il solo MPN collegato. Verifica foto locale, produttore, fornitore, lotti e seconda importazione senza duplicazioni.
- tests/test_inventory_013.py esercita anche la migrazione della chiave tecnica con lotto, categoria, documento e storico. Controlla rifiuto delle collisioni, recupero da URL, mancata copia, alias, priorità MPN e passaggio alla modalità ridotta.
- tests/test_product_photo.py verifica selezione del soggetto, sfondo uniforme, punti invalidi, conservazione dell’originale e indipendenza dal provider esterno. Chromium verifica i comandi su desktop 1440 × 900 e mobile 390 × 844 con file selezionati programmaticamente. Per il collaudo sul sito verificare anche la fotocamera fisica.
- Prova visiva locale su otto immagini pubbliche di elettronica. Quattro foto di schede su fondo chiaro e due scene su legno hanno prodotto un ritaglio. Due scene con più oggetti hanno mantenuto il fotogramma. Su fondi complessi rimangono possibili residui di ombre, riflessi e tagli su connettori e cavi. È una verifica qualitativa e richiede conferma umana. Esempi di partenza su [Raspberry Pi](https://www.raspberrypi.com/news/edge-impulse-and-tinyml-on-raspberry-pi/) e [documentazione hardware](https://www.raspberrypi.com/documentation/computers/raspberry-pi-5.html). Nessuna fotografia di terzi è inclusa nella distribuzione per questi test.

## 0.1.4 · Correzione del confronto fotografico

Sul commit [0543181](https://github.com/desalvo/store-organizer/actions/runs/52878833039) sono passati sette controlli, compreso InvenTree con 102 parti. La prova del container si è fermata sulla sostituzione rapida della foto. Nessuna pubblicazione da quel tentativo. La finestra ora annulla la richiesta e scollega i comandi prima di chiudersi. Il test aggiuntivo simula tre selezioni consecutive e un evento di chiusura tardivo, poi verifica che la scelta sia confermabile e reversibile. Verificare tutti i job del nuovo commit e il digest sul registro pubblico.

## 0.1.5 · Build 2026123104

- Baseline 0.1.4 verificata in [Actions 52880479551](https://github.com/desalvo/store-organizer/actions/runs/52880479551). Localmente Python 3.12 ha superato 169 prove SQLite e 170 su PostgreSQL 16 con schemi temporanei. La CI verifica anche PostgreSQL 18, il ripristino, InvenTree reale e la persistenza nell’immagine candidata. Consultare il run del commit per il risultato effettivo.
- Chromium locale ha verificato la sequenza di scripts/browser_smoke.py a 1440 e 390 px con due ingressi da scanner simulato, QR, trasferimento di due unità, tre lotti per articolo campione e 22 unità totali a fine prova. Controllo aggiuntivo su 16 viste a 320, 390, 768, 1024, 1280, 1440 e 1920 px, con nomi e codici lunghi, ricerca di pulsanti troncati e testo verticale. Riprovare anche con lettori e fotocamera fisici. Il canale Wi-Fi richiede input da tastiera o client integrato con sessione.
- Prove pubbliche via proxy di laboratorio con pagina e immagini reali, senza usarle come dati del magazzino. Arduino Uno Rev3, SparkFun RedBoard Qwiic e Adafruit 377 hanno restituito tre codici SKU, tre prezzi con valuta e rispettivamente 5, 2 e 1 immagini leggibili. La prova del parser usa il trasporto del laboratorio. Controllare separatamente il DNS e le regole di uscita sul sito.
- Icecat con GTIN 5397184119709 e marca DELL con MPN 5587-9709 ha riconosciuto G5 5587 in entrambi i casi. Risposte pubbliche anche da Open Library, Open Beauty Facts e Open Pet Food Facts. Per Open Products Facts il campione non aveva un nome valido. Go-UPC API, Keepa, SP-API e i casi Amazon di link abbreviato, blocco e scheda sono prove simulate. Nessuna prova su un account commerciale o sulla pagina Amazon di un cliente.
- Verificare che un trasferimento rifiuti saldo superato, seriali incoerenti, rilettura di un modulo superato e ruoli senza permessi. Controllare l’archivio documentale del lotto d’origine, il costo di acquisto dopo l’aggiornamento dell’offerta e il conteggio con valute miste. I test sono in tests/test_directories.py e tests/test_product_codes.py.

## 0.1.6 · Build 2026123105

La [CI 0.1.5](https://github.com/desalvo/store-organizer/actions/runs/52895997779) ha superato i nove job su ad0e21a. Il registro Docker riporta la stessa revisione per 0.1.5 e latest prima del nuovo ciclo.

- Eseguire `python -m pytest -q tests/test_print_labels.py`. I test ricostruiscono i pixel ZPL, verificano il PDF multipagina, le copie nello ZIP, il controllo dei ruoli e CSRF, la rilettura dei PNG, i limiti e il mancato riuso di un UID eliminato. Il caso con codice troppo denso deve lasciare la richiesta senza file.
- Per la prova di stampa virtuale, generare un PDF con un articolo ABC123, un’ubicazione con UID di 32 cifre esadecimali e il lotto 91 per ciascun formato in PROFILES, alla prima risoluzione disponibile, con QR e Data Matrix. Per Code 128 usare il solo ABC123. Renderizzare ogni pagina alla risoluzione scelta e rileggere il payload con ZXing. Con PyMuPDF locale le 65 combinazioni di profilo e formato hanno dato 195 QR, 195 Data Matrix e 59 Code 128 corretti. Altri sei formati sono stati rifiutati per densità. Scarto sulle dimensioni della pagina inferiore a 0,001 mm. La verifica digitale non misura il trascinamento reale, le tolleranze della testina o il ridimensionamento del driver.
- Su Python 3.12 con fixture storica, 181 test SQLite e 182 PostgreSQL 16 superati. Riconoscimento su 21 immagini sintetiche riuscito. Helm 3.20.2 e 4.1.1 verificati. La prova Chromium copre 1440 × 900 e 390 × 844. Dopo il cambio di larghezza la prova della tastiera attende il completamento dello scorrimento prima del focus, perché un evento in coda nascondeva il suggerimento. Controllati anche gli ingombri della pagina Etichette a nove larghezze tra 320 e 1440 px.
- La composizione usa Cairo e ZXing. Il PNG è monocromatico, il PDF conserva le misure decimali e il file ZPL suddivide la grafica in blocchi da non più di 99999 byte. La scansione dei codici avviene in Lettore. Restano da provare l’app mobile, l’invio Bluetooth e le stampanti fisiche. Nessun accesso al sito nel ciclo di pubblicazione.

Riferimenti per verificare le impostazioni del dispositivo e dei supporti

- [NIIMBOT B3S](https://portal.niimbot.com/us/serviceSupport/niimbot-b3s) e [manuale B3S](https://m.media-amazon.com/images/I/C11OYN1WM4L.pdf)
- [Brother DK](https://www.brother.it/-/media/pdf/it/dati_tecnici-dk_ita_it_2020.pdf) e [DYMO LabelWriter](https://download.dymo.com/dymo/technical-data-sheets/230305_DYMO_LW_Rolls_Technical_Data_Sheet_v7.pdf)
- [Zebra ZPL Graphic Field](https://docs.zebra.com/us/en/printers/software/zpl-pg/c-zpl-zpl-commands/r-zpl-gf.html)

## 0.1.7 · Build 2026123106

La [CI della 0.1.6](https://github.com/desalvo/store-organizer/actions/runs/52898587521) ha superato i nove job su afb0569. Verifiche locali della nuova versione con dati di prova eseguite il 31 dicembre 2026.

- Python 3.12 con la fixture storica, 183 test SQLite e 184 PostgreSQL 16 superati. Eseguire `python -m pytest -q` con il percorso storico indicato dalla CI. Per PostgreSQL impostare anche SO_TEST_POSTGRES_URL su un database di prova isolato. Bandit e le prove Helm 3.20.2 e 4.1.1 sono riusciti.
- Eseguire `python scripts/browser_smoke.py` sul servizio di prova. Chromium ha completato la sequenza a 1440 × 900 e 390 × 844. In Magazzino ed Etichette verificata la larghezza della pagina a 320, 390, 600, 901, 1210 e 1390 px. Provati anche la selezione delle righe, lo zoom da elenco, griglia e coda di stampa, il trascinamento degli angoli e il salvataggio della foto con rilettura della scheda.
- `tests/test_product_photo.py` usa un trapezio sintetico con riferimento colorato per verificare orientamento, bordi e dimensioni. Provare anche il ripristino senza salvataggio. Appiattisci corregge la prospettiva di un piano, non stima dimensioni fisiche o superfici nascoste. Controllare i vertici suggeriti in presenza di riflessi e sfondi complessi.
- Ripetuta la prova virtuale della 0.1.6. Sui 65 abbinamenti profilo e formato sono stati riletti 195 QR, 195 Data Matrix e 59 Code 128. Sei Code 128 troppo densi sono stati rifiutati. Scaricamento e verifica di PNG, ZIP e PDF sui sei profili a 390 e 1440 px, compresi salvataggio delle preferenze e controllo delle misure personalizzate. La prova fisica su rotolo resta da fare.
- Aprire gli indici dei tre PDF illustrati e usare i collegamenti ai capitoli e il ritorno all’indice. Verificati rendering, margini e destinazioni dei capitoli su 21 pagine utente, 38 amministratore e 6 della guida di produzione. Nel visualizzatore web verificare anche la ricerca e il collegamento al capitolo delle foto.

## 0.1.8 · Build 2026123107

La [CI della 0.1.7](https://github.com/desalvo/store-organizer/actions/runs/52909772326) ha completato i nove job su ff88618. Mancava una prova con una colonna intera preesistente in `article_batches.location_id`. Il problema dipende dal tipo della colonna a prescindere dal numero di righe. Un semplice cast nella SELECT lascerebbe incompatibili la scrittura degli UID e il collegamento a `locations.uid`.

- Riproduzione su uno schema PostgreSQL 16.2 isolato con un lotto di 12 unità, riferimento numerico 47, percorso di prova e migrazione 0.1.5-001 pendente. Con la 0.1.7 e i parametri del Dockerfile, entrambi i worker Gunicorn falliscono su `coalesce(location_id,'')` e il master esce con codice 3. Con la correzione, due avvii consecutivi hanno restituito HTTP 200 su `/ready` con UID, riferimento e quantità invariati fra i riavvii.
- Eseguire `python -m pytest -q tests/test_location_upgrade.py` su un database temporaneo configurando SO_TEST_POSTGRES_URL. Le prove verificano avvii simultanei, ripristino in uno schema vuoto, lotti privi di percorso, vincoli e valori predefiniti numerici, database già aggiornato, indice e rollback su conflitto. I numeri sono conservati per riferimento. L’applicazione usa i percorsi disponibili per gli UID attivi. Il backup applicativo conserva i valori numerici, non ricrea tabelle esterne all’app.
- Test locali con la fixture storica, 183 test SQLite e 188 PostgreSQL 16 superati. Riusciti Bandit e le prove Helm 3.20.2 e 4.1.1. Verificati rendering, numero di pagine, segnalibri e collegamenti dei manuali. I test su schema isolato non verificano il cluster dell’operatore.
- Prima della sostituzione dell’immagine salvare un backup ripristinabile. Se l’applicazione è ferma usare il backup del database e dei volumi. Mantenere i PVC, il Secret e l’Ingress. Usare il tag 0.1.8 nei valori del gestore esistente. Dopo il rollout confrontare immagine effettiva, disponibilità, quantità e percorsi con l’archivio di partenza.

## 0.1.9 · Build 2026123108

La [CI della 0.1.8](https://github.com/desalvo/store-organizer/actions/runs/52939919353) ha completato i nove job su aa82247. La prova della chiave intera lasciava però una rubrica moderna. CREATE TABLE IF NOT EXISTS lascia invariata anche una tabella locations priva di norm.

- Per riprodurre l’errore usare `tests/fixtures/legacy_places.sql` solo in uno schema PostgreSQL temporaneo. Le due tabelle riproducono colonne, tipi, valori predefiniti e indici storici con chiave intera sui lotti senza vincolo esterno. Su PostgreSQL 16.2 entrambi i worker della 0.1.8 falliscono su `WHERE norm=$1` e Gunicorn termina con codice 3. Con la correzione, due avvii consecutivi con due worker e quattro thread hanno restituito HTTP 200 su `/ready` e mantenuto quantità, numero storico, QR e UID.
- Provare anche un’ubicazione senza lotti e un lotto con solo location_id. Verificare che place diventi il nome e che position, notes e qr_code siano disponibili dopo il ripristino. Il lettore risolve localmente i QR storici univoci e segnala i duplicati, anche dopo aver rinominato uno scaffale. Per un codice numerico corrispondente all’ID storico usare la modalità Ubicazione.
- Eseguire `python -m pytest -q tests/test_location_upgrade.py tests/test_storage.py` con SO_TEST_POSTGRES_URL su un database temporaneo. Le prove coprono anche collegamenti senza percorso, ubicazioni vuote, nomi ripetuti, migrazione già registrata, percorsi discordanti, perdita del vincolo univoco, conservazione degli UID e rollback su collisione. Il ripristino in uno schema vuoto verifica rubrica, note, quantità e numeri storici dei lotti.
- La CI del container ricostruisce la coppia di tabelle storiche nel database usa e getta dopo il test browser. Su due avvii dell’immagine verifica 22 unità totali, quattro lotti collegati e la corrispondenza tra ogni vecchia e nuova ubicazione. La stessa trasformazione SQL è stata provata in locale con Gunicorn.
- Con la fixture storica, 183 test SQLite e 197 PostgreSQL 16 superati. Riusciti Bandit, Helm 3.20.2 e 4.1.1 e i controlli su pagine, collegamenti e segnalibri dei manuali. I dati sono sintetici. La prova riproduce le due tabelle, senza accesso al database del sito.
- Prima di aggiornare salvare database PostgreSQL e volumi. La rubrica precedente resta in `legacy_locations` nel database originale. L’archivio applicativo trasferisce le ubicazioni attive e i numeri storici dei lotti. Per ripristinare anche l’intera tabella precedente con i suoi vincoli usare il backup PostgreSQL. Verificare immagine effettiva, disponibilità, quantità e percorsi.

## 0.1.10 · Build 2026123109

Riproduzione su PostgreSQL con due worker e dati sintetici, a 390 e 1440 pixel. Su 0.1.9, da **Aggiungi batch**, sia una posizione esistente sia una creata con **+ Nuova ubicazione** sono presenti nel POST, nel lotto e alla riapertura. Partendo invece da una scheda senza lotti e aumentando la quantità da **Modifica giacenza**, la 0.1.9 crea il lotto senza proporre una posizione. L’ID mostrato è quello del lotto.

1. Registrare un articolo a zero. Da **Modifica giacenza** indicare due pezzi, due seriali e una nuova ubicazione. Riaprire e confrontare il percorso con quello di **Ubicazioni**. Ripetere da **Aggiungi batch**. Per un lotto già senza posizione usare **Assegna ubicazione** e verificare che la rettifica lasci invariati seriali e quantità.
2. Scaricare un seriale, verificare la quantità residua e ripetere da una scheda rimasta aperta. Provare due lotti e una selezione incompleta sul secondo. Nessuna variazione del primo deve sopravvivere al rifiuto.
3. Provare barcode con zeri iniziali, PN condiviso, seriale completo e prefisso. Il Lettore deve chiedere quale scheda aprire in caso di ambiguità. Un QR articolo esplicito continua a identificare la scheda.
4. Creare una sottocategoria dalla scheda senza perdere i campi compilati. Rinominare e cancellare il ramo di prova. Verificare che gli articoli rimangano classificati. Ripetere con una posizione libera e una usata. Solo quella libera si può eliminare.

`python -m pytest -q tests/test_stock_codes.py tests/test_location_upgrade.py` copre anche il ripristino con `SO_TEST_POSTGRES_URL` su istanza dedicata. `python scripts/browser_smoke.py` usa un’istanza locale usa e getta. La CI verifica anche il riavvio del container sullo schema storico. Le prove non danno informazioni sul contenuto del database di un impianto reale.

## 0.1.11 · Build 2026123110

- Run `python -m pytest -q tests/test_overview_languages.py` with SQLite and repeat with `SO_TEST_POSTGRES_URL` pointing to a disposable PostgreSQL instance. The tests rebuild the historical global constraint, preserve IDs on repeated startup, exercise same-name InvenTree paths, reject ambiguous names and check replacing assignments on a saved item. Verify that a stale form leaves memberships intact.
- Check the overview against unfiltered inventory. Use an empty warehouse, an exhausted item, multiple memberships, two currencies and changes in both directions. The UTC chart excludes opening balances. The catalog moved to `/articles`. Existing filters at `/` still open the catalog.
- In the container job run `scripts/browser_smoke.py` on the disposable instance. Create a child on a saved item, replace its former category and switch languages on desktop and phone. Check that the selector disappears with only one language enabled. The site default remains available in Admin → Plugin.
- Local tests used synthetic inventory. Catalogs were prepared offline with machine translation and targeted review. The live cluster, physical printers and an independent linguistic review are outside these tests.

## 0.1.12 · Build 2027010101

- Run `python -m pytest -q tests/test_reader_workflows.py tests/test_stock_codes.py` on SQLite and with `SO_TEST_POSTGRES_URL` pointing to a disposable database. Verify plugin removal, role checks and CSRF, GTIN checksum, local precedence, conflicting identifiers, changed product pages, denied access, canonical links and existing stock. The store fixtures are synthetic. Access to live pages, seller accounts, carrier scanners and a real installation is outside the automated evidence.
- In `scripts/browser_smoke.py` scan the destination location into a transfer and review the selected path. Exercise the manual alternative, cancellation of a pending stock issue and explicit confirmation of manual reductions on phone and desktop. Additional local checks use a synthetic EAN-13, Code 128 and QR in Chromium with local product responses.
- Try mixed lots and two articles. Test duplicate serials, more loose units than available and a changed second lot. No line may be applied on rejection. Retry a successful request with its stale revision and verify the counts remain unchanged. Reducing a lot to zero by scanner keeps its documentation.
- Verify that purchase URL suggestions are ranked by count, escape pattern characters and respect writer access. Check the URL after a partial transfer and after PostgreSQL restore. Before a site update, restore the previous backup to isolated storage, compare lots and serials, and check the new column without opening any private document.
- Compare the two image manifests and OCI revision to the successful CI run. Preserve all earlier version tags. No deployment is involved.

## 0.1.13 · Build 2027010102

- Run `python -m pytest -q tests/test_print_labels.py`. Cover every preset at printer resolution. Read high-resolution QR, Data Matrix and Code 128 PNGs with ZXing on all six profiles, including rotated stock. Check the physical density metadata, barcode pixels, preview and download identity, access controls, ZIP order, PDF geometry and ZPL raster.
- Capture the actual Cairo text operations for names over 160 characters, unbroken codes and location paths. Check the reconstructed fields, margins, line separation and overfull error. Check a short name as well as a long one on the same stock.
- Run `scripts/browser_smoke.py` on a disposable instance for desktop and phone. Confirm that the default 50 × 30 mm B3S preview reports a 1200 × 720 PNG at 609 dpi and the printer setting stays at 203 dpi.
- Site validation is separate. Import the original PNG at the selected size without cropping, print one proof and read the complete code on the intended device. Check actual text legibility and margins before printing a series.

## 0.1.14 · Build 2027010103

- Run `python -m pytest -q tests/test_bulk.py` on SQLite and PostgreSQL. Verify multiple category paths, adding, removing, replacing and last-category handling. Use equivalent paths in different branches, accented names, secondary assignments, current shelf names and restricted searches.
- Exercise full and partial transfers in one transaction. Check the original stock total, batch lineage, purchase URL, per-lot serials and audit rows. Reject duplicate IDs, invalid serial subsets, non-integer amounts, wrong scans, changed paths, stale or altered reviews, replay, missing CSRF and insufficient permissions. Simulate a failure on the second transfer. Submit two reverse-order transfers concurrently and verify one succeeds.
- Run `python scripts/browser_bulk.py` on the disposable stack after both legacy database restarts. The script creates synthetic items and moves real quantities on that test instance. Check list and grid controls, category creation, destination scan, cancel and confirm, residual quantities, category and location links, and the camera button on desktop and phone layouts.

## 0.1.15 · Build 2027010104

- Run `python -m pytest -q tests/test_workshop.py` on both database engines. Cover disabled modules, roles, cross-module actions, permissions, microphone policy and confirmation. Count a location, suspend and resume, compare unknown with zero, change a lot concurrently and reject the stale correction. Reissue an assigned serial, return part to another location and replay the return. Check on-hand plus assigned stock, purchase metadata and locked reservations.
- Verify two A3 drawers, positive lots containing 8 and 2, the 12 V relay next to the 24 V version, spoken digits retaining a leading zero, assigned serial lookup, category fields, scaled units and command drafts. Test the KiCad BOM at four kits, receipt duplication, invalid service payloads, LED timers, reminders and multi-line rollback.
- Run `python scripts/browser_workshop.py` only against the disposable stack, after the bulk script. This enables modules and writes test inventory. Confirm both phone and desktop layouts, the canceled assignment, accepted assignment, resumed count and rejection of the same serial scanned twice.
- Local checks included SQLite and PostgreSQL 16, Chromium at 390 and 1440 px, a synthetic Italian audio sample decoded with Whisper Base, 21 synthetic label cases, Bandit, JS syntax, Helm 3/4 and PDF links. CI additionally targets PostgreSQL 18 with legacy inventory restoration. The tests use simulated integration endpoints. Before enabling optional services on site, verify their credentials, device response, timeouts, transcript accuracy with real background noise, microphone denial, local speech synthesis and restore to an isolated volume.

## Parent categories in 0.1.16

- On the disposable stack, run `python scripts/browser_bulk.py` with the test administrator credentials. Check the actual option text in the parent selector on both the bulk form and the item page. With the checklist filtered to “Relè”, create a child under each of two roots. Reopen the dialog before saving, save the item and reload. Both paths must be readable and the two earlier assignments must remain. Run `python -m pytest -q tests/test_overview_languages.py` to check rendered IDs, labels and duplicate names in separate branches.
- In Chromium on 0.1.15 the form displayed the root placeholder followed by blank rows. At 390 and 1440 px on 0.1.16 the same checks passed. Also tested an uncategorized item with a parent containing an ampersand, then created a top-level category and used it immediately as the parent of a new child. These are browser viewport tests. A physical phone was not used.
- Local runs passed 239 tests on SQLite and 254 on PostgreSQL 16, Bandit, JavaScript syntax, 21 synthetic label checks, Helm 3.20.2 and 4.1.1 and PDF navigation checks. No schema change from 0.1.15.

## Search, list controls and return position in 0.1.17

- Run `python scripts/browser_bulk.py` and `python scripts/browser_workshop.py` only on the disposable stack. Test selecting outside the visible square in list and grid, partial selection, cancellation and enabling a module from the middle of Admin → Plugins. The active card should remain at the same viewport offset after each POST. Verify keyboard activation and that a real search still moves to the results.
- In the 0.1.16 layout at 440 px the microphone measured 344 px and crossed the toolbar by 23 px in both local engines. At 1440 px it remained within the field. The local engines rendered the original squares at 19 px. The larger iOS rendering was reported on a physical phone. In 0.1.17 check 17 px squares with 44 px row labels and a 40 px shortcut. Test no module, voice and parameters independently. Chromium and WebKit passed geometry checks at 18 viewport widths from 320 to 1920 px, including 760 and 761.
- Reproduced a return to the top on desktop and phone layouts after changing a plugin or saving providers. On 0.1.17 checked 32 saves in Chromium and WebKit at 390 and 1440 px across workshop, languages, built-in plugin details, default language and providers. The same control remained within 3 px of its previous position. Canceled removal did not set a pending restore. The one-use position expires in two minutes and needs session storage. Verify on a physical phone separately.
- Local runs passed 239 SQLite tests, 254 PostgreSQL 16 tests, 21 synthetic label checks, Bandit, JS syntax, Helm 3/4 and PDF navigation. No new migration from 0.1.16.

- On the first 0.1.17 commit, WebKit followed the appended inventory fragment after saving an inline quantity. Open a filtered item list, expand management and a group, save a middle lot and check that the original field remains visible without a fragment. Also add a second batch on the item page. Confirmed both actions in WebKit and Chromium at 390 and 1440 px, with the control within 3 px of its previous position.

## 0.1.18 · Verifica spaziale e recupero

La base è [288c1ed](https://github.com/desalvo/store-organizer/commit/288c1ed91414f5cefde818bbe2ff119f8fb82b8c). Le prove locali dell’intero ciclo hanno dato 244 test superati su SQLite e 259 su PostgreSQL 16, con dati storici e due avvisi di ldap3. Dopo le rifiniture sulla scelta dei modelli, sul pacchetto sorgente e sulle autorizzazioni sono riusciti anche 46 casi mirati su SQLite e 12 su PostgreSQL. Bandit, 21 letture sintetiche, Helm 3.20.2 e 4.1.1 e i controlli di indice e collegamenti PDF sono riusciti.

Per riprodurre le prove esegui `python -m pytest -q tests/test_spatial.py tests/test_recovery.py` con entrambi i backend di laboratorio. Usa uno schema PostgreSQL vuoto e il riferimento storico indicato nella CI. Le verifiche coprono QR valido, sconosciuto o ambiguo, quantità, permessi, revisione obsoleta, geometrie non valide, quote negative, conversione della griglia, struttura GLB, disinstallazione, documenti, memoria locale con WAL e recupero dei modelli con risposte simulate, senza accedere a provider privati.

Su uno stack di prova con i tre nuovi plugin inizialmente disattivati, usa `python scripts/browser_spatial.py`. Per ripetere su WebKit imposta `SPATIAL_BROWSER=webkit`. La prova genera due QR dall’app, legge la foto, usa anche un flusso video sintetico su Chromium, prepara una mappa, annulla e conferma il salvataggio, poi ricarica e scarica il modello. Verificate le larghezze da 320 a 1440 px. La prova sul browser locale ha incontrato arresti di Chromium durante percorsi preesistenti. Ripetuti i test degli strumenti con Chromium 158. La CI completa sul container è il riferimento per il commit pubblicato. Restano da verificare l’Ingress effettivo, dispositivi reali, leggibilità delle etichette, rete e spazio sul sito. Non è stato eseguito alcun deploy.

## 0.1.19 · Mobile and server sessions

- Run `python -m pytest -q tests/test_devices.py tests/test_stereo.py tests/test_spatial.py` with SQLite and the disposable PostgreSQL test DSN. Include credential expiry and replay, ownership, CSRF, logout, changed password, backup exclusion, valid/empty/inconsistent image pairs and role checks.
- With Playwright installed, run `DEVICE_BROWSERS=chromium,webkit python -m scripts.browser_devices`. It creates a separate TLS loopback fixture and two independent contexts per language. The temporary certificate exception belongs only to the fixture. The app builds enforce HTTPS certificate validation.
- On the disposable browser stack, `python scripts/browser_spatial.py` also checks native callback behavior, two synthetic frames through the actual worker, floor metrics and the quantity overlay. Optional WebXR requires a compatible immersive browser.
- See [mobile](../mobile/README.md) for native builds. CI checks the Android APK signature and server prompt on an emulator. macOS compiles Swift checks and both simulator and physical targets, then runs XCUITest on the ad hoc signed simulator application to check foreground launch, HTTP rejection and HTTPS acceptance. Probe permissions, camera focus, authenticated file export, perceived scale and sensor accuracy on real devices separately.
- Publication requires all ten checks on the identical commit, including both mobile platforms. The Docker Hub job uses the tested application image. The mobile products are separate Actions artifacts.
