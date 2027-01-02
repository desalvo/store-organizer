# Store Organizer · App Android, iPhone e iPad

Versione 0.1.24 · Build 2027010113 · 1 gennaio 2027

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

### Misura una stanza come amministratore

Apri **3D Mapper → Misura con il dispositivo**. Su Android con ARCore indica tre angoli consecutivi del pavimento e un punto sul bordo del soffitto. Tieni fermo il mirino dopo ogni tocco. Su iPhone o iPad compatibili con RoomPlan segui i suggerimenti e premi **Fine**. Confronta le misure con un metro e correggi la bozza prima di salvare. Se il sensore manca usa il modulo manuale.

## 05 · Sessione e assistenza

### Passa a un altro server

Salva le bozze e fai logout. In **Server Setup** inserisci il nuovo indirizzo e premi **Connetti**. Prima di confermare ricorda che il cambio elimina sessione e bozze locali. Per passare da un magazzino all’altro dello stesso server usa invece il selettore del magazzino.

### Revoca un telefono smarrito

Da un altro dispositivo accedi allo stesso server e apri **Profilo → Dispositivi autorizzati**. Identifica il telefono tramite nome e data. Scegli **Revoca accesso** e conferma. Se hai dubbi avvisa anche l’amministratore. Sul dispositivo condiviso fai sempre logout quando hai finito.

### Leggi una guida senza login

Apri **Server Setup → Manuali e informazioni**. Con una connessione a Internet scegli il manuale per l’app, il manuale utente, il manuale amministratore o la guida AgID. Il browser apre il sito pubblico. Digita una parola per filtrare i capitoli e tocca un titolo nell’indice. Scegli **Scarica PDF** per conservare una copia da consultare senza rete.

### Segnala un problema

Nella stessa finestra trovi il creatore Alessandro De Salvo, il collegamento al progetto e la versione con la build installata. Il numero della beta TestFlight può differire dalla build del server. Annota modello, sistema operativo, versione, build e azioni per riprodurre il problema. Evita credenziali, indirizzi privati, foto e dati di magazzino nelle segnalazioni pubbliche.
