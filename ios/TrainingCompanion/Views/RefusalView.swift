import SwiftUI

/// Why a program was not built, one row a reason: the server's sentence and,
/// where it offers one, its fix as a button (design-system §6.64). Used
/// wherever a generate is refused — the preview, the builder's last step, the
/// regenerate offer and the settings sheet — so a refusal reads the same
/// everywhere and none of them words one.
///
/// Rows, not a container: place it in a `Section` or a `VStack`.
struct RefusalRows: View {
    let reasons: [Refusal]
    var isWorking = false
    /// Applies a reason's fix. Nil shows the fix as words only (a place that
    /// cannot preview again, like the offer card).
    var onFix: ((Refusal, RefusalPatch) -> Void)? = nil

    var body: some View {
        ForEach(reasons) { reason in
            VStack(alignment: .leading, spacing: AppMetrics.gapSmall) {
                Text(RefusalWords.causeLabel(reason.cause).uppercased())
                    .font(.caption2.weight(.semibold))
                    .foregroundStyle(.secondary)
                Text(reason.message)
                    .font(.subheadline)
                    .fixedSize(horizontal: false, vertical: true)
                if let patch = reason.patch, let text = reason.fixText, let onFix {
                    // A sentence as a label: without its full stop.
                    Button(text.hasSuffix(".") ? String(text.dropLast()) : text) { onFix(reason, patch) }
                        .appButton(.secondary)
                        .disabled(isWorking)
                } else if let text = reason.fixText, reason.isTheAthletes {
                    Text(text).font(.caption).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                }
                // The other ways out, each as its own choice.
                ForEach(reason.alternatives) { other in
                    if let onFix {
                        Button(other.text.hasSuffix(".") ? String(other.text.dropLast()) : other.text) {
                            onFix(reason, other.patch)
                        }
                        .appButton(.secondary)
                        .disabled(isWorking)
                    } else {
                        Text("Or: \(other.text)").font(.caption).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    if let note = other.note {
                        Text(note).font(.caption).foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            .padding(.vertical, 2)
            .accessibilityElement(children: .contain)
        }
    }
}
