import SwiftUI

/// How a method runs on fewer days than it is written for: one row a way
/// (as written, compressed, stretched), each the server's sentence with its
/// note under it, the chosen one ticked (design-system §6.66). A way these
/// days refuse is a notice, not a row to pick. Shown only when there is a choice.
struct FitChoiceSection: View {
    let options: [ProfileEffects.FitOption]
    @Binding var selection: String
    /// Stretch exists for these days but an event date rules it out: said.
    var stretchHidden = false

    /// One of the ways that can be built is chosen: the others step back.
    private var hasChoice: Bool { options.contains { $0.mode == selection && $0.refused != true } }

    var body: some View {
        Section {
            ForEach(options) { option in
                if option.refused == true {
                    // A way that cannot be built is said, never offered.
                    HStack(alignment: .firstTextBaseline, spacing: AppMetrics.gapMedium) {
                        Image(systemName: "exclamationmark.triangle.fill")
                            .foregroundStyle(AppColor.warning)
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(option.text)
                                .fixedSize(horizontal: false, vertical: true)
                            Text(options.count > 1 ? "Choose one of the ways below." : "Add training days to build it.")
                                .font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    .accessibilityElement(children: .combine)
                } else {
                    Button {
                        selection = option.mode
                    } label: {
                        HStack(alignment: .firstTextBaseline, spacing: AppMetrics.gapMedium) {
                            Image(systemName: selection == option.mode ? "checkmark.circle.fill" : "circle")
                                .foregroundStyle(selection == option.mode ? AnyShapeStyle(.tint) : AnyShapeStyle(.secondary))
                            VStack(alignment: .leading, spacing: 2) {
                                Text(option.text)
                                    .foregroundStyle(.primary)
                                    .fixedSize(horizontal: false, vertical: true)
                                if let note = option.note {
                                    Text(note).font(.caption).foregroundStyle(.secondary)
                                        .fixedSize(horizontal: false, vertical: true)
                                }
                            }
                        }
                    }
                    .accessibilityAddTraits(selection == option.mode ? .isSelected : [])
                    .choiceDimmed(hasChoice && selection != option.mode)
                }
            }
        } header: {
            Text("Fitting Your Days")
        } footer: {
            if stretchHidden {
                Text("Stretching it over more weeks is not offered with an event date: the program would end after it.")
            }
        }
    }
}
