import SwiftUI

/// Program ▸ Preview: a generated program before it is anyone's
/// (design-system §6.39; the web's `pages/ProgramPreview.tsx`).
///
/// The builder's last step and the Program settings sheet's full regenerate
/// land here with a draft (`.new`); the profile's regenerate offer with the
/// rest of the active program rebuilt for the new settings (`.regenerate`).
/// The athlete sees the plan, what their constraints held back and what
/// would restore it, adjusts and swaps on the draft, and only Start / Apply
/// saves it. The builder used to post `persist: true` and throw the answer
/// away — a refusal silently kept the old program.
struct ProgramPreviewView: View {
    enum Mode: Equatable {
        case new
        /// The tail from week index `start`; `changed` marks the sessions the
        /// change moves ("weekIndex|day|sessionIndex").
        case regenerate(start: Int, changed: Set<String>)
    }

    @EnvironmentObject var appState: AppState
    let mode: Mode
    /// Called once the draft is saved (true) or the athlete leaves it (false).
    let onFinished: (Bool) -> Void
    /// Days and minutes are the schedule's: the builder's step 2, or the
    /// profile's Schedule. Nil hides the action.
    var onEditSchedule: (() -> Void)? = nil

    @State private var request: GenerateProgramRequest
    @State private var draft: GeneratedProgram
    @State private var changed: Set<String>
    @State private var edits = 0
    /// Bumped on each re-preview, so Held back asks again.
    @State private var generation = 0
    @State private var tab: PreviewTab = .plan
    @State private var impact: ImpactState = .loading
    @State private var isWorking = false
    @State private var error: String? = nil
    @State private var target: SessionTarget? = nil
    @State private var adjusting = false
    @State private var confirming = false
    @State private var addToProfile = true

    init(mode: Mode, request: GenerateProgramRequest, draft: GeneratedProgram,
         onEditSchedule: (() -> Void)? = nil, onFinished: @escaping (Bool) -> Void) {
        self.mode = mode
        self.onFinished = onFinished
        self.onEditSchedule = onEditSchedule
        _request = State(initialValue: request)
        _draft = State(initialValue: draft)
        if case .regenerate(_, let changed) = mode {
            _changed = State(initialValue: changed)
        } else {
            _changed = State(initialValue: [])
        }
        #if DEBUG
        // `TC_PREVIEW_TAB=heldback` opens on Held back (ProgramPreviewDebugLaunch).
        if ProcessInfo.processInfo.environment["TC_PREVIEW_TAB"] == "heldback" {
            _tab = State(initialValue: .heldBack)
        }
        #endif
    }

    private enum PreviewTab: Int, AppSubTab {
        case plan, heldBack
        var label: String { self == .plan ? "Plan" : "Held back" }
    }

    enum ImpactState {
        case loading
        case loaded(ConstraintImpact)
        case failed(String)
    }

    struct SessionTarget: Identifiable {
        let weekIndex: Int
        let day: String
        let sessionIndex: Int
        var id: String { "\(weekIndex)|\(day)|\(sessionIndex)" }
    }

    private var names: HeldBack.Names {
        HeldBack.Names(exercise: { appState.exerciseCatalog[$0]?.name },
                       flag: { id in appState.injuryFlagDefs.first { $0.id == id }?.name })
    }

    private var title: String {
        let ids = request.sourceIds
        let names = appState.philosophies.filter { ids.contains($0.id) }.map(\.name)
        return names.isEmpty ? (ids.first.map(HeldBack.label) ?? "Program") : names.joined(separator: " + ")
    }

    private var startWeek: Int {
        if case .regenerate(let start, _) = mode { return start + 1 }
        return 1
    }

    /// Equipment the draft is built for that the profile lacks: offered back.
    private var extraEquipment: [String] {
        guard mode == .new else { return [] }
        return ProgramConstraintsDiff.realEquipment(request.constraints.equipment)
            .filter { !appState.profile.equipment.contains($0) }
    }

    var body: some View {
        List {
            headerSection
            if draft.isInfeasible {
                refusedSections
            } else {
                switch tab {
                case .plan: planSections
                case .heldBack: heldBackSections
                }
            }
        }
        .listStyle(.insetGrouped)
        .safeAreaInset(edge: .top, spacing: 0) {
            if !draft.isInfeasible {
                AppSubTabPicker(selection: $tab).background(.bar)
            }
        }
        .appActionBar { commitBar }
        .navigationTitle(mode == .new ? "Preview" : "Preview changes")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button("Adjust") { adjusting = true }.disabled(isWorking)
            }
        }
        .task(id: generation) { await loadImpact() }
        .task { await appState.loadExercisesIfNeeded(); await appState.loadInjuryFlagsIfNeeded() }
        .sheet(item: $target) { t in
            PreviewSessionSheet(program: draft, target: t, request: request, names: names) { edited in
                draft = edited
                edits += 1
            }
            .environmentObject(appState)
        }
        .sheet(isPresented: $adjusting) {
            PreviewAdjustSheet(constraints: request.constraints, edits: edits,
                               // One track's effects; a composition's tracks each have their own.
                               philosophyId: request.sourceIds.count == 1 ? request.sourceIds.first : nil,
                               trackId: request.constraints.trackId ?? draft.weeks.first?.trackId,
                               onEditSchedule: onEditSchedule.map { action in { adjusting = false; action() } }) { c in
                adjusting = false
                Task { await repreview(c) }
            }
            .environmentObject(appState)
        }
        .confirmationDialog(confirmTitle, isPresented: $confirming, titleVisibility: .visible) {
            Button(confirmAction) { Task { await commit() } }
            Button("Keep previewing", role: .cancel) {}
        } message: {
            Text(confirmMessage)
        }
    }

    // MARK: - Sections

    private var headerSection: some View {
        Section {
            VStack(alignment: .leading, spacing: 8) {
                Text(title).font(.headline)
                if !draft.isInfeasible {
                    let counts = HeldBack.summary(draft)
                    Text("\(draft.weeks.count) weeks"
                         + (counts.sessions > 0 ? " · \(counts.sessions) session\(counts.sessions == 1 ? "" : "s") with something held back" : ""))
                        .font(.caption).foregroundStyle(.secondary)
                    PhaseProgressBar(weeks: draft.weeks, currentIndex: nil)
                }
                if case .regenerate = mode, !draft.isInfeasible {
                    Text((changed.isEmpty ? "Nothing changes from week \(startWeek). "
                          : "\(changed.count) session\(changed.count == 1 ? "" : "s") change from week \(startWeek), marked below. ")
                         + (startWeek > 1 ? "Weeks 1–\(startWeek - 1), and the days already behind you this week, stay as they are."
                            : "The days already behind you this week stay as they are.")
                         + " Nothing is saved until you apply.")
                        .font(.caption).foregroundStyle(.secondary)
                }
                if isWorking {
                    HStack(spacing: 8) { ProgressView(); Text("Previewing again…").font(.caption) }
                }
                if let error {
                    Label(error, systemImage: "exclamationmark.triangle")
                        .font(.caption).foregroundStyle(AppColor.warning)
                }
            }
            .padding(.vertical, 4)
        }
    }

    @ViewBuilder
    private var planSections: some View {
        if draft.compositionLanes.count > 1 {
            Section("Tracks") { CompositionTracks(program: draft).padding(.vertical, 4) }
        }
        ForEach(Array(draft.weeks.enumerated()), id: \.offset) { wi, week in
            Section {
                ForEach(Regeneration.dayOrder, id: \.self) { day in
                    ForEach(Array((week.schedule[day] ?? []).enumerated()), id: \.offset) { si, session in
                        sessionRow(session, day: day, target: SessionTarget(weekIndex: wi, day: day, sessionIndex: si))
                    }
                }
            } header: {
                HStack(spacing: 6) {
                    Text("Week \(week.weekNumber)")
                    Text(week.phaseLabel).foregroundStyle(PhaseStyle.color(for: week.phase))
                    if week.isDeload { Text("Deload") }
                }
            } footer: {
                if !week.testsSkippedReasons.isEmpty {
                    Text("Test skipped: " + week.testsSkippedReasons.map(HeldBack.label).joined(separator: ", "))
                }
            }
        }
    }

    private func sessionRow(_ session: ProgramSession, day: String, target: SessionTarget) -> some View {
        let held = HeldBack.heldBackSlots(session)
        let notes = HeldBack.sessionNotes(session)
        let isChanged = changed.contains(target.id)
        return Button {
            AppHaptics.light()
            self.target = target
        } label: {
            HStack(alignment: .top, spacing: 10) {
                Text(day.prefix(3)).font(.subheadline).foregroundStyle(.secondary)
                    .frame(minWidth: 34, alignment: .leading)
                Image(symbol: SessionIcon.symbol(icon: session.icon, modality: session.modality))
                    .foregroundStyle(ModalityStyle.color(for: session.modality))
                    .font(.caption)
                    .padding(.top, 3)
                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 6) {
                        Text(session.archetype?.name ?? ModalityStyle.label(for: session.modality))
                            .font(.subheadline).foregroundStyle(.primary)
                        if session.testInfo != nil { TestBadge() }
                        TrackBadge(session: session)
                    }
                    if held > 0 {
                        // Symbol and words, never colour alone (§1.6).
                        Label("\(held) held back", systemImage: "circle.slash")
                            .labelStyle(.inline)
                            .font(.caption).foregroundStyle(AppColor.warning)
                    }
                    ForEach(notes, id: \.self) { n in
                        Text(n).font(.caption).foregroundStyle(AppColor.warning)
                    }
                    if isChanged {
                        Label("Changes", systemImage: "arrow.triangle.2.circlepath")
                            .labelStyle(.inline)
                            .font(.caption).fontWeight(.medium).foregroundStyle(Color.accentColor)
                    }
                }
                Spacer(minLength: 4)
                Image(systemName: "chevron.right").font(.caption).foregroundStyle(.tertiary).padding(.top, 3)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .listRowBackground(isChanged ? Color.accentColor.opacity(AppColor.Opacity.tint) : nil)
    }

    @ViewBuilder
    private var heldBackSections: some View {
        let counts = HeldBack.summary(draft)
        Section("In this program") {
            Text(counts.slots == 0 && counts.sessions == 0
                 ? "No slot is left empty and no session runs in place of another."
                 : "\(counts.slots) exercise slot\(counts.slots == 1 ? "" : "s") left empty across \(counts.sessions) session\(counts.sessions == 1 ? "" : "s"); open a session in Plan for why.")
                .font(.subheadline)
        }
        let schedule = HeldBack.scheduleFindings(draft)
        if !schedule.isEmpty {
            Section {
                ForEach(schedule, id: \.self) { Text($0).font(.caption) }
                if let onEditSchedule {
                    Button("Change schedule", action: onEditSchedule)
                }
            } header: {
                Text("Schedule")
            }
        }
        // What the server noted about a program it did build, by what it is
        // about (the schedule's are above). Most of these were dropped.
        let noted = draft.cautions.filter { !["days", "minutes"].contains($0.cause) && $0.code != "SCHEDULE_MEETS_IDEAL" }
        if !noted.isEmpty {
            Section("Also noted") {
                RefusalRows(reasons: noted, isWorking: isWorking) { _, patch in
                    Task { await repreview(patch.applied(to: request.constraints)) }
                }
            }
        }
        switch impact {
        case .loading:
            Section {
                HStack(spacing: 10) {
                    ProgressView()
                    Text("Checking what your constraints change — this builds the program several ways (about 10 s).")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
        case .failed(let message):
            Section {
                Text("Could not compare against the unconstrained program: \(message)").font(.caption)
                Button("Try again") { Task { await loadImpact() } }
            }
        case .loaded(let result):
            impactSections(result)
        }
    }

    @ViewBuilder
    private func impactSections(_ result: ConstraintImpact) -> some View {
        if !result.referenceGenerates {
            Section { Text(result.detail ?? "Nothing to compare the program with.").font(.caption) }
        } else if result.direct.isEmpty {
            Section {
                Text("Your constraints change nothing: this is the program the methodology writes with nothing in the way.")
                    .font(.subheadline)
            }
        } else {
            Section {
                ForEach(result.restore.prefix(6)) { r in
                    Button {
                        Task { await addEquipment([r.id]) }
                    } label: {
                        Label("Add \(HeldBack.label(r.id)) · restores \(r.changes)", systemImage: "plus.circle")
                    }
                    .disabled(isWorking)
                }
                if result.lifted.contains("injury"), let text = result.lifts["injury"] {
                    Button("Preview \(text)") { Task { await repreviewPatch { $0.injuryFlags = [] } } }
                        .disabled(isWorking)
                }
                if result.lifted.contains("level"), let level = result.reference?.trainingLevel {
                    Button("Preview at \(level)") { Task { await repreviewPatch { $0.trainingLevel = level } } }
                        .disabled(isWorking)
                }
            } header: {
                Text("What would restore it")
            } footer: {
                Text("\(result.direct.count)\(result.sessionsTotal.map { " of \($0)" } ?? "") session\(result.direct.count == 1 && result.sessionsTotal == nil ? "" : "s") change against the same program with nothing in the way\(draft.weeks.count > 12 ? ", over its first 12 weeks" : ""). Each action previews again; your profile changes only if you start the program and keep the switch on.")
            }
            ForEach(["equipment", "injury", "level", "proficiency", "combined"], id: \.self) { cause in
                let group = result.direct.filter { $0.primaryCause == cause }
                if !group.isEmpty {
                    Section {
                        ForEach(group) { change in
                            let line = change.line
                            VStack(alignment: .leading, spacing: 2) {
                                Text(line.title).font(.caption).fontWeight(.medium)
                                ForEach(line.detail, id: \.self) {
                                    Text($0).font(.caption).foregroundStyle(.secondary)
                                }
                            }
                        }
                    } header: {
                        Text("\(Self.causeLabel(cause)) · \(group.count)")
                    }
                }
            }
            if !result.knockOn.isEmpty {
                Section {
                    Text("\(result.knockOn.count) more change\(result.knockOn.count == 1 ? "" : "s") follow from these: the rotation moved.")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
        }
    }

    static func causeLabel(_ cause: String) -> String {
        switch cause {
        case "equipment": return "Equipment"
        case "injury": return "Injuries"
        case "level": return "Level"
        case "proficiency": return "Proficiency"
        case "schedule": return "Schedule"
        default: return "More than one constraint"
        }
    }

    /// A refused draft: the server's reasons, each with its own fix as a
    /// button (applied to the draft's constraints, then previewed again — a
    /// fix may only uncover the next reason), and what the comparison found
    /// would let it build all at once.
    @ViewBuilder
    private var refusedSections: some View {
        let reasons = draft.refusals
        Section("Can't build as asked") {
            if reasons.isEmpty {
                Text("The methodology cannot build this program with these settings.").font(.subheadline)
            } else {
                RefusalRows(reasons: reasons, isWorking: isWorking) { _, patch in
                    Task { await repreview(patch.applied(to: request.constraints)) }
                }
            }
        }
        switch impact {
        case .loading:
            Section { HStack(spacing: 10) { ProgressView(); Text("Finding what would let it build…").font(.caption) } }
        case .failed(let message):
            // Said, with a way to ask again: this used to draw nothing.
            Section {
                Text("Could not check what else would let it build: \(message)").font(.caption)
                Button("Try again") { Task { await loadImpact() } }
            }
        case .loaded(let result):
            // What the reasons above do not already offer: several fixes
            // together, or one the older comparison found.
            let more = result.unblockedBy.filter { u in
                u.patch == nil || !reasons.contains { $0.patch == u.patch }
            }
            if !more.isEmpty {
                Section("What would let it build") {
                    ForEach(more, id: \.self) { u in
                        VStack(alignment: .leading, spacing: 6) {
                            Text("\(RefusalWords.causeLabel(u.cause)): \(u.text)").font(.subheadline)
                            if let patch = u.patch {
                                Button(u.cause == "combined" ? "Do all of it and preview" : "Do this and preview") {
                                    Task { await repreview(patch.applied(to: request.constraints)) }
                                }
                                .appButton(.secondary).disabled(isWorking)
                            } else {
                                unblockAction(u.cause, result: result)
                            }
                        }
                        .padding(.vertical, 2)
                    }
                }
            } else if !reasons.contains(where: { $0.patch != nil }) && result.unblockedBy.isEmpty {
                Section {
                    Text(reasons.contains(where: \.isTheAthletes)
                         ? "No single change to your settings lets it build. Adjust them below, or choose another track."
                         : "Nothing in your settings is in the way: this method does not build this program.")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
        }
        Section {
            Button("Adjust") { adjusting = true }
            if let onEditSchedule, reasons.contains(where: { ["days", "minutes"].contains($0.cause) }) {
                Button("Change schedule", action: onEditSchedule)
            }
        }
    }

    @ViewBuilder
    private func unblockAction(_ cause: String, result: ConstraintImpact) -> some View {
        switch cause {
        case "equipment":
            let missing = ProgramConstraintsDiff.realEquipment(result.reference?.equipment ?? [])
                .filter { !request.constraints.equipment.contains($0) }
            if !missing.isEmpty {
                Button("Add \(missing.map(HeldBack.label).joined(separator: ", ")) and preview") {
                    Task { await addEquipment(missing) }
                }
                .appButton(.secondary).disabled(isWorking)
            }
        case "injury":
            Button("Preview without the injury flags") { Task { await repreviewPatch { $0.injuryFlags = [] } } }
                .appButton(.secondary).disabled(isWorking)
        case "level":
            if let level = result.reference?.trainingLevel {
                Button("Preview at \(level)") { Task { await repreviewPatch { $0.trainingLevel = level } } }
                    .appButton(.secondary).disabled(isWorking)
            }
        case "schedule":
            if let onEditSchedule {
                Button("Change schedule", action: onEditSchedule).appButton(.secondary)
            }
        default:
            EmptyView()
        }
    }

    // MARK: - Commit

    @ViewBuilder private var commitBar: some View {
        if !extraEquipment.isEmpty && !draft.isInfeasible {
            // A setting, not a button: it keeps a surface of its own in the bar.
            Toggle("Also add \(extraEquipment.map(HeldBack.label).joined(separator: ", ")) to my profile",
                   isOn: $addToProfile)
                .font(.footnote)
                .padding(.horizontal, AppMetrics.gapMedium)
                .padding(.vertical, AppMetrics.gapSmall)
                .glassEffect(.regular, in: .rect(cornerRadius: AppMetrics.radiusCard))
        }
        Button {
            confirming = true
        } label: {
            Text(mode == .new ? "Start this program" : "Apply from week \(startWeek)")
                .fontWeight(.semibold)
                .frame(maxWidth: .infinity)
        }
        .appButton(.primary)
        .disabled(draft.isInfeasible || isWorking)
    }

    private var hasActive: Bool { appState.serverProgram?.currentProgram != nil }

    private var confirmTitle: String {
        switch mode {
        case .new: return hasActive ? "Replace your current program?" : "Start this program?"
        case .regenerate: return "Apply the changes from week \(startWeek)?"
        }
    }
    private var confirmAction: String {
        switch mode {
        case .new: return hasActive ? "Replace" : "Start"
        case .regenerate: return "Apply"
        }
    }
    private var confirmMessage: String {
        switch mode {
        case .new:
            return hasActive
                ? "\(title) becomes your program. The one you are on now stays in Program ▸ History with its logs and linked workouts."
                : "\(title) becomes your program."
        case .regenerate:
            return "Your program is rebuilt from week \(startWeek) as previewed. The weeks and days already behind you keep their sessions, logs and linked workouts, and the plan you have now stays in Program ▸ History."
        }
    }

    private func commit() async {
        isWorking = true
        error = nil
        defer { isWorking = false }
        do {
            switch mode {
            case .new:
                try await appState.startProgram(draft, request: request)
                if addToProfile && !extraEquipment.isEmpty {
                    appState.profile.equipment += extraEquipment
                    await appState.saveProfile()
                }
            case .regenerate(let start, _):
                try appState.applyRegeneratedTail(draft, from: start)
            }
            AppHaptics.success()
            onFinished(true)
        } catch {
            self.error = (error as? LocalizedError)?.errorDescription ?? error.localizedDescription
        }
    }

    // MARK: - Re-preview

    private func loadImpact() async {
        impact = .loading
        do {
            impact = .loaded(try await appState.programImpact(request.impactRequest(for: draft)))
        } catch is CancellationError {
        } catch {
            impact = .failed(RefusalWords.message(for: error, fallback: "the server did not answer."))
        }
    }

    private func addEquipment(_ ids: [String]) async {
        await repreviewPatch { c in
            for id in ids where !c.equipment.contains(id) { c.equipment.append(id) }
        }
    }

    private func repreviewPatch(_ patch: (inout GenerateConstraints) -> Void) async {
        var c = request.constraints
        patch(&c)
        await repreview(c)
    }

    /// The same request with other constraints, previewed again; swaps on
    /// the draft are dropped with it. A regenerate keeps the days behind the
    /// athlete and marks what the new draft changes.
    private func repreview(_ constraints: GenerateConstraints) async {
        guard let api = appState.api else { return }
        isWorking = true
        error = nil
        defer { isWorking = false }
        let next = request.with(constraints: constraints)
        do {
            let d = try await api.generateProgramPreview(next)
            request = next
            edits = 0
            if case .regenerate(let start, _) = mode {
                (draft, changed) = appState.regeneratePreviewDraft(d, from: start)
            } else {
                draft = d
                changed = []
            }
            generation += 1
        } catch {
            self.error = RefusalWords.message(for: error, fallback: "Could not preview that. Try again.")
        }
    }
}

// MARK: - One session of the draft

private struct PreviewSessionSheet: View {
    let program: GeneratedProgram
    let target: ProgramPreviewView.SessionTarget
    let request: GenerateProgramRequest
    let names: HeldBack.Names
    let onEdit: (GeneratedProgram) -> Void

    @EnvironmentObject var appState: AppState
    @Environment(\.dismiss) private var dismiss
    @State private var swapIndex: SwapIndex? = nil

    private struct SwapIndex: Identifiable { let value: Int; var id: Int { value } }

    var body: some View {
        let week = program.weeks[safe: target.weekIndex]
        let session = week?.schedule[target.day]?[safe: target.sessionIndex]
        NavigationStack {
            List {
                if let session {
                    let notes = HeldBack.sessionNotes(session)
                    if !notes.isEmpty {
                        Section { ForEach(notes, id: \.self) { Text($0).font(.subheadline) } }
                    }
                    Section {
                        ForEach(Array(session.exercises.enumerated()), id: \.offset) { i, ea in
                            if !(ea.meta || ea.skipsExercise) { exerciseRow(ea, index: i, swappable: session.archetype != nil) }
                        }
                    } footer: {
                        Text("Changes here edit this preview only; nothing is saved until you start the program.")
                    }
                }
            }
            .navigationTitle(session?.archetype?.name ?? session.map { ModalityStyle.label(for: $0.modality) } ?? "Session")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
            }
            .appPush(item: $swapIndex) { s in
                SwapExerciseSheet(weekIndex: target.weekIndex, dayName: target.day,
                                  sessionIndex: target.sessionIndex, exerciseIndex: s.value,
                                  draft: .init(program: program, philosophyIds: request.sourceIds,
                                               constraints: request.constraints) { assignment in
                                      onEdit(ProgramEdits.replacingExercise(
                                          in: program, weekIndex: target.weekIndex, day: target.day,
                                          sessionIndex: target.sessionIndex, exerciseIndex: s.value,
                                          with: assignment))
                                  },
                                  pushed: true)
            }
        }
    }

    private func exerciseRow(_ ea: ProgramExerciseAssignment, index: Int, swappable: Bool) -> some View {
        let empty = HeldBack.emptySlotText(ea, names: names)
        return HStack(alignment: .top) {
            VStack(alignment: .leading, spacing: 3) {
                Text(ea.exercise?.name ?? HeldBack.label(ea.slotRole ?? "slot"))
                    .font(.body).fontWeight(ea.exercise == nil ? .regular : .medium)
                    .foregroundStyle(ea.exercise == nil ? .secondary : .primary)
                if ea.exercise != nil {
                    Text(LoadFormat.describe(ea)).font(.subheadline.monospaced()).foregroundStyle(.secondary)
                }
                ForEach([LoadFormat.scaledFromText(ea), LoadFormat.scaledText(ea)].compactMap { $0 }, id: \.self) { line in
                    Text(line).font(.caption).foregroundStyle(.secondary)
                }
                if let was = ea.substitutedForExercise {
                    let flag = ea.substitutedByFlag.map { " (\(names.flag($0) ?? HeldBack.label($0)))" } ?? ""
                    Text("In place of \(names.exercise(was) ?? HeldBack.label(was))\(flag)")
                        .font(.caption).foregroundStyle(.secondary)
                }
                if let empty {
                    Label(empty, systemImage: "circle.slash")
                        .labelStyle(.inline)
                        .font(.caption).foregroundStyle(AppColor.warning)
                }
            }
            Spacer(minLength: 8)
            if ea.exercise != nil && swappable {
                Button {
                    swapIndex = SwapIndex(value: index)
                } label: {
                    Label("Swap", systemImage: "arrow.left.arrow.right").labelStyle(.inline).font(.caption)
                }
                .appButton(.secondary)
            }
        }
        .padding(.vertical, 2)
    }
}

// MARK: - Adjust

private struct PreviewAdjustSheet: View {
    @State var constraints: GenerateConstraints
    let edits: Int
    let onEditSchedule: (() -> Void)?
    let onApply: (GenerateConstraints) -> Void
    let philosophyId: String?
    let trackId: String?
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject private var appState: AppState
    /// What each choice does to the draft's track (§6.65).
    @State private var effects: ProfileEffects? = nil

    init(constraints: GenerateConstraints, edits: Int, philosophyId: String? = nil, trackId: String? = nil,
         onEditSchedule: (() -> Void)?, onApply: @escaping (GenerateConstraints) -> Void) {
        _constraints = State(initialValue: constraints)
        self.philosophyId = philosophyId
        self.trackId = trackId
        self.edits = edits
        self.onEditSchedule = onEditSchedule
        self.onApply = onApply
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    Picker("Level", selection: $constraints.trainingLevel) {
                        ForEach(ClientVocab.trainingLevels, id: \.self) {
                            Text($0.capitalized).tag($0)
                        }
                    }
                    .pickerStyle(.menu)
                } header: {
                    Text("Training Level")
                } footer: {
                    Text("Change what the program is built for and preview it again. Your profile stays as it is.")
                }
                EquipmentToggleSection(selection: $constraints.equipment, effects: effects)
                InjuryToggleSection(selection: $constraints.injuryFlags, effects: effects)
                if let onEditSchedule {
                    Section {
                        Button("Change the schedule", action: onEditSchedule)
                    } footer: {
                        Text("Days and session length come from the schedule.")
                    }
                }
                if edits > 0 {
                    Section {
                        Label("Previewing again replaces your \(edits) swap\(edits == 1 ? "" : "s") on this draft.",
                              systemImage: "exclamationmark.triangle")
                            .font(.footnote).foregroundStyle(AppColor.warning)
                    }
                }
            }
            .task(id: constraints.trainingLevel) {
                effects = await appState.profileEffects(philosophyId: philosophyId, trackId: trackId,
                                                        level: constraints.trainingLevel)
            }
            .navigationTitle("Adjust")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Update preview") { onApply(constraints) }.fontWeight(.semibold)
                }
            }
        }
    }
}

#if DEBUG
/// `SIMCTL_CHILD_TC_PREVIEW=<philosophy id>` (and `TC_PREVIEW_WEEKS`, default
/// 8) opens Program ▸ Preview on launch with a draft built from the profile's
/// level, equipment, injuries and schedule — the builder's last step without
/// the taps the simulator cannot script (`ROUTE='trainingcompanion://program'`).
/// `TC_PREVIEW_LEVEL`, `TC_PREVIEW_DAYS` and `TC_PREVIEW_EQUIPMENT` (comma
/// separated) override the profile's level, days and equipment (a scaled
/// level, a method that needs more days or kit than the profile has);
/// `TC_PREVIEW_INJURIES` (comma separated flag ids), `TC_PREVIEW_MINUTES` and
/// `TC_PREVIEW_TRACK` reach a refusal of every cause the same way, and
/// `TC_PREVIEW_FIT=compress` a draft compressed into `TC_PREVIEW_DAYS`. An empty
/// `TC_PREVIEW_EQUIPMENT=` is no equipment.
enum ProgramPreviewDebugLaunch {
    @MainActor
    static func draft(appState: AppState,
                      environment: [String: String] = ProcessInfo.processInfo.environment) async -> PreviewDraft? {
        guard let id = environment["TC_PREVIEW"], !id.isEmpty, let api = appState.api else { return nil }
        await appState.loadProfile()   // the launch may not have read it yet
        let p = appState.profile
        var c = GenerateConstraints()
        c.trainingLevel = environment["TC_PREVIEW_LEVEL"] ?? p.trainingLevel
        c.equipment = environment["TC_PREVIEW_EQUIPMENT"].map { $0.split(separator: ",").map(String.init) } ?? p.equipment
        c.injuryFlags = environment["TC_PREVIEW_INJURIES"].map { $0.split(separator: ",").map(String.init) } ?? p.injuryFlags
        c.daysPerWeek = Int(environment["TC_PREVIEW_DAYS"] ?? "")
            ?? ProgramConstraintsDiff.daysPerWeek(p.weeklySchedule) ?? 3
        c.sessionTimeMinutes = Int(environment["TC_PREVIEW_MINUTES"] ?? "") ?? 75
        c.trackId = environment["TC_PREVIEW_TRACK"]
        c.scheduleFit = environment["TC_PREVIEW_FIT"]      // "compress"
        let request = GenerateProgramRequest(philosophyId: id, constraints: c,
                                             numWeeks: Int(environment["TC_PREVIEW_WEEKS"] ?? "") ?? 8,
                                             startDate: nil, eventDate: nil)
        guard let draft = try? await api.generateProgramPreview(request) else { return nil }
        return PreviewDraft(request: request, draft: draft)
    }
}
#endif
