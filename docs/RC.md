# Store Organizer 0.1.0 · Percorso verso RC1

## Build 2026122901

La versione rimane in sviluppo. La baseline Git è fe43838 del 16 giugno 2026. La build corrente aggiunge la lettura delle etichette, l’anteprima InvenTree, controlli sulle identità e sulle scritture, ripristino PostgreSQL e una pipeline di test senza pubblicazione.

## Verifiche ripetibili

1. Installa Python 3.12, Tesseract italiano e inglese e i pacchetti dei due file requirements in un ambiente isolato. Esegui `python -m pytest -q --cov=app` per SQLite.
2. Imposta `SO_TEST_POSTGRES_URL` su una base PostgreSQL 18 di laboratorio con driver psycopg e permessi per creare schemi. Ripeti il comando. Ogni test usa uno schema temporaneo.
3. Per il controllo dei container usa lo stack usa e getta definito nel workflow. Lo script browser_smoke.py aggiunge articoli di prova e richiede un’istanza locale dedicata. Verifica che il riavvio mantenga i dati.
4. Controlla su GitHub Actions l’esito di tutti i job del commit candidato. La pipeline non crea tag o immagini di registro.

## Verifiche consigliate prima di RC1

- Ripetere aggiornamento, backup e ripristino con una copia rappresentativa dell’inventario, incluse foto e allegati. Confrontare i conteggi e le quantità prima e dopo.
- Provare il riconoscimento su etichette reali da smartphone. Includere riflessi, più codici, seriali e articoli già a magazzino. Registrare errori e correzioni manuali.
- Verificare anteprima, conferma e reimportazione con un’istanza InvenTree di prova. Controllare la corrispondenza tra identificatori e codici già presenti.
- Eseguire i collaudi delle integrazioni abilitate nell’ambiente destinatario. LDAP, SSO e modello visivo sono coperti nei test con risposte simulate. Il modello visivo è facoltativo.
- Valutare risultati e regressioni e scegliere il commit candidato. La creazione di un tag o la pubblicazione sono operazioni separate.

## Prove di laboratorio del 29 dicembre 2026

- Nel passaggio dalla build di giugno alla nuova versione e nel successivo ripristino sono state confrontate le schede di 25 articoli, con 50 batch, 250 pezzi, 25 allegati di prova e 2 utenti su ciascun database.
- Per ripetere la lettura locale esegui `python -m scripts.check_labels` con i dati linguistici italiani e inglesi di Tesseract. Il campione comprende tre etichette con tre inclinazioni ciascuna e quattro tipi di codice con tre orientamenti. Si controlla il codice primario dopo normalizzazione. Il risultato su immagini sintetiche non rappresenta una misura di accuratezza su fotografie reali.
- La prova web dell’import usa un servizio HTTP simulato con due pagine. L’anteprima distingue due parti importabili e una senza codice. Dopo la conferma, il secondo controllo propone due aggiornamenti e nessun nuovo articolo.
