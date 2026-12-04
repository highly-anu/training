import Combine
import Foundation
import UIKit
import WatchConnectivity

/// A watch's workout, followed on the phone (design-system §6.70,
/// docs/watch.md): when the Apple Watch or the Garmin starts a session, the
/// phone shows the same step and clocks. The watch stays the one that runs
/// and records it; the phone plays each state the watch sends
/// (`LiveWorkout`) on an engine of its own, which counts the seconds between
/// two states and logs nothing.
///
/// The Apple Watch sends its state straight to the phone (WatchConnectivity,
/// which wakes the app) and takes the phone's Pause and Resume. The Garmin
/// sends its state to the server; the phone reads it there while the app is
/// open, and can only watch.
@MainActor
final class WorkoutFollower: ObservableObject {
    static let shared = WorkoutFollower()

    /// The follower's own engine: silent, and never uploaded.
    let engine = WorkoutSessionState()
    @Published private(set) var live: LiveWorkout?
    @Published private(set) var session: WatchSession?
    /// A Pause or Resume on its way to the watch.
    @Published private(set) var sending = false
    /// The last Pause or Resume did not reach the watch.
    @Published private(set) var commandFailed = false

    /// Set by SyncManager with the signed-in client.
    var api: APIClient?

    private var clock: Timer?
    private var poll: Task<Void, Never>?
    private var active = false
    private var bag = Set<AnyCancellable>()
    private var drawnKey: String?

    /// How often the server is asked: while a Garmin's workout is followed,
    /// and while the app is open with none (a Garmin may start one).
    static let followEvery: TimeInterval = 5
    static let lookEvery: TimeInterval = 20

    private init() {
        engine.muted = true
        engine.objectWillChange
            .sink { [weak self] _ in self?.objectWillChange.send() }
            .store(in: &bag)
        // A move of the follower's own clock (a rest over, a new round)
        // redraws the Live Activity, as the player's does.
        engine.$phase
            .removeDuplicates()
            .dropFirst()
            .sink { [weak self] _ in Task { @MainActor in self?.redrawLockScreen() } }
            .store(in: &bag)
    }

    var isFollowing: Bool { live != nil && session != nil }

    /// "Step 4 of 9 · on Apple Watch", for the tab bar's accessory.
    var progressText: String {
        guard let live, let session else { return "" }
        let steps = session.exercises.indices.filter { !WatchSteps.isFolded(session, $0) }
        let index = min(engine.phase.exerciseIndex ?? live.step, max(0, session.exercises.count - 1))
        let place = (steps.firstIndex(of: index) ?? max(0, steps.count - 1)) + 1
        return "\(live.isPaused ? "Paused · " : "")Step \(place) of \(max(1, steps.count)) · on \(live.deviceName)"
    }

    // MARK: - A state arrives

    /// Whether a state is worth following: not ended, not hours old, and no
    /// older than the one already followed for the same workout. Pure, for
    /// the tests.
    nonisolated static func accepts(_ new: LiveWorkout, over current: LiveWorkout?, now: Date) -> Bool {
        guard let at = new.moment, now.timeIntervalSince(at) < 4 * 3600 else { return false }
        if let current, current.sessionId == new.sessionId, current.startedAt == new.startedAt,
           let was = current.moment, at < was {
            return false
        }
        return true
    }

    /// A watch's state, from the Apple Watch or the server. The phone's own
    /// workout (the player's, kept above the tab bar) is never replaced.
    func receive(_ new: LiveWorkout, now: Date = Date()) async {
        if new.isEnded {
            if let live, live.sessionId == new.sessionId, live.startedAt == new.startedAt { stop() }
            return
        }
        if let kept = KeptWorkout.shared.record, !kept.finished { return }
        guard Self.accepts(new, over: live, now: now) else { return }
        if session?.sessionId != new.sessionId || live?.date != new.date {
            guard let found = await loadSession(new) else {
                AppLogger.logFromBackground("Follow: no session \(new.sessionId) on \(new.date) to follow")
                return
            }
            session = found
        }
        guard let session else { return }
        engine.follow(new, session: session, now: now)
        let cadenceChanged = live?.source != new.source
        live = new
        if cadenceChanged { restartPoll() }
        commandFailed = false
        startClock()
        redrawLockScreen(force: true)
    }

    private func loadSession(_ live: LiveWorkout) async -> WatchSession? {
        guard let api, let data = try? await api.fetchWatchDay(date: live.date),
              let day = try? JSONDecoder().decode(WatchDay.self, from: data) else { return nil }
        let all = (day.sessions ?? []) + (day.days ?? []).flatMap(\.sessions)
        return all.first { $0.sessionId == live.sessionId }
    }

    /// The watch's workout is over, or nobody knows of it any more.
    func stop() {
        guard live != nil || session != nil else { return }
        let hadActivity = live?.takesCommands == true
        live = nil
        session = nil
        sending = false
        commandFailed = false
        drawnKey = nil
        clock?.invalidate()
        clock = nil
        engine.reset()
        // Never the phone's own workout's Live Activity.
        if hadActivity, KeptWorkout.shared.record == nil { WorkoutLockScreen.shared.end() }
        restartPoll()
    }

    // MARK: - The clock between two states

    private func startClock() {
        guard clock == nil else { return }
        let t = Timer(timeInterval: 0.25, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.engine.catchUp(to: Date()) }
        }
        RunLoop.main.add(t, forMode: .common)
        clock = t
    }

    /// The Live Activity for a workout whose watch tells the phone of every
    /// move even while the app is behind the Lock Screen (the Apple Watch).
    /// A Garmin's is read only while the app is open, so it gets none: it
    /// would stand still on the Lock Screen.
    private func redrawLockScreen(force: Bool = false) {
        guard let live, live.takesCommands, let session, KeptWorkout.shared.record == nil else { return }
        let key = engine.phaseKey + (engine.isPaused ? ":paused" : "")
        guard force || key != drawnKey else { return }
        drawnKey = key
        WorkoutLockScreen.shared.update(engine: engine, session: session, title: session.archetypeName,
                                        following: live)
    }

    // MARK: - Asking where a workout stands

    /// The app came to the front (or went): ask the Apple Watch and the
    /// server whether a workout is running, and keep asking the server.
    func setActive(_ isActive: Bool) {
        active = isActive
        if isActive {
            if isFollowing { engine.catchUp(to: Date()) }
            Task { await refresh() }
        }
        restartPoll()
    }

    func refresh() async {
        askWatch()
        await pollServer()
    }

    /// The Apple Watch answers with its state, or with nothing when no
    /// workout runs — which ends a follow of one it was running.
    private func askWatch() {
        guard WCSession.isSupported(), WCSession.default.activationState == .activated,
              WCSession.default.isReachable else { return }
        WCSession.default.sendMessage(["type": LiveWorkoutMessage.request], replyHandler: { reply in
            let answer = LiveWorkoutMessage.live(from: reply)
            Task { @MainActor in
                if let answer { await WorkoutFollower.shared.receive(answer) }
                else if WorkoutFollower.shared.live?.source == LiveWorkout.appleWatch { WorkoutFollower.shared.stop() }
            }
        }, errorHandler: { _ in })
    }

    private func restartPoll() {
        poll?.cancel()
        poll = nil
        // An Apple Watch's workout comes by itself; only the server is asked.
        guard active, live?.source != LiveWorkout.appleWatch else { return }
        let every = live == nil ? Self.lookEvery : Self.followEvery
        poll = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: UInt64(every * 1_000_000_000))
                guard !Task.isCancelled, let self else { return }
                let before = self.live?.source
                await self.pollServer()
                if before != self.live?.source { return }   // a new cadence: restarted below
            }
        }
    }

    /// The Garmin's state as the server has it: "none" ends a follow of a
    /// Garmin's workout; no answer at all (offline) changes nothing.
    private func pollServer() async {
        guard let api else { return }
        do {
            let answer = try await api.fetchLiveWorkout()
            if let answer {
                await receive(answer)
            } else if live?.source == LiveWorkout.garmin {
                stop()
            }
        } catch {
            // Offline for a moment: the engine counts on; ask again.
        }
    }

    // MARK: - Pause and Resume, on the watch

    func togglePause() {
        guard let live, live.takesCommands, !sending else { return }
        let command: LiveWorkoutMessage.Command = engine.isPaused ? .resume : .pause
        guard WCSession.default.isReachable else { commandFailed = true; return }
        sending = true
        commandFailed = false
        WCSession.default.sendMessage(LiveWorkoutMessage.message(command), replyHandler: { reply in
            let answer = LiveWorkoutMessage.live(from: reply)
            Task { @MainActor in
                let follower = WorkoutFollower.shared
                follower.sending = false
                if let answer { await follower.receive(answer) } else { follower.stop() }
            }
        }, errorHandler: { _ in
            Task { @MainActor in
                WorkoutFollower.shared.sending = false
                WorkoutFollower.shared.commandFailed = true
            }
        })
    }
}
