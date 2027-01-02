"""Generate native chrome resources for both builds from the same translations."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

COPY = {
    'surface_title': ['Acquisisci con foto', 'Scan with photos', 'Relever avec photos', 'Mit Fotos scannen'],
    'surface_notice': ['I ritagli delle superfici saranno salvati sul server e nei backup. Evita persone, documenti e dati personali.', 'Surface crops will be saved on the server and in backups. Avoid people, documents and personal data.', 'Les extraits de surfaces seront enregistrés sur le serveur et dans les sauvegardes. Évitez les personnes, documents et données personnelles.', 'Bildausschnitte werden auf dem Server und in Sicherungen gespeichert. Personen, Dokumente und persönliche Daten vermeiden.'],
    'address': ['Server Setup'] * 4,
    'connect': ['Connetti', 'Connect', 'Connexion', 'Verbinden'],
    'invalid': ['Indica solo https://host o https://host:porta.', 'Enter only https://host or https://host:port.', 'Indiquez uniquement https://hôte ou https://hôte:port.', 'Nur https://host oder https://host:port eingeben.'],
    'switch_server': ['Cambiando server perderai sessione e bozze locali. Continuare?', 'Switching servers clears the session and local drafts. Continue?', 'Changer de serveur efface la session et les brouillons locaux. Continuer ?', 'Serverwechsel löscht Sitzung und lokale Entwürfe. Fortfahren?'],
    'cancel': ['Annulla', 'Cancel', 'Annuler', 'Abbrechen'],
    'done_button': ['Fine', 'Done', 'Terminer', 'Fertig'],
    'camera_error': ['Fotocamera o sensore non disponibile. Controlla i permessi o usa il modulo manuale.', 'Camera or sensor unavailable. Check permissions or use manual entry.', 'Caméra ou capteur indisponible. Vérifiez les autorisations ou utilisez la saisie manuelle.', 'Kamera oder Sensor nicht verfügbar. Berechtigungen prüfen oder manuell eingeben.'],
    'offline': ['Connessione non riuscita. Controlla server, rete e certificato.', 'Connection failed. Check the server, network and certificate.', 'Échec de connexion. Vérifiez le serveur, le réseau et le certificat.', 'Verbindung fehlgeschlagen. Server, Netzwerk und Zertifikat prüfen.'],
    'prompt_scan': ['Inquadra un codice', 'Aim at a code', 'Visez un code', 'Code erfassen'],
    'first': ['Pavimento · angolo sinistro', 'Floor · left corner', 'Sol · coin gauche', 'Boden · linke Ecke'],
    'second': ['Pavimento · angolo destro', 'Floor · right corner', 'Sol · coin droit', 'Boden · rechte Ecke'],
    'third': ['Pavimento · angolo adiacente al destro', 'Floor · corner next to right corner', 'Sol · coin adjacent au coin droit', 'Boden · nächste Ecke rechts'],
    'top': ['Soffitto · punto sulla parete', 'Ceiling · point on wall', 'Plafond · point sur le mur', 'Decke · Punkt an der Wand'],
    'hold': ['Resta fermo…','Hold still…','Ne bougez plus…','Still halten…'],
    'aim': ['Mira con il mirino e tocca qui', 'Aim the crosshair and tap here', 'Visez et appuyez ici', 'Zielen und hier tippen'],
    'retry': ['Misura non valida. Riprova.', 'Invalid measurement. Try again.', 'Mesure incorrecte. Réessayez.', 'Ungültige Messung. Erneut versuchen.'],
    'undo_button': ['Indietro','Back','Retour','Zurück'],
    'home_button': ['Panoramica','Overview','Aperçu','Übersicht'],
    'save_error': ['Impossibile salvare il file.', 'Cannot save file.', 'Enregistrement impossible.', 'Speichern fehlgeschlagen.'],
    'camera_notice': ['Per leggere codici, fotografare articoli e misurare stanze.', 'Read codes, photograph items and measure rooms.', 'Lire les codes, photographier les articles et mesurer les pièces.', 'Codes lesen, Artikel fotografieren und Räume vermessen.'],
    'mic_notice': ['Per la ricerca vocale.', 'For voice search.', 'Pour la recherche vocale.', 'Für die Sprachsuche.'],
}
MOBILE_EXTRAS = {
    'about_title': ['Manuali e informazioni','Manuals and info','Manuels et informations','Handbücher und Infos'],
    'about_version': ['Versione','Version','Version','Version'],
    'about_creator': ['Creatore','Creator','Créateur','Entwickler'],
    'about_manuals': ['Manuali online in italiano','Online manuals in Italian','Manuels en ligne en italien','Online-Handbücher auf Italienisch'],
    'about_mobile': ['App Android, iPhone e iPad','Android, iPhone and iPad','Android, iPhone et iPad','Android, iPhone und iPad'],
    'about_user': ['Manuale utente','User guide','Manuel utilisateur','Benutzerhandbuch'],
    'about_admin': ['Manuale amministratore','Administrator guide','Manuel administrateur','Administratorhandbuch'],
    'about_agid': ['Guida alla produzione AgID','AgID deployment guide','Guide de déploiement AgID','AgID-Betriebshandbuch'],
    'about_project': ['Progetto su GitHub','Project on GitHub','Projet sur GitHub','Projekt auf GitHub'],
    'about_mirror': ['Leggi i manuali su GitHub','Read the manuals on GitHub','Lire les manuels sur GitHub','Handbücher auf GitHub lesen'],
    'demo_add': ['Aumenta','Increase','Augmenter','Erhöhen'],
    'demo_remove': ['Diminuisci','Decrease','Réduire','Verringern'],
    'demo': ['Prova la demo', 'Try demo', 'Essayer la démo', 'Demo testen'],
    'demo_site': ['Magazzino', 'Warehouse', 'Entrepôt', 'Lager'],
    'demo_lab': ['Laboratorio', 'Workshop', 'Atelier', 'Werkstatt'],
    'demo_note': ['Dati di esempio. Le modifiche si perdono alla chiusura.', 'Sample data. Changes disappear when you close the demo.', 'Données fictives. Les modifications sont perdues à la fermeture.', 'Beispieldaten. Änderungen gehen beim Schließen verloren.'],
    'demo_stock': ['Unità visibili', 'Visible units', 'Unités visibles', 'Sichtbare Einheiten'],
    'demo_qty': ['Quantità', 'Quantity', 'Quantité', 'Menge'],
    'demo_find': ['Articolo, lotto o ubicazione', 'Item, lot or location', 'Article, lot ou emplacement', 'Artikel, Los oder Lagerort'],
    'demo_empty': ['Nessun risultato', 'No results', 'Aucun résultat', 'Keine Treffer'],
    'demo_cable': ['Cavo USB-C', 'USB-C cable', 'Câble USB-C', 'USB-C-Kabel'],
    'demo_switch': ['Switch a 8 porte', '8-port switch', 'Switch 8 ports', '8-Port-Switch'],
    'demo_label': ['Etichette 50 × 30 mm', 'Labels 50 × 30 mm', 'Étiquettes 50 × 30 mm', 'Etiketten 50 × 30 mm'],
    'demo_reset': ['Ripristina esempi', 'Reset samples', 'Réinitialiser les exemples', 'Beispiele zurücksetzen'],
}

for i, lang in enumerate(['it', 'en', 'fr', 'de']):
    folder = Path(__file__).resolve().parent
    android = folder / 'android/app/src/main/res' / ('values' if lang == 'en' else 'values-'+lang)
    apple = folder / 'ios/StoreOrganizer' / (lang+'.lproj')
    for path in (android, apple):
        path.mkdir(parents=True, exist_ok=True)
    (android/'strings.xml').write_text('<resources>\n'+''.join(
        f'  <string name="{k}">{escape(v[i])}</string>\n' for k,v in {**COPY, **MOBILE_EXTRAS}.items())+'</resources>\n')
    strings = {key: json.dumps(v[i],ensure_ascii=False) for key,v in {**COPY, **MOBILE_EXTRAS}.items()}
    (apple/'Localizable.strings').write_text(''.join(f'"{k}" = {v};\n' for k,v in strings.items()))
    (apple/'InfoPlist.strings').write_text(f'"NSCameraUsageDescription" = {strings["camera_notice"]};\n'
                                           f'"NSMicrophoneUsageDescription" = {strings["mic_notice"]};\n')

from offline.build import build
build({**COPY, **MOBILE_EXTRAS})

# Same full-colour source for Android adaptive icons and the native iOS info sheet.
photo = (folder.parent/'app/static/img/store.jpg').read_bytes()
for parent in ('ios/StoreOrganizer', 'android/app/src/main/res/drawable-nodpi'):
    dest = folder / parent
    dest.mkdir(parents=True, exist_ok=True)
    (dest / ('StoreLogo.jpg' if parent.startswith('ios') else 'store_logo.jpg')).write_bytes(photo)
