# Store Organizer mobile · 0.1.25

Both apps offer **Try demo** under **Server Setup** before sign-in. Test them in airplane mode using search, stock edits and reset. Each presentation has a new sample. The demo has no network or persistent storage. **Manuals and info** shows the installed version and build, author, licence and project URL offline. The four Italian guides open in the system browser. [Mobile HTML](https://desalvo.github.io/store-organizer/manuali/app/) · [PDF](../docs/mobile_guide.pdf) · [Markdown](../docs/mobile_guide.md)

For real data both clients require a running Store Organizer site at an HTTPS origin. Sign in on the server. No independent inventory, local replica or offline editing. The same responsive application supplies permissions, forms, plugins and data. A trusted main-frame link can start a local barcode reader or room measurement. Navigation invalidates pending captures. Enter the server root including a non-default port if needed. Local and LDAP credentials are entered on the server page. For persistent login enable secure session cookies on the server, choose a period on the login form and name the device. Revoke under Profile or log out before switching servers. External identity-provider navigation may require the system browser. Web and app sessions are separate. Untrusted certificates are not accepted.

## Development builds

- In a Python 3.12 virtual environment run `python3 -m pip install -r mobile/offline/requirements.txt` and `python3 mobile/text.py` from the root before building or signing. This renders the same templates, stylesheet, type and translations used by this server revision into both clients. Choose Auto, Italiano, English, Français or Deutsch from Server Setup. Explicit changes are applied to the configured site on connection. The site can restrict its enabled languages.
- The demo includes the catalogue, overview and inventory with sample lots. It cannot change a real inventory, capture data, call plugins or query the network. The server and app must use the same revision for visual parity. Rebuild the clients after server UI changes. Run the offline regression and capture pages as described in [RC](../docs/RC.md).
- Android phones and tablets, API 26+. In `mobile/android` with JDK 17, Android SDK 35 and Gradle 8.9, run `gradle :app:testDebugUnitTest :app:assembleDebug :app:bundleRelease`. Only the debug APK is signed for testing. A new CI key may require uninstalling a previous test build. The release bundle is unsigned.
- iPhone and iPad, iOS 16+. With Xcode 27 or later, the iOS 27 SDK or later and XcodeGen, in `mobile/ios` run `swift Icon.swift` and `xcodegen generate`. Open StoreOrganizer.xcodeproj. For a physical device select your team and a unique bundle ID, then build and run. The Actions project ZIP already contains generated resources. Run the StoreOrganizer scheme’s UI tests on an iPhone simulator to verify the server prompt and HTTPS validation. The simulator product uses local ad hoc signing only. For a booted simulator unzip the simulator product and run `xcrun simctl install booted StoreOrganizer.app`.
- The [internal TestFlight workflow](ios/TESTFLIGHT.md) requires explicit owner review on protected main. No public submission. Hardware validation requires real devices. See the [CI workflow](../.github/workflows/ci.yml).

## Verifica su dispositivo

Configurare un server di prova HTTPS. Controllare login, permessi, navigazione, rotazione, selezione di file, annullamento delle conferme e logout. Nel Lettore provare un codice noto e uno sconosciuto. In 3D Mapper, da amministratore, provare una stanza rettangolare nota. Su iPhone/iPad compatibili usare RoomPlan, su Android ARCore opzionale. Confrontare le tre misure con un metro e correggerle prima di salvare. Provare anche il rifiuto della fotocamera e il modulo manuale. Un esito verde della compilazione non certifica le misure.

## Local signing and offline export

Use a trusted workstation and a fresh checkout. The default CI artifacts are the debug APK, unsigned AAB, Xcode project and simulator and unsigned device builds. The extra Android check discards its temporary key and outputs. The build and simulator jobs run without Apple credentials. The separate protected job handles cloud signing and internal upload.

### Android

Install Android Build Tools 35.0.0, JDK 17, Gradle 8.9, OpenSSL and shasum. Set ANDROID_HOME and supply SO_ANDROID_KEYSTORE (absolute path to an existing keystore), SO_ANDROID_KEY_ALIAS, SO_ANDROID_STORE_PASSWORD and SO_ANDROID_KEY_PASSWORD from a local secret manager. Keep secrets out of shell history, logs and the checkout. Use the existing upload key for updates. Check any Play App Signing requirements separately.

Run `bash mobile/android/release.sh "$HOME/store-android-24"` from the repository root. Choose a new output directory. The script aligns and signs the APK, signs the AAB and checks both signatures against the selected certificate before writing the files and SHA256SUMS. Clear the credentials from the environment afterwards.

### Apple

Install Xcode 27 or later, XcodeGen, the Apple Distribution identity and private key in the login keychain and a matching distribution profile for eu.desalvo.storeorganizer. Use the team identifier and absolute path of that same installed profile. From the repository root run `python3 mobile/ios/release.py "$PROFILE" "$TEAM" release-testing "$HOME/store-ios-24"` to export for registered devices. For an App Store Connect package use the corresponding profile and replace release-testing with app-store-connect. Both modes export locally. The script checks profile expiry, team, app, export method, the signature on the exported app and its embedded profile. It writes the IPA and SHA256SUMS to a new directory. No certificates are created.

On a test device check HTTPS login, session revocation, scanner permission, selection and cancellation. On ARCore, hold the crosshair still after each of four taps. Repeated unstable samples clear the current reading. For RoomPlan, include at least two perpendicular directions. Compare against tape measurements. Manual entry remains available.


### Rilievi e fotografie

RoomPlan salva pareti, porte, aperture, finestre e oggetti riconosciuti, con orientamento e dimensioni. In **Acquisisci con foto** su iOS e iPadOS 17 o successivi puoi autorizzare il campionamento delle superfici visibili. Evita persone, documenti e dati riservati. Inquadra frontalmente l’oggetto intero. I ritagli possono includere ostacoli. Verificali e, se necessario, sostituiscili con **Foto della superficie** o usa **Rimuovi foto**.

ARCore conserva i piani rilevati. Controlla la categoria e le misure e completa manualmente gli elementi mancanti. Con due foto il server suggerisce rettangoli e volumi sulla parete selezionata. Le ipotesi su finestre, porte e oggetti richiedono verifica. Puoi scegliere di conservare un campione a colori della parete. I sensori non garantiscono che ogni superficie o oggetto venga riconosciuto.

### Verifica gli aggiornamenti

L’avviso in alto appare agli amministratori sul server e nelle app collegate. Aprilo per confrontare versione attuale e proposta. In **Admin → Plugin → Catalogo GitHub** premi **Aggiorna catalogo** per forzare il controllo. Di norma il server riutilizza il catalogo per un’ora. In assenza di rete considera la data dell’ultima verifica.

Usa **Aggiorna alla** per un pacchetto compatibile. Il server controlla versione e integrità del pacchetto dichiarativo, conserva la versione precedente per il recupero e mantiene lo stato di attivazione. I moduli integrati e gli aggiornamenti incompatibili richiedono una versione del server adatta. Per questi segui la procedura di aggiornamento del server.
