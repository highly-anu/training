import SwiftUI

/// How a method runs on fewer days than it is written for: one row a way
/// (as written, compressed, stretched), each the server's sentence with its
/// note under it, the chosen one ticked (design-system §6.66). Shown only when
/// there is a choice.
struct FitChoiceSection: View {
    let options: [ProfileEffects.FitOption]
    @Binding var selection: String
    /// Stretch exists for these days but an event date rules it out: said.
    var stretchHidden = false

    var body: some View {
        Section {
            ForEach(options) { option in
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
                            if option.refused == true {
                                Text("\(Image(systemName: "exclamationmark.triangle.fill")) Cannot be built this way on these days.")
                                    .font(.caption).foregroundStyle(AppColor.warning)
                            }
                            if let note = option.note {
                                Text(note).font(.caption).foregroundStyle(.secondary)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                        }
                    }
                }
                .accessibilityAddTraits(selection == option.mode ? .isSelected : [])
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
