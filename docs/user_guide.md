# Store Organizer · Manuale utente

Versione 0.1.26 · Build 2027010202 · 2 gennaio 2027

Alessandro De Salvo · EUPL-1.2 · https://github.com/desalvo/store-organizer

## Indice

- 01 · Primi passi
- 02 · Lettori e articoli
- 03 · Foto e riconoscimento
- 04 · Giacenze e ubicazioni
- 05 · Etichette e stampa
- 06 · Inventario e report
- 07 · Importazione da InvenTree
- 08 · Plugin e strumenti
- 09 · Appendice · Rotoli e problemi di stampa
- 10 · Codici, seriali e ubicazioni
- 11 · Panoramica, lingue e categorie
- 12 · Scansioni e movimenti
- 13 · Operazioni multiple
- 14 · Strumenti di magazzino
- 15 · Assegnazioni e acquisti
- 16 · Magazzino AR e 3D Mapper
- 17 · App e misure sul campo
- Appendice · Cataloghi e misure
- Appendice · Più magazzini
- Appendice · La beta su iPhone e iPad
- Appendice · Demo e manuali sul telefono

## 01 · Primi passi

## Scopo

Store Organizer è un'applicazione web per consultare e organizzare articoli di magazzino. Gli articoli possono essere ricercati manualmente oppure tramite barcode e QR code acquisiti da un lettore fisico compatibile con input da tastiera.

## Accesso e ruoli

Accedi con l’account locale oppure usa LDAP o SSO se l’amministratore li ha configurati. I comandi visibili dipendono dal ruolo.

- **Reader** consulta il magazzino, cerca codici locali ed esporta etichette.
- **Writer** può anche registrare articoli, gestire lotti, foto e documenti e correggere le giacenze.
- **Admin** gestisce inoltre utenti, configurazione, importazione InvenTree, backup e audit.

## Magazzino su computer e telefono

In Archivio la barra laterale raccoglie articoli, classificazioni, produttori, amministrazione e manuali in base al ruolo. Sul telefono apri **Menu** nella barra in basso. Il pulsante con le iniziali apre il profilo, le informazioni sulla build e il comando Logout.

- Digita un nome, una marca o un codice nella barra di ricerca e premi Invio. Da tastiera il tasto / porta alla ricerca.
- Scegli una categoria oppure apri **Filtri** per indicare la quantità da superare. **Azzera filtri** torna al catalogo completo.
- L’**Elenco** mostra foto, codice, disponibilità e unità. I totali in alto comprendono tutte le pagine del risultato. Ogni articolo conta una sola volta. Per sfogliare le foto scegli **Griglia**. Sul telefono puoi cambiare vista da **Filtri**.
- Su uno schermo ampio scegli una riga per vedere a destra le unità per ubicazione. Da qui puoi esportare l’etichetta e, se autorizzato, spostare la giacenza. Con più lotti scegli quello di origine.
- Premi la freccia a destra o tocca di nuovo il nome selezionato. Sul telefono e in griglia basta un tocco sul nome. La finestra mostra i lotti e i comandi **Scheda articolo** e, se autorizzato, **Aggiungi lotto**. La foto apre l’ingrandimento.
- In fondo alla pagina apri **Gestione per categoria e lotto** per correggere quantità e classificazioni. La paginazione di questa sezione è indipendente dalle 24 schede per pagina del catalogo.

## Applicare un filtro a tutto il catalogo

In **Filtri** inserisci il valore in **Quantità maggiore di**. Il conteggio di anteprima riguarda la pagina corrente. Premi **Applica filtri** per interrogare l’intero inventario.

## Come leggere la guida

Cerca una parola da **Manuali** oppure apri il PDF e seleziona un capitolo nell’indice. Nel PDF puoi tornare all’indice dal piè di pagina. In caso di dubbi sulla versione, premi le iniziali del profilo e apri **Informazioni**. Il logo a forma di cassettiera riporta al magazzino.

## 02 · Lettori e articoli

## Lettore esterno, fotocamera e galleria

1. Collega un lettore USB o associa il dispositivo Bluetooth in modalità tastiera HID. Per il Wi-Fi usa un ricevitore o il software del lettore che scrive i caratteri nel campo attivo. Allinea la lingua della tastiera su entrambi i dispositivi, soprattutto per i simboli degli URL.
2. Scegli **Lettore**. Seleziona l’operazione, porta il cursore su **Codice** e leggi l’etichetta. Configura il suffisso Invio. Se il dispositivo usa Tab attiva la casella corrispondente. In assenza di suffisso premi **Leggi codice**.
3. **Cerca in magazzino** apre la scheda locale. I QR di lotto e ubicazione aprono direttamente le rispettive schede. Puoi cercare un lotto per ID o tag univoco e un’ubicazione per nome univoco, percorso o identificativo. Per tornare alla lettura usa Indietro.
4. Con permessi di scrittura, **Cerca e inserisci articolo** controlla prima il magazzino e poi i provider abilitati. Salva il prodotto se la ricerca ha esito positivo. In caso contrario completa la scheda proposta.
5. Puoi anche scegliere **Scatta foto** o **Scegli dalla galleria**. Seleziona il simbolo corretto se ne compare più di uno. Per leggere anche il testo e combinare fino a quattro foto usa il collegamento in fondo al lettore. I codici QR generici non aprono automaticamente siti esterni.

## Quali codici si possono leggere

Nel campo “Barcode, QR code o URL con GTIN/EAN/UPC/ISBN” inserire manualmente il codice o scansionarlo con un reader. L'applicazione supporta:

- barcode monodimensionali EAN/UPC/GTIN/ISBN;
- QR code che contengono codici, URL o payload testuali;
- URL o QR code che contengono parametri `barcode`, `ean`, `upc`, `gtin` o `isbn`, oppure un GTIN/EAN/UPC/ISBN nel testo.

Se un articolo non è presente nel database locale, solo utenti Writer o Admin possono recuperarlo da provider esterni e registrarlo automaticamente.

## Se il prodotto è nuovo

Apri **Nuovo articolo** e cerca il codice. Se conosci solo il nome, avvia la ricerca per nome. Quando il servizio trova un EAN, GTIN, UPC o ISBN può usarlo per interrogare i cataloghi abilitati. Controlla prima se l’articolo esiste già, anche con una grafia diversa.

Se non arriva una scheda completa, usa i collegamenti di verifica oppure inserisci i dati manualmente. Compila almeno codice o SKU e nome. Aggiungi, se disponibili, produttore, categoria, provenienza, quantità, data, prezzo, descrizione e immagine. Verifica le proposte prima di confermare. Per una semplice consultazione usa **Lettore → Cerca in magazzino**.

## Dove cercare i dati mancanti

Le fonti dipendono dai plugin installati. DuckDuckGo può fornire una risposta strutturata. Google Web Search può proporre una ricerca per nome o codice. BarcodeFinder Web, ShoppingScraper, Dynamsoft, EAN-Search.org, Scanbot, Verified by GS1 e Go-UPC offrono verifiche manuali. Aprire un collegamento di verifica lascia invariata la scheda.

Se il dispositivo inserisce caratteri sbagliati, controlla il layout della tastiera su entrambi i dispositivi. Se la ricerca resta in attesa, verifica il suffisso Invio o Tab e riporta il cursore nel campo Codice.

## Articoli da link e offerte dei lotti

In **Nuovo articolo** incolla il collegamento condiviso di una pagina prodotto Amazon o di un altro negozio. Se necessario premi **Leggi scheda pubblica**. Verifica codice prodotto, marca, descrizione, foto, prezzo, valuta, disponibilità e venditore quando presenti. Salva per conservare la fonte nella scheda. Usa solo URL pubblici privi di credenziali e dati personali.

Il risultato dipende dai dati pubblici leggibili. Una pagina di ricerca, un accesso obbligatorio, una richiesta di verifica o contenuti caricati solo da script possono impedire l’estrazione. In tal caso usa **Compila dal testo copiato** o il codice prodotto. Il prezzo proposto in catalogo resta distinto dal costo di acquisto.

Nella scheda del lotto, **Offerta del lotto** propone il collegamento dell’articolo. Puoi sostituirlo e scegliere **Salva solo link** oppure **Ricontrolla offerta**. Controlla variante, venditore e prezzo, quindi usa **Conferma rilevazione** entro 15 minuti. Le rilevazioni precedenti restano consultabili nel lotto. **Usa link articolo** ripristina la fonte comune. La verifica avviene su richiesta e lascia invariati giacenza e costo di acquisto.

## 03 · Foto e riconoscimento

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

## Scegliere quando usare l’AI

In **Magazzino → Leggi etichetta** carica da una a quattro foto dello stesso articolo. Con la casella vuota il server legge testo, barcode e QR localmente. Se il modello è pronto, accanto alla casella compare la destinazione scelta dall’amministratore. **Plugin interno** elabora le foto sul server dello store. Per un provider esterno controlla il nome e il dominio prima di autorizzare l’invio.

Seleziona la casella per la singola lettura e premi **Leggi foto**. Se il provider è cambiato, ricarica la pagina e ricontrolla la destinazione. Se il servizio non risponde puoi usare il risultato locale. Controlla sempre le proposte del modello con la foto, soprattutto codici simili, lotti e numeri di serie. La scheda viene registrata con la conferma finale.

L’amministratore può installare, provare, aggiornare o rimuovere i pesi e scegliere il provider da **Admin → Intelligenza artificiale**. Se manca la casella verifica che il motore sia pronto e riapri la pagina.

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

## Sostituire la foto in archivio

In **Modifica articolo** controlla nome e descrizione. Scegli un file o inserisci un collegamento pubblico all’immagine. Dopo il salvataggio riapri la scheda per controllare la copia locale. Se un dato letto dalla targhetta è incerto, verifica il modello sul prodotto prima di registrare una nuova scheda.

## 04 · Giacenze e ubicazioni

## Trovare un articolo e correggere la giacenza

In **Categorie** digita una parte del nome o del percorso. I suggerimenti ignorano maiuscole e accenti. Seleziona un risultato oppure usa le frecce e Invio. Il tasto Esc cancella la ricerca. Apri le sottocategorie con la freccia accanto al nome. Selezionando il nome del ramo ottieni anche gli articoli discendenti, conteggiati una volta per codice. Sul telefono puoi usare **Menu** oppure **Filtri** accanto alla ricerca.

In **Produttori** cerca il nome e premi **Vedi articoli**. Con un solo risultato puoi premere Invio. Combina il filtro con una categoria o una ricerca e usa **Rimuovi filtro** per tornare agli altri produttori. Nella ricerca del magazzino puoi digitare anche una posizione, un lotto, un seriale, una descrizione o un codice MPN o SKU importato.

Da **Magazzino** seleziona l’articolo e apri **Modifica giacenza** o **Scheda articolo**. Writer e Admin possono scrivere il valore disponibile e premere **Salva giacenza**. Con più lotti modifica le righe interessate, controlla il nuovo totale e salva. Se un altro operatore ha modificato le quantità, ricontrollale. Per modificare un’ubicazione apri il singolo lotto.

**Elimina articolo** diventa disponibile solo a giacenza zero. Verifica il codice nella richiesta di conferma. Annulla per conservare la scheda. Se confermi, la cancellazione rimuove i lotti vuoti e le associazioni. I documenti restano consultabili in archivio. Il server ricontrolla le quantità di tutti i lotti. Conserva un backup prima di eliminare dati.

## Registrare un lotto

Apri **Aggiungi lotto**. Registra la quantità e la data di riferimento. Se occorre, indica ubicazione, seriali, note, **Tag (opzionale)** e **Prezzo unitario di acquisto**. Il codice della scheda identifica il prodotto, mentre un lotto distingue le quantità della singola partita.

Per modificare il lotto apri la data. Svuota il campo del tag o del prezzo e salva per rimuoverlo. Una rettifica rapida della quantità conserva il tag. A zero l’amministratore può aver previsto la rimozione automatica del lotto.

**Esempio.** Hai 48 cuscinetti nello scaffale A-01. Ne sposti 16 in A-02. Verifica che il riepilogo indichi 32 nella prima ubicazione, 16 nella seconda e ancora 48 in totale.

## Ubicazioni e trasferimenti

In **Ubicazioni** inserisci nome, posizione facoltativa e note. Cerca per percorso, apri la scheda e controlla i lotti. Puoi scaricare il QR in SVG o stampare l’etichetta. **Lettore** riconosce i QR storici univoci anche dopo la rinomina. Per i duplicati stampa i nuovi QR. Puoi eliminare solo ubicazioni senza lotti.

Nell’inserimento di un lotto scegli dall’elenco o usa **Nuova ubicazione**. La nuova voce resta selezionata e il modulo conserva i dati già digitati. Per una rettifica usa le frecce o digita la quantità e salva. Nelle liste i pulsanti compatti mostrano la spiegazione al passaggio del mouse, con il focus della tastiera o con una pressione prolungata. Lo spazio disponibile determina quando la tabella passa a schede.

Per cambiare scaffale apri **Sposta giacenza** dalla scheda articolo o dal lotto. Scegli l’ubicazione di arrivo o creane una. Tutta la quantità conserva il lotto e il QR originali. Se ne trasferisci solo una parte, seleziona gli eventuali seriali da spostare e conferma. La parte trasferita ha un nuovo ID e QR, lo stesso tag, la stessa data, il costo e lo storico delle offerte alla data della divisione. Il saldo complessivo non cambia. I documenti restano consultabili dall’archivio dei lotti d’origine. Se il saldo di partenza è cambiato ricarica la scheda.

## Gestione categorie e sottocategorie

Apri **Gestione categorie** nel menu principale. La pagina di gestione categorie mostra ora una struttura ad albero: le sottocategorie sono visualizzate all'interno della categoria padre, in sezioni collassabili. La pagina include una ricerca dedicata per trovare rapidamente categorie e sottocategorie da aggiornare o eliminare.

L'eliminazione di una categoria richiede sempre conferma. Se viene eliminata una categoria padre, vengono eliminate anche le sottocategorie figlie. Gli articoli non vengono cancellati; vengono rimosse solo le associazioni alle categorie eliminate e, se un articolo resta senza categorie, viene assegnato automaticamente a **Senza categoria**.

Per creare una sottocategoria specifica il padre. Per associare una categoria trascinala sull’articolo nella gestione per categoria oppure scrivi le prime lettere in **Aggiungi categoria**. Se vuoi sostituire l’unica categoria di una scheda, aggiungi prima la nuova e poi rimuovi quella precedente.

In **Gestione per categoria e lotto** lo stesso articolo può comparire in più gruppi. Le caselle per categorie e articoli per categoria accettano valori da 1 a 100. Per una conta complessiva usa **Inventario**.

## Produttori e dati pubblici

Da **Produttori** cerca nome, contatti, sito o MPN. **Vedi articoli** apre il magazzino filtrato. Apri il nome per la scheda. In **Nuovo produttore** puoi cercare sul web, usare Wikidata o indicare il sito ufficiale e premere **Leggi sito**. Verifica l’identità dell’azienda, il logo e i dati proposti, poi usa **Compila solo i campi vuoti** e salva.

Nella scheda esistente **Completa dal web** esegue un aggiornamento su richiesta. Usa il sito salvato o una corrispondenza univoca. Vengono ricontrollati i dati locali al salvataggio e compilati solo i campi ancora vuoti. In caso di omonimie indica il sito ufficiale. Le funzioni richiedono il provider di ricerca web abilitato.

## Logo del produttore

Quando aggiorni il logo di un produttore inserendo un link, Store Organizer copia sempre l'immagine negli upload locali dell'applicazione e usa quel file locale per mostrarla nelle pagine. In questo modo il logo resta disponibile anche nei backup completi dell'applicazione.

Dalla pagina dettaglio produttore puoi anche caricare direttamente un'immagine logo dal tuo dispositivo. Sono ammessi PNG, JPG/JPEG, SVG, WebP e GIF fino a 5 MB. Se il produttore ha già un logo, puoi eliminarlo con il pulsante **Elimina logo**.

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

## 06 · Inventario e report

## Inventario e disponibilità

Apri **Inventario** dal menu. Ogni apertura o pressione di **Aggiorna** rileva la situazione in un unico istante, indicato in UTC. La vista include gli articoli esauriti. Mostra 40 articoli per pagina e calcola i totali su tutti i risultati. Apri **Filtra inventario** per cercare nome, codice, produttore, categoria e sottocategorie, ubicazione o disponibilità. Puoi cambiare la soglia di scorta bassa, inizialmente cinque unità.

Seleziona le barre per vedere gli articoli di una fascia di disponibilità o delle sei ubicazioni principali. Con un filtro di ubicazione la quantità di ciascun articolo comprende i soli lotti di quella sede. Il valore di acquisto somma il costo unitario di ogni lotto per la sua quantità. Le valute restano separate. Se manca la valuta del lotto si usa quella dell’articolo. Le unità non valorizzate sono indicate a parte.

Apri il nome per la scheda articolo o il singolo lotto per gestirlo. **Esporta tutti i risultati in CSV** produce una riga per lotto e include gli articoli senza lotto. L’esportazione effettua una nuova rilevazione con gli stessi filtri. Usa **Statistiche** per lo storico.

**Esempio di lettura.** Con soglia a 5, un articolo da 48 pezzi è sopra soglia, due da 4 e 3 sono in scorta bassa e uno a zero è esaurito. Le 55 unità dell’esempio sono ancora senza ubicazione. I pezzi privi di prezzo o valuta restano nel conteggio fisico anche quando sono esclusi dal valore di acquisto.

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

## 07 · Importazione da InvenTree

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

## 08 · Plugin e strumenti

## Plugin e catalogo GitHub

L’amministratore apre **Admin → Plugin**. Il catalogo si aggiorna all’apertura quando l’ultima verifica risale a oltre un’ora prima. **Aggiorna catalogo** forza una nuova lettura. Controlla la versione, premi **Installa** e poi **Abilita**. Nella pagina Statistiche vedrai i nuovi report CSV. Per rimuovere un report dalla pagina usa **Disabilita**. Per cancellare il pacchetto scegli **Disinstalla** e conferma.

- **Lista di riordino** comprende anche gli articoli esauriti e applica la soglia scelta.
- **Inventario fisico** ordina i lotti per ubicazione e aggiunge due colonne vuote per la conta e le note.
- **Lotti senza costo** evidenzia dati da completare.
- **Riduzioni di scorta** seleziona le variazioni negative nel periodo.

I connettori di ricerca e import inclusi nell’immagine si rimuovono dal registro applicativo e si possono reinstallare dalla stessa schermata. La configurazione e gli articoli rimangono disponibili. Per il modello AI apri **Gestisci il plugin AI visivo**.

## Dopo un aggiornamento

Verifica da **Informazioni** che la versione aperta sia quella prevista. Controlla la quantità di un articolo noto e confrontala con i lotti. Apri **Inventario** e ripeti il controllo senza filtri. Se c’è una differenza annota codice, ora della rilevazione e filtri attivi prima di avvertire l’amministratore.

Con un account Writer o Admin prova **Leggi etichetta** su due foto dello stesso prodotto. Verifica la destinazione dell’eventuale invio al modello e annulla prima del salvataggio. Per collaudare un rotolo nuovo ripeti la prova su un solo articolo.

## Dati da raccogliere per l’assistenza

Indica versione, build, dispositivo e browser. Per una stampa aggiungi profilo, misure, risoluzione e tipo di file. Se necessario riproduci il problema con un articolo di esempio. Escludi dalle immagini credenziali, indirizzi, dati dei fornitori e seriali reali.

## 09 · Appendice · Rotoli e problemi di stampa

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

## 10 · Codici, seriali e ubicazioni

### Identifica un componente

Conserva il codice principale, per esempio l’ASIN. In Nuovo articolo o nella scheda compila i campi facoltativi Barcode articolo e Barcode PN. Digita il valore, usa un lettore oppure premi Leggi da foto e scegli il codice. Mantieni gli zeri iniziali.

### Ricerca e codici condivisi

Nel Lettore inserisci il codice articolo, il PN, il codice lotto o il seriale completo. Se più articoli corrispondono, confronta il nome, il codice principale e il campo trovato. Apri la scheda corretta prima di registrare il movimento.

### Crea e assegna una categoria

Premi + Nuova categoria nella scheda di inserimento. Indica il nome e, per una sottocategoria, scegli la categoria superiore. Premi Crea e seleziona. La categoria è già in archivio. Salva il nuovo articolo per associarla. Per rinominarla o eliminarla apri Gestione categorie.

### Registra il primo carico

Da Modifica giacenza, se non ci sono lotti, imposta la quantità e scegli l’ubicazione. Anche in Aggiungi batch puoi usare + Nuova ubicazione. Dopo Crea e seleziona verifica il percorso e salva il carico. Inserisci un seriale per riga, anche per una sola parte dei pezzi.

### Completa un lotto precedente

Il numero dopo Lotto identifica il batch. Se leggi Nessuna ubicazione, premi Assegna ubicazione, scegli la posizione o creala e premi Salva dati batch. Lascia invariati quantità e seriali. Per cambiare il nome di una posizione apri Ubicazioni e scegli Modifica.

### Scarica solo le unità uscite

Apri Scarica per seriale e seleziona i pezzi prelevati. La quantità proposta è quella residua. Se escono anche pezzi privi di seriale, riduci ancora il valore e salva. Con tre pezzi A, B e C, selezionando B rimangono due pezzi, A e C.

## 11 · Panoramica, lingue e categorie

### Leggi la panoramica iniziale

Dopo l’accesso trovi il numero di articoli, le unità in magazzino, le scorte basse e gli esauriti. Premi un indicatore per aprire il dettaglio. Articoli apre il catalogo. Il logo riporta alla panoramica.

### Interpreta i grafici

Il grafico ad anello conta gli articoli una sola volta, anche con più categorie. Le barre giornaliere mostrano aumenti e riduzioni nette per singolo movimento negli ultimi sette giorni UTC. Sono incluse le rettifiche. Gli spostamenti interni a saldo invariato non generano entrate o uscite.

### Controlla ubicazioni e riordino

Apri una delle sei ubicazioni con più pezzi per filtrare l’inventario. Da riordinare elenca fino a sei articoli, partendo dagli esauriti. I valori di acquisto sono separati per valuta. Verifica le unità escluse quando mancano prezzo o valuta.

### Scegli la lingua

Con almeno due lingue attive, apri Lingua nella barra laterale o in Menu sul telefono. La scelta vale per questo browser. Seleziona Auto o Predefinita per tornare alla regola configurata dall’amministratore. I nomi e le note inseriti dagli utenti conservano il testo originale.

### Distingui i percorsi

Ricambi / Relè e Nuovi / Relè sono categorie distinte. Scegli il percorso completo. Per creare una sottocategoria premi + Nuova categoria, indica il nome e seleziona la categoria superiore. Nello stesso ramo il nome deve essere univoco.

### Cambia categoria dopo la creazione

Apri la scheda da Articoli e premi Modifica categorie. Spunta i percorsi da assegnare. Per crearne uno scegli + Nuova categoria e indica il nome. In Categoria superiore scegli il percorso completo oppure lascia Nessuna per creare una categoria principale. Premi Crea e seleziona e poi Salva categorie. Quantità, seriali e ubicazioni restano invariati.

## 12 · Scansioni e movimenti

### Importa dal lettore

Nel Lettore scegli Importa da eBay, AliExpress o un altro catalogo. Digita un PN come 32013-003500-100-RS o scansiona un codice con Invio o Tab. Puoi usare Scatta foto o la galleria. Scegli il simbolo se ne vedi più di uno. Premi Leggi codice. Se cambi negozio il codice resta nel campo.

### Controlla la scheda

Se il codice è in archivio, si apre la scheda. Per un PN verifica modello e confezione e premi Conferma e importa. Il PN si conserva con i trattini. Un GTIN verificato può creare direttamente la scheda a giacenza zero. Se il sito blocca la ricerca, aprila nel browser, incolla il link del prodotto e premi Verifica scheda. Se resta illeggibile usa Nuovo articolo.

### Prepara uno scarico

Scegli Scarica giacenze dal magazzino o dal Lettore. Scansiona uno o più articoli, anche tramite foto. Scegli articolo e lotto se il codice è condiviso o ci sono più lotti. Per pezzi senza seriale puoi ripetere la scansione dello stesso lotto non serializzato o impostare la quantità. Controlla il totale in uscita.

### Scegli i seriali e conferma

Spunta i seriali da scaricare. Per un lotto misto aggiungi il numero di pezzi senza seriale. Per esempio, con A, B e un pezzo senza seriale, scegli B e indica un pezzo senza seriale per lasciare A. Premi Conferma scarico e controlla il riepilogo. Annulla lascia invariate le scorte. Se un lotto è cambiato, rimuovilo dalla lista e ripeti la scansione.

### Sposta giacenza

Apri il lotto e scegli Sposta giacenza. Mantieni la scelta manuale oppure scansiona il barcode o QR della destinazione nel campo dedicato. Invio o Tab seleziona il percorso. Puoi usare anche la fotocamera o una foto. Verifica percorso, quantità e seriali prima di confermare.

### Collega i documenti del lotto

In Aggiungi lotto o Modifica dati batch compila URL documentazione di acquisto. Scrivi parte del dominio o del percorso per vedere prima gli indirizzi più usati. Puoi incollare un nuovo URL HTTP o HTTPS, modificarlo o svuotarlo. Se dividi il lotto, il collegamento resta su entrambe le parti.

## 13 · Operazioni multiple

### Cerca e seleziona

In Articoli cerca per nome, codice, categoria o ubicazione. Usa “categoria:Ricambi/Relè” anche per le categorie secondarie o “ubicazione:Deposito/A3” per uno scaffale. Tocca la casella o lo spazio intorno. Seleziona pagina agisce sui risultati visibili. Il trattino indica una selezione parziale.

### Cambia più categorie

Premi Modifica categorie. Aggiungi conserva le categorie già assegnate. Sostituisci imposta lo stesso insieme su tutti gli articoli selezionati. Rimuovi toglie solo le associazioni indicate. Se rimuovi l’ultima, resta Senza categoria. Puoi creare una categoria con + Nuova categoria e selezionare più percorsi.

### Verifica e salva

Premi Vedi riepilogo. Confronta Prima e Dopo per ogni articolo. Premi Indietro per correggere la scelta oppure Salva categorie per applicarla. Una categoria appena creata rimane in archivio anche se annulli le assegnazioni.

### Scegli i lotti e la destinazione

In Articoli seleziona i prodotti e premi Sposta giacenze. Controlla tutti i lotti disponibili, anche quelli in altre ubicazioni. Puoi selezionare i singoli lotti direttamente da Inventario, dalla scheda articolo o dalla scheda di un’ubicazione. Scegli la destinazione dall’elenco, creala oppure leggi il barcode o il QR con il lettore, Scatta foto o la galleria.

### Sposta una parte o tutto

Deseleziona i lotti da lasciare fermi. Indica per ciascuno la quantità da spostare. Per un lotto intero i seriali seguono tutte le unità. Per uno parziale spunta i seriali in partenza. Ad esempio, per spostare due pezzi di cui uno con seriale, indica 2 e spunta quel seriale. Deve essere disponibile almeno un pezzo senza seriale.

### Conferma il movimento

Premi Vedi riepilogo e verifica destinazione, quantità, residui e seriali. Conferma trasferimento applica tutte le righe insieme. Il lotto diviso conserva i riferimenti di acquisto e rimanda ai documenti d’origine. La quantità totale di ogni articolo resta invariata. Se i dati sono cambiati, riparti dalla lista aggiornata.

## 14 · Strumenti di magazzino

### Cerca con la voce

Da Articoli premi il microfono nel campo di ricerca. Nella pagina Ricerca vocale toccalo per iniziare. Chiedi «Dove sono i relè da 12 volt?». Tocca di nuovo per fermarti o annulla. Correggi il testo o digita la domanda. Con Risposta parlata attiva, premi Ascolta per sentire disponibilità e ubicazioni.

### Restringi i risultati

Premi Chiedi ancora sul prodotto e chiedi «Quanti ne ho in laboratorio?». Confronta la quantità nel locale con quella complessiva. Quando due cassetti si chiamano A3, scegli il percorso completo. Per estendere la ricerca rimuovi il filtro Ubicazione. Un comando di spostamento o scarico prepara una proposta. Devi scegliere i lotti e confermare.

### Confronta le caratteristiche

In Ricerca parametrica seleziona un articolo e inserisci una caratteristica per riga, ad esempio C = 100 µF e V = 25 V. Cerca «condensatori 100 µF almeno 25 V» o usa i filtri. Consulta Dati mancanti per completare le schede. La ricerca semantica aiuta a trovare componenti con nomi diversi. Verifica sempre le specifiche.

### Trova il cassetto

Apri Mappa del magazzino e scegli il locale. Segui il percorso indicato sulla scheda. Se il cassetto è associato a una luce, premi il pulsante accanto all’ubicazione. L’accensione è temporanea.

### Conta un’ubicazione

Avvia Inventario guidato, scegli l’ubicazione o leggi il QR e premi Inizia conta. Scansiona i pezzi o indica le quantità reali. Lascia vuoti i lotti da verificare e scrivi zero solo per quelli controllati e vuoti. Spunta i seriali assenti. Puoi salvare e sospendere la sessione. Prima di Rettifica e chiudi controlla differenze e note. Se nel frattempo la giacenza è cambiata, ripeti la verifica.

## 15 · Assegnazioni e acquisti

### Metti un articolo in uso

Apri la scheda di un articolo e scegli In uso. Nel lotto giusto indica quantità, persona, progetto o impianto e seleziona i seriali interessati. Premi Assegna e controlla il riepilogo. Se assegni il relè S02 al banco ottico partendo da dieci pezzi, ne restano nove in magazzino e uno in uso. Il totale posseduto resta dieci.

### Registra un rientro

Per un’attrezzatura da restituire entro una data usa Prestiti e rientri. Per un componente installato a tempo indeterminato usa In uso. Quando recuperi anche solo parte dei pezzi, apri l’assegnazione, scegli Registra rientro e specifica quantità, seriali e ubicazione di destinazione. Controlla lo storico dopo la conferma.

### Prepara un kit

In Kit e progetti indica il numero di kit e importa una distinta CSV, anche esportata da KiCad. Per ogni kit servono due relè e tre morsetti. Con dieci relè e dodici morsetti puoi prepararne quattro. Controlla carenze e costi per valuta. Verifica tu le eventuali alternative. Prenota i pezzi, poi segui i prelievi per ubicazione e conferma lotti e seriali al consumo.

### Ricevi una fornitura

In Documenti di acquisto carica un PDF, un’immagine o un CSV. Controlla il testo riconosciuto e completa le righe con codice, quantità, prezzo unitario e lotto. Inserisci un riferimento univoco, la data, la valuta, l’ubicazione e, se presente, il collegamento al documento. Conferma solo dopo il confronto con la fornitura ricevuta.

### Pianifica gli acquisti

In Riordino intelligente indica soglia minima, obiettivo, confezione, tempi e quantità già ordinate. Consulta Confronto prezzi prima di ordinare al fornitore. L’acquisto resta manuale. Registra la fine della garanzia in Garanzie e controlla gli avvisi nella panoramica.

### Cerca un articolo e registra un destinatario

Digita una parte del nome o del codice nel campo Articolo. Tocca il suggerimento o usa le frecce e Invio. Verifica codice e lotto prima di confermare. In **In uso**, **Prestiti e rientri** e **Kit e progetti** comincia a scrivere il nome o il riferimento del destinatario. Seleziona la scheda corretta. Se manca, inserisci il nome e apri **Nuova anagrafica** nello stesso modulo. Per distinguere due omonimi usa **Crea un omonimo** e indica un riferimento univoco.

Da **Anagrafica destinatari** puoi rivedere lo storico anche dopo il rientro, modificare i recapiti, caricare o rimuovere allegati PDF, JPG e PNG. Ogni scheda ammette 20 file da 5 MiB. Usa **Collega storico** per recuperare una vecchia denominazione dopo aver verificato che appartenga a una sola destinazione. L’amministratore può cancellare la scheda su richiesta. I movimenti restano registrati senza il collegamento al destinatario.

## 16 · Magazzino AR e 3D Mapper

### Inquadra le etichette

Apri Strumenti di magazzino e scegli Magazzino AR. Premi Avvia fotocamera e autorizza il browser. Inquadra i QR delle ubicazioni, anche più di uno. Tocca il riquadro di uno scaffale per aprire il riepilogo di articoli, quantità e lotti. Premi Ferma fotocamera quando hai finito. I fotogrammi restano sul dispositivo.

### Trova un articolo

Cerca per nome o codice, oppure usa il microfono se Ricerca vocale è attiva. Le ubicazioni corrispondenti sono evidenziate. Puoi usare anche Foto QR, un lettore o la lista Ubicazione. La selezione manuale rimane un riferimento sullo schermo. Per avviare un inventario apri il collegamento nella scheda e conferma la conta nel relativo strumento.

### Esplora più piani

In 3D Mapper scegli edificio, piano e stanza. Edificio 3D mostra i piani alle rispettive quote. Intero piano riunisce le stanze di un livello. Passa a Pianta o Assonometria per uno scaffale, oppure usa Prima persona e le frecce. Tocca un punto per leggere la giacenza. L’elenco sotto la vista permette di raggiungere anche punti sovrapposti.

### Riordina gli strumenti

Apri **Strumenti di magazzino** e trascina la maniglia accanto all’icona. Con la tastiera porta il fuoco sulla maniglia e usa le frecce. Attendi **Ordine salvato**. Ogni utente ha il proprio ordine per ciascun magazzino, anche accedendo da un altro dispositivo. **Ordine originale** ripristina la disposizione iniziale.

### Disegna il magazzino

Come amministratore, apri Stanze e piani. Per ogni stanza indica dimensioni in metri, posizione X e Z e quota del piano. Per esempio, usa −3 m per il seminterrato, 0 m per il piano terra e 3,2 m per il primo piano. Aggiungi scaffali e ripiani. Applica ogni modifica alla bozza. In Pianta tocca il punto desiderato, scegli l’ubicazione e specifica Y dal pavimento.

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

### Posiziona più QR insieme

Inquadra frontalmente lo scaffale riempiendo la foto. Premi Posiziona i QR in 3D, scegli stanza e scaffale e controlla le coordinate stimate. La profondità è quella del fronte dello scaffale. Correggi i punti, applica alla bozza e premi Salva mappa. Conferma la revisione condivisa. Spostare un punto grafico lascia invariati i lotti e le quantità.

## 17 · App e misure sul campo

### Collega telefono o tablet

Inserisci l’indirizzo HTTPS del server, senza percorsi. Accedi con il tuo account Store Organizer. Ritrovi articoli, mappe e permessi del sito. La connessione è necessaria. Prima di cambiare server, salva le bozze ed esegui il logout.

### Ricorda un dispositivo personale

Nel modulo di accesso scegli 7, 30 o 90 giorni e indica un nome riconoscibile. Su un dispositivo condiviso scegli Solo questa sessione ed esci a fine lavoro. Se perdi il telefono, da un altro dispositivo apri Profilo → Dispositivi autorizzati. Controlla nome e data, scegli Revoca accesso e conferma.

### Leggi un codice

Apri Lettore e premi Scanner del dispositivo. Consenti la fotocamera e inquadra un solo codice. La consultazione locale parte subito. Per uno scarico o un’importazione controlla il codice e premi Leggi codice. Per scaricare verifica quantità e seriali prima della conferma.

### Misura una stanza

Come amministratore, apri 3D Mapper e premi Misura con il dispositivo. Con RoomPlan segui i suggerimenti e premi Fine. Con ARCore indica tre angoli consecutivi del pavimento, poi un punto sul bordo del soffitto. Verifica le misure con un metro. Inserisci stanza, piano e quota. Premi Applica alla bozza e poi Salva mappa.

### Usa due foto o esplora il modello

Con il worker attivo, apri Stima da due foto. Sposta la fotocamera a destra, a pari altezza e senza ruotare. Indica lo spostamento, l’angolo di campo e la distanza dal muro alle spalle. Tocca due angoli opposti della parete frontale. Invia le foto solo se autorizzato. Mappa delle quantità evidenzia i pezzi nelle ubicazioni posizionate. Nei browser compatibili prova Modello in XR.

## Appendice · Cataloghi e misure

### Scegli una scheda con il PN

Nel Lettore seleziona il negozio e cerca il codice completo, ad esempio 32013-003500-100-RS. Se il negozio offre risultati API, confronta descrizione, prezzo e confezione con il prodotto. Il prezzo, quando presente, è quello osservato durante la ricerca.

### Controlla prima di importare

Apri il collegamento per verificare il prodotto. Premi Conferma e importa entro dieci minuti. Se la proposta scade, ripeti la ricerca. Se manca una scheda leggibile, apri la ricerca pubblica, incolla il link al prodotto oppure usa Nuovo articolo.

### Leggi una foto sfocata

Se il Lettore recupera un EAN dalle barre sfocate, confronta le cifre con quelle stampate e premi Leggi codice. In caso di dubbio ripeti la foto con luce diffusa. Un codice non confermato non viene inviato al negozio.

### Calibra la stima da due foto

Nel 3D Mapper seleziona i due angoli della stessa parete. Se hai misurato la larghezza fra quei punti, inseriscila in metri. Uno scarto superiore al 10% rispetto al riferimento blocca la stima. La dispersione in pixel descrive la coerenza dei punti, senza garantire la precisione in metri.

### Misura con il telefono

Su Android tieni fermo il mirino dopo ogni tocco. Su iPhone e iPad con RoomPlan inquadra almeno tre pareti, includendo un angolo retto. Confronta la stima con un metro e correggi la bozza prima di salvare la mappa.

## Appendice · Più magazzini

### Controlla il magazzino attivo

Il primo magazzino si chiama Default finché un amministratore lo rinomina. Sul telefono controlla il nome in alto e apri Menu. Se hai più assegnazioni, scegli il magazzino e premi Apri. Salva prima le modifiche in corso. Riapri eventuali moduli rimasti in altre schede del browser.

### Registra un’ubicazione

In Ubicazioni scegli il nome dello scaffale o del contenitore. Puoi indicare edificio, piano, stanza e posizione. Ad esempio, inserisci A, 1, Laboratorio, Fila 3 e Scaffale B. Anche un altro magazzino può usare lo stesso percorso. Il QR resta associato alla sua ubicazione.

### Scegli quale articolo usare

Quando inserisci un codice principale presente in un altro magazzino, verifica il nome e il produttore. Con Usa articolo esistente condividi anche la descrizione e la foto principale. Scegli Crea articolo indipendente per una variante diversa. Puoi annullare prima di salvare.

### Registra soltanto le tue giacenze

La scheda condivisa parte senza lotti esterni. Registra quantità, seriali, prezzo e ubicazione del nuovo lotto. Allega i tuoi documenti. Le modifiche ai dati della scheda restano nel magazzino aperto. Le variazioni di giacenza mantengono il collegamento al catalogo.

### Cerca e controlla i risultati

Ricerca, Lettore, inventario, statistiche e report riguardano il magazzino attivo. Se il QR di un lotto o di uno scaffale non viene trovato, controlla il magazzino selezionato. Se non hai alcuna assegnazione, chiedi all’amministratore di abilitarti.

## Appendice · La beta su iPhone e iPad

### Installa la beta interna

Installa TestFlight dall’App Store. Apri l’invito con l’account abilitato al gruppo interno. Scegli Store Organizer e tocca Installa. Verifica la versione e il numero della build nella scheda prima di segnalare un problema.

### Apri la demo

Alla richiesta del server scegli Prova la demo. Se hai già configurato il server, apri Server Setup nella barra in basso. Puoi provare l’inventario senza indicare un indirizzo e senza credenziali.

### Cambia magazzino

In Default ci sono 16 unità. Scegli Laboratorio per vedere le altre 23. Il cavo USB-C compare in entrambi i magazzini con lotti, posizioni e quantità differenti.

### Cerca e modifica le quantità

Cerca USB-C-2M oppure L-201. Apri la riga, cambia la quantità e tocca Salva giacenza. Il totale considera solo le righe visibili. Ripristina esempi riporta i due magazzini allo stato iniziale.

### Torna al tuo server

Tocca Fine. I dati della demo vengono eliminati e la connessione già configurata rimane invariata. Per usare i dati reali scegli Server Setup e indica il server fornito dall’amministratore. Verifica il magazzino attivo prima di registrare movimenti.

## Appendice · Demo e manuali sul telefono

### Prova la demo senza account

Apri Server Setup, scegli la lingua in alto a destra e tocca Prova la demo. Puoi provare l’inventario anche in modalità aereo. Il server eventualmente già salvato rimane invariato.

### Trova un cavo in due magazzini

Default contiene 16 unità in tutto. Cerca USB-C-2M per vedere i 12 cavi nel lotto L-101. Passa a Laboratorio con la stessa ricerca. Qui il lotto è L-201 e ci sono 3 cavi nella posizione C07.

### Simula un prelievo

Apri il cavo, premi il meno per L-201 e tocca Salva giacenza. Il totale filtrato scende a 2. Cancella la ricerca per vedere tutte le 22 unità rimaste in Laboratorio. Ripristina esempi riporta entrambi i magazzini allo stato iniziale. Con Fine le prove vengono cancellate.

### Apri i manuali

In Server Setup scegli Manuali e informazioni. Con una connessione a Internet apri nel browser la guida per le app, il manuale utente, il manuale amministratore o la guida AgID. Cerca una parola e apri un capitolo dall’indice. Scarica il PDF per leggerlo anche senza rete.

### Identifica la tua app

Nella stessa schermata trovi il creatore Alessandro De Salvo, il collegamento al progetto e la versione con il numero di build dell’app installata. Se segnali un problema, indica anche il dispositivo e il sistema operativo. Ometti dati personali e credenziali.
