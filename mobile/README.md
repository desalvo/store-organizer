# Store Organizer mobile · 0.1.19

These clients require a running Store Organizer site at an HTTPS origin. Sign in on the server. No independent inventory, local replica or offline editing. The same responsive application supplies permissions, forms, plugins and data. A trusted main-frame link can start a local barcode reader or room measurement. Navigation invalidates pending captures. Enter the server root including a non-default port if needed. Local and LDAP credentials are entered on the server page. For persistent login enable secure session cookies on the server, choose a period on the login form and name the device. Revoke under Profile or log out before switching servers. External identity-provider navigation may require the system browser. Web and app sessions are separate. Untrusted certificates are not accepted.

## Development builds

- Run `python3 mobile/text.py` from the repository root before building. The native controls follow the system language. The web application keeps its language settings.
- Android phones and tablets, API 26+. In `mobile/android` with JDK 17, Android SDK 35 and Gradle 8.9, run `gradle :app:testDebugUnitTest :app:assembleDebug :app:bundleRelease`. Only the debug APK is signed for testing. A new CI key may require uninstalling a previous test build. The release bundle is unsigned.
- iPhone and iPad, iOS 16+. With Xcode and XcodeGen, in `mobile/ios` run `swift Icon.swift` and `xcodegen generate`. Open StoreOrganizer.xcodeproj. For a physical device select your team and a unique bundle ID, then build and run. The Actions project ZIP already contains generated resources. Run the StoreOrganizer scheme’s UI tests on an iPhone simulator to verify the server prompt and HTTPS validation. The simulator product uses local ad hoc signing only. For a booted simulator unzip the simulator product and run `xcrun simctl install booted StoreOrganizer.app`.
- No publishing, production signing, automatic deployment or app-store submission. Hardware validation requires real devices. See the [CI workflow](../.github/workflows/ci.yml).

## Verifica su dispositivo

Configurare un server di prova HTTPS. Controllare login, permessi, navigazione, rotazione, selezione di file, annullamento delle conferme e logout. Nel Lettore provare un codice noto e uno sconosciuto. In 3D Mapper, da amministratore, provare una stanza rettangolare nota. Su iPhone/iPad compatibili usare RoomPlan, su Android ARCore opzionale. Confrontare le tre misure con un metro e correggerle prima di salvare. Provare anche il rifiuto della fotocamera e il modulo manuale. Un esito verde della compilazione non certifica le misure.
