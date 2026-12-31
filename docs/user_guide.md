# Store Organizer - Documentazione utente

## Scopo

Store Organizer è un'applicazione web per consultare e organizzare articoli di magazzino. Gli articoli possono essere ricercati manualmente oppure tramite barcode e QR code acquisiti da un lettore fisico compatibile con input da tastiera.

## Accesso

Aprire l'applicazione e autenticarsi con le credenziali assegnate. I metodi supportati sono:

- utente locale;
- LDAP, se configurato dall'amministratore;
- SSO/OIDC, se configurato dall'amministratore.

## Ruoli

- **Reader**: può leggere tutti gli elementi del magazzino e ricercare articoli già presenti nel database locale.
- **Writer**: può leggere e modificare gli elementi del magazzino, aggiornare quantità e registrare articoli recuperati da provider esterni.
- **Admin**: ha amministrazione completa dell'applicazione.

## Magazzino su computer e telefono

In Archivio la barra laterale raccoglie articoli, classificazioni, produttori, amministrazione e manuali in base al ruolo. Sul telefono apri il menu in alto a sinistra. Il pulsante con le iniziali apre il profilo, le informazioni sulla build e il comando Logout.

- Digita un nome, una marca o un codice nella ricerca sulla fotografia e premi Invio. Da tastiera il tasto / porta alla ricerca.
- Scegli una categoria oppure apri **Filtri** per indicare la quantità da superare. **Azzera filtri** torna al catalogo completo.
- Passa da **Griglia** a **Elenco** per leggere rapidamente le giacenze. Ogni articolo compare una volta nel catalogo anche se appartiene a più categorie. Le foto mancanti hanno un simbolo generico.
- Tocca una scheda per vedere le quantità per lotto. Apri **Scheda articolo** per i dati completi. Con permessi di scrittura puoi scegliere **Aggiungi lotto**.
- In fondo alla pagina apri **Gestione per categoria e lotto** per correggere quantità e classificazioni. La paginazione di questa sezione è indipendente dalle 24 schede per pagina del catalogo.

## Esportare etichette per articoli, ubicazioni e lotti

Apri **Etichette** dal menu oppure scegli **Esporta etichetta** in una scheda. L’operazione è disponibile anche in sola lettura. Non cambia la quantità in magazzino.

1. Premi **Aggiungi**, scegli il tipo e cerca per nome, codice, percorso o tag. Con molti risultati restringi la ricerca. Seleziona le schede e premi **Fine**. Tocca una riga della selezione per vederne l’anteprima. La croce la toglie solo dalla stampa.
2. Scegli stampante e rotolo. La prima proposta è **NIIMBOT B3S, 50 × 30 mm, 203 dpi**. Per altri rotoli scegli il formato oppure modifica direttamente le misure. La prima misura è la larghezza trasversale. La seconda è la lunghezza lungo l’avanzamento della carta, senza lo spazio fra le etichette. Su carta continua indica la lunghezza desiderata per il taglio.
3. Controlla margini e orientamento. Il testo si dispone lungo il lato maggiore. Per invertire il verso usa **Ruota la stampa di 180°**. Il browser ricorda l’ultimo formato valido sul dispositivo. Ricontrollalo quando cambi rotolo. Selezione e numero di copie sono temporanei.
4. Scegli **QR** o **Data Matrix** per uno scanner 2D. Per uno scanner lineare usa **Code 128**. I codici lunghi possono richiedere più spazio, soprattutto per le ubicazioni. Se il simbolo è troppo fitto, scegli Data Matrix o un formato più grande. I testi lunghi possono finire con puntini. Il contenuto codificato rimane intero.
5. Seleziona le copie per ciascuna scheda. Una sola etichetta produce un PNG, più etichette producono uno ZIP di PNG numerati. Il PDF contiene una pagina per copia, nelle misure impostate. Ogni richiesta può comprendere al massimo 50 etichette e 40 megapixel complessivi. Dividi i lavori più grandi.

### Sulla NIIMBOT B3S

Con 50 × 30 mm a 203 dpi il PNG in bianco e nero misura 400 × 240 pixel. Premi **Scarica PNG** o, se il telefono lo offre, **Condividi PNG**. Salva l’immagine nella galleria se necessario. Apri l’app NIIMBOT, collega la B3S via Bluetooth, scegli lo stesso rotolo e inserisci il PNG come immagine. Mantieni le proporzioni e il bordo bianco. Evita filtri, ritagli e schermate dell’anteprima. Prova una copia prima della serie.

### Su altre stampanti

- **Brother QL e DYMO LabelWriter**. Seleziona il formato presente sulla confezione. Per esempio, DK-11201 è 29 × 90 mm e DK-11202 è 62 × 100 mm. Con DK-22205 imposta la lunghezza sulla larghezza fissa di 62 mm. Controlla i formati accettati dal modello. Apri il PDF e stampa con il driver al 100%, disattivando l’adattamento alla pagina.
- **Zebra e compatibili ZPL**. Seleziona la risoluzione della testina. Usa il PDF con il driver o invia il file ZPL con l’utilità della postazione configurata per il linguaggio ZPL. Controlla prima la calibrazione del supporto. Se hai richiesto più copie, la quantità è già nel file.
- **Universale**. Scegli un rotolo standard o inserisci le misure in millimetri. I formati 100 × 150 mm e 4 × 6 pollici (101,6 × 152,4 mm) sono distinti. Per rotoli continui da 58 o 80 mm considera la larghezza effettivamente stampabile e aumenta i margini se il driver taglia i bordi.

Verifica una prova con **Lettore** in consultazione locale. Deve aprirsi la scheda attesa. I simboli esportati identificano record di questo archivio. Per aprire direttamente la pagina di un’ubicazione con la fotocamera del telefono rimane disponibile **Scarica QR in SVG** nella sua scheda.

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

## Preparare la foto del prodotto

Scatta con uno sfondo uniforme e lascia un po’ di spazio intorno all’articolo. Puoi usare la fotocamera o la galleria anche durante l’inserimento manuale e dalla sezione **Modifica articolo** di una scheda esistente.

1. Alla selezione, il browser invia una copia ridotta al server Store Organizer. L’anteprima temporanea usa la CPU del server. Non richiede plugin, pesi AI o servizi esterni.
2. Confronta le immagini. **Scontorna** isola il soggetto e lo centra su bianco. **Migliora** regola contrasto e nitidezza. Puoi disattivare ciascuna opzione separatamente. Tocca l’oggetto nell’originale per indicare il soggetto quando ce ne sono diversi.
3. Controlla riflessi, connettori, parti trasparenti e cavi. Se lo sfondo si confonde con il prodotto, il ritaglio può essere impreciso o l’app può mantenere l’intera inquadratura. Premi **Sostituisci** per un altro scatto, **Usa originale** per mantenere l’inquadratura senza effetti oppure **Annulla** per scartare la nuova proposta. La foto viene comunque ridimensionata e ricodificata in JPEG senza i metadati dello scatto.
4. **Usa anteprima** sceglie la proposta. Per una scheda esistente verifica la miniatura e premi **Salva dati articolo**. Fino a quel momento **Ripristina** annulla la sostituzione. Per una nuova scheda da etichetta, indica la foto nel campo **Foto da conservare sulla scheda** prima della conferma finale. Lascia **Nessuna foto** se vuoi solo leggere l’etichetta.

Il lettore usa sempre lo scatto completo per testo, barcode e QR. La scelta della foto di copertina è separata dall’eventuale invio al provider visivo, che richiede l’apposita autorizzazione. L’aggiunta di un lotto conserva la copertina esistente.

## Inventario e disponibilità

Apri **Inventario** dal menu. Ogni apertura o pressione di **Aggiorna** rileva la situazione in un unico istante, indicato in UTC. La vista include gli articoli esauriti. Mostra 40 articoli per pagina e calcola i totali su tutti i risultati. Apri **Filtra inventario** per cercare nome, codice, produttore, categoria e sottocategorie, ubicazione o disponibilità. Puoi cambiare la soglia di scorta bassa, inizialmente cinque unità.

Seleziona le barre per vedere gli articoli di una fascia di disponibilità o delle sei ubicazioni principali. Con un filtro di ubicazione la quantità di ciascun articolo comprende i soli lotti di quella sede. Il valore di acquisto somma il costo unitario di ogni lotto per la sua quantità. Le valute restano separate. Se manca la valuta del lotto si usa quella dell’articolo. Le unità non valorizzate sono indicate a parte.

Apri il nome per la scheda articolo o il singolo lotto per gestirlo. **Esporta tutti i risultati in CSV** produce una riga per lotto e include gli articoli senza lotto. L’esportazione effettua una nuova rilevazione con gli stessi filtri. Usa **Statistiche** per lo storico.

## Lettore esterno, fotocamera e galleria

1. Collega un lettore USB o associa il dispositivo Bluetooth in modalità tastiera HID. Per il Wi-Fi usa un ricevitore o il software del lettore che scrive i caratteri nel campo attivo. Allinea la lingua della tastiera su entrambi i dispositivi, soprattutto per i simboli degli URL.
2. Scegli **Lettore**. Seleziona l’operazione, porta il cursore su **Codice** e leggi l’etichetta. Configura il suffisso Invio. Se il dispositivo usa Tab attiva la casella corrispondente. In assenza di suffisso premi **Leggi codice**.
3. **Cerca in magazzino** apre la scheda locale. I QR di lotto e ubicazione aprono direttamente le rispettive schede. Puoi cercare un lotto per ID o tag univoco e un’ubicazione per nome univoco, percorso o identificativo. Per tornare alla lettura usa Indietro.
4. Con permessi di scrittura, **Cerca e inserisci articolo** controlla prima il magazzino e poi i provider abilitati. Salva il prodotto se la ricerca ha esito positivo. In caso contrario completa la scheda proposta.
5. Puoi anche scegliere **Scatta foto** o **Scegli dalla galleria**. Seleziona il simbolo corretto se ne compare più di uno. Per leggere anche il testo e combinare fino a quattro foto usa il collegamento in fondo al lettore. I codici QR generici non aprono automaticamente siti esterni.

## Ubicazioni e trasferimenti

Apri **Ubicazioni**. Crea una voce con nome, posizione facoltativa e note. Cerca per percorso e apri la scheda per vedere i lotti. Puoi scaricare il QR in SVG oppure stampare la sola etichetta. Rinomina e cambio di posizione conservano il QR se l’indirizzo del servizio è invariato. Si possono eliminare solo ubicazioni senza lotti.

Nell’inserimento di un lotto scegli dall’elenco o usa **Nuova ubicazione**. La nuova voce resta selezionata e il modulo conserva i dati già digitati. Per una rettifica usa le frecce o digita la quantità e salva. Nelle liste i pulsanti compatti mostrano la spiegazione al passaggio del mouse, con il focus della tastiera o con una pressione prolungata. Lo spazio disponibile determina quando la tabella passa a schede.

Per cambiare scaffale apri **Sposta giacenza** dalla scheda articolo o dal lotto. Scegli l’ubicazione di arrivo o creane una. Tutta la quantità conserva il lotto e il QR originali. Se ne trasferisci solo una parte, seleziona gli eventuali seriali da spostare e conferma. La parte trasferita ha un nuovo ID e QR, lo stesso tag, la stessa data, il costo e lo storico delle offerte alla data della divisione. Il saldo complessivo non cambia. I documenti restano consultabili dall’archivio dei lotti d’origine. Se il saldo di partenza è cambiato ricarica la scheda.

## Produttori e dati pubblici

Da **Produttori** cerca nome, contatti, sito o MPN. **Vedi articoli** apre il magazzino filtrato. Apri il nome per la scheda. In **Nuovo produttore** puoi cercare sul web, usare Wikidata o indicare il sito ufficiale e premere **Leggi sito**. Verifica l’identità dell’azienda, il logo e i dati proposti, poi usa **Compila solo i campi vuoti** e salva.

Nella scheda esistente **Completa dal web** esegue un aggiornamento su richiesta. Usa il sito salvato o una corrispondenza univoca. Vengono ricontrollati i dati locali al salvataggio e compilati solo i campi ancora vuoti. In caso di omonimie indica il sito ufficiale. Le funzioni richiedono il provider di ricerca web abilitato.

## Articoli da link e offerte dei lotti

In **Nuovo articolo** incolla il collegamento condiviso di una pagina prodotto Amazon o di un altro negozio. Se necessario premi **Leggi scheda pubblica**. Verifica codice prodotto, marca, descrizione, foto, prezzo, valuta, disponibilità e venditore quando presenti. Salva per conservare la fonte nella scheda. Usa solo URL pubblici privi di credenziali e dati personali.

Il risultato dipende dai dati pubblici leggibili. Una pagina di ricerca, un accesso obbligatorio, una richiesta di verifica o contenuti caricati solo da script possono impedire l’estrazione. In tal caso usa **Compila dal testo copiato** o il codice prodotto. Il prezzo proposto in catalogo resta distinto dal costo di acquisto.

Nella scheda del lotto, **Offerta del lotto** propone il collegamento dell’articolo. Puoi sostituirlo e scegliere **Salva solo link** oppure **Ricontrolla offerta**. Controlla variante, venditore e prezzo, quindi usa **Conferma rilevazione** entro 15 minuti. Le rilevazioni precedenti restano consultabili nel lotto. **Usa link articolo** ripristina la fonte comune. La verifica avviene su richiesta e lascia invariati giacenza e costo di acquisto.

## Importare le parti da InvenTree

In modalità **Inventario completo** abilita sul token la lettura delle aziende, delle ubicazioni e dei relativi media. La procedura importa anche le ubicazioni vuote e i produttori senza articoli collegati. Le schede possono includere sito, logo, descrizione, recapiti, indirizzo, identificativo fiscale, ruoli, valuta, stato, parametri e note. I loghi devono essere raggiungibili sull’istanza InvenTree. I campi già compilati localmente sono protetti. Controlla in anteprima i conteggi e gli avvisi di accesso per ciascuna risorsa.

L’importazione REST è riservata al ruolo **Admin**. Gli altri utenti possono controllare le schede importate dalla pagina Articoli. La modalità completa acquisisce anagrafiche, foto accessibili, produttori, fornitori, ubicazioni, lotti e giacenze correnti. Lo storico delle transazioni e gli allegati amministrativi di InvenTree restano nel sistema di origine.

1. Prima di aggiornare un catalogo esistente, scarica un backup da **Admin → Pannello Admin → Backup completo**. Per la prima prova usa un ambiente di collaudo.
2. In InvenTree accedi con un utente autorizzato a leggere le parti. Apri le impostazioni utente, quindi **Security → Access Tokens**. Crea un token dedicato, con una scadenza adatta all’importazione. Copialo in un luogo protetto.
3. In Store Organizer apri **Admin → Plugin**. Tra i connettori inclusi espandi **inventree**. Se necessario premi **Installa** e poi **Abilita**.
4. Apri **Admin → Import InvenTree**. Inserisci l’URL base raggiungibile dal server, per esempio `https://inventree.example.org`. Conserva l’eventuale sottopercorso dell’installazione. Ometti `/api/part/`, che l’app aggiunge automaticamente. Incolla il solo valore del token, senza prefisso e senza password.
5. Scegli **Inventario completo**. Per recuperare una vecchia importazione lascia **Completa le precedenti importazioni InvenTree e crea le nuove schede**. Usa lo stesso URL di origine. Questa scelta completa le schede InvenTree senza sostituire i campi locali compilati e lascia intatte le altre schede. Puoi scegliere di creare solo i nuovi articoli oppure aggiornare anche i dati descrittivi delle schede esistenti. Usa **Solo catalogo** per la precedente lettura delle sole parti.
6. Lascia attivi **Carica giacenze** e **Copia foto e loghi dei produttori** se vuoi recuperare anche questi dati. Concedi al token i permessi di lettura su parti, aziende, parti produttore e fornitore, scorte e ubicazioni. Verifica che lo store raggiunga le immagini protette sullo stesso server.
7. Premi **Mostra anteprima**. Controlla i codici da sostituire, i codici provvisori, i produttori, i fornitori, le unità, i lotti, le ubicazioni e le foto previste. Se manca un permesso controlla gli avvisi e ripeti la prova dopo averlo abilitato. In assenza di modifiche applicabili il pulsante di conferma resta nascosto.
8. Premi **Conferma importazione**. Lo store rilegge l’origine e verifica le schede e i lotti locali prima di scrivere. Se qualcosa cambia, ripeti l’anteprima. Le foto JPEG, PNG o WebP fino a 5 MiB e 20 megapixel vengono copiate negli upload. La foto locale resta prioritaria. Se una foto fallisce, controlla il riepilogo e la raggiungibilità del percorso media. Puoi ripetere il completamento.
9. Cerca un codice in **Magazzino** e controlla **Scheda articolo**. Verifica marca, MPN, fornitori, SKU, ubicazioni, prezzi di acquisto, quantità e seriali disponibili. Revoca il token quando hai terminato.

**Come vengono caricate le scorte.** Per una parte senza lotti e con quantità zero, ogni riga fisicamente in giacenza diventa un lotto con ubicazione. I carichi già importati rimangono protetti anche dopo l’esaurimento. I lotti locali non vengono sommati o azzerati. La sezione InvenTree della scheda conserva le ultime quantità di origine lette. L’importazione è puntuale. Eventuali movimenti successivi vanno verificati prima di rettificare le giacenze. Se un lotto ha quantità frazionaria, l’intera parte resta esclusa dal carico in unità intere e il valore originale resta consultabile.

**Come interpretare i codici.** La scheda mostra il codice prodotto con i separatori originali, ad esempio XR-42.7. L’ordine di scelta è codice interno IPN, codice produttore MPN, codice fornitore SKU e infine codice a barre commerciale. In assenza di questi dati vedrai ad esempio INV-42 per la parte 42. Solo la modalità completa interroga anche le tabelle separate di produttori e fornitori.

**Correggere le schede già importate.** Usa lo stesso URL, **Inventario completo** e **Completa le precedenti importazioni**. Per correggere solo anagrafiche e foto deseleziona **Carica giacenze**. Controlla il numero di sostituzioni prima di confermare. Quando identifica la parte, lo store sostituisce la chiave tecnica barcode_hash e conserva lotti, documenti collegati, categorie e storico. Il vecchio codice continua a trovare la scheda se univoco. Le chiavi interne conservano solo lettere e cifre. Se due parti diventano lo stesso codice, ad esempio AB-12 e AB12, l’operazione si interrompe. Correggi l’origine prima di riprovare.

**Recuperare le immagini.** Attiva **Copia foto e loghi dei produttori** anche in **Solo catalogo**. L’importatore prova l’immagine principale e la miniatura. Riconosce inoltre i collegamenti JPEG, PNG e WebP nella descrizione verso i percorsi media della stessa istanza. Con la foto locale disponibile rimuove il collegamento dalla descrizione e conserva il testo. Se il download fallisce, verifica il riepilogo, i permessi e il percorso /media/ dietro il proxy. I collegamenti esterni e i reindirizzamenti non ricevono il token.

**Problemi frequenti.** Per accesso negato controlla scadenza, permessi ed eventuale MFA richiesta da InvenTree. Per endpoint non trovato verifica l’URL base. In caso di reindirizzamento usa l’URL finale HTTPS. Per una connessione fallita verifica DNS, certificato TLS e raggiungibilità dal container. La paginazione deve restare sulla stessa origine e terminare entro 1000 pagine.

Riferimenti ufficiali per [autenticazione e token](https://docs.inventree.org/en/stable/api/) e [API delle parti](https://docs.inventree.org/en/latest/api/schema/part/).

## Trovare un articolo e correggere la giacenza

In **Categorie** digita una parte del nome o del percorso. I suggerimenti ignorano maiuscole e accenti. Seleziona un risultato oppure usa le frecce e Invio. Il tasto Esc cancella la ricerca. Apri le sottocategorie con la freccia accanto al nome. Selezionando il nome del ramo ottieni anche gli articoli discendenti, conteggiati una volta per codice. Sul telefono puoi usare il menu laterale o il pulsante delle categorie sopra il magazzino.

In **Produttori** cerca il nome e premi **Vedi articoli**. Con un solo risultato puoi premere Invio. Combina il filtro con una categoria o una ricerca e usa **Rimuovi filtro** per tornare agli altri produttori. Nella ricerca del magazzino puoi digitare anche una posizione, un lotto, un seriale, una descrizione o un codice MPN o SKU importato.

Da **Magazzino** seleziona l’articolo e apri **Modifica giacenza** o **Scheda articolo**. Writer e Admin possono scrivere il valore disponibile e premere **Salva giacenza**. Con più lotti modifica le righe interessate, controlla il nuovo totale e salva. Se un altro operatore ha modificato le quantità, ricontrollale. Per modificare un’ubicazione apri il singolo lotto.

**Elimina articolo** diventa disponibile solo a giacenza zero. Verifica il codice nella richiesta di conferma. Annulla per conservare la scheda. Se confermi, la cancellazione rimuove i lotti vuoti e le associazioni. I documenti restano consultabili in archivio. Il server ricontrolla le quantità di tutti i lotti. Conserva un backup prima di eliminare dati.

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

## Plugin e catalogo GitHub

L’amministratore apre **Admin → Plugin**. Il catalogo si aggiorna all’apertura quando l’ultima verifica risale a oltre un’ora prima. **Aggiorna catalogo** forza una nuova lettura. Controlla la versione, premi **Installa** e poi **Abilita**. Nella pagina Statistiche vedrai i nuovi report CSV. Per rimuovere un report dalla pagina usa **Disabilita**. Per cancellare il pacchetto scegli **Disinstalla** e conferma.

- **Lista di riordino** comprende anche gli articoli esauriti e applica la soglia scelta.
- **Inventario fisico** ordina i lotti per ubicazione e aggiunge due colonne vuote per la conta e le note.
- **Lotti senza costo** evidenzia dati da completare.
- **Riduzioni di scorta** seleziona le variazioni negative nel periodo.

I connettori di ricerca e import inclusi nell’immagine si rimuovono dal registro applicativo e si possono reinstallare dalla stessa schermata. La configurazione e gli articoli rimangono disponibili. Per il modello AI apri **Gestisci il plugin AI visivo**.

## Ricerca articoli

Dalla pagina principale è possibile cercare articoli per:

- nome;
- produttore;
- provenienza;
- categoria;
- codice barcode/QR.

## Lookup tramite barcode o QR code

Nel campo “Barcode, QR code o URL con GTIN/EAN/UPC/ISBN” inserire manualmente il codice o scansionarlo con un reader. L'applicazione supporta:

- barcode monodimensionali EAN/UPC/GTIN/ISBN;
- QR code che contengono codici, URL o payload testuali;
- URL o QR code che contengono parametri `barcode`, `ean`, `upc`, `gtin` o `isbn`, oppure un GTIN/EAN/UPC/ISBN nel testo.

Se un articolo non è presente nel database locale, solo utenti Writer o Admin possono recuperarlo da provider esterni e registrarlo automaticamente.

## Quantità di magazzino

Gli utenti Writer e Admin possono modificare il campo quantità direttamente nella tabella degli articoli. Gli utenti Reader visualizzano la quantità ma non possono modificarla.

## Informazioni applicazione

Il comando “Informazioni” nel profilo mostra nome applicazione, versione, build, creatore e licenza.

## Documentazione online

La voce “Documentazione” permette di consultare le guide online, cercare parole chiave e aprire la versione PDF dei documenti.

## Logo

Il logo nella barra di navigazione rappresenta un sacchetto di magazzino con barcode e spunta di organizzazione, coerente con lo scopo dell'applicazione.

## Database e upgrade

Il database utilizzato, SQLite o PostgreSQL, viene scelto dall'amministratore all'avvio. Per l'utente finale il funzionamento dell'interfaccia non cambia. Gli upgrade tra versioni sono gestiti da migrazioni applicative eseguite all'avvio.



### Lookup tramite DuckDuckGo

Se abilitato dall'amministratore, il plugin DuckDuckGo usa il codice letto come query verso la Instant Answer API pubblica. Quando riceve dati strutturati utili, Store Organizer registra l'articolo nel database locale; quando non riceve dati sufficienti, mostra un link di ricerca DuckDuckGo manuale.

### Lookup tramite Google senza Custom Search Engine

Se l'amministratore abilita il plugin `Google Web Search`, Store Organizer usa la stringa letta dal barcode/QR code per generare un link di ricerca Google da aprire manualmente. Il plugin non usa Custom Search Engine e non richiede API key o `cx`. Se abilitata dall'amministratore, la ricerca per nome può analizzare la pagina risultati Google e alcune pagine candidate per rilevare codici EAN/GTIN da usare con i provider barcode configurati.

Per l'estrazione automatica dei dati prodotto restano disponibili gli altri provider configurati, come Wikidata GTIN, Open EAN/GTIN Database, UPCitemdb, Open Food Facts e Barcode Lookup API.

## Organizzazione per categorie

Gli articoli sono visualizzati raggruppati per categoria. Se un articolo ha più categorie, compare in ciascun gruppo associato. Gli articoli non ancora classificati sono raccolti nel gruppo `Senza categoria`.

Gli utenti Writer e Admin possono associare categorie agli articoli tramite drag and drop: trascinare una categoria dalla sezione `Categorie magazzino` e rilasciarla nell'area categorie dell'articolo. Per rimuovere una categoria da un articolo usare il pulsante `x` sul badge della categoria.

## Cancellazione articoli

Gli utenti Writer e Admin possono cancellare un articolo usando il pulsante `Elimina` nella riga dell'articolo. La cancellazione rimuove anche le associazioni con le categorie. Gli utenti Reader non possono cancellare articoli.

## Ricerca Google per nome articolo

Quando è necessario verificare manualmente un prodotto, la pagina principale consente di generare un link Google usando solo il nome dell'articolo, anche senza barcode. La funzione non usa Custom Search Engine, non richiede API key e non estrae automaticamente dati da Google: apre una ricerca manuale nel browser.

## Sezioni categoria collassabili e filtro quantità

I gruppi di categoria sono sezioni separate e collassabili. Per default restano chiuse, così la lista rimane leggibile anche con molti articoli. Aprire una categoria per visualizzare gli articoli contenuti.

Il campo `Quantità maggiore di` nella ricerca permette di mostrare solo gli articoli con quantità superiore al valore indicato. Il filtro può essere combinato con la ricerca testuale per nome, produttore, provenienza, categoria o codice.

## Dettagli articolo, produttore e immagini

Nella lista articoli sono disponibili azioni rapide:

- click sull'immagine prodotto: apre l'immagine a dimensione maggiore nella pagina;
- click sul codice o sul nome articolo: apre la pagina di dettaglio dell'articolo;
- click sulla produttore: apre la pagina di dettaglio del produttore, con riepilogo e articoli collegati.

## Data associata alla quantità

Oltre al valore numerico della quantità, gli utenti Writer e Admin possono indicare una data di riferimento della quantità. La data viene salvata insieme alla quantità e mostrata nella lista, nel dettaglio articolo e nelle pagine produttore.

## Aggiunta categorie da casella di ricerca

Oltre al drag and drop, gli utenti Writer e Admin possono aggiungere categorie a un articolo iniziando a scrivere il nome nella casella `Aggiungi categoria...` presente nella cella categorie dell'articolo. La lista delle categorie disponibili viene proposta dinamicamente; selezionando una voce o premendo Invio viene aggiunta all'articolo.

Le categorie possono essere rimosse dal badge dell'articolo, ma l'applicazione mantiene sempre almeno una categoria associata a ogni articolo. Per sostituire l'ultima categoria, aggiungerne prima un'altra e poi rimuovere quella precedente.

## Paginazione inventario

La pagina principale permette di controllare la dimensione della lista:

- `Categorie per pagina`: numero di sezioni categoria mostrate nella pagina;
- `Articoli per categoria`: numero massimo di articoli visibili dentro ogni categoria.

I valori rapidi sono 10, 50 e 100. Selezionando `Personalizzato` è possibile inserire un valore numerico specifico. Quando ci sono più categorie rispetto al limite scelto, la barra di paginazione consente di passare alla pagina precedente o successiva.

Dopo una ricerca o un lookup, la pagina viene ricaricata mantenendo il punto di scorrimento, così l'utente resta nella stessa area dell'interfaccia.

## Ricerca per nome, EAN rilevato e inserimento manuale

La ricerca “Cerca nome su Google” può essere usata anche quando non si conosce il codice a barre. Il plugin Google Web Search non usa Custom Search Engine e non richiede API key. Prepara un link Google per la verifica manuale e, se abilitato, tenta di individuare EAN/GTIN nei risultati disponibili e nelle pagine candidate.

Se nella stringa inserita è presente un codice EAN, GTIN, UPC o ISBN, l'applicazione lo rileva automaticamente e prova a registrare l'articolo tramite i provider automatici abilitati. Se il codice è già nel database, viene mostrato l'articolo esistente; se un provider lo trova in rete, l'articolo viene salvato nel database locale.

Se non viene trovato alcun articolo, Store Organizer mostra una form di inserimento manuale. L'utente deve indicare almeno codice/SKU e nome articolo, e può aggiungere categoria, provenienza, quantità, data della quantità, prezzo, descrizione, immagine prodotto e dati del produttore. Per la produttore è disponibile una ricerca Google assistita: inserendo il nome del produttore si ottiene un link di ricerca utile a trovare sito, logo o immagine. Se non emergono dati certi, i campi del produttore e immagine/logo del produttore possono essere completati manualmente.

## Sottocategorie, batch e documenti

Le categorie possono avere sottocategorie. Nella gestione categorie, scegli una categoria padre per creare una sottocategoria. Una categoria non può essere eliminata finché contiene articoli o sottocategorie.

Ogni articolo può avere più batch di quantità. Un batch rappresenta una giacenza con data, quantità, eventuali seriali o identificativi e note. Nel dettaglio articolo è disponibile la sezione “Batch quantità”, che mostra il totale dell’articolo e le quantità dei singoli batch. Per aggiungere un batch, usa la form “Nuovo batch”.

Nella lista articoli, la data del batch è un link. Aprendola si visualizza la pagina del batch con riepilogo, QR code del batch e documenti associati. I documenti batch possono essere caricati in formato PDF, JPG, JPEG o PNG e scaricati dalla pagina del batch dagli utenti Writer e Admin.

## Conferma produttore assistita

Quando compili manualmente un nuovo articolo e inserisci una produttore non ancora registrata, usa il pulsante di ricerca del produttore. L'applicazione cerca possibili link tramite Google e, se trova candidati, mostra un elenco di link. Selezionando un candidato, Store Organizer registra la URL del produttore e prova a usare il logo o l'immagine trovata nel sito selezionato. Se non ci sono candidati o non vuoi usarli, puoi inserire manualmente URL del sito del produttore e URL del logo.

## Ricerca articoli e filtro quantità

In **Filtri** inserisci il valore in **Quantità maggiore di**. Il conteggio di anteprima riguarda la pagina corrente. Premi **Applica filtri** per interrogare l’intero inventario.

## Pagine principali aggiornate

La voce “Articoli” mostra solo gli articoli già presenti nel magazzino. Per cercare o inserire un nuovo articolo usa la voce “Nuovo articolo”. Per gestire categorie e sottocategorie usa la voce “Classificazioni”, disponibile agli utenti con permessi di scrittura.

## Ricerca per nome con rilevamento EAN/GTIN dai risultati

Quando usi “Nuovo articolo” e cerchi un articolo per nome, Store Organizer ora tenta anche di individuare automaticamente codici EAN, GTIN, UPC o ISBN collegati all'articolo. Il controllo avviene sulla pagina risultati Google disponibile e, se configurato, su un numero limitato di pagine candidate.

Se viene trovato un codice valido, l'applicazione lo usa subito con i provider barcode abilitati. Quando un provider restituisce un articolo, Store Organizer lo salva nel database locale e mostra il collegamento alla scheda articolo. Se il codice viene rilevato ma nessun provider restituisce dati sufficienti, viene proposta la form di inserimento manuale con le informazioni già note.

## Modifica batch e aggiornamento produttore

Ogni batch può essere modificato dalla pagina di dettaglio batch: data, quantità, seriali/identificativi e note sono campi aggiornabili dagli utenti Writer e Admin. Nella pagina “Articoli” la quantità di ogni batch può essere aggiornata direttamente dalla lista, senza aprire la scheda del batch.

Se l'amministratore abilita l'opzione di eliminazione automatica dei batch con giacenza 0, salvando un batch con quantità zero il batch viene rimosso e il totale dell'articolo viene ricalcolato.

Dalla pagina di dettaglio produttore, gli utenti Writer e Admin possono usare “Aggiorna dati del produttore da web” per cercare automaticamente URL ufficiale e logo del produttore. Se vengono trovati dati utili, la produttore viene aggiornata nel database e resta associata agli articoli già presenti.

## Aggiornamento categorie e dati articolo

Quando aggiungi o rimuovi una categoria da un articolo nella pagina “Articoli”, l'applicazione ricarica la lista e ripristina automaticamente la posizione di scorrimento precedente, così l'utente resta nello stesso punto della pagina.

Nel dettaglio articolo gli utenti Writer e Admin possono aggiornare direttamente nome, descrizione e URL della fotografia del prodotto dalla sezione “Modifica articolo”.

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

Apri **Classificazioni** nel menu principale. La pagina di gestione categorie mostra ora una struttura ad albero: le sottocategorie sono visualizzate all'interno della categoria padre, in sezioni collassabili. La pagina include una ricerca dedicata per trovare rapidamente categorie e sottocategorie da aggiornare o eliminare.

L'eliminazione di una categoria richiede sempre conferma. Se viene eliminata una categoria padre, vengono eliminate anche le sottocategorie figlie. Gli articoli non vengono cancellati; vengono rimosse solo le associazioni alle categorie eliminate e, se un articolo resta senza categorie, viene assegnato automaticamente a **Senza categoria**.

## Aggiornamento: tag batch e azioni compatte

Il campo precedentemente usato come identificativo opzionale del batch è ora denominato **tag (opzionale)**. Nella lista degli articoli ogni batch mostra sempre la data e, quando presente, anche il tag. I pulsanti **Salva** ed **Elimina** dei batch sono disposti verticalmente e con altezza ridotta per rendere più compatta la lista.

## Aggiornamento: loghi produttori locali, upload diretto e menu Articoli

Quando aggiorni il logo di un produttore inserendo un link, Store Organizer copia sempre l'immagine negli upload locali dell'applicazione e usa quel file locale per mostrarla nelle pagine. In questo modo il logo resta disponibile anche nei backup completi dell'applicazione.

Dalla pagina dettaglio produttore puoi anche caricare direttamente un'immagine logo dal tuo dispositivo. Sono ammessi PNG, JPG/JPEG, SVG, WebP e GIF fino a 5 MB. Se il produttore ha già un logo, puoi eliminarlo con il pulsante **Elimina logo**.

Apri **Articoli** per consultare il magazzino e **Classificazioni** per gestire le categorie.

## Aggiornamento: conteggi nelle categorie padre

Nella pagina **Classificazioni**, una categoria padre mostra la somma degli articoli presenti nella categoria stessa e nelle sottocategorie figlie. Questo rende più semplice valutare il contenuto complessivo di un ramo della classificazione senza aprire ogni sottocategoria.

## Correzione: rimozione tag batch

Nella modifica di un batch, il campo **Tag (opzionale)** può essere lasciato vuoto per eliminare il tag precedentemente salvato. La modifica rapida della sola quantità nella lista Articoli non altera il tag del batch.

## Aggiornamento: prezzo unitario di acquisto batch

Nella gestione dei batch è disponibile il campo opzionale **Prezzo unitario di acquisto**. Puoi valorizzarlo quando aggiungi o modifichi un batch; per eliminarlo è sufficiente salvare il batch con il campo vuoto.

## Aggiornamento: provider UPC free aggiuntivi

Sono stati aggiunti provider pubblici/free aggiuntivi per la verifica di codici UPC/EAN/GTIN:

- **BarcodeFinder API**, provider JSON configurabile per lookup automatico quando disponibile.
- **BarcodeFinder Web**, link manuale al motore gratuito BarcodeFinder, senza chiave API.
- **ShoppingScraper GTIN Free**, link manuale al tool free per EAN/UPC/GTIN con quota pubblica limitata.
- **Dynamsoft UPC/EAN Lookup**, link manuale al tool gratuito UPC/EAN.

I provider manuali non fanno scraping e non registrano automaticamente dati: mostrano un link di verifica all'operatore. I provider automatici continuano a essere usati prima dei fallback manuali.

## Fallback manuale dopo ricerca web non riuscita

Quando la ricerca web di un nuovo articolo tramite barcode, QR code o nome non trova dati sufficienti, Store Organizer mostra automaticamente agli utenti Writer/Admin la form di inserimento manuale. La form viene precompilata con il codice o il nome cercato e consente di salvare subito articolo, produttore, categorie, quantità iniziale e dati descrittivi.

Il provider **Barcode Lookup** compare nella configurazione dei provider ed è utilizzabile dall'applicazione quando l'amministratore lo abilita e configura la relativa chiave.

## Provider EAN aggiuntivi e uso su dispositivi mobili

La ricerca barcode può mostrare anche link di verifica verso provider EAN/UPC/GTIN aggiuntivi: EAN-Search.org, Scanbot EAN/UPC Lookup, Verified by GS1 e Go-UPC Web. Questi provider sono usati come supporto manuale: l'operatore apre il link quando i provider automatici non trovano dati sufficienti.

Su smartphone scegli la griglia fotografica o l’elenco compatto. In Gestione per categoria e lotto trovi anche produttore, fonte, classificazioni e azioni.

## Aggiornamento: immagini articolo locali e verifica web manuale

Quando la ricerca di un articolo tramite nome non produce dati principali sufficienti, l'interfaccia mostra sempre i link di verifica per tutti i plugin di lookup abilitati, non solo Google, oltre alla form di inserimento manuale. In questo modo l'operatore può confrontare rapidamente i risultati dei provider configurati e verificare se dal web si ricavano informazioni utili prima di completare la scheda.

Quando un articolo viene registrato nel database locale, l'immagine prodotto indicata tramite URL viene scaricata nello storage dell'applicazione (`uploads/article_images`) e l'articolo punta alla copia locale. L'inserimento manuale permette anche di caricare direttamente un file immagine prodotto; anche in questo caso il file viene salvato nello storage applicativo.


## Verificare Archivio dopo l’aggiornamento

Dalla versione 0.1.1 trovi la testata fotografica Magazzino sia sul computer sia sul telefono. I due pulsanti accanto ai filtri passano dalla galleria all’elenco compatto. Controlla le quantità di alcuni articoli conosciuti. Se rimane la grafica precedente, verifica la versione in Informazioni e segnala all’amministratore la build visualizzata.

Con il ruolo Writer o Admin scegli Leggi etichetta. Se il modello è attivo compare la richiesta di consenso per le copie ridotte delle foto. Puoi usare la lettura locale anche senza consenso. Per una verifica prova due foto, controlla il risultato e annulla prima del salvataggio.

## Scegliere quando usare l’AI

In **Magazzino → Leggi etichetta** carica da una a quattro foto dello stesso articolo. Con la casella vuota il server legge testo, barcode e QR localmente. Se il modello è pronto, accanto alla casella compare la destinazione scelta dall’amministratore. **Plugin interno** elabora le foto sul server dello store. Per un provider esterno controlla il nome e il dominio prima di autorizzare l’invio.

Seleziona la casella per la singola lettura e premi **Leggi foto**. Se il provider è cambiato, ricarica la pagina e ricontrolla la destinazione. Se il servizio non risponde puoi usare il risultato locale. Controlla sempre le proposte del modello con la foto, soprattutto codici simili, lotti e numeri di serie. La scheda viene registrata con la conferma finale.

L’amministratore può installare, provare, aggiornare o rimuovere i pesi e scegliere il provider da **Admin → Intelligenza artificiale**. Se manca la casella verifica che il motore sia pronto e riapri la pagina.
