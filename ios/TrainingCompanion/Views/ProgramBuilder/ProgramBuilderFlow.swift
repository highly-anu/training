import SwiftUI

// MARK: - Program Builder Flow

/// The four steps of a new program, one screen each, under a step indicator
/// in the bar and over one glass action — Next, then Preview program on the
/// last (design-system §6.55). Until 1.39 the action was a text button in the
/// corner of the bar, the last step's a row at the end of its list, and
/// nothing said how many steps there were.
struct ProgramBuilderFlow: View {
    static let stepTitles = ["Methodology", "Schedule", "Constraints", "Review"]

    @EnvironmentObject var appState: AppState
    @Environment(\.dismiss) private var dismiss

    /// A shared program's recipe (docs/roadmap.md item 25): the builder opens
    /// on its methods, tracks and length, at Schedule — the athlete's own
    /// settings are the steps that follow.
    var start: BuilderStart? = nil

    @StateObject private var builder = BuilderState()
    @State private var step = 1
    @State private var appliedStart = false

    var body: some View {
        NavigationStack {
            Group {
                switch step {
                case 1: BuilderStep1PhilosophyView(builder: builder)
                case 2: BuilderStep2ScheduleView(builder: builder)
                case 3: BuilderStep3ConstraintsView(builder: builder)
                case 4: BuilderStep4ReviewView(builder: builder)
                default: EmptyView()
                }
            }
            .navigationTitle("New Program")
            .navigationBarTitleDisplayMode(.inline)
            .task {
                guard let start, !appliedStart else { return }
                appliedStart = true
                await appState.loadPhilosophiesIfNeeded()
                builder.apply(start, philosophies: appState.philosophies)
                if builder.isStep1Valid { step = 2 }
            }
            #if DEBUG
            .task {
                guard let launch = BuilderDebugLaunch.current else { return }
                await appState.loadPhilosophiesIfNeeded()
                // Several ids, comma separated, pick several (the first step's Compare).
                if builder.lanes.isEmpty {
                    for id in (launch.philosophyId ?? "").split(separator: ",") {
                        if let pick = appState.philosophies.first(where: { $0.id == id }) { builder.toggle(pick) }
                    }
                }
                if builder.isStep1Valid { step = launch.step }
            }
            #endif
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    if step > 1 {
                        Button("Back") { step -= 1 }
                    } else {
                        Button("Cancel") { dismiss() }
                    }
                }
                ToolbarItem(placement: .principal) {
                    BuilderStepIndicator(step: step, titles: Self.stepTitles)
                }
            }
            .appActionBar {
                Button {
                    if step == 2, builder.needsFitChoice { builder.fitChoiceNudge += 1 }
                    else if step < 4 { step += 1 } else { Task { await generateProgram() } }
                } label: {
                    Group {
                        if builder.isGenerating {
                            ProgressView()
                        } else if step == 2, builder.needsFitChoice {
                            Text("Choose how to fit your days")
                        } else if step < 4 {
                            Text("Next")
                        } else {
                            Label("Preview program", systemImage: "eye")
                        }
                    }
                    .fontWeight(.semibold)
                    .frame(maxWidth: .infinity)
                }
                .appButton(.primary)
                .disabled(!canAdvance || builder.isGenerating)
            }
            .navigationDestination(item: $builder.preview) { p in
                ProgramPreviewView(mode: .new, request: p.request, draft: p.draft,
                                   onEditSchedule: {
                                       builder.preview = nil
                                       step = 2
                                   }) { started in
                    if started { builder.didSucceed = true }
                }
            }
        }
        .task {
            await appState.loadPhilosophiesIfNeeded()
            await appState.loadInjuryFlagsIfNeeded()
            // Pre-fill constraints from profile
            builder.constraints.trainingLevel = appState.profile.trainingLevel
            builder.constraints.equipment = appState.profile.equipment
            builder.constraints.injuryFlags = appState.profile.injuryFlags
            // The days the athlete has said they train (Profile ▸ Schedule).
            // The builder used to start at four whatever the profile said,
            // and the program then differed from the profile the day it began.
            if let days = ProgramConstraintsDiff.daysPerWeek(appState.profile.weeklySchedule), days > 0 {
                builder.constraints.daysPerWeek = min(max(days, 2), 7)
            }
        }
        .onChange(of: builder.didSucceed) { _, succeeded in
            if succeeded { dismiss() }
        }
    }

    private var canAdvance: Bool {
        switch step {
        case 1: return builder.isStep1Valid
        case 4: return builder.entryReady(in: appState.philosophies)
        default: return true
        }
    }

    private func generateProgram() async {
        guard builder.isComposed || builder.selectedPhilosophyId != nil else { return }
        builder.isGenerating = true
        builder.generationError = nil

        let dayFmt = DateFormatter(); dayFmt.dateFormat = "yyyy-MM-dd"
        let startStr = dayFmt.string(from: builder.startDate)
        let eventStr = builder.eventDate.map { dayFmt.string(from: $0) }

        // The track and its start phase, by id. The phase picker used to send
        // `phase` only, a key the server never read, so every phone-built
        // program started wherever the server defaulted.
        var constraints = builder.constraints
        constraints.trackId = builder.selectedTrackId
        // A start phase belongs to its track: a level changed in step 3 can
        // move the athlete to another track (`track_for_level`), whose phases
        // are its own — the old one's id was refused as not in the track.
        let phases = builder.track(in: appState.philosophies.first { $0.id == builder.selectedPhilosophyId })?.phases ?? []
        let startPhase = builder.startPhaseId.flatMap { id in phases.contains { $0.id == id } ? id : nil }
        constraints.startPhase = builder.eventDate == nil ? startPhase : nil
        constraints.phase = nil
        constraints.trainingPhase = nil

        // A draft: nothing is saved until the preview's Start. This used to
        // post `persist: true` and throw the answer away, so a refusal kept
        // the old program with nothing said.
        // Several tracks: each its own track and start phase (none with an
        // event date, which puts every track's last phase on it).
        let total = builder.lanes.reduce(0) { $0 + $1.weight }
        let lanes: [ProgramLane]? = builder.isComposed ? builder.lanes.map {
            ProgramLane(philosophyId: $0.philosophyId, trackId: $0.trackId,
                        weight: $0.weight / (total > 0 ? total : 1),
                        startPhase: builder.eventDate == nil ? $0.startPhaseId : nil)
        } : nil
        if lanes != nil { constraints.trackId = nil; constraints.startPhase = nil }
        let request = GenerateProgramRequest(
            philosophyId: lanes == nil ? builder.selectedPhilosophyId : nil,
            lanes: lanes,
            constraints: constraints,
            numWeeks: builder.numWeeks,
            startDate: startStr,
            eventDate: eventStr,
            persist: false
        )
        defer { builder.isGenerating = false }
        guard let api = appState.api else {
            builder.generationError = "Sign in to generate a program."
            return
        }
        do {
            // A refusal is previewed too: it says what alone would let it build.
            let draft = try await api.generateProgramPreview(request)
            builder.preview = PreviewDraft(request: request, draft: draft)
        } catch {
            // The server's own reason when it gave one (an unknown track, a
            // composition that cannot be read); never a bare "failed".
            builder.generationError = RefusalWords.message(
                for: error, fallback: "The program could not be built. Try again.")
        }
    }
}

/// Where the athlete is in the builder: "Step 2 of 4 · Schedule" over one
/// segment per step, in the navigation bar.
struct BuilderStepIndicator: View {
    let step: Int
    let titles: [String]

    var body: some View {
        VStack(spacing: AppMetrics.gapTight) {
            Text("Step \(step) of \(titles.count) · \(titles[min(max(step, 1), titles.count) - 1])")
                .font(.caption).fontWeight(.semibold)
            HStack(spacing: AppMetrics.gapTight) {
                ForEach(1...titles.count, id: \.self) { n in
                    Capsule()
                        .fill(n <= step ? AnyShapeStyle(AppColor.accent) : AnyShapeStyle(.quaternary))
                        .frame(width: 28, height: 4)
                }
            }
        }
        .animation(AppAnimation.springSnappy, value: step)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Step \(step) of \(titles.count), \(titles[min(max(step, 1), titles.count) - 1])")
        .accessibilityAddTraits(.isHeader)
    }
}

#if DEBUG
/// Debug builds open the builder on launch with
/// `SIMCTL_CHILD_TC_BUILDER=<step>[:<philosophy id>[,<id>…]]` — the builder is behind
/// a tap, and the Simulator's window cannot be scripted.
struct BuilderDebugLaunch {
    let step: Int
    let philosophyId: String?

    static var current: BuilderDebugLaunch? {
        guard let value = ProcessInfo.processInfo.environment["TC_BUILDER"], !value.isEmpty else {
            // A method route alone opens the builder on its first step.
            return MethodRoute.debugLaunch == nil ? nil : BuilderDebugLaunch(step: 1, philosophyId: nil)
        }
        let parts = value.split(separator: ":", maxSplits: 1).map(String.init)
        return BuilderDebugLaunch(step: min(max(Int(parts[0]) ?? 1, 1), 4),
                                  philosophyId: parts.count > 1 ? parts[1] : nil)
    }
}
#endif
