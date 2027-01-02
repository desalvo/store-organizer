import SwiftUI

/// External links use the system browser and never inherit the inventory web view session.
struct AboutStore: View {
    private let project = "https://github.com/desalvo/store-organizer"
    private let manuals = "https://desalvo.github.io/store-organizer/manuali/"
    let close: () -> Void

    private var version: String {
        let marketing = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "—"
        let build = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "—"
        return "\(tr("about_version")) \(marketing) · Build \(build)"
    }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    VStack(alignment: .leading, spacing: 8) {
                        HStack {
                            Image("StoreLogo").resizable().frame(width:48,height:48).cornerRadius(10)
                            Text("Store Organizer").font(.title2.bold())
                        }
                        Text(version).font(.subheadline.monospacedDigit()).accessibilityIdentifier("app-version")
                        Text(tr("about_creator") + " · Alessandro De Salvo").foregroundColor(.secondary)
                        Text("EUPL-1.2").font(.caption).foregroundColor(.secondary)
                    }.padding(.vertical, 8)
                }
                Section(tr("about_manuals")) {
                    Link(destination: URL(string: manuals + "app/")!) {
                        Label(tr("about_mobile"), systemImage: "iphone")
                    }.accessibilityIdentifier("manual-app")
                    Link(destination: URL(string: manuals + "utente/")!) {
                        Label(tr("about_user"), systemImage: "book")
                    }.accessibilityIdentifier("manual-user")
                    Link(destination: URL(string: manuals + "amministratore/")!) {
                        Label(tr("about_admin"), systemImage: "gearshape")
                    }.accessibilityIdentifier("manual-admin")
                    Link(destination: URL(string: manuals + "agid/")!) {
                        Label(tr("about_agid"), systemImage: "checkmark.shield")
                    }.accessibilityIdentifier("manual-agid")
                    Link(tr("about_mirror"), destination: URL(string: project + "/tree/main/docs")!)
                }
                Section(tr("about_project")) {
                    Link(project, destination: URL(string: project)!)
                        .textSelection(.enabled).font(.callout)
                }
            }
            .navigationTitle(tr("about_title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button(tr("done_button"), action: close).accessibilityIdentifier("about-close")
                }
            }
        }.tint(Color(red: 0.03, green: 0.52, blue: 0.46))
    }
}
