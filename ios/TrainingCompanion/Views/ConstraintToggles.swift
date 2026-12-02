import SwiftUI

// The equipment and injury toggles the program builder and the settings sheet
// share. One copy, so a served package's equipment (`ServedVocabulary`) shows in
// every place a program's equipment is chosen.
//
// With `effects` (the selected track's `ProfileEffects`, design-system §6.65)
// each toggle carries the server's sentence for what the choice does to that
// track, and a choice that stops it as it stands — an implement it cannot run
// without that is off, a flag that blocks it that is on — is marked.

/// A toggle's label with the server's sentence under it.
struct ChoiceEffectRow: View {
    let label: String
    let effect: ProfileEffects.Choice?
    /// The choice, as it stands, keeps the track from running.
    let stops: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(label)
            if let effect {
                // The mark is a symbol as well as a colour (§6.57), in the
                // sentence's own first line.
                (stops ? Text("\(Image(systemName: "exclamationmark.triangle.fill")) \(effect.text)")
                       : Text(effect.text))
                    .font(.caption)
                    .foregroundStyle(stops ? AnyShapeStyle(AppColor.warning) : AnyShapeStyle(.secondary))
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .combine)
    }
}

struct EquipmentToggleSection: View {
    @Binding var selection: [String]
    @EnvironmentObject var appState: AppState
    var title = "Equipment"
    var effects: ProfileEffects? = nil

    var body: some View {
        Section(title) { toggles(EquipmentItem.all) }
        // What the athlete's own methods bring (their vocabulary.yaml): served,
        // in no build's list, so it has its own heading after the shared one.
        if !appState.servedEquipment.isEmpty {
            Section(ServedVocabulary.equipmentGroup) { toggles(appState.servedEquipment) }
        }
    }

    private func toggles(_ items: [EquipmentItem]) -> some View {
        ForEach(items) { item in
            let on = selection.contains(item.id)
            Toggle(isOn: Binding(
                get: { selection.contains(item.id) },
                set: { on in
                    if on { if !selection.contains(item.id) { selection.append(item.id) } }
                    else { selection.removeAll { $0 == item.id } }
                }
            )) {
                ChoiceEffectRow(label: item.label, effect: effects?.equipment(item.id),
                                stops: effects?.stops(equipment: item.id, selected: on) ?? false)
            }
        }
    }
}

struct InjuryToggleSection: View {
    @Binding var selection: [String]
    @EnvironmentObject var appState: AppState
    var title = "Active Injuries"
    var effects: ProfileEffects? = nil

    var body: some View {
        Section(title) {
            ForEach(appState.injuryFlagDefs) { flag in
                let on = selection.contains(flag.id)
                Toggle(isOn: Binding(
                    get: { selection.contains(flag.id) },
                    set: { on in
                        if on { if !selection.contains(flag.id) { selection.append(flag.id) } }
                        else { selection.removeAll { $0 == flag.id } }
                    }
                )) {
                    ChoiceEffectRow(label: flag.name, effect: effects?.injury(flag.id),
                                    stops: effects?.stops(injury: flag.id, selected: on) ?? false)
                }
            }
        }
    }
}
