import SwiftUI

/// A self-contained sample. It has no reference to the browser, credentials or configured server.
struct InventoryDemo: View {
    private struct Lot: Identifiable {
        let id: String
        let warehouse: Int
        let name: String
        let code: String
        let shelf: String
        let symbol: String
        var quantity: Int
    }

    private static let sample = [
        Lot(id:"L-101", warehouse:0, name:"demo_cable", code:"USB-C-2M", shelf:"A · 01 · A12", symbol:"cable.connector", quantity:12),
        Lot(id:"L-102", warehouse:0, name:"demo_switch", code:"SW-8", shelf:"A · 02 · B03", symbol:"network", quantity:4),
        Lot(id:"L-201", warehouse:1, name:"demo_cable", code:"USB-C-2M", shelf:"B · 01 · C07", symbol:"cable.connector", quantity:3),
        Lot(id:"L-202", warehouse:1, name:"demo_label", code:"LBL-50-30", shelf:"B · 01 · C08", symbol:"tag", quantity:20)
    ]
    @State private var lots = InventoryDemo.sample
    @State private var warehouse = 0
    @State private var query = ""
    let close: () -> Void

    private var visible: [Int] {
        lots.indices.filter { index in
            let lot = lots[index]
            return lot.warehouse == warehouse && (query.isEmpty ||
                [lot.id, lot.code, lot.shelf, tr(lot.name)].contains { $0.localizedCaseInsensitiveContains(query) })
        }
    }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Picker(tr("demo_site"), selection: $warehouse) {
                        Text("Default").tag(0)
                        Text(tr("demo_lab")).tag(1)
                    }
                    .pickerStyle(.segmented)
                    .accessibilityIdentifier("demo-warehouse")
                    HStack {
                        Label(tr("demo_stock"), systemImage: "shippingbox")
                        Spacer()
                        Text(String(visible.reduce(0) { $0 + lots[$1].quantity }))
                            .monospacedDigit().bold().accessibilityIdentifier("demo-total")
                    }
                } footer: {
                    Text(tr("demo_note"))
                }
                Section {
                    ForEach(visible, id: \.self) { i in
                        VStack(alignment: .leading, spacing: 8) {
                            Label(tr(lots[i].name), systemImage: lots[i].symbol).font(.headline)
                            Text(lots[i].code + "  ·  " + lots[i].id).font(.subheadline.monospaced())
                            Label(lots[i].shelf, systemImage: "mappin.and.ellipse")
                                .font(.subheadline).foregroundColor(.secondary)
                            Stepper(value: $lots[i].quantity, in: 0...999) {
                                Text(tr("demo_qty") + "  " + String(lots[i].quantity)).monospacedDigit()
                            }
                            .accessibilityIdentifier("demo-stepper-" + lots[i].id)
                        }.padding(.vertical, 5)
                    }
                    if visible.isEmpty { Text(tr("demo_empty")).foregroundColor(.secondary) }
                }
                Button(tr("demo_reset")) { lots = Self.sample; query = ""; warehouse = 0 }
            }
            .navigationTitle(tr("demo"))
            .navigationBarTitleDisplayMode(.inline)
            .searchable(text: $query, prompt: tr("demo_find"))
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button(tr("done_button"), action: close).accessibilityIdentifier("demo-close")
                }
            }
        }.tint(.teal)
    }
}
