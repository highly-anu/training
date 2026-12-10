import Combine
import Foundation
import UIKit

/// The phone's workout player (design-system §6.44): any session of the
/// program, step by step, on the engine the Apple Watch runs
/// (WorkoutSessionState), drawn from the screens the server writes for both
/// watches. The athlete records with a band; the phone shows what to do,
/// times it, and logs what was done.
///
/// The clock is the wall clock: the phone may lock, or the app go to the
/// background, so a second is never counted by a timer that might not fire —
/// on every tick, and on coming back, the engine catches up to the time it
/// is (`catchUp`). What it was doing is saved as it goes (ActiveWorkoutStore),
/// so a workout outlives the app.
@MainActor
final class WorkoutPlayerModel: ObservableObject {

    /// The session to run: where it sits in the program and on which day.
    struct Target: Codable, Equatable, Identifiable {
        var id: String { sessionKey }
        let sessionKey: String
        /// The day it falls on (yyyy-MM-dd), what `today-session?date=` reads.
        let date: String
        let title: String
    }

    enum LoadState: Equatable {
        case loading, ready, failed(String)
    }

    let target: Target
    let engine = WorkoutSessionState()
    @Published private(set) var loadState: LoadState = .loading
    @Published private(set) var session: WatchSession?
    /// Started: the first step is up and the clock runs.
    @Published private(set) var startedAt: Date?
    /// The athlete ended it: the completion screen is up.
    @Published var finished = false
    @Published var notes = ""
    @Published private(set) var saving = false

    private var timer: Timer?
    private var bag = Set<AnyCancellable>()

    /// The player for a target, carrying on where the kept workout stopped
    /// when it is this one (ActiveWorkoutStore).
    static func resumingIfKept(_ target: Target) -> WorkoutPlayerModel {
        let player = WorkoutPlayerModel(target: target)
        if let kept = ActiveWorkoutStore.load(),
           kept.target.sessionKey == target.sessionKey, kept.target.date == target.date {
            player.resume(kept)
        }
        return player
    }

    init(target: Target) {
        self.target = target
        engine.cues = PhoneCueOutput.shared
        // Every move of the engine re-draws the player, is said aloud with
        // Voice on, and is saved. A move is a change of step, set, round or
        // rest (`phaseKey`), never a second of its clock: the phase carries
        // its seconds, and handling each one made a return from a long lock
        // thousands of saves and forecasts (`phaseChanged`).
        engine.objectWillChange
            .sink { [weak self] _ in self?.objectWillChange.send() }
            .store(in: &bag)
        engine.$phase
            .removeDuplicates()
            .dropFirst()
            .sink { [weak self] _ in
                Task { @MainActor in self?.phaseChanged() }
            }
            .store(in: &bag)
    }

    // MARK: - Loading

    /// The session as the server words it for the watches, on its own day;
    /// without the server, the stored program's (`PlayerFallback`), which has
    /// no last times.
    func load(api: APIClient?, fallback: ProgramSession?) async {
        loadState = .loading
        if let api, let data = try? await api.fetchWatchDay(date: target.date),
           let day = try? JSONDecoder().decode(WatchDay.self, from: data),
           let found = day.sessions?.first(where: { $0.sessionId == target.sessionKey }) {
            session = found
            loadState = .ready
            return
        }
        if let fallback, let built = PlayerFallback.session(fallback, key: target.sessionKey) {
            session = built
            loadState = .ready
            return
        }
        loadState = .failed("The workout could not be loaded. Check the connection and try again.")
    }

    // MARK: - Running

    func begin() {
        guard let session, startedAt == nil else { return }
        let now = Date()
        startedAt = now
        engine.startSession(session)
        engine.lastTickAt = now
        startClock()
        save()
        WorkoutRemote.player = self
    }

    /// A workout the store kept, back where it was and caught up to now.
    func resume(_ record: ActiveWorkoutStore.Record) {
        session = record.session
        loadState = .ready
        startedAt = record.startedAt
        notes = record.notes
        engine.restore(record.snapshot, session: record.session)
        finished = record.finished
        WorkoutRemote.player = self
        if !finished {
            engine.muted = true
            engine.catchUp(to: Date())
            engine.muted = false
            if isPastLastStep {
                // Saved after the last step (by a build that drew it again):
                // the end screen.
                finish()
                finished = true
            } else {
                startClock()
            }
        }
    }

    /// Every step behind the athlete: the engine's step is past the session's last.
    var isPastLastStep: Bool {
        guard let count = session?.exercises.count, let i = engine.phase.exerciseIndex else { return false }
        return i >= count
    }

    private func startClock() {
        timer?.invalidate()
        // Four looks a second: a second shows within a quarter of one of
        // passing, however late a fire is (catchUp counts whole seconds).
        let t = Timer(timeInterval: 0.25, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.engine.catchUp(to: Date()) }
        }
        RunLoop.main.add(t, forMode: .common)
        timer = t
        UIApplication.shared.isIdleTimerDisabled = true
    }

    private func stopClock() {
        timer?.invalidate()
        timer = nil
        UIApplication.shared.isIdleTimerDisabled = false
    }

    /// Pause, or Resume: every clock of the workout held where it stands.
    func togglePause() {
        guard startedAt != nil, !finished else { return }
        engine.catchUp(to: Date())
        engine.isPaused ? engine.resumeWorkout() : engine.pauseWorkout()
        save()
        WorkoutLockScreen.shared.update(self)
    }

    /// Back in the foreground: the seconds the phone was away, caught up
    /// silently; the moment it is now sounds once.
    func cameToForeground() {
        guard startedAt != nil, !finished else { return }
        engine.catchUp(to: Date())
        WorkoutLockScreen.shared.cancelCues()
        startClock()
    }

    /// To the background: the clock's moments ahead become notifications and
    /// the Live Activity's countdown (WorkoutLockScreen).
    func wentToBackground() {
        guard startedAt != nil, !finished else { return }
        save()
        WorkoutLockScreen.shared.scheduleCues(engine.forecast(), session: target.title)
        WorkoutLockScreen.shared.update(self)
    }

    /// How many moves of the engine were handled (the tests count them).
    private(set) var movesHandled = 0
    /// The move handled last, so a second of the same step is not one.
    private var handledKey: String?

    private func phaseChanged() {
        guard startedAt != nil else { return }
        let key = engine.phaseKey
        guard key != handledKey else { return }
        handledKey = key
        movesHandled += 1
        if engine.phase == .sessionComplete {
            finished = true
            stopClock()
        } else if isPastLastStep {
            // The engine moves past the last step once its last set, rest or
            // clock is done — where the watch shows Finish Session. The phone
            // drew the last step there again, from its first set.
            finish()
            return
        } else if !engine.muted {
            PhoneCueOutput.shared.announce(engine.cueText)
        }
        WorkoutLockScreen.shared.update(self)
        save()
    }

    /// A button of the Live Activity (WorkoutRemote), pressed while the app
    /// is behind the Lock Screen: the engine caught up to now, moved, and
    /// what the Lock Screen shows made again from where it stands.
    func remote(_ action: WorkoutActivityControl.Action) {
        guard let session, startedAt != nil, !finished else { return }
        engine.catchUp(to: Date())
        WorkoutRemote.apply(action, to: engine, session: session)
        save()
        WorkoutLockScreen.shared.scheduleCues(engine.forecast(), session: target.title)
        WorkoutLockScreen.shared.update(self)
    }

    /// End: the completion screen, where the results, notes and Save are.
    func finish() {
        // The clock up to this second, so the time and the last step's
        // window end now, not at the last tick.
        engine.catchUp(to: Date())
        engine.completeSession()
    }

    /// Jump to any step from the step list.
    func go(to index: Int) {
        guard let session, index < session.exercises.count else { return }
        engine.advance(to: index)
    }

    // MARK: - Saving the workout

    /// What the session produced, as the watches send it
    /// (WatchUpload.sessionLog), with each step's window by the wall clock —
    /// what lines it up with the band's heart rate once the band's workout
    /// links — and the notes.
    func sessionLog() -> [String: Any]? {
        guard let session, let startedAt else { return nil }
        let iso = ISO8601DateFormatter()
        let end = Date()
        let df = DateFormatter()
        df.dateFormat = "yyyy-MM-dd"
        let summary = WatchWorkoutSummary(
            sessionId: session.sessionId, date: target.date,
            startedAt: iso.string(from: startedAt), endedAt: iso.string(from: end),
            durationMinutes: max(1, engine.elapsedSeconds / 60), avgHR: nil, peakHR: nil,
            setLogs: engine.setLogs, exercisesCompleted: engine.completedExerciseIds.count,
            source: Self.source, hrSamples: nil, gpsTrack: nil, distanceMeters: nil,
            elevationGainMeters: nil, cadenceAvg: nil, paceSecsPerKm: nil,
            exerciseTimeline: engine.exerciseTimeline(startedAt: startedAt),
            outcomes: engine.outcomes.isEmpty ? nil : engine.outcomes,
            standardResults: engine.standardDecisions(session))
        var log = WatchUpload.sessionLog(summary: summary)
        log["notes"] = notes
        if let timeline = summary.exerciseTimeline,
           let data = try? JSONEncoder().encode(timeline),
           let json = try? JSONSerialization.jsonObject(with: data) {
            log["exerciseTimeline"] = json
        }
        if let uid = session.sessionUid { log["sessionUid"] = uid }
        return log
    }

    /// The log's source: the phone ran the steps.
    static let source = "phone"

    /// The Results answer (a test day) and the upload; the store is cleared
    /// once the server has it. False when the upload failed (the workout is
    /// kept, to try again).
    func save(decision: String?, appState: AppState) async -> Bool {
        engine.resultDecision = decision
        guard let log = sessionLog() else { return false }
        saving = true
        defer { saving = false }
        let ok = await appState.finishWorkout(sessionKey: target.sessionKey, sessionUid: session?.sessionUid, log: log)
        if ok {
            ActiveWorkoutStore.clear()
            WorkoutLockScreen.shared.end()
        } else {
            save()
        }
        return ok
    }

    /// Leave without saving anything.
    func discard() {
        stopClock()
        ActiveWorkoutStore.clear()
        WorkoutLockScreen.shared.end()
    }

    /// Leave, keeping the workout to resume (Today offers it).
    func leaveForLater() {
        save()
        stopClock()
        WorkoutLockScreen.shared.end()
    }

    private func save() {
        guard let session, let startedAt else { return }
        ActiveWorkoutStore.save(.init(target: target, session: session, startedAt: startedAt,
                                      snapshot: engine.snapshot(), finished: finished, notes: notes))
    }

    deinit {
        timer?.invalidate()
    }
}

/// The workout in progress, kept in Application Support so it outlives the
/// app: a relaunch offers it again above the tab bar (`KeptWorkout`).
@MainActor
enum ActiveWorkoutStore {
    struct Record: Codable {
        let target: WorkoutPlayerModel.Target
        let session: WatchSession
        let startedAt: Date
        let snapshot: WorkoutSessionState.Snapshot
        let finished: Bool
        let notes: String
    }

    private static var url: URL? {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first?
            .appendingPathComponent("active-workout.json")
    }

    static func save(_ record: Record) {
        guard let url, let data = try? JSONEncoder().encode(record) else { return }
        try? FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        try? data.write(to: url, options: .atomic)
        KeptWorkout.shared.record = record
    }

    /// The workout kept, unless it is more than a day old.
    static func load() -> Record? {
        guard let url, let data = try? Data(contentsOf: url),
              let record = try? JSONDecoder().decode(Record.self, from: data) else { return nil }
        guard Date().timeIntervalSince(record.startedAt) < 24 * 3600 else {
            // Only the file: `KeptWorkout` reads through here as it is made.
            try? FileManager.default.removeItem(at: url)
            return nil
        }
        return record
    }

    static func clear() {
        guard let url else { return }
        try? FileManager.default.removeItem(at: url)
        KeptWorkout.shared.record = nil
    }
}

/// The kept workout as the app sees it: what the tab bar's accessory shows
/// from any tab (design-system §6.45). The store writes it on every save and
/// clear, so no screen reads the file to find out.
@MainActor
final class KeptWorkout: ObservableObject {
    static let shared = KeptWorkout()
    @Published fileprivate(set) var record: ActiveWorkoutStore.Record?

    private init() { record = ActiveWorkoutStore.load() }

    /// After a day the store lets a workout go; ask again on coming back.
    func refresh() { record = ActiveWorkoutStore.load() }

    func discard() { ActiveWorkoutStore.clear() }
}

extension ActiveWorkoutStore.Record {
    /// "Step 4 of 9", or what is left to do with a finished one.
    var progressText: String {
        if finished { return "Finished · save it" }
        let count = session.exercises.count
        guard let index = snapshot.phase.exerciseIndex, count > 0 else {
            return "Started \(startedAt.formatted(date: .omitted, time: .shortened))"
        }
        return "Step \(min(index + 1, count)) of \(count)"
    }
}

/// A session built from the stored program when the server's day cannot be
/// read (no connection): the step data the watch payload carries, from the
/// program's own fields, and each step drawn with its slot type's screen.
enum PlayerFallback {
    static func session(_ s: ProgramSession, key: String) -> WatchSession? {
        let rows: [[String: Any]] = s.exercises.compactMap { ea in
            guard let ex = ea.exercise else { return nil }
            var e: [String: Any] = [
                "exerciseId": ex.id, "name": ex.name,
                "slotType": LoadFormat.resolvedSlotType(ea), "slotRole": ea.slotRole ?? "",
                "isMeta": ea.meta, "loadDescription": LoadFormat.describe(ea),
            ]
            let l = ea.load
            if let v = l.sets { e["sets"] = v }
            if let v = l.reps?.displayString { e["reps"] = v }
            if let v = l.weightKg { e["weightKg"] = v }
            if let v = l.targetRpe { e["targetRpe"] = v }
            if let v = l.durationMinutes { e["durationMinutes"] = v }
            if let v = l.timeMinutes { e["timeMinutes"] = v }
            if let v = l.targetRounds { e["targetRounds"] = v }
            if let v = l.holdSeconds { e["holdSeconds"] = v }
            if let v = l.distanceKm { e["distanceKm"] = v }
            if let v = l.zoneTarget { e["zoneTarget"] = v }
            if let v = ea.restSec { e["restSeconds"] = v }
            if let v = ea.loadNote { e["loadNote"] = v }
            if let v = ea.notes ?? ex.notes { e["coachingCue"] = v }
            for (key, wire) in [("work_sec", "workSec"), ("rest_sec", "intervalRestSec"),
                                ("reps_per_round", "repsPerRound"), ("switch_at_sec", "switchAtSec")] {
                if case .int(let n)? = l.extra[key] { e[wire] = n }
            }
            if case .bool(true)? = l.extra["each_side"] { e["eachSide"] = true }
            if case .array(let items)? = l.extra["rep_scheme"] {
                e["repScheme"] = items.compactMap { item -> Int? in if case .int(let n) = item { return n }; return nil }
            }
            if case .string(let v)? = ea.extra["parent_slot_role"] { e["parentSlotRole"] = v }
            if case .int(let n)? = l.extra["rest_after_sec"] { e["restAfterSec"] = n }
            // An AMRAP of one movement scored in reps counts down as a timed
            // step and asks for its reps at the end (watch_spec.step_type).
            if case .bool(true)? = l.extra["max_reps"] {
                e["slotType"] = "time_domain"
                e["logs"] = ["reps"]
            }
            if case .object(let rep)? = l.extra["repeat"] { e[WatchRepeats.key] = rep }
            return e
        }
        let exercises: [WatchExercise] = WatchRepeats.unroll(rows).compactMap { e in
            guard let data = try? JSONSerialization.data(withJSONObject: e) else { return nil }
            return try? JSONDecoder().decode(WatchExercise.self, from: data)
        }
        guard !exercises.isEmpty else { return nil }
        return WatchSession(sessionId: key, modalityId: s.modality, archetypeName: s.archetype?.name ?? s.modality,
                            estimatedMinutes: s.archetype?.durationEstimateMinutes ?? 45, isDeload: s.isDeload,
                            exercises: exercises, standInFor: s.standsInFor)
    }
}

/// Rounds of blocks written out as steps: the server's `src/repeats.unroll`,
/// for a session the player builds from the stored program (each step's load
/// carries its `repeat`). Change both; RepeatUnrollTests holds them to
/// `data/repeat_unroll_fixture.json`.
enum WatchRepeats {
    static let key = "_repeat"

    static func unroll(_ steps: [[String: Any]]) -> [[String: Any]] {
        var out: [[String: Any]] = []
        var i = 0
        func repeatOf(_ step: [String: Any]) -> [String: JSONValue]? {
            guard let rep = step[key] as? [String: JSONValue], case .string? = rep["id"] else { return nil }
            return rep
        }
        func int(_ v: JSONValue?) -> Int? { if case .int(let n)? = v { return n }; return nil }
        func id(_ rep: [String: JSONValue]) -> String { if case .string(let s)? = rep["id"] { return s }; return "" }
        while i < steps.count {
            guard let rep = repeatOf(steps[i]) else {
                var s = steps[i]; s.removeValue(forKey: key); out.append(s); i += 1; continue
            }
            var run: [[String: Any]] = []
            while i < steps.count, let r = repeatOf(steps[i]), id(r) == id(rep) { run.append(steps[i]); i += 1 }
            let rounds = max(1, int(rep["rounds"]) ?? 1)
            let forTime: Bool = { if case .bool(true)? = rep["for_time"] { return true }; return false }()
            // The rests on the round's last step that is not a piece's movement.
            let last = run.indices.last { ((run[$0]["parentSlotRole"] as? String) ?? "").isEmpty } ?? run.count - 1
            for r in 1...rounds {
                for (k, step) in run.enumerated() {
                    var s = step
                    s.removeValue(forKey: key)
                    if rounds > 1 || forTime {
                        let label = rounds <= 1 ? "For time" : "Round \(r) of \(rounds)"
                        s["focus"] = (s["focus"] as? String).map { "\(label) · \($0)" } ?? label
                    }
                    s["round"] = r
                    s["rounds"] = rounds
                    s["repeatId"] = id(rep)
                    if k == last, let rest = r < rounds ? int(rep["rest_sec"]) : int(rep["rest_after_sec"]), rest > 0 {
                        s["restAfterSec"] = rest
                    }
                    out.append(s)
                }
            }
        }
        return out
    }
}
