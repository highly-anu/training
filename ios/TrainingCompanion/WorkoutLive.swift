import Foundation

/// Where a watch's workout stands now, for the phone to follow (docs/watch.md,
/// src/live_workout.py — the same keys). The Apple Watch sends it to the phone
/// at each move; the Garmin sends it to the server, where the phone reads it.
/// It carries only what an engine cannot work out by itself: the step, the
/// sets and rounds done, what each running clock read, and when (`at`).
/// Between two states the phone's own engine counts the seconds on.
nonisolated struct LiveWorkout: Codable, Equatable {
    struct Interval: Codable, Equatable {
        var round: Int
        var work: Bool
        var leftSec: Int
    }

    static let running = "running", paused = "paused", ended = "ended"
    static let appleWatch = "apple_watch", garmin = "garmin"

    var sessionId: String
    /// The athlete's day the session is on (yyyy-MM-dd).
    var date: String
    var source: String
    var startedAt: String
    /// When this state was read (ISO 8601).
    var at: String
    var status: String
    /// The session's clock, which stands while paused.
    var elapsedSec: Int
    /// Index of the current step in the session's exercises.
    var step: Int
    var setsDone: Int? = nil
    var rounds: Int? = nil
    var sideIsLeft: Bool? = nil
    /// A rest between sets, or after the step's last (`restAdvances`).
    var resting: Bool? = nil
    var restLeftSec: Int? = nil
    var restTotalSec: Int? = nil
    var restAdvances: Bool? = nil
    /// Seconds on the step's own running clock, counted up; nil while that
    /// clock has not been started.
    var stepSec: Int? = nil
    /// An interval step that is running.
    var interval: Interval? = nil

    var isEnded: Bool { status == Self.ended }
    var isPaused: Bool { status == Self.paused }
    var moment: Date? { ISO8601DateFormatter().date(from: at) }

    /// Whether the phone can pause it: the Apple Watch hears the phone; the
    /// Garmin's state only comes through the server.
    var takesCommands: Bool { source == Self.appleWatch }

    /// "Apple Watch" or "Garmin": where it runs, in the athlete's words.
    var deviceName: String { source == Self.garmin ? "Garmin" : "Apple Watch" }

    /// Everything but the moment it was read: two states that differ only
    /// in `at` and the seconds that passed say the same thing.
    var moveKey: String {
        [sessionId, startedAt, status, "\(step)", "\(setsDone ?? 0)", "\(rounds ?? 0)", "\(sideIsLeft ?? true)",
         "\(resting ?? false)", "\(restTotalSec ?? 0)", "\(stepSec != nil)",
         interval.map { "\($0.round):\($0.work)" } ?? "-"].joined(separator: "|")
    }
}

/// The live state between the Apple Watch and the phone (WatchConnectivity):
/// the watch's state, the phone's Pause and Resume, and the phone asking
/// where a workout stands when it opens.
nonisolated enum LiveWorkoutMessage {
    static let state = "live_workout"
    static let command = "live_command"
    static let request = "live_request"

    enum Command: String {
        case pause, resume
    }

    static func message(_ live: LiveWorkout) -> [String: Any]? {
        guard let data = try? JSONEncoder().encode(live),
              let dict = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        return ["type": state, "live": dict]
    }

    static func live(from message: [String: Any]) -> LiveWorkout? {
        guard message["type"] as? String == state, let dict = message["live"] as? [String: Any],
              let data = try? JSONSerialization.data(withJSONObject: dict) else { return nil }
        return try? JSONDecoder().decode(LiveWorkout.self, from: data)
    }

    static func message(_ command: Command) -> [String: Any] {
        ["type": Self.command, "command": command.rawValue]
    }

    static func command(from message: [String: Any]) -> Command? {
        guard message["type"] as? String == command else { return nil }
        return (message["command"] as? String).flatMap(Command.init)
    }
}

extension WorkoutSessionState {

    /// The engine as a live state: what a follower needs to stand where this
    /// one does. nil before the start.
    func live(sessionId: String, date: String, source: String, startedAt: Date) -> LiveWorkout? {
        guard phase != .idle, let session else { return nil }
        let iso = ISO8601DateFormatter()
        var live = LiveWorkout(sessionId: sessionId, date: date, source: source,
                               startedAt: iso.string(from: startedAt), at: iso.string(from: now),
                               status: phase == .sessionComplete ? LiveWorkout.ended
                                   : isPaused ? LiveWorkout.paused : LiveWorkout.running,
                               elapsedSec: elapsedSeconds, step: phase.exerciseIndex ?? session.exercises.count)
        guard let index = phase.exerciseIndex, session.exercises.indices.contains(index) else { return live }
        let ex = session.exercises[index]
        live.setsDone = setLogs[ex.exerciseId]?.count ?? 0
        live.rounds = outcomes[ex.exerciseId]?.rounds
        live.sideIsLeft = sideIsLeft
        switch phase {
        case let .resting(_, _, left):
            live.resting = true
            live.restLeftSec = left
            live.restTotalSec = max(restTotalSec, left)
            live.restAdvances = restAdvances
        case let .timedWork(_, elapsed):
            live.stepSec = elapsed
        case let .emomInterval(_, round, isWork, left):
            live.interval = .init(round: round, work: isWork, leftSec: left)
        case let .amrapRunning(_, left):
            live.stepSec = max(0, (ex.timeMinutes ?? 0) * 60 - left)
        case .active:
            if let started = holdStartedAt ?? clockStarts[index] {
                live.stepSec = max(0, Int(now.timeIntervalSince(started)))
            }
        case .idle, .sessionComplete:
            break
        }
        return live
    }

    /// Stand where a live state says the watch's workout stood, then count
    /// on to `now`: the step, its sets and rounds, each clock from what it
    /// read at the state's moment. The engine is the follower's own — it
    /// logs nothing and sounds nothing — so the sets done are placeholders
    /// carrying the prescription, which is what the page reads off them.
    func follow(_ live: LiveWorkout, session: WatchSession, now: Date = Date()) {
        let wasMuted = muted
        muted = true
        defer { muted = wasMuted }
        reset()
        self.session = session
        let at = live.moment ?? now
        let count = session.exercises.count
        for i in 0..<min(max(0, live.step), count) where !WatchSteps.isFolded(session, i) {
            completedExerciseIds.insert(session.exercises[i].exerciseId)
        }
        guard !live.isEnded else {
            elapsedSeconds = live.elapsedSec
            phase = .sessionComplete
            return
        }
        let index = max(0, live.step)
        var starts: [Int: Date] = [:]
        var hold: Date? = nil
        var next: Phase = .active(exerciseIndex: index, setIndex: 0)
        if index < count {
            let ex = session.exercises[index]
            let screen = session.screen(for: ex)
            let sets = max(0, live.setsDone ?? 0)
            let reps = Int(ex.reps?.prefix { $0.isNumber } ?? "")
            setLogs[ex.exerciseId] = sets == 0 ? nil : (0..<sets).map {
                WatchSetLog(setIndex: $0, repsActual: reps, weightKg: ex.weightKg, rpe: nil, completed: true,
                            durationSeconds: nil, startOffset: nil, endOffset: nil)
            }
            if let rounds = live.rounds, rounds > 0 { recordOutcome(ex.exerciseId, rounds: rounds) }
            let clockStart = live.stepSec.map { at.addingTimeInterval(-TimeInterval($0)) }
            if live.resting == true {
                next = .resting(exerciseIndex: index, completedSet: max(0, sets - 1),
                                secondsRemaining: max(1, live.restLeftSec ?? 1))
            } else if let iv = live.interval {
                next = .emomInterval(exerciseIndex: index, round: max(1, iv.round), isWork: iv.work,
                                     remaining: max(1, iv.leftSec))
            } else {
                switch screen.template {
                case .sets:
                    next = .active(exerciseIndex: index, setIndex: sets)
                case .hold:
                    next = .active(exerciseIndex: index, setIndex: sets)
                    hold = clockStart
                case .timed, .roundTimer:
                    if let sec = live.stepSec { next = .timedWork(exerciseIndex: index, secondsElapsed: sec) }
                case .rounds:
                    if let sec = live.stepSec, let cap = ex.timeMinutes, cap > 0 {
                        next = .amrapRunning(exerciseIndex: index, secondsRemaining: max(1, cap * 60 - sec))
                    } else if let clockStart {
                        starts[index] = clockStart
                    }
                case .forTime, .distance:
                    if let clockStart { starts[index] = clockStart }
                case .interval:
                    break   // not started: it waits for its Start
                }
            }
        }
        phase = next
        elapsedSeconds = live.elapsedSec
        sideIsLeft = live.sideIsLeft ?? true
        restTotalSec = live.restTotalSec ?? live.restLeftSec ?? 0
        restAdvances = live.restAdvances ?? false
        clockStarts = starts
        holdStartedAt = hold
        lastTickAt = at
        if live.isPaused {
            pausedAt = at
        } else {
            catchUp(to: now)
        }
    }
}
