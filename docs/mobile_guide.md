# Store Organizer · App Android, iPhone e iPad

Versione 0.1.26 · Build 2027010202 · 2 gennaio 2027

Alessandro De Salvo · EUPL-1.2 · https://github.com/desalvo/store-organizer

## Indice

1. Prima apertura su Android e iOS
2. Un prelievo nella demo
3. Accesso al tuo magazzino
4. Codici, foto e misure
5. Sessione e assistenza

## 01 · Prima apertura su Android e iOS

### Android su telefono e tablet

Usa un dispositivo con Android 8 o successivo. Per la prova chiedi all’amministratore l’APK di test della revisione verificata. Se la chiave di firma è cambiata, Android può rifiutare l’aggiornamento. Salva il lavoro ed esci dalla sessione prima di sostituire la vecchia app. L’AAB è un pacchetto di distribuzione e non si installa direttamente sul telefono.

### iPhone e iPad

Con iOS o iPadOS 16 o successivo installa TestFlight dall’App Store. Apri l’invito con l’account abilitato al gruppo interno. In TestFlight scegli Store Organizer e tocca **Installa** o **Aggiorna**. Se la build non compare, chiedi all’amministratore di controllare l’elaborazione e l’assegnazione al gruppo. Il file per il simulatore è destinato a Xcode.

### Scegli come iniziare

Alla prima apertura, nel menu in alto a destra, scegli **Auto**, **Italiano**, **English**, **Français** o **Deutsch**. Auto segue il dispositivo. La scelta resta memorizzata. Il server può limitare le lingue attive. Per esplorare gli esempi tocca **Prova la demo**. Per leggere le guide scegli **Manuali e informazioni**. Entrambe le opzioni sono disponibili prima dell’accesso. Se hai già configurato l’app, ritrovi queste azioni toccando **Server Setup** in basso.

### Ritrova i comandi

**Indietro** torna alla pagina precedente. **Panoramica** su Android e la casetta su iPhone e iPad riportano alla pagina iniziale del server. Termina o salva un’operazione prima di cambiare pagina. Il pulsante **Server Setup** riapre la configurazione.

## 02 · Un prelievo nella demo

### Inizia anche in modalità aereo

Scegli **Prova la demo** senza compilare il campo del server. I due magazzini di esempio restano nella memoria dell’app fino alla chiusura della demo. Puoi provare ricerca e quantità senza rete, account, fotocamera o permessi speciali.

### Segui un articolo fra due magazzini

In **Default** trovi 16 unità in tutto. Nel campo di ricerca scrivi **USB-C-2M**. Il lotto L-101 ha 12 cavi in A12. Con lo stesso filtro passa a **Laboratorio**. Ora vedi 3 cavi nel lotto L-201, in C07.

### Preleva un’unità

Tocca la riga del cavo, premi il meno accanto a L-201 e scegli **Salva giacenza**. Il contatore **Unità** mostra 2. Cancella la ricerca. In Laboratorio il totale è 22, inclusi i 20 pezzi del lotto di etichette. Passa a Default e controlla che siano ancora 16. Il più permette di simulare un carico.

### Ricomincia da capo

Cerca una posizione come C08 o un lotto come L-202 in Laboratorio. Per rimuovere tutti i filtri e annullare le modifiche tocca **Ripristina esempi** in alto. **Fine** chiude la demo. Quando la riapri, i due magazzini contengono di nuovo 16 e 23 unità. Nessuna prova viene trasferita sul server.

## 03 · Accesso al tuo magazzino

### Collega il server

Chiedi all’amministratore l’indirizzo HTTPS. In **Server Setup** inserisci solo il dominio ed eventualmente la porta, per esempio `https://inventario.example.org` senza percorsi. Tocca **Connetti**. Se la connessione fallisce controlla l’indirizzo, la rete, l’eventuale VPN e la validità del certificato con l’amministratore.

### Entra con il tuo account

Accedi nella pagina del server. Per un dispositivo condiviso scegli **Solo questa sessione**. Se l’amministratore ha abilitato gli accessi persistenti, sul telefono personale puoi scegliere 7, 30 o 90 giorni e assegnare un nome riconoscibile al dispositivo. L’app e il browser possono avere sessioni separate.

### Controlla il magazzino attivo

Seleziona il magazzino e premi **Apri**. Gli amministratori possono gestirli tutti. I lettori possono consultare solo quelli assegnati. Chi ha il ruolo Writer può modificarne i dati. Se un magazzino manca chiedi all’amministratore di verificare le assegnazioni. Prima di un movimento controlla il nome e l’ubicazione.

### Consulta una giacenza

Cerca il codice o il nome dell’articolo. Apri la scheda e controlla il lotto, la posizione e la quantità. Lo stesso articolo può condividere la descrizione fra magazzini. I lotti e i documenti rimangono separati. Per lavorare sui dati reali mantieni la connessione e verifica la conferma di ogni operazione.

## 04 · Codici, foto e misure

### Leggi un codice

Apri **Lettore → Scanner del dispositivo**. Consenti la fotocamera e inquadra un solo codice. Se rifiuti il permesso, puoi digitare il codice. Con uno scanner esterno configurato come tastiera tocca prima il campo. Verifica che il codice letto sia completo, inclusi eventuali trattini.

### Controlla prima di salvare

Per uno scarico scegli l’operazione, premi **Leggi codice** e verifica articolo, magazzino, lotto, quantità e seriali. Conferma solo quando i dati corrispondono. Se la rete cade dopo la conferma, riapri la scheda e controlla il saldo e i movimenti prima di ripetere l’azione.

### Fotografa un’etichetta

Nel modulo che accetta immagini scegli lo scatto o un file dalla galleria. Inquadra l’etichetta evitando riflessi e dati personali estranei. Verifica l’anteprima e confronta i codici proposti con la confezione. Per importare dati o immagini sul server usa solo materiale autorizzato.

### Riordina gli strumenti

Apri **Strumenti di magazzino** e trascina la maniglia accanto all’icona. Con la tastiera porta il fuoco sulla maniglia e usa le frecce. Attendi **Ordine salvato**. Ogni utente ha il proprio ordine per ciascun magazzino, anche accedendo da un altro dispositivo. **Ordine originale** ripristina la disposizione iniziale.

### Misura una stanza come amministratore

Apri **3D Mapper → Misura con il dispositivo**. Su Android con ARCore indica tre angoli consecutivi del pavimento e un punto sul bordo del soffitto. Tieni fermo il mirino dopo ogni tocco. Su iPhone o iPad compatibili con RoomPlan segui i suggerimenti e premi **Fine**. Confronta le misure con un metro e correggi la bozza prima di salvare. Se il sensore manca usa il modulo manuale.

### Rilievi e fotografie

RoomPlan salva pareti, porte, aperture, finestre e oggetti riconosciuti, con orientamento e dimensioni. In **Acquisisci con foto** su iOS e iPadOS 17 o successivi puoi autorizzare il campionamento delle superfici visibili. Evita persone, documenti e dati riservati. Inquadra frontalmente l’oggetto intero. I ritagli possono includere ostacoli. Verificali e, se necessario, sostituiscili con **Foto della superficie** o usa **Rimuovi foto**.

ARCore conserva i piani rilevati. Controlla la categoria e le misure e completa manualmente gli elementi mancanti. Con due foto il server suggerisce rettangoli e volumi sulla parete selezionata. Le ipotesi su finestre, porte e oggetti richiedono verifica. Puoi scegliere di conservare un campione a colori della parete. I sensori non garantiscono che ogni superficie o oggetto venga riconosciuto.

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

### Cerca un articolo e registra un destinatario

Digita una parte del nome o del codice nel campo Articolo. Tocca il suggerimento o usa le frecce e Invio. Verifica codice e lotto prima di confermare. In **In uso**, **Prestiti e rientri** e **Kit e progetti** comincia a scrivere il nome o il riferimento del destinatario. Seleziona la scheda corretta. Se manca, inserisci il nome e apri **Nuova anagrafica** nello stesso modulo. Per distinguere due omonimi usa **Crea un omonimo** e indica un riferimento univoco.

Da **Anagrafica destinatari** puoi rivedere lo storico anche dopo il rientro, modificare i recapiti, caricare o rimuovere allegati PDF, JPG e PNG. Ogni scheda ammette 20 file da 5 MiB. Usa **Collega storico** per recuperare una vecchia denominazione dopo aver verificato che appartenga a una sola destinazione. L’amministratore può cancellare la scheda su richiesta. I movimenti restano registrati senza il collegamento al destinatario.

### Verifica gli aggiornamenti

L’avviso in alto appare agli amministratori sul server e nelle app collegate. Aprilo per confrontare versione attuale e proposta. In **Admin → Plugin → Catalogo GitHub** premi **Aggiorna catalogo** per forzare il controllo. Di norma il server riutilizza il catalogo per un’ora. In assenza di rete considera la data dell’ultima verifica.

Usa **Aggiorna alla** per un pacchetto compatibile. Il server controlla versione e integrità del pacchetto dichiarativo, conserva la versione precedente per il recupero e mantiene lo stato di attivazione. I moduli integrati e gli aggiornamenti incompatibili richiedono una versione del server adatta. Per questi segui la procedura di aggiornamento del server.

## 05 · Sessione e assistenza

### Passa a un altro server

Salva le bozze e fai logout. In **Server Setup** inserisci il nuovo indirizzo e premi **Connetti**. Prima di confermare ricorda che il cambio elimina sessione e bozze locali. Per passare da un magazzino all’altro dello stesso server usa invece il selettore del magazzino.

### Revoca un telefono smarrito

Da un altro dispositivo accedi allo stesso server e apri **Profilo → Dispositivi autorizzati**. Identifica il telefono tramite nome e data. Scegli **Revoca accesso** e conferma. Se hai dubbi avvisa anche l’amministratore. Sul dispositivo condiviso fai sempre logout quando hai finito.

### Leggi una guida senza login

Apri **Server Setup → Manuali e informazioni**. Con una connessione a Internet scegli il manuale per l’app, il manuale utente, il manuale amministratore o la guida AgID. Il browser apre il sito pubblico. Digita una parola per filtrare i capitoli e tocca un titolo nell’indice. Scegli **Scarica PDF** per conservare una copia da consultare senza rete.

### Segnala un problema

Nella stessa finestra trovi il creatore Alessandro De Salvo, il collegamento al progetto e la versione con la build installata. Il numero della beta TestFlight può differire dalla build del server. Annota modello, sistema operativo, versione, build e azioni per riprodurre il problema. Evita credenziali, indirizzi privati, foto e dati di magazzino nelle segnalazioni pubbliche.
