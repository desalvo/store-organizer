# Store Organizer 0.1.3 · build 2026123102

GitHub main is authoritative. The parent of the initial 0.1.3 checkpoint is 8a706a1, the [verified 0.1.2 publication](https://github.com/desalvo/store-organizer/actions/runs/52863313820). Its public image digest is sha256:4a2c0b4591d31060fbb30c8d168589aedae92bdee0e94f7d86efe6fa890db27d. Check [Actions](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain) for the outcome on the exact new SHA. The approved scope is main, full CI, Docker Hub 0.1.3 and latest after eight checks. No Git tag, GitHub Release, deployment or site access.

## Ripresa operativa

- Verificare SHA remoto, file .handoff, issue, PR e tutti i job. Il publisher usa l’immagine linux/amd64 già provata in CI e controlla i digest precedenti. Verificare manifest e metadati sul registry prima di annunciare la pubblicazione.
- L’importazione InvenTree legge anche anagrafiche collegate, descrizioni, foto, ubicazioni, costi e giacenze. Per recuperare una vecchia importazione scegliere Inventario completo, modalità Completa e anteprima. Le schede locali estranee, gli stock già ricevuti e le frazioni non rappresentabili restano protetti. Usare scripts/check_inventree.py contro un server 1.8.0 isolato.
- L’interfaccia Archivio cerca su tutti i livelli della gerarchia e per produttore. Le rettifiche mantengono i lotti. La cancellazione articolo richiede conferma esplicita e saldo nullo verificato dal server sotto lock.
- Storico e archivio si inizializzano con la migrazione 0.1.3-002. L’andamento dei saldi parte dall’apertura. I prezzi di acquisto datati si leggono dai lotti. La cancellazione dell’articolo non rimuove i documenti. Le scadenze sono facoltative e amministrative.
- Il supervisore del container esegue app.maintenance. Controllare coda, ultima esecuzione, retention e ambiente prima del ripristino. Il backup include dati, upload, documenti storici, profili AI ed estensioni. Conservare separatamente chiavi e variabili. I modelli si riscaricano. Test S3 solo su emulatore. Audit riservato, ricerca e purge manuale e automatico sono controlli tecnici. Le politiche e le verifiche di conformità dipendono dal sito.
- Il catalogo è su GitHub in plugins/catalog.json. Contratto dichiarativo, aggiornamenti compatibili e integrità in plugins/README.md. Le estensioni sono salvate nel database. La rimozione dei plugin inclusi agisce sul registro attivo. Il plugin AI conserva il proprio ciclo di installazione e rimozione.
- Manuali utente e amministratore e brochure in docs, Markdown e PDF. Procedura, test e limiti in [docs/RC.md](docs/RC.md). Conservare le regole del [protocollo](.handoff/PROTOCOL.md), lo [stato](.handoff/state.json), le [attività](.handoff/tasks.json) e la [cronologia](.handoff/history.jsonl).

Per il sito non è necessaria una conversione a Helm. Mantenere Secret, PVC e Ingress HAProxy. Rilevare lo spazio disponibile e la dimensione delle copie prima di decidere eventuali estensioni. Non disporre modifiche al cluster da questo ciclo.

## Verification update · f9e7837

Seven checks passed on f9e7837. InvenTree 1.8.0 returned a blank thumbnail for parts without images. The photo assertion stopped Docker Hub publication. Exclude InvenTree static placeholders from previews, imports and legacy entries. Keep real image failures visible and allow more time for the GitHub plugin catalogue on slow connections. [Run 52874159393](https://github.com/desalvo/store-organizer/actions/runs/52874159393). Check the new SHA before reporting publication.
