# Store Organizer · 0.1.0

## Stato al 29 dicembre 2026

Il riferimento è [main](https://github.com/desalvo/store-organizer/tree/main). La build **2026122904** prepara i sorgenti di 0.1.0 per l’inserimento assistito. La precedente [RC1](https://github.com/desalvo/store-organizer/commit/6c1cee9f8bc72ea2b5da200bbecade61f715c124) ha superato [5 job su 5](https://github.com/desalvo/store-organizer/actions/runs/52604984717). Per verificare questa build controllare il commit effettivo in [GitHub Actions](https://github.com/desalvo/store-organizer/actions/workflows/ci.yml?query=branch%3Amain). Il workflow esegue sette job. Questo ciclo esclude tag, pubblicazione e deploy.

- Il lettore recupera EAN-13 sfocati, verifica le riletture UPC-E e riprova sui testi poco nitidi. Le alternative restano visibili. Se due proposte hanno pari priorità, occorre scegliere il codice.
- Qwen3-VL è stato provato su CPU con llama.cpp e un endpoint HTTP temporaneo. Le proposte visive possono contenere dati errati anche quando il codice è leggibile. Il servizio è facoltativo e richiede il consenso dell’operatore. Nessun caricamento di dati reali del magazzino durante i test.
- I [risultati e i comandi di prova](docs/RC.md) distinguono letture corrette, errate e assenti. Il campione comprende foto usate nello sviluppo. La precisione nel magazzino di destinazione rimane da misurare.
- La procedura per importare le parti InvenTree inizia a pagina 2 del [manuale utente](docs/user_guide.pdf) e a pagina 3 del [manuale amministratore](docs/admin_guide.pdf). L’importazione riguarda le schede. Le giacenze locali si conservano.

## Prossimi controlli

1. Verificare che SQLite, PostgreSQL, labels, autofocus, vision, container e InvenTree siano verdi sul commit esaminato. La suite locale SQLite ha superato 113 test inclusa la migrazione da giugno.
2. Per l’adozione sul sito, provare gli smartphone effettivi e una copia del proprio inventario con ripristino in una destinazione isolata. Verificare l’eventuale servizio visivo scelto dal gestore prima di inviare targhette e seriali.
3. Per una futura pubblicazione usare il commit verificato ed esplicita autorizzazione. Non installare il vecchio archivio preRC1 sopra il ramo corrente.

Vedi [protocollo](.handoff/PROTOCOL.md), [stato](.handoff/state.json), [attività](.handoff/tasks.json) e [cronologia](.handoff/history.jsonl).
