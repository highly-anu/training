import SwiftUI

// MARK: - Program Settings Sheet (the program the athlete is on)

/// The settings of the current program, from the Program tab's gear: what it
/// is, the one setting that is the program's own (the session length) and a
/// rebuild of its rest. A new program is not started here — Program ▸
/// Overview's "Start a new program" opens the builder — and what is the
/// athlete's (training days, equipment, injuries, level) is changed in
/// Profile, where the regenerate offer follows it (§6.17). Until 2026-12-02 this
/// sheet did all three, and its "Preview from this week" ignored the form.
struct ProgramSettingsSheet: View {
    @EnvironmentObject var appState: AppState
    @Environment(\.dismiss) private var dismiss

    private let program: ServerProgram
    private let weeks: [ProgramWeek]
    /// The session length the rebuild asks for; the program's own until changed.
    @State private var sessionMinutes: Int
    private let builtMinutes: Int

    @State private var isRegeneratingTail = false
    @State private var generationError: String? = nil
    @State private var didSucceed = false
    /// The rest of this program rebuilt from this week, previewed before it
    /// is applied: (start week index, the sessions it changes, the draft).
    @State private var tailPreview: TailPreview? = nil
    /// The temporary-change form, pushed (never a sheet on a sheet, §1.4).
    @State private var addsTemporary = false

    struct TailPreview: Identifiable, Hashable {
        let draft: PreviewDraft
        let start: Int
        let changed: Set<String>
        var id: PreviewDraft.ID { draft.id }
    }

    init(program: ServerProgram, weeks: [ProgramWeek], profile: UserProfile) {
        self.program = program
        self.weeks = weeks
        var minutes = 60
        if case .object(let saved)? = program.currentProgram?.extra["constraints"],
           let stored = ProgramConstraintsDiff.int(saved["session_time_minutes"]) {
            minutes = stored
        }
        builtMinutes = minutes
        _sessionMinutes = State(initialValue: minutes)
    }

    private var methodNames: String {
        let composed = program.currentProgram?.compositionLanes ?? []
        if composed.count > 1 { return composed.map(\.name).joined(separator: " · ") }
        let names = appState.programMethodologies().map(\.name)
        return names.isEmpty ? "—" : names.joined(separator: " · ")
    }

    private var trainingDays: Int? {
        ProgramConstraintsDiff.int(appState.programConstraints["days_per_week"])
    }

    var body: some View {
        NavigationStack {
            Form {
                programSection
                temporarySection
                sessionSection
                rebuildSection
                if let generationError {
                    Section {
                        Label(generationError, systemImage: "exclamationmark.triangle")
                            .foregroundStyle(AppColor.warning).font(.footnote)
                    }
                }
            }
            .navigationTitle("Program Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
            }
            .navigationDestination(item: $tailPreview) { p in
                ProgramPreviewView(mode: .regenerate(start: p.start, changed: p.changed),
                                   request: p.draft.request, draft: p.draft.draft) { applied in
                    if applied { didSucceed = true }
                }
            }
            .navigationDestination(isPresented: $addsTemporary) {
                TemporaryChangeForm { didSucceed = true }
            }
        }
        .task {
            await appState.loadPhilosophiesIfNeeded()
            #if DEBUG
            if ProgramSettingsDebugLaunch.opensTemporary { addsTemporary = true }
            #endif
        }
        .onChange(of: didSucceed) { _, succeeded in
            if succeeded { dismiss() }
        }
    }

    // MARK: - Sections

    private var programSection: some View {
        Section {
            LabeledContent("Method", value: methodNames)
            LabeledContent("Length", value: "\(weeks.count) weeks")
            if let start = Self.shown(program.programStartDate) { LabeledContent("Started", value: start) }
            if let event = Self.shown(program.eventDate) { LabeledContent("Event", value: event) }
            if let trainingDays { LabeledContent("Training days", value: "\(trainingDays) a week") }
        } header: {
            Text("This program")
        } footer: {
            Text("Training days, equipment, injuries and level are yours, not this program's. Change them in Profile and the program offers to follow.")
        }
    }

    /// A constraint for a period: travelling, a niggle. The live ones, each
    /// with End now, and the way to add one.
    private var temporarySection: some View {
        Section {
            if !appState.temporaryChanges.isEmpty {
                TemporaryChangeBanner()
                    .listRowInsets(EdgeInsets())
            }
            Button {
                addsTemporary = true
            } label: {
                Label("Add a temporary change", systemImage: "clock.arrow.circlepath")
            }
        } header: {
            Text("For a while")
        } footer: {
            Text(appState.temporaryChanges.isEmpty
                 ? "Travelling, or resting something? Change equipment, injuries, days or session length for a set period. The program stays the same program and goes back to normal after."
                 : "Another change may follow this one, for a period it does not cover.")
        }
    }

    private var sessionSection: some View {
        Section {
            Stepper("Session length: \(sessionMinutes) min", value: $sessionMinutes, in: 20...180, step: 10)
        } footer: {
            if sessionMinutes != builtMinutes {
                Text("Built for \(builtMinutes) min. Preview from this week to see what \(sessionMinutes) min changes.")
            }
        }
    }

    private var rebuildSection: some View {
        Section {
            Button {
                Task { await regenerateFromThisWeek() }
            } label: {
                HStack {
                    Spacer()
                    if isRegeneratingTail {
                        ProgressView()
                    } else {
                        Label("Preview from this week", systemImage: "arrow.uturn.forward")
                    }
                    Spacer()
                }
            }
            .appButton(.primary)
            .disabled(isRegeneratingTail)
        } footer: {
            // Previews first and asks before it changes anything; the block
            // carries on, with everything logged against it.
            Text("Keeps the weeks and days behind you and rebuilds the rest with these settings and your profile. It shows the result first; nothing changes until you apply it.")
                .font(.caption)
        }
    }

    // MARK: - Rebuild

    /// Rebuilds the rest from this week with the sheet's session length and
    /// shows it; the preview's Apply saves.
    private func regenerateFromThisWeek() async {
        isRegeneratingTail = true
        generationError = nil
        let minutes = sessionMinutes
        do {
            let p = try await appState.previewRegenerateFromCurrentWeek { $0.sessionTimeMinutes = minutes }
            tailPreview = TailPreview(draft: PreviewDraft(request: p.request, draft: p.draft),
                                      start: p.start, changed: p.changed)
        } catch {
            generationError = RefusalWords.message(
                for: error, fallback: "The rest of the program could not be rebuilt. Try again.")
        }
        isRegeneratingTail = false
    }

    /// A stored day (YYYY-MM-DD) as the sheet shows it; nil when there is none.
    private static func shown(_ day: String?) -> String? {
        guard let day else { return nil }
        let parse = DateFormatter()
        parse.locale = Locale(identifier: "en_US_POSIX")
        parse.dateFormat = "yyyy-MM-dd"
        guard let date = parse.date(from: day) else { return nil }
        return date.formatted(date: .abbreviated, time: .omitted)
    }
}

#if DEBUG
/// `SIMCTL_CHILD_TC_PROGRAM_SETTINGS=1` opens the sheet on launch (the
/// Simulator window is not scriptable).
enum ProgramSettingsDebugLaunch {
    static var requested: Bool { ProcessInfo.processInfo.environment["TC_PROGRAM_SETTINGS"] != nil }
    /// `=temporary` also pushes the temporary-change form.
    static var opensTemporary: Bool { ProcessInfo.processInfo.environment["TC_PROGRAM_SETTINGS"] == "temporary" }
}
#endif
