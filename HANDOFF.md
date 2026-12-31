# Store Organizer 0.1.4 · build 2026123103

GitHub main is authoritative. The previous checkpoint is [0.1.3 at 498231a](https://github.com/desalvo/store-organizer/actions/runs/52875117847), with nine successful jobs and digest sha256:c29f7cb69c3295dfb0877eb702ff7322a2aca5d9945d4c5237725372b9c5d3ae. Check [Actions](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain) for the exact 0.1.4 commit. Scope includes main, full CI and Docker Hub 0.1.4 and latest only after eight successful checks. No Git tag, GitHub Release, deployment or site access.

## Novità e verifica

- Eseguire il backup e controllare lo spazio disponibile negli upload. Da Admin → Import InvenTree usare lo stesso URL, Inventario completo, Completa e Copia le foto. Disattivare Carica giacenze per la sola correzione di anagrafiche e foto. Controllare i codici proposti e i download falliti. La chiave tecnica cambia solo se il riferimento è riconosciuto e la chiave di destinazione è libera. I codici precedenti univoci restano ricercabili. Il ripristino dei dati richiede il backup.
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
