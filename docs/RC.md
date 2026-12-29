# Store Organizer 0.1.0-rc.1 · RC1 tecnica

## Build 2026122903 del 29 dicembre 2026

La RC1 tecnica prosegue il lavoro della build 2026122902, qualificata nei [quattro job della CI](https://github.com/desalvo/store-organizer/actions/runs/52600479795). Ora un quinto job verifica le letture EAN su fotografie pubbliche. Il risultato della RC1 si consulta nella [CI di main](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain). Per collaudare un aggiornamento dal 16 giugno si usa il commit fe43838, build 2026061605. La pipeline non crea tag e non pubblica immagini.

## Prove di laboratorio

| Area | Risultato e limiti |
| --- | --- |
| Suite applicativa | La suite comprende 101 test su SQLite e 102 su PostgreSQL con la copia di giugno. Le suite condividono la maggior parte dei casi. I due avvisi di deprecazione provengono da ldap3 e pyasn1. |
| InvenTree 1.8.0 | Istanza locale da sorgente 73d4162 e container in CI. Il database del servizio InvenTree usa PostgreSQL 17 per il client pg_dump incluso. Store Organizer è collaudato su PostgreSQL 18. Importate via API 101 parti di prova su due pagine. La prima conferma crea 100 articoli e mantiene una scheda locale. La seconda aggiorna 101 schede. Restano 12 pezzi e la marca locale sulla scheda preesistente. Verifiche aggiuntive tramite Chromium a 390 × 844 con entrambe le modalità e i due manuali online. |
| Fotografie | Chromium desktop e mobile verificano caricamento multiplo, rotazione, ingrandimento, salvataggio della foto, annullamento e conferma di un nuovo lotto sulla scheda riconosciuta. La quantità finale dei due percorsi è di 20 pezzi complessivi. Un secondo avvio applicativo sullo stesso schema PostgreSQL ha confermato 5 articoli, 20 pezzi e 2 lotti da etichetta. |
| Lettura dei codici | 21 codici primari corretti su 21 immagini sintetiche. Tre test aggiuntivi leggono GTIN, lotto e seriale GS1 tramite DataMatrix, Code 128 e QR Digital Link. |
| Accesso | LDAP su directory temporanea UnboundID con ricerca e bind. Provider OIDC di laboratorio con discovery, scambio HTTP del codice e firma RS256. Verificati utente disattivato, nonce errato, riuso della risposta e modifica delle credenziali del client. |
| Recupero | Da ciascun database di giugno si confrontano 25 articoli, 50 lotti, 250 pezzi, due utenti, 25 foto JPEG e 25 documenti PDF dopo il ripristino in una nuova destinazione. I file vengono confrontati byte per byte. |
| Modello visivo | Il test simula la risposta del servizio e la sua indisponibilità. La funzione è opzionale e disabilitata per impostazione iniziale. |

La CI esegue Bandit e pip-audit. Validati il workflow con actionlint, la sintassi JavaScript e il rendering delle due configurazioni Kubernetes. Le verifiche locali non comportano un deploy.

## Prova del lettore su immagini pubbliche

Per ogni fotografia il controllo valuta il **codice articolo precompilato**, prima di qualsiasi correzione. Un campo vuoto conta come astensione anche quando ci sono alternative selezionabili. Una lettura diversa da quella attesa conta come errore. Più fotografie possono mostrare lo stesso prodotto. Le percentuali descrivono questi campioni, senza stimare l’accuratezza su un magazzino diverso.

In totale sono state usate 822 immagini pubbliche. Le tabelle della versione finale coprono 814 immagini con riferimento, con 544 proposte corrette, 3 errate e 267 astensioni. Restano fuori dal conteggio tre foto prive di codice atteso e cinque esempi di dispositivi. Le serie comprendono sia casi di sviluppo sia prove separate.

### ArteLab

Sono state elaborate tutte le 430 fotografie del [Medium Barcode 1D](https://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.html). Dopo aver ordinato i percorsi dello ZIP, una foto ogni cinque a partire dalla prima è stata riservata allo sviluppo, per un totale di 86. Su queste le letture corrette sono passate da 43 a 48, con zero errori e 38 astensioni dopo la prima modifica.

La prima prova sulle altre 344 immagini ha trovato tre annotazioni vuote, escluse dai conteggi di correttezza. Su 341 immagini valutabili ha prodotto **202 letture corrette, 5 errate e 134 astensioni**. Quattro errori riguardavano simboli letti su strisce sottili. Il quinto era una sequenza numerica ricavata dall’OCR in una riga con altre cifre. Ora il lettore scarta quei rilevamenti troppo stretti e lascia i frammenti numerici fra le alternative da verificare.

La tabella riporta la **riprova sull’intero archivio** dopo la correzione. Include le immagini usate per diagnosticare gli errori.

| Serie | Corrette | Errate | Astensioni | Senza riferimento |
| --- | ---: | ---: | ---: | ---: |
| Con autofocus | 192 | 1 | 21 | 1 |
| Senza autofocus | 47 | 0 | 166 | 2 |

Fonte e attribuzione per i dati ArteLab, licenza CC BY 3.0. Alessandro Zamberletti, Ignazio Gallo, Moreno Carullo ed Elisabetta Binaghi, *Neural Image Restoration For Decoding 1-D Barcodes Using Common Camera Phones*, Computer Vision, Imaging and Computer Graphics. Theory and Applications, Springer Berlin Heidelberg, 2011.

### ZXing

Le [immagini e annotazioni ZXing](https://github.com/zxing/zxing/tree/9ffe6068c4d625d43d137f3dbac864336a472a02/core/src/test/resources/blackbox) provengono da una revisione fissata. Le sei serie EAN sono un controllo di regressione. Le nove serie UPC sono state prese dopo le correzioni, per una prova separata. Il confronto UPC usa la forma GTIN a 14 cifre ed espande UPC-E in UPC-A senza alterare la scheda.

| Serie | Corrette | Errate | Astensioni |
| --- | ---: | ---: | ---: |
| EAN-13 ed EAN-8 prima degli interventi | 124 | 2 | 39 |
| EAN-13 ed EAN-8 con la RC1 | 137 | 0 | 28 |
| UPC-A | 123 | 1 | 43 |
| UPC-E | 45 | 1 | 9 |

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
4. Sulla stessa copia di ZXing esegui `python -m scripts.check_upc /percorso/zxing/core/src/test/resources/blackbox`. Per ArteLab scarica lo [ZIP originale](https://artelab.dista.uninsubria.it/downloads/datasets/barcode/medium_barcode_1d/medium_barcode_1d.zip) ed esegui `python -m scripts.check_artelab /percorso/medium_barcode_1d.zip --split all`. Il programma verifica l’impronta dell’archivio. I gruppi originari si selezionano con `--split dev` e `--split test`.
5. Usa gli ambienti usa e getta descritti nel workflow per InvenTree, LDAP, OIDC e il browser. I programmi di prova scrivono dati di laboratorio. Non collegarli a istanze operative.
6. Per il recupero segui il manuale amministratore. La verifica dello ZIP con `python -m app.restore_files backup.zip recupero` crea una nuova cartella. Per PostgreSQL ripristina anche le tabelle nello schema vuoto con `python -m app.restore_postgres backup.zip`.

## Ambito della RC1

La build è destinata al collaudo assistito. Serve la verifica dell’operatore prima di registrare una scheda o caricare un lotto. I risultati dei codici non misurano il riconoscimento del nome o dell’oggetto.

Prima di adottarla in un magazzino operativo, provare gli smartphone, un campione di etichette del sito e una copia del proprio inventario. Verificare anche gli eventuali servizi esterni abilitati sul sito. La qualifica tecnica è separata da tag, pubblicazione e deploy.
