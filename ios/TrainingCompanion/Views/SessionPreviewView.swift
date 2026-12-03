import SwiftUI

/// A session found, picked or written, in full, before anything is saved
/// (design-system §6.43, §6.69): its kind, name, minutes and where it comes
/// from, every exercise in its blocks with its prescription, then Add /
/// Replace — and another of the kind. Pushed inside `AddSessionSheet` and
/// `ReplaceWorkoutSheet`.
struct SessionPreviewView: View {
    let session: ProgramSession
    /// "Add Session" or "Replace Workout".
    let confirmTitle: String
    /// What it is when added ("An extra: it counts once you do it…"); nil when replacing.
    var note: String? = nil
    /// Another session of the kind; nil when the session was picked by hand.
    var onSearchAgain: (() -> Void)? = nil
    var searchAgainTitle = "Search Again"
    var isSearching: Bool = false
    /// Search Again's refusal, shown here rather than behind this screen.
    var error: String? = nil
    /// A written session only: say what to change, and keep it in My sessions.
    var onChange: (() -> Void)? = nil
    var onKeep: (() -> Void)? = nil
    var isKeeping = false
    var kept = false
    let onConfirm: () -> Void

    private var exercises: [ProgramExerciseAssignment] {
        session.exercises.filter { !$0.meta && !$0.injurySkip }
    }

    var body: some View {
        List {
            Section {
                VStack(alignment: .leading, spacing: 8) {
                    Label(ModalityStyle.label(for: session.modality),
                          systemImage: ModalityStyle.icon(for: session.modality))
                        .font(.caption)
                        .foregroundStyle(ModalityStyle.color(for: session.modality))
                    Text(session.archetype?.name ?? ModalityStyle.label(for: session.modality))
                        .font(.title3.weight(.semibold))
                    HStack(spacing: 12) {
                        if let mins = session.archetype?.durationEstimateMinutes {
                            Label("\(mins) min", systemImage: "clock")
                        }
                        if !exercises.isEmpty {
                            Label("\(exercises.count) exercises", systemImage: "list.bullet")
                        }
                    }
                    .font(.subheadline)
                    .foregroundStyle(.secondary)
                    if let via = ReplaceWorkoutSheet.borrowedLabel(session) {
                        Text("via \(via)").font(.caption).foregroundStyle(.secondary)
                    }
                    if session.isGenerated {
                        Text("Written from your words").font(.caption).foregroundStyle(.secondary)
                    }
                    if let why = session.generatedWhy, !why.isEmpty {
                        Text(why).font(.subheadline).foregroundStyle(.secondary)
                    }
                }
                .padding(.vertical, 4)
            } footer: {
                if let note { Text(note) }
            }

            if !session.blocks.isEmpty && !exercises.isEmpty {
                // The session in its blocks (§6.62): a round's movements inside their round.
                Section {
                    let byRole = Dictionary(session.exercises.compactMap { ea in ea.slotRole.map { ($0, ea) } },
                                            uniquingKeysWith: { first, _ in first })
                    SessionBlocksView(blocks: session.blocks, accent: ModalityStyle.color(for: session.modality),
                                      showsLoad: false) { movement, _ in
                        if let ea = byRole[movement.role] { exerciseRow(ea) } else { BlockMovementRow(movement: movement) }
                    }
                    .listRowBackground(Color.clear)
                    .listRowInsets(EdgeInsets())
                }
            } else {
                Section("Exercises") {
                    if exercises.isEmpty {
                        Text("Coach-led — no exercises listed").foregroundStyle(.secondary)
                    }
                    ForEach(Array(exercises.enumerated()), id: \.offset) { _, ea in exerciseRow(ea) }
                }
            }
        }
        .navigationTitle("Preview")
        .navigationBarTitleDisplayMode(.inline)
        .appActionBar {
            if let error {
                Label(error, systemImage: "exclamationmark.triangle")
                    .font(.footnote).foregroundStyle(AppColor.warning)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            Button(action: onConfirm) {
                Text(confirmTitle).fontWeight(.semibold).frame(maxWidth: .infinity)
            }
            .appButton(.primary)
            .disabled(isSearching)
            if let onSearchAgain {
                Button(action: onSearchAgain) {
                    HStack(spacing: 6) {
                        if isSearching { ProgressView().controlSize(.small) }
                        Text(searchAgainTitle)
                    }
                    .frame(maxWidth: .infinity)
                }
                .appButton(.secondary)
                .disabled(isSearching)
            }
            if onChange != nil || onKeep != nil {
                HStack(spacing: AppMetrics.gapSmall) {
                    if let onChange {
                        Button(action: onChange) { Text("Change It").frame(maxWidth: .infinity) }
                            .appButton(.secondary)
                            .disabled(isSearching)
                    }
                    if let onKeep {
                        Button(action: onKeep) {
                            HStack(spacing: 6) {
                                if isKeeping { ProgressView().controlSize(.small) }
                                else if kept { Image(systemName: "checkmark") }
                                Text(kept ? "Kept" : "Keep in My Sessions")
                            }
                            .frame(maxWidth: .infinity)
                        }
                        .appButton(.secondary)
                        .disabled(isKeeping || kept || isSearching)
                    }
                }
            }
        }
    }

    private func exerciseRow(_ ea: ProgramExerciseAssignment) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(ea.exercise?.name ?? (ea.slotRole ?? "").replacingOccurrences(of: "_", with: " ").capitalized)
                .font(.body.weight(.medium))
            Text(LoadFormat.describe(ea))
                .font(.subheadline).monospacedDigit()
                .foregroundStyle(.secondary)
            if let note = ea.loadNote, !note.isEmpty {
                Text(note).font(.caption).foregroundStyle(.secondary).italic()
            }
        }
        .padding(.vertical, 2)
        .accessibilityElement(children: .combine)
    }
}
