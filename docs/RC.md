# Store Organizer 0.1.0 · Percorso verso RC1

## Build 2026122902 del 29 dicembre 2026

Questa build di sviluppo parte da 849cdaf. Per collaudare un aggiornamento dal 16 giugno si usa il commit fe43838, build 2026061605. Il controllo della CI riguarda sempre il commit candidato. La pipeline non crea tag e non pubblica immagini.

## Prove di laboratorio

| Area | Risultato e limiti |
| --- | --- |
| Suite applicativa | 89 test superati su SQLite e 90 su PostgreSQL 18.7. Copertura combinata delle due esecuzioni pari al 78,20%. I due avvisi di deprecazione provengono da ldap3 e pyasn1. |
| InvenTree 1.8.0 | Istanza locale da sorgente 73d4162. Importate via API 101 parti di prova su due pagine. La prima conferma crea 100 articoli e mantiene una scheda locale. La seconda aggiorna 101 schede. Restano 12 pezzi e la marca locale sulla scheda preesistente. Verifiche aggiuntive tramite Chromium a 390 × 844 con entrambe le modalità e i due manuali online. |
| Fotografie | Chromium desktop e mobile verificano caricamento multiplo, rotazione, salvataggio della foto, annullamento e conferma di un nuovo lotto sulla scheda riconosciuta. La quantità finale dei due percorsi è di 20 pezzi complessivi. Un secondo avvio applicativo sullo stesso schema PostgreSQL ha confermato 5 articoli, 20 pezzi e 2 lotti da etichetta. |
| Lettura dei codici | 21 codici primari corretti su 21 immagini sintetiche. Tre test aggiuntivi leggono GTIN, lotto e seriale GS1 tramite DataMatrix, Code 128 e QR Digital Link. |
| Accesso | LDAP su directory temporanea UnboundID con ricerca e bind. Provider OIDC di laboratorio con discovery, scambio HTTP del codice e firma RS256. Verificati utente disattivato, nonce errato, riuso della risposta e modifica delle credenziali del client. |
| Recupero | Da ciascun database di giugno si confrontano 25 articoli, 50 lotti, 250 pezzi, due utenti, 25 foto JPEG e 25 documenti PDF dopo il ripristino in una nuova destinazione. I file vengono confrontati byte per byte. |
| Modello visivo | Il test simula la risposta del servizio e la sua indisponibilità. La funzione è opzionale e disabilitata per impostazione iniziale. |

Bandit e pip-audit non hanno prodotto segnalazioni. Validati il workflow con actionlint, la sintassi JavaScript e il rendering delle due configurazioni Kubernetes. Le verifiche locali non comportano un deploy.

## Lettura su immagini esterne

Il campione contiene tutte le 165 immagini delle serie ean13-1, ean13-2, ean13-3, ean13-4, ean13-5 ed ean8-1 del [corpus ZXing](https://github.com/zxing/zxing/tree/9ffe6068c4d625d43d137f3dbac864336a472a02/core/src/test/resources/blackbox). Il controllo confronta il codice proposto per primo con il testo atteso. L’intero campione è stato usato per migliorare il lettore. Non è un test indipendente su articoli del magazzino.

| Lettura | Corretta | Errata | Nessuna proposta |
| --- | ---: | ---: | ---: |
| Prima degli interventi sul lettore EAN | 124 | 2 | 39 |
| Dopo gli interventi | 136 | 0 | 29 |

Nella serie ean13-5 il lettore non ha proposto alcun codice sulle 18 immagini. Per le immagini sfocate o parziali è preferibile ripetere lo scatto. La misura riguarda solo il primo codice proposto. Nomi, marche e seriali richiedono un controllo umano.

## Ripetere le verifiche

1. Installa Python 3.12, Tesseract italiano e inglese e i pacchetti dei due file requirements in un ambiente isolato. Esegui `python -m pytest -q --cov=app`. Per includere l’aggiornamento di giugno imposta `SO_LEGACY_ROOT` sulla copia del commit fe43838 estratta in una directory separata come nel workflow.
2. Imposta `SO_TEST_POSTGRES_URL` su PostgreSQL 18 di laboratorio con driver psycopg e permessi per creare schemi. Ripeti il comando. Ogni test usa uno schema temporaneo.
3. Per la lettura locale esegui `python -m scripts.check_labels`. Con una copia locale del corpus alla revisione indicata esegui `python -m scripts.check_ean /percorso/zxing/core/src/test/resources/blackbox`.
4. Usa gli ambienti usa e getta descritti nel workflow per InvenTree, LDAP, OIDC e il browser. I programmi di prova scrivono dati di laboratorio. Non collegarli a istanze operative.
5. Per il recupero segui il manuale amministratore. La verifica dello ZIP con `python -m app.restore_files backup.zip recupero` crea una nuova cartella. Per PostgreSQL ripristina anche le tabelle nello schema vuoto con `python -m app.restore_postgres backup.zip`.

## Prima di proporre RC1

- Verificare che tutti i job della nuova pipeline passino sullo stesso commit, inclusi lo stack Compose con riavvio e InvenTree in container.
- Ripetere la prova su un campione indipendente di etichette scattate con gli smartphone destinati all’uso. Annotare codici errati, mancate letture e correzioni di nome, modello, lotto e seriali.
- Se disponibili, confrontare un inventario rappresentativo prima e dopo il ripristino e verificare i servizi effettivamente abilitati sul sito. Tenere separata la valutazione del modello visivo facoltativo.
- Riesaminare le regressioni e scegliere il commit candidato. Tag, pubblicazione e deploy restano operazioni separate.
