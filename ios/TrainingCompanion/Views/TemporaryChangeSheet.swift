import SwiftUI

// MARK: - Temporary change (design-system §6.67)
//
// A constraint that holds for a period inside the program the athlete is on:
// travelling with one kettlebell, resting a wrist. Pushed from the Program
// settings sheet: the form (how long, what differs), then the server's
// preview — each session the period changes, and each the method cannot run
// in it, for which the athlete picks a stand-in or a rest day — and Apply.
// The program's own settings are not changed and the block carries on.

/// How long, and what differs from the program's own settings.
struct TemporaryChangeForm: View {
    @EnvironmentObject var appState: AppState
    /// Called once a change was applied, so the sheet can close.
    let onApplied: () -> Void

    private enum Length: Hashable { case oneWeek, twoWeeks, fourWeeks, date, open }

    @State private var length: Length = .twoWeeks
    @State private var untilDate = Date().addingTimeInterval(60 * 60 * 24 * 13)
    @State private var equipment: [String] = []
    @State private var injuries: [String] = []
    @State private var days = 4
    @State private var minutes = 60
    @State private var seeded = false

    @State private var isLoading = false
    @State private var error: String? = nil
    @State private var result: Previewed? = nil

    struct Previewed: Identifiable, Hashable {
        let id = UUID()
        let request: TemporaryChangeRequest
        let preview: TemporaryChangePreview
    }

    private var period: TemporaryPeriod {
        switch length {
        case .oneWeek: return .weeks(1)
        case .twoWeeks: return .weeks(2)
        case .fourWeeks: return .weeks(4)
        case .date: return .until(untilDate)
        case .open: return .open
        }
    }

    private var request: TemporaryChangeRequest {
        var out = TemporaryChangeRequest.differing(equipment: equipment, injuries: injuries, days: days,
                                                   minutes: minutes, from: appState.programConstraints)
        out.period = period
        return out
    }

    var body: some View {
        Form {
            Section {
                Picker("For", selection: $length) {
                    Text("1 week").tag(Length.oneWeek)
                    Text("2 weeks").tag(Length.twoWeeks)
                    Text("4 weeks").tag(Length.fourWeeks)
                    Text("Until a date").tag(Length.date)
                    Text("Until I end it").tag(Length.open)
                }
                if length == .date {
                    DatePicker("Until", selection: $untilDate, in: Date()..., displayedComponents: .date)
                }
            } header: {
                Text("How long")
            } footer: {
                Text("Starts today. Your program and your profile keep their own settings; only the days of this period are written again.")
            }
            Section("Schedule in this period") {
                Stepper("Training days: \(days) a week", value: $days, in: 1...7)
                Stepper("Session length: \(minutes) min", value: $minutes, in: 10...180, step: 10)
            }
            EquipmentToggleSection(selection: $equipment, title: "Equipment in this period")
            InjuryToggleSection(selection: $injuries, title: "Injuries in this period")
            if let error {
                Section {
                    Label(error, systemImage: "exclamationmark.triangle")
                        .foregroundStyle(AppColor.warning).font(.footnote)
                }
            }
        }
        .navigationTitle("Temporary Change")
        .navigationBarTitleDisplayMode(.inline)
        .appActionBar {
            Button {
                Task { await preview() }
            } label: {
                HStack {
                    Spacer()
                    if isLoading { ProgressView() } else { Text("Preview the period").fontWeight(.semibold) }
                    Spacer()
                }
            }
            .appButton(.primary)
            .disabled(isLoading || !request.changesAnything)
        }
        .navigationDestination(item: $result) { r in
            TemporaryChangePreviewView(request: r.request, preview: r.preview, onApplied: onApplied)
        }
        .task {
            guard !seeded else { return }
            seeded = true
            let base = appState.programConstraints
            equipment = ProgramConstraintsDiff.strings(base["equipment"])
            injuries = ProgramConstraintsDiff.strings(base["injury_flags"])
            days = ProgramConstraintsDiff.int(base["days_per_week"]) ?? 4
            minutes = ProgramConstraintsDiff.int(base["session_time_minutes"]) ?? 60
            await appState.loadInjuryFlagsIfNeeded()
            #if DEBUG
            // `SIMCTL_CHILD_TC_TEMPORARY_PREVIEW=<equipment ids, comma-separated>`
            // previews a week with only that equipment (empty: none), so the
            // preview screen is reachable without a tap.
            if let only = ProcessInfo.processInfo.environment["TC_TEMPORARY_PREVIEW"] {
                equipment = only.split(separator: ",").map(String.init)
                length = .oneWeek
                await preview()
            }
            #endif
        }
    }

    private func preview() async {
        isLoading = true
        error = nil
        let asked = request
        do {
            result = Previewed(request: asked, preview: try await appState.previewTemporaryChange(asked))
        } catch {
            self.error = RefusalWords.message(for: error, fallback: "The period could not be previewed. Try again.")
        }
        isLoading = false
    }
}

/// The server's preview of the period, the athlete's answers, and Apply.
struct TemporaryChangePreviewView: View {
    @EnvironmentObject var appState: AppState
    let request: TemporaryChangeRequest
    let preview: TemporaryChangePreview
    let onApplied: () -> Void

    /// Session key → an alternative's id, `rest` or `keep`; empty is unanswered.
    @State private var answers: [String: String] = [:]
    @State private var isApplying = false
    @State private var error: String? = nil

    private var unanswered: Int { preview.unfit.filter { (answers[$0.key] ?? "").isEmpty }.count }

    var body: some View {
        List {
            Section {
                VStack(alignment: .leading, spacing: AppMetrics.gapSmall) {
                    Text(preview.text).font(.headline)
                    Text(preview.summary).font(.subheadline).foregroundStyle(.secondary)
                }
                .accessibilityElement(children: .combine)
            }
            if !preview.unfit.isEmpty {
                Section {
                    ForEach(preview.unfit) { item in unfitRow(item) }
                } header: {
                    Text("Cannot run as written")
                } footer: {
                    Text("Pick what you do instead. A stand-in is not part of your method, so it earns it no progress.")
                }
            }
            if !preview.changes.isEmpty {
                Section("Changes") {
                    ForEach(preview.changes) { row in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(TemporaryChangeWords.day(row.date)).font(.caption).foregroundStyle(.secondary)
                            Text(TemporaryChangeWords.change(row)).font(.subheadline)
                            if let before = row.before, row.change != "added" {
                                Text("Instead of \(before)").font(.caption).foregroundStyle(.secondary)
                            }
                        }
                        .accessibilityElement(children: .combine)
                    }
                }
            }
            Section {
                Text(preview.afterText).font(.footnote).foregroundStyle(.secondary)
                if let error {
                    Label(error, systemImage: "exclamationmark.triangle")
                        .foregroundStyle(AppColor.warning).font(.footnote)
                }
            }
        }
        .navigationTitle("This Period")
        .navigationBarTitleDisplayMode(.inline)
        .appActionBar {
            Button {
                Task { await apply() }
            } label: {
                HStack {
                    Spacer()
                    if isApplying { ProgressView() } else { Text("Apply \(preview.window.words)").fontWeight(.semibold) }
                    Spacer()
                }
            }
            .appButton(.primary)
            .disabled(isApplying || unanswered > 0 || !preview.affected)
        }
    }

    private func unfitRow(_ item: TemporaryChangePreview.Unfit) -> some View {
        VStack(alignment: .leading, spacing: AppMetrics.gapSmall) {
            VStack(alignment: .leading, spacing: 2) {
                Text(TemporaryChangeWords.day(item.date)).font(.caption).foregroundStyle(.secondary)
                Text(item.name).font(.subheadline).fontWeight(.medium)
                Text(item.reason).font(.caption).foregroundStyle(.secondary)
            }
            .accessibilityElement(children: .combine)
            Picker("Instead", selection: Binding(
                get: { answers[item.key] ?? "" },
                set: { answers[item.key] = $0 }
            )) {
                Text("Choose").tag("")
                ForEach(item.alternatives) { alt in
                    Text(alt.minutes.map { "\(alt.name) · \($0) min" } ?? alt.name).tag(alt.archetypeId)
                }
                Text("Rest this day").tag(TemporaryChangeRequest.rest)
                if item.canKeep { Text("Keep it, with the gaps").tag(TemporaryChangeRequest.keep) }
            }
            .pickerStyle(.menu)
        }
        .padding(.vertical, 2)
    }

    private func apply() async {
        isApplying = true
        error = nil
        var asked = request
        asked.standIns = answers.filter { !$0.value.isEmpty }
        do {
            try await appState.applyTemporaryChange(asked)
            AppHaptics.success()
            onApplied()
        } catch {
            self.error = RefusalWords.message(for: error, fallback: "The change could not be applied. Try again.")
        }
        isApplying = false
    }
}

// MARK: - Banner

/// The live temporary changes, where the athlete trains: what holds, until
/// when, and the ways to end it now or move its end. Draws nothing without one.
struct TemporaryChangeBanner: View {
    @EnvironmentObject var appState: AppState
    @State private var ending: TemporaryChange? = nil
    /// The change whose end date is being edited, in place (never a sheet:
    /// the banner also sits inside the Program settings sheet, §1.4).
    @State private var moving: TemporaryChange? = nil
    @State private var newEnd = Date()
    @State private var isBusy = false
    @State private var error: String? = nil

    var body: some View {
        let changes = appState.temporaryChanges
        if !changes.isEmpty {
            VStack(alignment: .leading, spacing: AppMetrics.gapSmall) {
                ForEach(changes) { change in
                    HStack(alignment: .firstTextBaseline, spacing: AppMetrics.gapSmall) {
                        Image(systemName: "clock.arrow.circlepath").foregroundStyle(.secondary)
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(change.active ? "Temporary change" : "Temporary change, from \(TemporaryChangeWords.day(change.from))")
                                .font(.caption).foregroundStyle(.secondary)
                            Text(change.text).font(.subheadline)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .accessibilityElement(children: .combine)
                        Menu {
                            Button("Change the end date") { startMoving(change) }
                            if change.until != nil {
                                Button("Keep it until I end it") { Task { await move(change, to: nil) } }
                            }
                            Button("End now", role: .destructive) { ending = change }
                        } label: {
                            Text(isBusy ? "Saving…" : "Change").font(.subheadline)
                        }
                        .disabled(isBusy)
                    }
                    if moving?.id == change.id {
                        DatePicker("Ends", selection: $newEnd, in: Date()..., displayedComponents: .date)
                            .font(.subheadline)
                        HStack(spacing: AppMetrics.gapLarge) {
                            Button("Save") { Task { await move(change, to: newEnd) } }
                                .fontWeight(.semibold)
                            Button("Cancel", role: .cancel) { moving = nil }
                        }
                        .font(.subheadline)
                        .disabled(isBusy)
                    }
                }
                if let error {
                    Text(error).font(.caption).foregroundStyle(AppColor.warning)
                }
            }
            .appCard()
            .confirmationDialog("End this temporary change?", isPresented: Binding(
                get: { ending != nil }, set: { if !$0 { ending = nil } }), titleVisibility: .visible) {
                Button("End now") {
                    guard let change = ending else { return }
                    Task { await end(change) }
                }
                Button("Keep it", role: .cancel) {}
            } message: {
                Text("From today your sessions go back to your method's own. The days behind you stay as they were.")
            }
        }
    }

    private func startMoving(_ change: TemporaryChange) {
        newEnd = TemporaryChangeWords.date(change.until) ?? Date().addingTimeInterval(60 * 60 * 24 * 7)
        error = nil
        moving = change
    }

    private func move(_ change: TemporaryChange, to end: Date?) async {
        isBusy = true
        error = nil
        do {
            try await appState.moveTemporaryChange(change, until: end)
            moving = nil
        } catch {
            self.error = RefusalWords.message(for: error, fallback: "The end date could not be changed. Try again.")
        }
        isBusy = false
    }

    private func end(_ change: TemporaryChange) async {
        isBusy = true
        error = nil
        do {
            try await appState.endTemporaryChange(change)
        } catch {
            self.error = RefusalWords.message(for: error, fallback: "The change could not be ended. Try again.")
        }
        isBusy = false
    }
}
