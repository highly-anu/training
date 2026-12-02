import SwiftUI

/// Add a session to today or a later day (design-system §6.69): describe it
/// and have it written, or pick one from every method's library — both on the
/// profile's equipment, injuries and level, changeable for this one session.
/// The server says what fits and why not (`AddOptions`); the session is pushed
/// in full before anything is saved (`SessionPreviewView`).
struct AddSessionSheet: View {
    enum Tab: AppSubTab {
        case describe, library
        var label: String { self == .describe ? "Describe" : "Library" }
    }

    /// What is shown in full before it is added.
    private struct Pending {
        var session: ProgramSession
        /// The hand-built draft a written session was read from; nil for a library one.
        var draft: JSONValue?
    }

    let api: APIClient
    let weekIndex: Int
    let dayName: String

    @EnvironmentObject var appState: AppState
    @Environment(\.dismiss) private var dismiss

    @State private var options: AddOptions?
    @State private var loadError: String?
    /// This session's settings as edited; nil until the first answer.
    @State private var settings: AddSettings?
    @State private var tab: Tab?
    @State private var filter = AddLibraryFilter()
    @State private var words = ""
    @State private var intensity = "any"
    @State private var tried = false
    @State private var pending: Pending?
    @State private var showPreview = false
    @State private var showSettings = false
    @State private var isWorking = false
    @State private var pickedId: String?
    @State private var error: String?
    @State private var composeState: ComposeState?
    @State private var askingChange = false
    @State private var feedback = ""
    @State private var isKeeping = false
    @State private var kept = false

    private var compose: ComposeState? { composeState ?? options?.compose }
    private var describeOffered: Bool { AddSessionWords.describeOffered(compose) }
    private var shownTab: Tab { describeOffered ? (tab ?? .describe) : .library }
    private var unavailable: String? { AddSessionWords.unavailable(compose) }
    private var week: ProgramWeek? { appState.serverProgram?.currentProgram?.weeks[safe: weekIndex] }
    private var mayKeep: Bool { appState.methods.map { $0.reason != "not_enabled" } ?? false }

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("Add a Session")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                }
                .navigationDestination(isPresented: $showSettings) {
                    if let base = options?.profile {
                        AddSessionSettingsView(settings: Binding(get: { settings ?? base }, set: { settings = $0 }),
                                               profile: base, assumed: options?.assumed ?? [])
                    }
                }
                .navigationDestination(isPresented: $showPreview) { previewScreen }
        }
        // Asked again whenever this session's settings change; the last answer stays up meanwhile.
        .task(id: settings) { await load() }
        .task {
            await appState.loadInjuryFlagsIfNeeded()
            if appState.methods == nil { _ = await appState.loadMethods() }
            #if DEBUG
            if let start = AddSessionDebugLaunch.tab { tab = start }
            if AddSessionDebugLaunch.opensSettings { showSettings = true }
            #endif
        }
    }

    @ViewBuilder
    private var content: some View {
        if let options {
            VStack(spacing: 0) {
                if describeOffered {
                    AppSubTabPicker(selection: Binding(get: { shownTab }, set: { tab = $0 }))
                    Divider()
                }
                if shownTab == .describe { describeTab(options) } else { libraryTab(options) }
            }
        } else if let loadError {
            AppFailedState(title: "Could not load what you can add", message: loadError) { await load() }
        } else {
            AppLoadingState(shape: .list, label: "Loading what you can add")
        }
    }

    // MARK: - Settings row

    private func settingsSection(_ options: AddOptions) -> some View {
        Section {
            Button { showSettings = true } label: {
                HStack(spacing: AppMetrics.gapSmall) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(AddSessionWords.summary(settings ?? options.constraints,
                                                     equipment: equipmentLabel, injury: injuryLabel))
                            .foregroundStyle(.primary)
                        Text(options.differs.isEmpty ? "From your profile" : "Changed for this session")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    Spacer(minLength: 0)
                    Image(systemName: "chevron.right").font(.footnote.weight(.semibold))
                        .foregroundStyle(.tertiary).accessibilityHidden(true)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityHint("Change the length, level, equipment and injuries for this session")
        } header: {
            Text("For This Session")
        }
    }

    private func equipmentLabel(_ id: String) -> String {
        (EquipmentItem.all + appState.servedEquipment).first { $0.id == id }?.label
            ?? id.replacingOccurrences(of: "_", with: " ").capitalized
    }

    private func injuryLabel(_ id: String) -> String {
        appState.injuryFlagDefs.first { $0.id == id }?.name
            ?? appState.profile.customInjuryFlags.first { $0.id == id }?.description
            ?? id.replacingOccurrences(of: "_", with: " ").capitalized
    }

    // MARK: - Describe

    private func describeTab(_ options: AddOptions) -> some View {
        Form {
            Section {
                AppLongTextField(prompt: "What to work on, how hard, anything to avoid", text: $words,
                                 lines: 3...6, label: "What do you want to do?")
                if tried, let problem = AddSessionWords.descriptionProblem(words) {
                    Label(problem, systemImage: "exclamationmark.triangle")
                        .font(.footnote).foregroundStyle(AppColor.warning)
                }
            } header: {
                Text(dayName)
            } footer: {
                Text([AddSessionWords.extra, options.day.text].compactMap { $0 }.joined(separator: " "))
            }

            Section("Or Start From") {
                ForEach(AddSessionWords.examples(loaded: options.day.regions,
                                                 minutes: (settings ?? options.constraints).sessionTimeMinutes),
                        id: \.self) { example in
                    Button { words = example } label: {
                        Text(example).foregroundStyle(.primary).frame(maxWidth: .infinity, alignment: .leading)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }

            Section {
                Picker("How Hard", selection: $intensity) {
                    Text("As the words say").tag("any")
                    ForEach(AddSessionWords.intensities, id: \.self) { Text($0.capitalized).tag($0) }
                }
            }

            settingsSection(options)

            Section {
                if let text = unavailable ?? error {
                    Label(text, systemImage: "exclamationmark.triangle")
                        .font(.footnote).foregroundStyle(AppColor.warning)
                }
            } footer: {
                Text("Written from the exercises your equipment, injuries and level allow, then checked and loaded by the app. You see it in full before it is added."
                     + (unavailable == nil ? (compose.map { " \($0.remaining) of \($0.daily) left today." } ?? "") : ""))
            }
        }
        .appActionBar {
            Button { Task { await write() } } label: {
                HStack(spacing: 6) {
                    if isWorking { ProgressView().controlSize(.small) } else { Image(systemName: "sparkles") }
                    Text(isWorking ? "Writing…" : "Write the Session").fontWeight(.semibold)
                }
                .frame(maxWidth: .infinity)
            }
            .appButton(.primary)
            .disabled(isWorking || unavailable != nil)
        }
    }

    // MARK: - Library

    private func libraryTab(_ options: AddOptions) -> some View {
        let shown = filter.apply(options.sessions)
        return List {
            Section {
                Picker("Kind", selection: $filter.kind) {
                    Text("Every kind").tag(String?.none)
                    ForEach(options.kinds.filter { $0.count > 0 || !filter.onlyFits }) { kind in
                        Text("\(ModalityStyle.label(for: kind.modality)) · \(kind.count)").tag(String?.some(kind.modality))
                    }
                }
                Picker("Method", selection: $filter.package) {
                    Text("Every method").tag("all")
                    if options.packages.contains(where: \.inProgram) { Text("This program").tag("program") }
                    if options.packages.contains(where: \.yours) { Text("Your methods").tag("yours") }
                    ForEach(options.packages) { p in Text("\(p.name ?? p.id) · \(p.count)").tag(p.id) }
                }
                Toggle("Only What Fits", isOn: $filter.onlyFits)
                // One of the sessions shown, at random. A row, not the action
                // bar: the search field already floats at the foot of this list.
                Button { surprise(shown) } label: { Label("Surprise Me", systemImage: "shuffle") }
                    .disabled(isWorking || !shown.contains(where: \.fits))
            } footer: {
                if !describeOffered {
                    Text([dayName + ".", AddSessionWords.extra, options.day.text].compactMap { $0 }.joined(separator: " "))
                }
            }

            settingsSection(options)

            Section {
                if shown.isEmpty {
                    Text(filter.onlyFits
                         ? "Nothing matches. Turn off Only What Fits to see what your settings rule out, and why."
                         : "Nothing matches. Try another kind or method.")
                        .foregroundStyle(.secondary)
                }
                ForEach(shown) { row in libraryRow(row, in: options) }
            } header: {
                Text("\(shown.count) \(shown.count == 1 ? "Session" : "Sessions")")
            } footer: {
                if let error { Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(AppColor.warning) }
            }
        }
        .listStyle(.insetGrouped)
        .searchable(text: $filter.query, placement: .navigationBarDrawer(displayMode: .always),
                    prompt: "Search sessions and methods")
        .autocorrectionDisabled()
    }

    @ViewBuilder
    private func libraryRow(_ row: AddCandidate, in options: AddOptions) -> some View {
        Button { Task { await pick(row) } } label: {
            HStack(alignment: .top, spacing: 12) {
                Image(symbol: SessionIcon.symbol(icon: row.icon, modality: row.modality))
                    .foregroundStyle(ModalityStyle.color(for: row.modality))
                    .font(.title3).frame(width: 28)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(row.name).fontWeight(.medium).foregroundStyle(row.fits ? .primary : .secondary)
                    Text([ModalityStyle.label(for: row.modality), row.packageName].compactMap { $0 }.joined(separator: " · "))
                        .font(.caption).foregroundStyle(.secondary)
                    if let reason = row.reason {
                        Label(reason.text, systemImage: "exclamationmark.triangle.fill")
                            .font(.caption).foregroundStyle(AppColor.warning)
                    }
                    if let why = row.why { Text(why).font(.caption).foregroundStyle(.secondary) }
                }
                Spacer(minLength: 0)
                if pickedId == row.id && isWorking {
                    ProgressView().controlSize(.small)
                } else if let minutes = row.minutes {
                    Text("\(minutes) min").font(.caption).monospacedDigit().foregroundStyle(.secondary)
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(isWorking || !row.fits)
        .accessibilityElement(children: .combine)
        // The server's fix for a session the settings rule out, applied to this session only.
        if let fix = row.reason?.fix {
            Button {
                AppHaptics.light()
                settings = (settings ?? options.constraints).applying(fix.patch)
            } label: {
                Label(fix.text, systemImage: "plus")
            }
        }
    }

    // MARK: - Preview

    @ViewBuilder
    private var previewScreen: some View {
        if let pending {
            let written = pending.draft != nil
            SessionPreviewView(
                session: pending.session,
                confirmTitle: "Add Session",
                note: AddSessionWords.extra,
                onSearchAgain: {
                    error = nil
                    if written { Task { await write(previous: .init(draft: pending.draft!)) } }
                    else { surprise(filter.apply(options?.sessions ?? [])) }
                },
                searchAgainTitle: "Another",
                isSearching: isWorking,
                error: error,
                onChange: written ? { feedback = ""; askingChange = true } : nil,
                onKeep: written && mayKeep ? { Task { await keep(pending.draft!) } } : nil,
                isKeeping: isKeeping,
                kept: kept,
                onConfirm: {
                    appState.addSession(weekIndex: weekIndex, day: dayName, session: pending.session)
                    dismiss()
                })
            .alert("What should change?", isPresented: $askingChange) {
                TextField("Fewer movements, no jumping", text: $feedback)
                Button("Cancel", role: .cancel) {}
                Button("Write It Again") {
                    let text = feedback.trimmingCharacters(in: .whitespacesAndNewlines)
                    guard !text.isEmpty, let draft = pending.draft else { return }
                    Task { await write(previous: .init(draft: draft, feedback: text)) }
                }
            }
        }
    }

    // MARK: - Work

    private func load() async {
        // A change of settings waits a moment: toggles come in runs.
        if options != nil { try? await Task.sleep(for: .milliseconds(300)) }
        if Task.isCancelled { return }
        var request = AddOptionsRequest(weekIndex: weekIndex, day: dayName, phase: week?.phase,
                                        weekInPhase: week?.weekInPhase)
        if let settings, let base = options?.profile { request.overrides = settings.overrides(from: base) }
        do {
            let answer = try await api.addOptions(request)
            if Task.isCancelled { return }
            options = answer
            loadError = nil
            if settings == nil { settings = answer.constraints }
        } catch is CancellationError {
        } catch {
            if options == nil { loadError = AddSessionWords.message(error, fallback: "Check your connection and try again.") }
        }
    }

    private func pick(_ row: AddCandidate) async {
        guard let current = settings ?? options?.constraints, !isWorking else { return }
        pickedId = row.id
        error = nil
        isWorking = true
        defer { isWorking = false }
        var request = GenerateSessionRequest(
            primarySources: [], modality: row.modality, phase: week?.phase ?? "base",
            weekInPhase: week?.weekInPhase ?? 1, isDeload: false,
            constraints: GenerateSessionConstraints(current), archetypeId: row.id)
        request.add = true
        do {
            pending = Pending(session: try await api.generateSession(request), draft: nil)
            kept = false
            showPreview = true
        } catch {
            self.error = AddSessionWords.message(error, fallback: "That session could not be filled. Pick another.")
        }
    }

    /// One of the sessions shown, at random: another than the one in front.
    private func surprise(_ shown: [AddCandidate]) {
        let pool = shown.filter { $0.fits && $0.id != pending?.session.archetype?.id }
        let within = pool.filter { !$0.long }
        guard let row = (within.isEmpty ? pool : within).randomElement() else { return }
        Task { await pick(row) }
    }

    private func write(previous: ComposeRequest.Previous? = nil) async {
        tried = true
        guard AddSessionWords.descriptionProblem(words) == nil, unavailable == nil, !isWorking else { return }
        error = nil
        isWorking = true
        defer { isWorking = false }
        var request = ComposeRequest(description: words.trimmingCharacters(in: .whitespacesAndNewlines),
                                     intensity: intensity == "any" ? nil : intensity,
                                     weekIndex: weekIndex, day: dayName, phase: week?.phase, previous: previous)
        if let settings, let base = options?.profile { request.overrides = settings.overrides(from: base) }
        do {
            switch try await api.composeSession(request) {
            case .composed(let answer):
                composeState = answer.compose
                pending = Pending(session: answer.session, draft: answer.draft)
                kept = false
                showPreview = true
            case .refused(let text, let state):
                if let state { composeState = state }
                error = text
            }
        } catch {
            self.error = AddSessionWords.message(error, fallback: "That session could not be written. Try again.")
        }
    }

    private func keep(_ draft: JSONValue) async {
        isKeeping = true
        defer { isKeeping = false }
        do {
            if let refusal = try await api.keepSession(draft: draft) { error = refusal } else { kept = true }
        } catch {
            self.error = AddSessionWords.message(error, fallback: "The session could not be kept. Try again.")
        }
    }
}

/// This session's settings (design-system §6.69): the profile's, changed for
/// this session only. Pushed inside `AddSessionSheet`; nothing here saves the profile.
struct AddSessionSettingsView: View {
    @Binding var settings: AddSettings
    let profile: AddSettings
    let assumed: [AddOptions.Assumed]

    private var minuteChoices: [Int] {
        (AddSessionWords.minuteChoices + [settings.sessionTimeMinutes]).reduce(into: [Int]()) {
            if !$0.contains($1) { $0.append($1) }
        }.sorted()
    }

    var body: some View {
        Form {
            Section {
                Picker("Length", selection: $settings.sessionTimeMinutes) {
                    ForEach(minuteChoices, id: \.self) { Text("\($0) min").tag($0) }
                }
                Picker("Level", selection: $settings.trainingLevel) {
                    ForEach(ClientVocab.trainingLevels, id: \.self) { Text($0.capitalized).tag($0) }
                }
                Picker("Today You Feel", selection: $settings.fatigueState) {
                    ForEach(AddSessionWords.fatigue, id: \.id) { Text($0.label).tag($0.id) }
                }
            } footer: {
                Text("Only this session. Your profile stays as it is.")
            }
            EquipmentToggleSection(selection: $settings.equipment, title: "Equipment for This Session")
            InjuryToggleSection(selection: $settings.injuryFlags, title: "Injuries for This Session")
            if !assumed.isEmpty {
                Section("Assumed") {
                    ForEach(assumed) { Text($0.text).font(.footnote).foregroundStyle(.secondary) }
                }
            }
            Section {
                Button("Reset to Profile") { settings = profile }
                    .disabled(settings == profile)
            }
        }
        .navigationTitle("For This Session")
        .navigationBarTitleDisplayMode(.inline)
    }
}

#if DEBUG
/// `SIMCTL_CHILD_TC_ADD=<week index>-<Day>[:describe|library|settings]` opens
/// that day's Add Session sheet on launch (the "…" menu reads it), on a tab or
/// on the settings screen.
enum AddSessionDebugLaunch {
    private static let parts = (ProcessInfo.processInfo.environment["TC_ADD"] ?? "").split(separator: ":").map(String.init)
    static var day: String? { parts.first }
    static var tab: AddSessionSheet.Tab? {
        switch parts[safe: 1] {
        case "describe": return .describe
        case "library", "settings": return .library
        default: return nil
        }
    }
    static var opensSettings: Bool { parts[safe: 1] == "settings" }
}
#endif
