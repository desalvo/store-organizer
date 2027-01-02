"""Public illustrations for Pages. Only explicit assets from the guides and sample UI."""
from html import escape as esc

# The photos and desktop screenshots are also embedded in the public PDF guides.
# Mobile captures are rebuilt from both apps' offline bundle by browser_offline.py.
COVERS = {'app':'drawers.webp','utente':'archive.jpg',
          'amministratore':'infrastructure.jpg','agid':'infrastructure.jpg'}
FIGURES = ['tools.jpg','mapper.jpg','archive.jpg','infrastructure.jpg','catalog.jpg','reader.jpg','labels.jpg',
           'inventory.jpg','backup.jpg','sample1.png','sample2.png','sample3.png']
SCREENS = ['start.jpg','list.jpg','lot.jpg','overview.jpg','report.jpg']
PUBLIC = FIGURES + SCREENS + ['drawers.webp','store.webp']


def gallery(*photos):
    cards = []
    for name,caption in photos:
        assert name in PUBLIC
        kind = 'phone' if name in SCREENS else 'photo' if name in COVERS.values() else 'screen'
        cards.append(f'<figure class="{kind}"><a href="../figures/{name}">'
                     f'<img src="../figures/{name}" alt="{esc(caption)}" loading="lazy" decoding="async"></a>'
                     f'<figcaption>{esc(caption)}</figcaption></figure>')
    return f'<div class="gallery cols-{len(cards)}">{"".join(cards)}</div>'


def table(title, header, *rows):
    cells = ''.join(f'<th scope="col">{esc(v)}</th>' for v in header)
    body = ''
    for key,*values in rows:
        assert len(values)+1 == len(header)
        body += f'<tr><th scope="row">{esc(key)}</th>' + ''.join(f'<td>{esc(v)}</td>' for v in values) + '</tr>'
    return (f'<div class="matrix" role="region" aria-label="{esc(title)}" tabindex="0">'
            f'<table><caption>{esc(title)}</caption><thead><tr>{cells}</tr></thead><tbody>{body}</tbody></table></div>')


def flow(*steps):
    return '<ol class="flow">' + ''.join(f'<li><strong>{esc(a)}</strong>{esc(b)}</li>' for a,b in steps) + '</ol>'


def stock():
    return (table('Un prelievo nella demo', ['Magazzino','Lotto','Prima','Dopo'],
                  ['Default · A12','L-101','12','12'],['Laboratorio · C07','L-201','3','2'],
                  ['Laboratorio · C08','L-202','20','20']) +
            '<figure class="bars"><figcaption>Unità in Laboratorio</figcaption>'
            '<label>Prima <meter min="0" max="23" value="23">23</meter><b>23</b></label>'
            '<label>Dopo <meter min="0" max="23" value="22">22</meter><b>22</b></label></figure>')


def illustration(slug, chapter):
    codes = gallery(('sample1.png','QR per uno scanner 2D.'),('sample2.png','Data Matrix per uno scanner 2D.'),
                    ('sample3.png','Code 128 per un lettore lineare.'))
    labels = gallery(('labels.jpg','Nello Studio etichette verifica formato del rotolo, simbolo e anteprima prima di esportare il PNG.'))
    backup = gallery(('backup.jpg','Se la pianificazione è disattivata, il pulsante Scarica ZIP adesso avvia una copia manuale.'))
    inventory = gallery(('inventory.jpg','Le barre a sinistra contano gli articoli per stato. A destra trovi le unità in ogni ubicazione.'))
    setup = ('start.jpg','Apri il selettore della lingua in alto a destra. Per provare la demo lascia vuoto il campo del server.')
    drawer = ('list.jpg','Articoli mostra le 16 unità di Default. Tocca una riga per aprire i lotti.')
    edit = ('lot.jpg','Nel lotto L-201 il meno porta i cavi a 2. Conferma con Salva giacenza.')
    overview = ('overview.jpg','Dopo il prelievo, Panoramica mostra 22 unità e un articolo sotto soglia.')
    report = ('report.jpg','Inventario riassume gli articoli e le quantità del magazzino attivo.')
    importer = flow(('Origine','Scegli dati e ubicazioni in InvenTree.'),('Anteprima','Confronta codici, quantità e duplicati.'),
                    ('Verifica','Dopo la conferma controlla un lotto per sede.'))
    mapping = flow(('Stanza','Avvia il rilievo su un telefono compatibile.'),('Dimensioni','Controlla larghezza, profondità e altezza.'),
                   ('Mappa','Aggiungi gli elementi e verifica le posizioni.'))
    mapping += gallery(('mapper.jpg','Vista a raggi di una stanza di esempio. Usa Schermo intero e trascina per guardarti intorno.'))
    mapping += table('Mappa e rilievi', ['Azione','Effetto'],['Unisci','Aggiorna la bozza.'],
                     ['Ripristina','Crea una nuova revisione.'],['Azzera cronologia','Conserva mappa e rilievi.'])
    printer = table('Prima di stampare', ['Controllo','Azione'],
                    ['Rotolo','Misura larghezza e altezza. Usa 50 × 30 mm solo sul supporto corrispondente.'],
                    ['NIIMBOT B3S','Esporta il PNG, importalo nell’app della stampante e conserva il bordo bianco.'],
                    ['Lettura','Scansiona il primo esemplare e confronta articolo, lotto o ubicazione.'])
    tools = gallery(('tools.jpg','Strumenti di magazzino. Trascina la maniglia a destra per cambiare l’ordine.'))
    sections = {
        'app': {
            1: gallery(setup,drawer),
            2: flow(('Cerca','Digita USB-C-2M.'),('Cambia sede','Scegli Laboratorio.'),('Preleva','Apri il lotto e salva 2 unità.')) +
               gallery(edit,overview) + stock(),
            3: gallery(report,('drawers.webp','Confronta il nome del magazzino con quello riportato sui cassetti prima di movimentare le scorte.')),
            4: tools + mapping + gallery(('reader.jpg','Il Lettore del server accetta anche il codice inserito a mano.')),
            5: table('Dove trovare assistenza', ['Serve','Apri'],['Build installata','Server Setup → Manuali e informazioni'],
                     ['Dispositivo smarrito','Profilo sul server → Revoca accesso'])},
        'utente': {
            1: gallery(('catalog.jpg','Magazzino sul desktop. Scegli un articolo per vedere la scheda a destra.')),
            2: gallery(('reader.jpg','Nel Lettore puoi digitare il codice o usare uno scanner esterno.')),
            3: gallery(('archive.jpg','Quando fotografi un componente, separalo dai pezzi vicini e inquadra la sigla.')),
            4: flow(('Origine','Controlla il lotto.'),('Quantità','Indica i pezzi da spostare.'),('Destinazione','Verifica le due giacenze.')),
            5: labels + printer, 6: inventory, 7: importer, 9: codes, 11: gallery(overview,report), 14: tools, 16: mapping,
            17: gallery(setup,drawer), 21: gallery(edit,overview) + stock()},
        'amministratore': {
            1: gallery(('infrastructure.jpg','Prepara un ambiente di prova separato per verificare accessi e ripristino.')),
            2: flow(('Backup','Copia dati e configurazione.'),('Aggiornamento','Verifica la versione dell’immagine.'),('Collaudo','Apri il catalogo e controlla i lotti.')),
            4: inventory, 5: labels + printer, 6: importer, 10: backup, 11: codes, 16: tools, 18: mapping, 19: gallery(setup,drawer),
            22: table('La beta non compare sul telefono', ['Stato','Verifica successiva'],
                      ['Conformità mancante','Completa la dichiarazione della build in App Store Connect.'],
                      ['Build elaborata','Controlla che il gruppo interno abbia accesso alla build.'],
                      ['Invito in sospeso','Controlla l’account del tester e reinvia l’invito dal gruppo se necessario.']),
            23: gallery(edit,overview)},
        'agid': {
            1: gallery(('infrastructure.jpg','Descrivi nella scheda dell’ambiente i sistemi che gestiscono traffico, dati e copie.')) +
               flow(('Ingresso','Annota dominio e terminazione TLS.'),('Applicazione','Verifica sessioni e ruoli.'),('Archiviazione','Censisci database, file e backup.')),
            2: table('Esempi di prove per ruolo', ['Profilo','Verifica','Evidenza'],
                     ['Lettura','Tentativo di modifica negato','Esito senza dati personali'],
                     ['Operatore','Movimento autorizzato su un lotto di test','Quantità prima e dopo'],
                     ['Amministratore','Controllo delle autorizzazioni','Ruoli e data della verifica']),
            3: backup + flow(('Copia','Registra ora e versione.'),('Ripristino','Usa un ambiente isolato.'),('Confronto','Verifica lotti, foto e documenti.')),
            4: table('Traccia di un verbale', ['Elemento','Dati da riportare'],
                     ['Identificazione','Ambiente, versione, data e responsabile'],
                     ['Esito','Risultato atteso, osservato ed evidenza'],
                     ['Anomalia','Intervento, scadenza e nuova verifica'])}
    }
    return sections[slug].get(chapter, '')
