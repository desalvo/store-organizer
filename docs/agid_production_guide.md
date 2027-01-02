# Store Organizer · Guida alla produzione AgID

Versione 0.1.26 · Build 2027010202 · 2 gennaio 2027

Alessandro De Salvo · EUPL-1.2 · https://github.com/desalvo/store-organizer

## Indice

- 01 · Perimetro e configurazione
- 02 · Accessi e dati operativi
- 03 · Continuità e controlli
- 04 · Appendice · Verbale di verifica

## 01 · Perimetro e configurazione

## Scopo e destinatari

Questa guida aiuta il responsabile tecnico a preparare e documentare la messa in esercizio di Store Organizer. Le verifiche descritte riguardano il software e la configurazione dell’installazione. La valutazione di conformità e la decisione di messa in servizio spettano all’organizzazione. Il manuale non costituisce una certificazione AgID.

Identifica l’ambiente, l’immagine effettivamente installata, il responsabile e il riferimento alla modifica. Acquisisci versione e build da **Informazioni**. Il manuale amministratore descrive l’installazione con Compose, Kubernetes e Helm.

## Variabili e credenziali

Imposta i valori seguenti nella configurazione protetta del servizio. I segnaposto tra parentesi angolari descrivono i valori da generare. Sostituiscili prima dell’avvio.

```text
SO_PRODUCTION=1
SO_DISABLE_CSRF=0
SO_SESSION_COOKIE_SECURE=1
SECRET_KEY=<valore casuale dedicato di almeno 32 caratteri>
ADMIN_INITIAL_PASSWORD=<password iniziale casuale di almeno 12 caratteri>
POSTGRES_PASSWORD=<password dedicata al database PostgreSQL>
```

In produzione il server controlla all’avvio l’attivazione della protezione CSRF, i cookie Secure e i requisiti minimi delle credenziali. Il controllo della lunghezza non misura la casualità. Mantieni stabile la chiave dell’applicazione e pianifica la rotazione dei segreti insieme al recupero delle configurazioni.

## Verifiche iniziali

- Verifica che il database attivo sia quello previsto. Un URL esplicito in SO_DATABASE_URL ha precedenza. Se usi PostgreSQL controlla anche le credenziali della connessione effettiva.
- L’utente iniziale viene creato solo se manca. Per cambiare una password esistente usa la gestione utenti e verifica l’accesso prima di chiudere la sessione amministrativa.
- Controlla `/health` per il processo e `/ready` per la disponibilità del database. Confronta la versione attiva con quella approvata.

## 02 · Accessi e dati operativi

## Verifica dal dominio pubblico

1. Apri il sito da una postazione di prova. Controlla il certificato e l’indirizzo HTTPS. Se usi un proxy, verifica protocollo e host pubblici ricevuti dall’applicazione.
2. Controlla gli attributi Secure, HttpOnly e SameSite del cookie di sessione. Verifica le intestazioni di sicurezza restituite attraverso il proxy. Evita di riportare i valori dei cookie nel verbale.
3. Controlla con la suite di test che una richiesta di modifica priva del token CSRF valido venga respinta. Verifica poi una modifica autorizzata su dati dimostrativi.
4. Verifica l’esecuzione del processo applicativo senza privilegi amministrativi e i permessi di scrittura dei volumi dati e upload.

## Prove per ruolo

- **Reader** cerca una scheda e prepara un’etichetta. Verifica che la giacenza sia invariata e che le operazioni di scrittura e di backup siano precluse.
- **Writer** registra un lotto di prova e controlla la somma delle quantità. Verifica che la gestione utenti resti riservata.
- **Admin** consulta audit e backup. Controlla lo stato degli account, i ruoli e l’eventuale associazione LDAP o OIDC. Mantieni un accesso di recupero verificato.

## Dati che possono lasciare il sistema

Prima di abilitare plugin e cataloghi esterni controlla quali codici, indirizzi e immagini possono essere inviati. Mantieni disabilitati i servizi non utilizzati. In **Leggi etichetta**, verifica la destinazione del modello prima di consentire l’invio di fotografie. Prova la lettura locale con la casella vuota.

Prova l’ingrandimento con il profilo di consultazione e la correzione prospettica con un profilo abilitato alla scrittura. Usa una foto di prova. Dopo **Annulla** verifica che la scheda conservi l’immagine precedente. L’anteprima è temporanea e viene elaborata sul server applicativo.

Il server genera i file di stampa in memoria. PNG, ZIP, PDF e ZPL possono restare nel dispositivo, nella galleria, nella coda del driver o nell’app della stampante. Stabilisci dove conservarli e chi può accedervi. Per le prove usa una scheda fittizia. Rileggi il codice con **Lettore** prima di distribuire le etichette.

## 03 · Continuità e controlli

## Prova di recupero

1. In **Admin → Backup** verifica data, destinazione e stato della copia. Prevedi spazio per il recupero e conserva separatamente configurazione e Secret.
2. Prepara un ambiente isolato con percorsi vuoti e accessi dedicati. Segui **Backup e ripristino** del manuale amministratore per convalidare l’archivio e ripristinare file e database. Mantieni disabilitate eventuali attività pianificate verso le destinazioni reali.
3. Controlla login, quantità di un articolo su più lotti, corrispondenza delle ubicazioni, apertura di un allegato e disponibilità di una fotografia. Prova anche la lettura di un’etichetta già emessa.
4. Annota l’ora della copia, il tempo necessario al ripristino, gli scostamenti e l’esito. Confrontali con gli obiettivi concordati per il servizio.

## Audit e conservazione

In **Admin → Audit** verifica una sessione di accesso e una modifica amministrativa identificabile. Limita la selezione a operatore, tipo di evento e intervallo UTC pertinenti. L’archivio di backup comprende anche il database con i registri di audit.

Distingui i tempi di conservazione dei documenti attivi, dei registri, delle copie di sicurezza e dei file di stampa. Controlla separatamente le destinazioni locali, NAS e S3. Prima di ogni cancellazione verifica la selezione e la procedura applicabile.

## Prove sul codice in esame

Dalla radice di una copia isolata del progetto con dipendenze di sviluppo installate esegui il controllo seguente.

```bash
sh scripts/agid_security_check.sh
```

Lo script esegue compilazione Python, pytest, Bandit e pip-audit in sequenza. Si arresta al primo errore. Un controllo non eseguito va registrato come tale. Verifica anche il risultato della pipeline sul commit di riferimento. Lo script non archivia automaticamente le evidenze.

## 04 · Appendice · Verbale di verifica

## Identificazione della prova

Compila una scheda per ciascun ambiente in un lettore PDF compatibile o a stampa. Indica dove sono conservate le evidenze autorizzate. Ometti credenziali e dati personali dai riferimenti.

- Ambiente, data e responsabile
- Versione, build e riferimento dell’immagine
- Commit e riferimento alla pipeline

## Lista di controllo

Registra per ogni riga un esito tra superato, da correggere, non eseguito o non applicabile. Per le ultime tre opzioni specifica il motivo.

- Configurazione di produzione, segreti e permessi dei volumi
- HTTPS, cookie, intestazioni e protezione CSRF
- Permessi Reader, Writer e Admin
- Plugin, trattamento delle immagini e file di stampa
- Audit, documenti e conservazione delle copie
- Ripristino isolato e tempi di recupero
- Test automatici e controlli sulle dipendenze

## Decisione

Registra anomalie, azioni necessarie, responsabile della verifica successiva e decisione finale. Se il ripristino fallisce o i permessi sono errati, conserva il servizio precedente e ripeti il controllo dopo la correzione.

### Controlla mappe e dati dei destinatari

Verifica la separazione fra magazzini. Solo gli amministratori gestiscono mappa, cronologia e rilievi originali. Limita la scrittura a chi deve usare le anagrafiche. Prova con dati di laboratorio la modifica, la cancellazione degli allegati e la rimozione dell’identità dallo storico. Documenta conservazione, accessi e scadenza dei backup preesistenti. Dopo un ripristino riapplica le richieste di cancellazione intervenute nel frattempo. Verifica i ritagli fotografici prima della condivisione.
