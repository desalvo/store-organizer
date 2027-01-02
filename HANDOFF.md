# Store Organizer 0.1.26 · build 2027010202

## CI follow-up · 2027-01-02T12:17:43+01:00

[ccb3239](https://github.com/desalvo/store-organizer/actions/runs/53289208264) · Run 53289208264 reproduced HTTP 400 when the spatial suite tried to re-enable modules already enabled by the workshop suite. No release from that run. Recheck all gates. Check module state before enabling spatial tools in the shared CI stack. Require all sixteen photographic tiles and keep the full spatial suite. Reproduced the failure locally on a shared database and verified the corrected order. Both suites passed at phone and desktop widths. The additional Chromium touch trial placed all 46 types and panned both views. WebKit browser tests do not establish physical iOS behaviour.

## Candidate · 2027-01-02T12:11:10+01:00

Prepare 0.1.26 build 2027010202 with editable rack conversions, 46 plan types, directional pan, independent ray zoom, selective names, per-user photographic tool ordering and mobile double-tap prevention.

- The user authorised main, full CI, Docker Hub 0.1.26 and latest after the required checks, illustrated Pages and the protected internal TestFlight request. No cluster deployment, source tag or public App Store release.
- Local SQLite suite passed 282 tests with 16 deselected. Rechecked 22 spatial and workshop tests. Chromium at 390 and 1440 covered synthetic rescans, name-only updates, a seven-level rotated rack, desktop drag and drop after mobile save, label selection and four-direction pan, ray zoom out, rollback and tool order. The touch test checks viewport scale after a double tap. HTTPS device tests passed in all four languages. The offline demo and four manuals passed browser checks. No physical LiDAR or WebView trial.
- After CI verify both published digests, previous tags, Pages assets and the protected Apple upload. The user confirmed PNG labels work on the B3S. No claim about its physical readback or a tester invitation.
- Baseline b2dc4b748d047bf55504db4579a748504c85169a passed all eleven checks in [CI](https://github.com/desalvo/store-organizer/actions/runs/53236782369). Docker Hub 0.1.25 and latest matched sha256:4e6125c95532225c63a3d46182c57ef85acd47b8f26ca715ca5cf67fe66bd9a6 before this release. Pages published. [Apple upload](https://github.com/desalvo/store-organizer/actions/runs/53236782369/job/164894351449) confirmed 0.1.25 (76.1), iOS SDK 27.1. Internal group access remains separate.

## Previous · 0.1.25 · build 2027010201

## Release checks · 2027-01-02T03:36:25+01:00

[55bae18](https://github.com/desalvo/store-organizer/actions/runs/53236363303) · The device removal check found the literal phone label in an unrelated translation dictionary on the profile page. Keep the recipient and mapper form labels in server translations and only send the new JavaScript strings used by the browser. All four device tests passed locally with the original assertions.

## Release checks · 2027-01-02T03:32:32+01:00

[e58eb6f](https://github.com/desalvo/store-organizer/actions/runs/53236092138) · Both native jobs failed to resolve the shared logo when building from a subdirectory. No publication. Resolve the generator path before looking up the master. Verified both native working directories and byte-identical copies. A simulated catalogue update also passed in a 390 px browser.

## Release candidate · 2027-01-02T03:28:57+01:00

Prepare 0.1.25 with captured and editable rooms, ray tracing, map revisions and backups, shared recipient records, plugin notifications and the new drawer icon. 0.1.24 on ef198fb passed CI, Pages and internal TestFlight upload 73.1. Local 0.1.25 checks passed. Verify the new SHA, Docker Hub, published manuals and internal Apple request separately.

[Previous CI](https://github.com/desalvo/store-organizer/actions/runs/53222378748) on ef198fbce64efea039f2f14e4b1aca050293b57e. [Apple job](https://github.com/desalvo/store-organizer/actions/runs/53222378748/job/164835102137) used SDK 27.1. The previous linux/amd64 server image 0.1.24 from 23f330e has digest sha256:4b7605f53999bb4be79209f89e7724e5af95099fc6d23202aafc0b7a30e71f70. Protect it and all earlier published numbers. Do not deploy to the cluster.

Map and recipient changes are warehouse scoped. Capture archives are separate from the previous ten revisions by default. Full backup restores the database including scans, surface samples and recipient attachments. A reset does not delete the live map or captures. Erasure cannot modify historical backup files.

On actual hardware compare RoomPlan objects and optional surface samples with the room. Check detected planes on ARCore. Optical candidates need review. The CPU ray tracer shows reconstructed geometry with optional photo patches. It cannot recover unseen details. Confirm tester group access independently of Apple upload.

## Previous release 0.1.24 · build 2027010113

## Mobile validation · 2027-01-02T01:22:33+01:00

[635d854](https://github.com/desalvo/store-organizer/actions/runs/53221494935) · Nine checks passed including illustrated Pages. Android compiled, but the emulator UI dump could not find the HTML input. iOS was queued. Check the packaged Android page, sample edits, reset and native About sheet using separate instrumentation. Load the local document as UTF-8 Base64.

## Mobile and illustrated manuals

[Previous build](https://github.com/desalvo/store-organizer/actions/runs/53217545288) on 23f330e05f452e7b2e36f00136bd8bdc70c46f8f. All eleven mandatory checks passed on 23f330e. Verified Docker Hub 0.1.24 and latest at `sha256:4b7605f53999bb4be79209f89e7724e5af95099fc6d23202aafc0b7a30e71f70` for Linux amd64. Prior numbered tags are unchanged. Keep that server image. This mobile and documentation revision does not republish it.

Use Server Setup on both platforms. The packaged demo renders the server templates for Articoli, Panoramica and Inventario from the same commit, in four languages. Changes to a running server do not alter an installed offline bundle. Check the real site after sign-in. The old 69.1 project contained a solid black icon. The revised pipeline checks colour in the master and compiled Apple icons, and supplies Android adaptive and monochrome resources. Use only the new candidate for owner review.

Local tests passed for five viewport/language combinations, offline quantity limits and reset, two Android bundle tests, fifteen Apple policy and package tests, and Pages search, image decoding and link checks at 360 and 1280 pixels. See [RC](docs/RC.md). Verify the new CI run, published site, both packages and owner approval separately. No tag, cluster change, public store submission or tester invitation is requested.

## Earlier Docker Hub and iOS SDK 27 checkpoint

[Source 0b6e211](https://github.com/desalvo/store-organizer/commit/0b6e211911498fd8a46dcb0fde9361cc5c004ce3) passed [all eleven checks](https://github.com/desalvo/store-organizer/actions/runs/53212740247). Verified Android and Apple packages, 278 SQLite tests, 293 PostgreSQL tests, and 652 correct, zero incorrect and 162 unread labels. [Pages](https://github.com/desalvo/store-organizer/actions/runs/53212740247/job/164793562895) published all four guides. All twelve files matched the public site, including the PDFs. The [internal upload](https://github.com/desalvo/store-organizer/actions/runs/53212740247/job/164793613489) completed for 0.1.24 (69.1), candidate.zip SHA-256 `9fad2b5490fcc7a4a7f3864cc6d8d6e02fa0d16469aa71b06b4f265220a1f8b9`. Check processing, tester access and physical installation separately.

The operator confirmed successful B3S printing from exported PNGs. Confirm the paper dimensions and scan a physical proof to complete SO-033. Docker Hub had 0.1.22 and latest at `sha256:7f6db5e996dec8aa1f4ec4360be1bd5ea5ff8f02bd569d01960b31c2ebf93527` before the requested server release. Neither 0.1.23 nor 0.1.24 was present. Check the publication run on main and the registry for the tested commit, identical 0.1.24 and latest digests and intact historical tags. Apple accepted 69.1 with the ITMS-90725 notice. The archived app identifies Xcode 26.6, SDK 26.5 and minimum OS 16.0. Build and export the new 0.1.24 candidate on xcode-27, check its SDK before signing and request a fresh owner review for internal TestFlight. The Docker Hub publication is independent of that manual review. No Git tag or cluster rollout.

### Export compliance follow-up

The [initial SDK run](https://github.com/desalvo/store-organizer/actions/runs/53216829111) on 1e812d0 was still in progress when the owner approved the OS-only encryption declaration. The next push supersedes that run before publication. The 69.1 binary lacked the flag and requires a separate answer in App Store Connect. Check the boolean false for ITSAppUsesNonExemptEncryption in the newly built device app and archive. Reassess this declaration before changing encryption usage or adding dependencies.

## Android, iPhone and iPad

From the server prompt open Try demo or Manuals and info. No login is needed. The two example warehouses reset on close. The live inventory still requires a trusted server. See the [mobile guide](docs/mobile_guide.md), [PDF](docs/mobile_guide.pdf), [public reader](https://desalvo.github.io/store-organizer/manuali/) and [verification procedure](docs/RC.md). The installed version comes from the native package.

The [0.1.23 run](https://github.com/desalvo/store-organizer/actions/runs/53207030042) on 30a29ac1f24e84e8ccc30a685511dc2efc438e0b passed the ten mandatory checks and Apple policy. Verified mobile artifacts and unsigned candidate 68.1 (SHA-256 of candidate.zip 18ffa36b2281bb91f24aa04bc60b672f7f704140d618fa00f7d5928dd73af89e). The first attempt failed credential validation before export. The second attempt left the queue without a runner. The third signed and uploaded 0.1.23 (68.1) to internal TestFlight after owner approval. Check processing, group access and installation separately.

Local 0.1.24 checks include two Android sample tests, four resource languages, Apple export policy and 13 synthetic tests, PDF inspection, HTML link and inventory checks, search and navigation at 360 and 1280 pixels. The original mobile run delivered Pages and the protected internal build independently of the server image.

## Previous · 0.1.23 · build 2027010112

[0.1.22 on main](https://github.com/desalvo/store-organizer/actions/runs/53168022688) passed the ten checks and publication on 450aa8d. Both mobile archives were inspected. Published Docker Hub digest for 0.1.22 and latest at verification was `sha256:7f6db5e996dec8aa1f4ec4360be1bd5ea5ff8f02bd569d01960b31c2ebf93527`. Keep that image until separately authorized publication.

The [iOS changes](mobile/ios/TESTFLIGHT.md) add an isolated, temporary two-warehouse demo and a privacy manifest for the local server preference. CI builds the unsigned candidate with a progressive number. An independent job checks the reviewed SHA and archive, uses Xcode automatic provisioning, and requests internal TestFlight distribution only after approval. No upload on this preparation push. See [verification](docs/RC.md), [user guide](docs/user_guide.pdf#page=32) and [admin guide](docs/admin_guide.pdf#page=49).

### First internal TestFlight run

The [preparation run](https://github.com/desalvo/store-organizer/actions/runs/53199489373) passed all ten required checks and created the GitHub environment. Xcode 26.6 passed the simulator test and verified the device privacy manifest. SHA-256 and contents of the Android, iOS and unsigned archive artifacts were checked. The internal candidate 67.1 was never submitted. SQLite passed 278 tests and PostgreSQL passed 293. The five reader series still produced 652 correct, zero incorrect and 162 empty results on 814 annotated images.

The owner requested a fresh internal build. The environment restricts deployments to the main branch and a single owner reviewer with administrative bypass disabled. Confirm the new CI results, approve the exact revision in GitHub and check the signing and upload job. Verify processing in App Store Connect and installation in the internal group separately. No public submission, external testers, Docker publication, Git tag or cluster deployment.

## Previous · 0.1.22

GitHub main is authoritative. The previous [0.1.21 run](https://github.com/desalvo/store-organizer/actions/runs/53158171588) passed all ten checks and published the tested image with digest `sha256:fed81a90565b3f80343a0a5d7428a27bcc5a799ee822e0db0293dd66229c086d` on commit `9005eb86d4bae006bb79b7422c311c30eceff584`. Verify Actions and Docker Hub for the new commit separately. No tag, deployment or store submission.

## Verifica su macOS

Nel [secondo ciclo](https://github.com/desalvo/store-organizer/actions/runs/53163885598) sul commit `99f9ca7ddbc571b71c6d4a4ad64f8eaf4e55eee7` sono passati nove controlli, compreso Android con verifica del campo HTTPS. I due tentativi iOS sono stati annullati in coda prima di eseguire Xcode. Docker Hub non è stato aggiornato. Il nuovo ciclo usa macOS 26 mantenendo tutti i controlli, compresi XCUITest e la verifica degli artefatti. Resta necessario l’esito positivo di tutti i dieci job per pubblicare.

## Android · verifica di avvio

Nel [primo ciclo 0.1.22](https://github.com/desalvo/store-organizer/actions/runs/53163187577) su `bb4f79c50870a532b5612d06eb36faa8fd8df7df` sono passati otto job, compresi 278 test SQLite, 293 PostgreSQL 18, il container e la prova multi-magazzino a 390 e 1366 pixel. Il confronto dei codici è rimasto a 652/0/162. Il pacchetto Android si è avviato dopo la verifica della firma di prova. Il controllo non ha rilevato il campo HTTPS. iOS ancora in coda alla registrazione. Nessuna pubblicazione di questo commit.

Il controllo aggiornato mantiene sveglio l’emulatore, riporta l’app in primo piano e richiede un campo di testo HTTPS abilitato nel pacchetto corretto. Controlla gli arresti anomali e usa ogni volta una nuova gerarchia. Superati sette casi XML locali e il controllo della sintassi shell. La nuova CI completa verifica l’emulatore e la pubblicazione. Il codice applicativo resta invariato.

## Più magazzini

- Prima dell’aggiornamento verificare il backup completo, arrestare i vecchi worker e conservare volumi e configurazione. Il database precedente diventa Default con gli utenti esistenti. Per tornare indietro ripristinare insieme database e upload pre-migrazione.
- Da Magazzini gli admin rinominano, creano, archiviano, ripristinano e assegnano gli accessi. Nuovi writer e reader senza assegnazioni, anche LDAP e SSO. Il cambio di magazzino rinnova la protezione CSRF. Percorsi facoltativi per edificio, piano, stanza e posizione. Gli ID delle ubicazioni restano invariati.
- Un codice principale esatto, normalizzato, propone nome e produttore del catalogo comune. La conferma collega anche descrizione e foto. Sono campi da considerare condivisibili. La modifica dei dati crea una copia locale. Giacenze, prezzi, lotti, foto secondarie, documenti, report e mappe rimangono separati.
- [Manuale utente](docs/user_guide.pdf#page=31) e [manuale amministratore](docs/admin_guide.pdf#page=48). Controllare [le prove](docs/RC.md) sul nuovo commit, i due archivi mobili e la corrispondenza tra Docker Hub e revisione OCI. Restano da verificare sul posto SO-005, SO-010, SO-033 e SO-038.

## Verifiche 0.1.21

- Controllare sul commit pubblicato i dieci job, gli artefatti per entrambe le piattaforme, le cinque serie di codici in [RC](docs/RC.md) e i manifest Docker Hub. In laboratorio superati i 31 casi del Lettore, i 7 stereo e i 47 casi etichette e ripristino. Superate anche le prove Chromium a 390 e 1440 pixel e la verifica Helm. L’esecuzione locale completa di ArteLab è stata interrotta. Usare il confronto integrale di Actions.
- In Provider lookup è possibile abilitare separatamente le API per PN. Credenziali e quote sono del titolare. Le prove simulate coprono cinque API. L’accesso pubblico resta disponibile su tutti e sette i cataloghi. Controllare le credenziali su un account autorizzato prima dell’uso. [Guida utente](docs/user_guide.pdf#page=30) e [amministratore](docs/admin_guide.pdf#page=47).
- Per stima stereo, RoomPlan e ARCore distinguere dati sintetici e collaudo con metro. [Firma locale](mobile/README.md) con identità esistenti. Nessuna chiave di produzione inclusa. Restano le prove fisiche e di impianto SO-005, SO-010, SO-033 e SO-038. Conservare il database di configurazione e i backup in modo protetto.

## Numeri di parte nel Lettore 0.1.20

- Scegli **Importa da** eBay, AliExpress, RS Online, ePRICE, Mouser, Farnell o Amazon.it e inserisci il PN. Gli zeri e i separatori rimangono nel campo quando cambi negozio. Verifica la proposta e premi **Conferma e importa**, anche se è l’unica. Un MPN discordante impedisce la creazione. Il PN e il GTIN occupano campi separati. La giacenza iniziale è zero.
- La chiamata riguarda solo il catalogo scelto. Per Amazon è necessario amazon_it. Se la pagina non si legge, apri la ricerca nel browser e incolla il link della scheda. Nessuna modifica dello schema. [Utente](docs/user_guide.pdf#page=24) e [amministratore](docs/admin_guide.pdf#page=41).
- [Prove del Lettore](docs/RC.md) con 24 test mirati, Chromium e WebKit a 390 e 1440 px. La risoluzione dei nomi esterni nel laboratorio non era disponibile. Il controllo della CI su richiesta distingue accettazione locale e risposta del sito. Per la verifica fisica restano SO-005, SO-010, SO-033 e SO-038, fuori dal ciclo software.

## Client mobili, sessioni e rilievi 0.1.19

- Il runner Android ha installato il pacchetto e trovato il campo HTTPS. Le due compilazioni Apple sono riuscite su 5ab311b, ma il controllo con ps non ha attestato l’avvio su due tentativi. Il simulatore ora usa una firma locale ad hoc e XCUITest verifica l’app in primo piano e il campo HTTPS. Il dispositivo fisico resta senza firma di distribuzione. Nessuna pubblicazione sul tentativo precedente.
- [Tentativo precedente con profilo Android assente](https://github.com/desalvo/store-organizer/actions/runs/53136955516).
- La compilazione Android e la verifica APK sono riuscite su 17a0e5d. Il runner ha cercato il profilo phone.ini nella directory sbagliata. La correzione imposta e verifica la directory AVD condivisa e rileva l’uscita prematura dell’emulatore. Nessun rilascio Docker sul commit precedente. La [prima compilazione su macOS e Linux](https://github.com/desalvo/store-organizer/actions/runs/53135345907) è riuscita su a92c09e.
- App online per telefono e tablet. Il sito configurato conserva i dati ed esegue le operazioni. Lettore nativo e misure RoomPlan o ARCore con conferma nella bozza. [Istruzioni per gli artefatti](mobile/README.md).
- Credenziali revocabili per dispositivo tramite login locale o LDAP su HTTPS con cookie Secure. Durata assoluta 7, 30 o 90 giorni su richiesta. Nessuna autorizzazione persistente negli archivi. Gestione in Profilo.
- Stima rettangolare assistita da due foto in memoria nel worker integrato, conteggio dei pezzi mappati, volumi e miniatura XR. [Contratto](docs/spatial-api.md). Nessun pod aggiuntivo o nuovo volume. Aggiornare solo la versione nel gestore esistente dopo verifica di backup e pubblicazione.
- [Verifiche](docs/RC.md) su SQLite (249) e PostgreSQL 16 (264). Su Chromium e WebKit verificati il recupero e la revoca da un altro dispositivo nelle quattro lingue, misure da fotogrammi sintetici e salvataggio esplicito. Ripetere le verifiche di camera, trasferimento file, precisione e XR su dispositivi reali. Nessun accesso al cluster.

## Magazzino AR, 3D Mapper e backup 0.1.18

- Magazzino AR legge più QR sul dispositivo, con fotocamera su HTTPS, foto, lettore e selezione manuale. Ricerca e schede mostrano le giacenze effettive. Il consenso è limitato alla pagina. 3D Mapper gestisce quote di piano anche negative e punti fisici in stanze e scaffali. Le stime da QR richiedono un fronte noto. Le app native, la fotogrammetria e la scansione LiDAR rimangono sviluppi separati. Vedi [API v1](docs/spatial-api.md).
- Il worker integrato, facoltativo, usa un processo breve nel container per GLB e griglia 2D. I dati restano in work_records. Nessun nuovo servizio, PVC o requisito GPU. Per aggiornare un impianto esistente preservare Secret, database e volumi e cambiare solo l’immagine con il gestore già in uso.
- ZIP con applicazione, estensioni, dati e documenti, mappe e memorie locali. Dopo lo staging il supervisore recupera i pesi originali per impronta. Se necessario l’amministratore sceglie un’alternativa. Restano esterni i segreti di infrastruttura e i servizi remoti. I pacchetti già eliminati prima di questa versione non sono recuperabili retroattivamente.
- [Verifiche locali](docs/RC.md) con SQLite, PostgreSQL 16, fotogrammi sintetici, foto e recupero isolato. Restano le prove sul sito e su dispositivi fisici. Aggiornati manuali, copertine, indici, localizzazioni e chart.

## Controlli del magazzino e posizione nei plugin 0.1.17

- Durante la [prima esecuzione per 4238010](https://github.com/desalvo/store-organizer/actions/runs/53124906073) è emerso un salto alla lista dopo il salvataggio della quantità in WebKit. Rimosso il frammento forzato per il ritorno alla pagina di origine. Verificati modifica in elenco filtrato e nuovo lotto su WebKit e Chromium a 390 e 1440 px. Per la pubblicazione verificare la CI sul commit aggiornato.

- Caselle da 17 px con area di selezione da 44 px in elenco e griglia. Il collegamento alla ricerca vocale o parametrica rimane nel campo di ricerca. Il suggerimento si adatta alla larghezza disponibile.
- Il ritorno alla stessa pagina dopo un salvataggio mantiene la posizione e le sezioni aperte. I plugin mostrano il messaggio sulla scheda aggiornata. La posizione usa sessionStorage della singola scheda, senza valori dei moduli. Nuove destinazioni, ricerche e annullamenti sono gestiti separatamente.
- Chromium e WebKit su 18 larghezze per la geometria. Verificati 32 salvataggi su telefono simulato e desktop. I browser locali mostravano il difetto del microfono e il salto a inizio pagina. Le caselle native su iPhone erano più grandi di quelle riprodotte in laboratorio. Restano le prove fisiche. Superati 239 test SQLite e 254 PostgreSQL 16, 21 letture sintetiche, Bandit, sintassi JavaScript, Helm 3 e 4 e navigazione PDF. [Verifiche](docs/RC.md), [utente](docs/user_guide.pdf#page=25), [amministratore](docs/admin_guide.pdf#page=42).
- Nessun cambio dello schema. Dopo il push verificare i nove job, i manifest di 0.1.17 e latest, il digest precedente e la revisione OCI.

## Categoria superiore dalla scheda articolo 0.1.16

- Le opzioni vuote nella scheda e nella modifica multipla ora riportano il percorso completo. Il selettore condivide i dati dell’inserimento e rimane indipendente dal filtro delle caselle. Lasciare Nessuna per creare una categoria principale. Non ci sono variazioni dello schema dalla 0.1.15.
- Riprodotto il difetto sulla 0.1.15. In Chromium a 390 e 1440 px verificati i nomi uguali su rami diversi, il salvataggio, la riapertura e la creazione di una radice e di una figlia dalla stessa scheda. Superati 239 test SQLite e 254 PostgreSQL 16, 21 letture sintetiche, Bandit, sintassi JavaScript, Helm 3 e 4 e navigazione PDF. [Verifiche](docs/RC.md), [utente](docs/user_guide.pdf#page=23), [amministratore](docs/admin_guide.pdf#page=40).
- Dopo il push verificare i nove job, i manifest di 0.1.16 e latest, il digest precedente e la revisione OCI. Restano le prove sul sito con dispositivi reali.

## Strumenti di magazzino 0.1.15

- La [prima esecuzione per 9d91fcd](https://github.com/desalvo/store-organizer/actions/runs/53081035110) era in corso al momento della correzione. Verificare la CI del commit successivo per la pubblicazione. Nel test Chromium con microfono simulato, dopo aver ridotto il silenzio agli estremi della registrazione, Whisper Base ha riconosciuto la domanda italiana sui relè e la ricerca ha restituito dieci pezzi. Con microfono negato ha funzionato la tastiera. Corretta la sovrapposizione del selettore file sui pulsanti foto della conta. Il test di interfaccia controlla anche l’apertura del selettore per la fotocamera.

- La migrazione 0.1.15-001 crea work_records. Verificare un backup completo e il ripristino isolato prima dell’aggiornamento. I 14 moduli sono disattivati inizialmente. In Admin → Plugin abilitarli singolarmente. La rimozione conserva i dati. Chiudere prima assegnazioni e prenotazioni.
- Ricerca vocale usa Whisper su CPU dopo l’installazione del modello o un endpoint privato configurato esplicitamente. La risposta parlata è separata. Provare «Dove sono i relè da 12 volt?», scegliere un articolo e restringere al laboratorio. La voce può preparare una bozza. Confermare manualmente lotti, seriali e movimento. Ricerca parametrica e semantica integrano filtri, unità e campi per categoria.
- Inventario guidato distingue zero e lotti da contare, conserva i seriali letti e verifica i cambiamenti alla chiusura. In uso e Prestiti e rientri mantengono le quantità possedute separate da quelle presenti in magazzino. Kit e progetti gestisce distinte, costi, prenotazioni e consumi.
- Verificare le proposte da documento, le date delle garanzie e le quantità da riordinare. I prezzi si possono inserire a mano. Per prezzi esterni, notifiche, ricerca semantica remota e luci tramite Home Assistant, inclusi i canali MQTT, vedere il [README](README.md). La mappa funziona anche senza periferiche.
- Superati 239 test SQLite e 254 PostgreSQL, Chromium 390 e 1440 px, 21 letture sintetiche, Bandit, sintassi JavaScript, Helm 3 e 4, indici e collegamenti PDF. [Verifiche](docs/RC.md), [utente](docs/user_guide.pdf#page=26), [amministratore](docs/admin_guide.pdf#page=43). Prove locali con audio italiano sintetico e servizi simulati. Restano le prove sul sito con telefono, rumore, periferiche e servizi reali.
- Dopo il push verificare i nove job, i manifest di 0.1.15 e latest, il digest precedente e la revisione OCI.

## Operazioni multiple, ricerca e lettore 0.1.14

- In Articoli selezionare le righe o le schede della pagina per aggiungere, sostituire o rimuovere categorie. La ricerca considera anche le categorie secondarie e i percorsi delle ubicazioni. Esempi di ricerca mirata sono `categoria:Ricambi/Relè` e `ubicazione:Deposito/A3`.
- Per spostare giacenze verificare i lotti degli articoli selezionati, anche nelle altre ubicazioni. In alternativa selezionare direttamente i lotti in Inventario o nelle schede. Scegliere una destinazione comune, quantità e seriali per i parziali. Controllare il riepilogo prima di confermare. Se un dato cambia ripartire dalla lista aggiornata. Nessun aggiornamento dello schema.
- Superati 225 test SQLite e 240 PostgreSQL, controlli Chromium a 1440 e 390 px inclusi i trasferimenti misti e il contrasto di Scatta foto, 21 letture sintetiche, Bandit, sintassi JavaScript, Helm 3 e 4, indici e collegamenti PDF. [Riproduzione](docs/RC.md), [utente](docs/user_guide.pdf#page=25), [amministratore](docs/admin_guide.pdf#page=42).
- Dopo il push verificare i nove job, i manifest di 0.1.14 e latest, il digest precedente e la revisione OCI. Sul posto restano da verificare la fotocamera e il lettore fisico, oltre alle prove di stampa.

## Etichette leggibili 0.1.13

- Le righe di nome, riferimento e dettaglio si adattano allo spazio libero. I testi troppo lunghi per la dimensione minima richiedono un rotolo più grande o margini ridotti. Le esportazioni PNG e l’anteprima disegnano i caratteri ad alta risoluzione e mantengono i moduli dei codici allineati alla griglia della stampante. Su B3S 50 × 30 mm a 203 dpi il PNG è di 1200 × 720 pixel a 609 dpi.
- Verificati in locale 218 test SQLite e 233 PostgreSQL, 25 prove di stampa software incluse, 21 letture sintetiche, Chromium desktop e telefono, Bandit, sintassi JavaScript, Helm 3 e 4, indici e collegamenti PDF. [Riproduzione](docs/RC.md), [utente](docs/user_guide.pdf#page=14), [amministratore](docs/admin_guide.pdf#page=18).
- Dopo il push verificare i nove job, i manifest di 0.1.13 e latest, il digest precedente e la revisione OCI. Sul posto resta da provare un’etichetta sul rotolo effettivo, verificando testi e lettura dei codici. Nessuna migrazione di schema per questa versione.

## Lettore e lotti 0.1.12

- In Admin → Plugin attivare i singoli cataloghi. Nel Lettore scegliere Amazon.it, ePRICE, AliExpress, RS Online, Farnell, Mouser o eBay. Prima viene consultato l’archivio locale. Verificare prodotti ambigui e pagine senza identificativo. Le prove usano risposte simulate, senza credenziali reali. Con SP-API o Keepa attivi, il Lettore li consulta prima del sito Amazon.it. Keepa può consumare token.
- Scarica giacenze consente la selezione di articoli, lotti e seriali. L’operazione è atomica e richiede conferma. Per i trasferimenti verificare la destinazione letta con scanner o foto prima di confermare. La migrazione 0.1.12-001 introduce un URL documentale per lotto, con suggerimenti per frequenza e mantenimento nei trasferimenti parziali.
- [Riproduzione](docs/RC.md), [utente](docs/user_guide.pdf#page=24) e [amministratore](docs/admin_guide.pdf#page=41). Dopo la CI controllare entrambi i manifest e la revisione OCI. Prima di un futuro aggiornamento dell’impianto provare il ripristino isolato di database e volumi, verificare gli URL e confrontare giacenze e seriali.

## Panoramica, lingue e categorie 0.1.11

- L’accesso apre la Panoramica. Il catalogo è in /articles e i precedenti filtri sulla radice continuano a funzionare. I grafici usano i dati di inventario, le variazioni di saldo negli ultimi sette giorni UTC e i valori separati per valuta.
- La migrazione 0.1.11-001 mantiene le associazioni e sostituisce l’unicità globale con quella tra categorie sorelle. La scheda permette di modificare più percorsi o creare una sottocategoria sul momento, con controllo delle modifiche concorrenti.
- Admin → Plugin gestisce i quattro cataloghi inclusi e la lingua del sito. Auto usa le preferenze del browser. La scelta personale viene salvata in un cookie. I dizionari sono stati preparati con traduzione automatica offline e revisione mirata delle schermate principali. Resta utile una revisione linguistica completa delle voci tecniche.
- [Riproduzione](docs/RC.md), [utente](docs/user_guide.pdf#page=23) e [amministratore](docs/admin_guide.pdf#page=40). Verificare i tag e la revisione OCI al termine di Actions. Prima di un successivo aggiornamento del sito verificare backup, ripristino e assegnazioni di categoria su una copia.

## Codici, categorie e ubicazioni 0.1.10

- Il primo aumento da Modifica giacenza ora consente di scegliere o creare una posizione e inserire seriali. Su 0.1.9 Aggiungi batch conservava già la posizione anche creandola sul momento. Le prove sono su dati sintetici. Il numero di lotto è distinto dal percorso. La migrazione 0.1.10-001 aggiorna i testi dei collegamenti certi. Per i lotti privi di ubicazione occorre identificare la posizione fisica e usare Assegna ubicazione.
- Aggiunti barcode articolo e PN facoltativi. Se più articoli corrispondono il lettore propone una scelta. Per lo scarico selezionare i seriali e verificare il residuo. In Gestione categorie la cancellazione di un ramo conserva gli articoli. Da Nuovo articolo si può creare una categoria senza lasciare la scheda.
- [Riproduzione](docs/RC.md), [utente](docs/user_guide.pdf#page=22) e [amministratore](docs/admin_guide.pdf#page=39). Verificare su CI gli otto controlli e il job di pubblicazione, poi entrambi i manifest, la revisione OCI e la conservazione della 0.1.9. Backup verificato di database e volumi prima di qualsiasi aggiornamento del sito.

## Avvio PostgreSQL 0.1.9

- Riprodotto l’errore della 0.1.8 con due worker, lotti con chiave intera e una tabella locations senza norm. Il controllo della struttura precede la creazione della rubrica. La migrazione condizionale 0.1.9-001 conserva la tabella legacy_locations con i vincoli storici. Importa anche le ubicazioni libere e collega i lotti in base ai riferimenti e ai percorsi disponibili.
- L’avvio va verificato su una copia rappresentativa del sito. Le prove usano dati sintetici con la struttura storica delle due tabelle, compresi place, position, notes e qr_code. Il lettore riconosce i codici storici univoci anche dopo il ripristino. Vedere [prove e riproduzione](docs/RC.md) e [manuale amministratore](docs/admin_guide.pdf), pagina 5. Il backup dell’app include rubrica attiva, giacenze e numeri storici dei lotti. Per la tabella originale e i vincoli serve il backup completo PostgreSQL.
- Verificare CI, digest, architettura e revisione OCI prima di aggiornare il sito. Conservare PVC, Secret e Ingress, salvare database e volumi e impostare esplicitamente l’immagine 0.1.9 dopo la pubblicazione. Controllare /ready, scorte e collegamenti. La verifica del sito resta separata.

## Avvio PostgreSQL 0.1.8

- Riprodotto su PostgreSQL con due worker il fallimento di avvio della 0.1.7 durante la migrazione delle ubicazioni. Una colonna location_id intera già presente rimaneva invariata dopo ADD COLUMN IF NOT EXISTS. Il confronto con la stringa vuota falliva prima dell’apertura del servizio.
- La 0.1.8 separa in transazione gli identificativi numerici storici dai nuovi UID. La migrazione condizionale 0.1.8-001 usa il percorso se disponibile. Per i numeri privi di percorso controllare l’ubicazione fisica. Vedere [prove e riproduzione](docs/RC.md) e [manuale amministratore](docs/admin_guide.pdf), pagina 5.

## Interfaccia e manuali 0.1.7

- Magazzino ed Etichette seguono le anteprime approvate. Verificare sia la vista per riga con il riquadro di dettaglio sia la griglia. La barra inferiore porta alle funzioni principali sul telefono. I conteggi seguono la ricerca su tutte le pagine.
- L’immagine apre lo zoom. Per raddrizzare la faccia piana di un articolo, usare Modifica foto attuale o caricare uno scatto. Appiattisci propone quattro angoli modificabili. Solo la conferma nella scheda invia la foto scelta per il salvataggio. Il lettore continua a usare l’inquadratura intera.
- Manuali utente, amministratore e produzione AgID in Markdown e PDF, con copertine fotografiche, dati dell’app e indice navigabile. Prove e limiti in [docs/RC.md](docs/RC.md).

## Etichette 0.1.6

- Aprire Etichette oppure Esporta etichetta su una scheda articolo, ubicazione o lotto. Per la B3S il formato iniziale è 50 × 30 mm a 203 dpi. Importare il PNG intero nell’app, collegare la stampante dal telefono e verificare una prova con Lettore. Lo stesso controllo vale per altre termiche, PDF al 100% e file ZPL. Supporti e collegamenti fisici restano da verificare.
- La composizione non effettua scritture di magazzino. L’immagine include Cairo e DejaVu Sans. Nessuna modifica ai dati persistenti della 0.1.5. Le etichette sono locali al magazzino. Il vecchio SVG per aprire il link web rimane disponibile. Vedere docs/RC.md per le prove di rilettura e i limiti.

## Novità e verifica della 0.1.5


- Aggiornare solo dopo backup. Il primo avvio collega le ubicazioni testuali ai record della rubrica. Controllare il QR SVG con il nome pubblico dietro HAProxy, l’importazione di loghi e sedi vuote, la ricerca e il completamento dei soli dati mancanti. Conservare Secret, PVC e Ingress.
- Inventario usa una lettura coerente dei dati correnti e valorizza i costi per valuta. Sposta giacenza divide i lotti in transazione e mantiene i riferimenti all’archivio dei lotti d’origine. Testare seriali e totale prima e dopo la divisione.
- Lettore riceve input da tastiera oppure fotocamera e galleria. La consultazione è locale. L’inserimento da provider richiede scrittura. Le prove HID sono simulate. In Admin configurare solo i cataloghi necessari. Vedere docs/RC.md per le prove pubbliche e le API simulate. Per le offerte controllare dati e variante prima della conferma. Verificare ancora su hardware reale e sul dominio del sito.
- Le tabelle si dispongono a schede secondo lo spazio disponibile. Verificare mouse, tastiera e pressione prolungata. I manuali e la brochure sono aggiornati anche in PDF.

## Procedure conservate

- Eseguire il backup e controllare lo spazio disponibile negli upload. Da Admin → Import InvenTree usare lo stesso URL, Inventario completo, Completa e Copia foto e loghi dei produttori. Disattivare Carica giacenze per la sola correzione di anagrafiche e foto. Controllare i codici proposti e i download falliti. La chiave tecnica cambia solo se il riferimento è riconosciuto e la chiave di destinazione è libera. I codici precedenti univoci restano ricercabili. Il ripristino dei dati richiede il backup.
- Il ritaglio è una proposta calcolata dalla CPU del server su una copia ridotta. Non richiede pesi AI. Un tocco sull’originale guida la selezione. Verificare anche la scelta di usare lo scatto intero, la sostituzione, la rotazione e l’annullamento. OCR e provider facoltativo conservano l’inquadratura completa. Si salva solo la foto scelta per la scheda.
- Vedere docs/RC.md per i limiti su soggetti multipli e i test su immagini pubbliche. Restano da verificare sul sito la fotocamera fisica, la raggiungibilità dei media protetti e la disponibilità dello spazio. Nessun nuovo volume obbligatorio per l’editor.

## Ripresa operativa

- Verificare SHA remoto, file .handoff, issue, PR e tutti i job. Il publisher usa l’immagine linux/amd64 già provata in CI e controlla i digest precedenti. Verificare manifest e metadati sul registry prima di annunciare la pubblicazione.
- L’importazione InvenTree legge anche anagrafiche collegate, descrizioni, foto, ubicazioni, costi e giacenze. Per recuperare una vecchia importazione scegliere Inventario completo, modalità Completa e anteprima. Le schede locali estranee, gli stock già ricevuti e le frazioni non rappresentabili restano protetti. Usare scripts/check_inventree.py contro un server 1.8.0 isolato.
- L’interfaccia Archivio cerca su tutti i livelli della gerarchia e per produttore. Le rettifiche mantengono i lotti. La cancellazione articolo richiede conferma esplicita e saldo nullo verificato dal server sotto lock.
- Storico e archivio si inizializzano con la migrazione 0.1.3-002. L’andamento dei saldi parte dall’apertura. I prezzi di acquisto datati si leggono dai lotti. La cancellazione dell’articolo non rimuove i documenti. Le scadenze sono facoltative e amministrative.
- Il supervisore del container esegue app.maintenance. Controllare coda, ultima esecuzione, retention e ambiente prima del ripristino. Il backup include dati, upload, documenti storici, profili AI ed estensioni. Conservare separatamente chiavi e variabili. I modelli si riscaricano. Test S3 solo su emulatore. Audit riservato, ricerca e purge manuale e automatico sono controlli tecnici. Le politiche e le verifiche di conformità dipendono dal sito.
- Il catalogo è su GitHub in plugins/catalog.json. Contratto dichiarativo, aggiornamenti compatibili e integrità in plugins/README.md. Le estensioni sono salvate nel database. La rimozione dei plugin inclusi agisce sul registro attivo. Il plugin AI conserva il proprio ciclo di installazione e rimozione.
- Manuali utente e amministratore e brochure in docs, Markdown e PDF. Procedura, test e limiti in [docs/RC.md](docs/RC.md). Conservare le regole del [protocollo](.handoff/PROTOCOL.md), lo [stato](.handoff/state.json), le [attività](.handoff/tasks.json) e la [cronologia](.handoff/history.jsonl).

Per il sito non è necessaria una conversione a Helm. Mantenere Secret, PVC e Ingress HAProxy. Rilevare lo spazio disponibile e la dimensione delle copie prima di decidere eventuali estensioni. Non disporre modifiche al cluster da questo ciclo.

## 0.1.4 · Correzione del confronto fotografico

Sul commit [0543181](https://github.com/desalvo/store-organizer/actions/runs/52878833039) sono passati sette controlli, compreso InvenTree con 102 parti. La prova del container si è fermata sulla sostituzione rapida della foto. Nessuna pubblicazione da quel tentativo. La finestra ora annulla la richiesta e scollega i comandi prima di chiudersi. Il test aggiuntivo simula tre selezioni consecutive e un evento di chiusura tardivo, poi verifica che la scelta sia confermabile e reversibile. Verificare tutti i job del nuovo commit e il digest sul registro pubblico.
