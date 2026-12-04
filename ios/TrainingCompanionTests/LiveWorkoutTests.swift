import XCTest
@testable import TrainingCompanion

/// A watch's workout followed on the phone (WorkoutLive.swift,
/// WorkoutFollower): every state of `data/live_workout_fixture.json` — the
/// shape both watches send and the server validates (test_live_workout.py) —
/// puts the follower's engine where the watch stood; the engine counts on
/// from the state's moment; an engine's own state followed by another
/// stands where the first does; and which states are worth following.
@MainActor
final class LiveWorkoutTests: XCTestCase {
    private static let repo = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()

    private struct Fixture: Decodable {
        struct Case: Decodable {
            struct Expect: Decodable {
                let phase: String
                var setsDone: Int? = nil
                var rounds: Int? = nil
                var elapsedSec: Int? = nil
                var holdLeftSec: Int? = nil
                var running: Bool? = nil
                var paused: Bool? = nil
            }
            let name: String
            let live: LiveWorkout
            let expect: Expect
        }
        let session: WatchSession
        let cases: [Case]
    }

    private var saved: [String: Any?] = [:]

    override func setUp() async throws {
        for key in [WatchCueSettings.leadInKey, WatchCueSettings.countdownStartKey, WatchCueSettings.voiceKey] {
            saved.updateValue(UserDefaults.standard.object(forKey: key), forKey: key)
            UserDefaults.standard.set(false, forKey: key)
        }
    }

    override func tearDown() async throws {
        for (key, value) in saved {
            if let value { UserDefaults.standard.set(value, forKey: key) } else { UserDefaults.standard.removeObject(forKey: key) }
        }
    }

    private func fixture() throws -> Fixture {
        let data = try Data(contentsOf: Self.repo.appendingPathComponent("data/live_workout_fixture.json"))
        return try JSONDecoder().decode(Fixture.self, from: data)
    }

    private func word(_ phase: WorkoutSessionState.Phase) -> String {
        switch phase {
        case .idle: return "idle"
        case let .active(ei, set): return "active:\(ei):\(set)"
        case let .timedWork(ei, s): return "timedWork:\(ei):\(s)"
        case let .emomInterval(ei, r, w, left): return "emomInterval:\(ei):\(r):\(w):\(left)"
        case let .amrapRunning(ei, left): return "amrapRunning:\(ei):\(left)"
        case let .resting(ei, set, left): return "resting:\(ei):\(set):\(left)"
        case .sessionComplete: return "sessionComplete"
        }
    }

    // MARK: - The fixture

    func testEveryStateOfTheFixturePutsTheEngineWhereTheWatchStood() async throws {
        let f = try fixture()
        XCTAssertGreaterThanOrEqual(f.cases.count, 10)
        for c in f.cases {
            let at = try XCTUnwrap(c.live.moment, c.name)
            let e = WorkoutSessionState()
            e.follow(c.live, session: f.session, now: at)
            e.simulatedNow = at
            XCTAssertEqual(word(e.phase), c.expect.phase, c.name)
            guard e.phase != .sessionComplete else { continue }
            XCTAssertEqual(e.elapsedSeconds, c.live.elapsedSec, "\(c.name): the session's clock")
            XCTAssertEqual(e.isPaused, c.expect.paused ?? false, "\(c.name): paused")
            let ex = f.session.exercises[c.live.step]
            let screen = f.session.screen(for: ex)
            let st = e.stepState(ex, index: c.live.step, screen: screen, now: at)
            if let sets = c.expect.setsDone { XCTAssertEqual(st.setsDone, sets, "\(c.name): sets done") }
            if let rounds = c.expect.rounds { XCTAssertEqual(st.rounds, rounds, "\(c.name): rounds") }
            if let sec = c.expect.elapsedSec { XCTAssertEqual(st.elapsedSec, sec, "\(c.name): the step's clock") }
            if let left = c.expect.holdLeftSec {
                XCTAssertTrue(st.holdRunning, c.name)
                XCTAssertEqual(st.holdLeftSec, left, "\(c.name): the hold's time left")
            }
            if let running = c.expect.running {
                XCTAssertEqual(e.isRunning(c.live.step, ex, screen), running, "\(c.name): its clock started")
            }
            // Steps behind the watch are done; the one it is on is not.
            for i in 0..<c.live.step {
                XCTAssertTrue(e.completedExerciseIds.contains(f.session.exercises[i].exerciseId), "\(c.name): step \(i) done")
            }
            XCTAssertFalse(e.completedExerciseIds.contains(ex.exerciseId), c.name)
        }
    }

    func testASetStillToDoShowsThePrescriptionNotAZero() async throws {
        // The sets done are placeholders: the page reads the next set's reps
        // off the last one logged.
        let f = try fixture()
        let c = try XCTUnwrap(f.cases.first { $0.name == "a set to do" })
        let e = WorkoutSessionState()
        e.follow(c.live, session: f.session, now: try XCTUnwrap(c.live.moment))
        XCTAssertEqual(e.workingSet(f.session.exercises[0]).reps, 5)
        XCTAssertEqual(e.workingSet(f.session.exercises[0]).weightKg, 100)
    }

    // MARK: - Counting on between two states

    func testTheEngineCountsOnFromTheStatesMoment() async throws {
        let f = try fixture()
        let rest = try XCTUnwrap(f.cases.first { $0.name == "a rest between sets" })
        let at = try XCTUnwrap(rest.live.moment)
        let e = WorkoutSessionState()
        e.follow(rest.live, session: f.session, now: at.addingTimeInterval(20))
        XCTAssertEqual(e.phase, .resting(exerciseIndex: 0, completedSet: 1, secondsRemaining: 25))
        XCTAssertEqual(e.elapsedSeconds, rest.live.elapsedSec + 20)
        // Read a minute late, the rest is over and the third set is up.
        e.follow(rest.live, session: f.session, now: at.addingTimeInterval(60))
        XCTAssertEqual(e.phase, .active(exerciseIndex: 0, setIndex: 2))

        let interval = try XCTUnwrap(f.cases.first { $0.name == "an interval's rest" })
        e.follow(interval.live, session: f.session, now: try XCTUnwrap(interval.live.moment).addingTimeInterval(25))
        XCTAssertEqual(e.phase, .emomInterval(exerciseIndex: 2, round: 4, isWork: true, remaining: 30),
                       "15 s of rest, then 10 s into round 4's work")
    }

    func testAPausedStateStandsStill() async throws {
        let f = try fixture()
        let c = try XCTUnwrap(f.cases.first { $0.name == "paused in a rest" })
        let at = try XCTUnwrap(c.live.moment)
        let e = WorkoutSessionState()
        e.follow(c.live, session: f.session, now: at.addingTimeInterval(300))
        XCTAssertTrue(e.isPaused)
        XCTAssertEqual(e.phase, .resting(exerciseIndex: 0, completedSet: 0, secondsRemaining: 60))
        e.catchUp(to: at.addingTimeInterval(600))
        XCTAssertEqual(e.elapsedSeconds, c.live.elapsedSec, "five more minutes away change nothing")
    }

    func testFollowingSoundsNothing() async throws {
        final class Counting: WorkoutCueOutput {
            var count = 0
            func haptic(_ cue: CueHaptic) { count += 1 }
            func leadIn(_ cue: WatchCues.LeadIn, secondsLeft: Int) { count += 1 }
        }
        let f = try fixture()
        let cues = Counting()
        let e = WorkoutSessionState()
        e.cues = cues
        for c in f.cases { e.follow(c.live, session: f.session, now: (c.live.moment ?? Date()).addingTimeInterval(90)) }
        XCTAssertEqual(cues.count, 0, "the watch gives the cues")
        XCTAssertFalse(e.muted, "the engine is left as it was")
    }

    // MARK: - An engine's own state

    func testAnEnginesStateFollowedStandsWhereTheEngineDoes() async throws {
        let f = try fixture()
        let t0 = Date(timeIntervalSince1970: 1_800_000_000)
        let watch = WorkoutSessionState()
        watch.muted = true
        watch.simulatedNow = t0
        watch.startSession(f.session)
        watch.lastTickAt = t0
        func wait(_ seconds: Int) {
            let t = (watch.lastTickAt ?? t0).addingTimeInterval(TimeInterval(seconds))
            watch.catchUp(to: t)
            watch.simulatedNow = t
        }
        func check(_ label: String) throws {
            let now = try XCTUnwrap(watch.simulatedNow)
            let live = try XCTUnwrap(watch.live(sessionId: "1-Monday-0", date: "2026-12-04",
                                                source: LiveWorkout.appleWatch, startedAt: t0), label)
            // Through the message, as the phone gets it.
            let sent = try XCTUnwrap(LiveWorkoutMessage.live(from: try XCTUnwrap(LiveWorkoutMessage.message(live))), label)
            XCTAssertEqual(sent, live, label)
            let phone = WorkoutSessionState()
            phone.follow(sent, session: f.session, now: now)
            phone.simulatedNow = now
            XCTAssertEqual(word(phone.phase), word(watch.phase), label)
            XCTAssertEqual(phone.elapsedSeconds, watch.elapsedSeconds, label)
            XCTAssertEqual(phone.isPaused, watch.isPaused, label)
            if let i = watch.phase.exerciseIndex, i < f.session.exercises.count {
                let ex = f.session.exercises[i], screen = f.session.screen(for: ex)
                let a = watch.stepState(ex, index: i, screen: screen, now: now)
                let b = phone.stepState(ex, index: i, screen: screen, now: now)
                XCTAssertEqual(WatchSpecText.title(ex, screen, b), WatchSpecText.title(ex, screen, a), label)
                for field in [screen.a, screen.b] {
                    XCTAssertEqual(WatchSpecText.field(field, ex, screen, b)?.value,
                                   WatchSpecText.field(field, ex, screen, a)?.value, "\(label): \(String(describing: field))")
                }
                XCTAssertEqual(phone.isRunning(i, ex, screen), watch.isRunning(i, ex, screen), label)
            }
        }

        let squat = f.session.exercises[0]
        try check("the first set")
        wait(30)
        watch.completeSet(WatchSetLog(setIndex: 0, repsActual: 5, weightKg: 100, rpe: 7, completed: true,
                                      durationSeconds: 30, startOffset: 0, endOffset: 30), for: squat.exerciseId)
        watch.finishSet(0, squat, f.session.screen(for: squat))
        wait(40)
        try check("a rest, 40 s in")
        watch.pauseWorkout()
        try check("paused in the rest")
        watch.simulatedNow = watch.simulatedNow?.addingTimeInterval(120)
        watch.resumeWorkout()
        try check("resumed")
        let plank = f.session.exercises[1]
        watch.advance(to: 1)
        watch.perform(.startHold, 1, plank, f.session.screen(for: plank))
        wait(10)
        try check("a hold, 10 s in")
        let swing = f.session.exercises[2]
        watch.advance(to: 2)
        try check("an interval before its Start")
        watch.start(2, swing, f.session.screen(for: swing))
        wait(75)
        try check("an interval in its second round")
        let cindy = f.session.exercises[4]
        watch.advance(to: 4)
        watch.start(4, cindy, f.session.screen(for: cindy))
        watch.perform(.logRound, 4, cindy, f.session.screen(for: cindy))
        wait(100)
        try check("an AMRAP with a round counted")
        let fran = f.session.exercises[5]
        watch.advance(to: 5)
        watch.start(5, fran, f.session.screen(for: fran))
        wait(42)
        try check("a for-time clock")
        watch.completeSession()
        let ended = try XCTUnwrap(watch.live(sessionId: "1-Monday-0", date: "2026-12-04",
                                             source: LiveWorkout.appleWatch, startedAt: t0))
        XCTAssertTrue(ended.isEnded)
    }

    func testAMoveChangesTheKeyAndASecondDoesNot() async throws {
        let f = try fixture()
        let rest = try XCTUnwrap(f.cases.first { $0.name == "a rest between sets" }).live
        var later = rest
        later.at = "2026-12-04T07:10:09Z"
        later.restLeftSec = 36
        later.elapsedSec += 9
        XCTAssertEqual(later.moveKey, rest.moveKey, "nine seconds of the same rest")
        var paused = rest
        paused.status = LiveWorkout.paused
        XCTAssertNotEqual(paused.moveKey, rest.moveKey)
        var nextSet = rest
        nextSet.resting = false
        XCTAssertNotEqual(nextSet.moveKey, rest.moveKey)
        var extended = rest
        extended.restTotalSec = 150
        XCTAssertNotEqual(extended.moveKey, rest.moveKey, "+30 s is a move")
    }

    // MARK: - Which states are followed

    func testAnOldOrOutOfOrderStateIsNotFollowed() async throws {
        let f = try fixture()
        let live = f.cases[0].live
        let at = try XCTUnwrap(live.moment)
        XCTAssertTrue(WorkoutFollower.accepts(live, over: nil, now: at.addingTimeInterval(5)))
        XCTAssertFalse(WorkoutFollower.accepts(live, over: nil, now: at.addingTimeInterval(5 * 3600)), "hours old")
        var newer = live
        newer.at = "2026-12-04T07:10:30Z"
        XCTAssertFalse(WorkoutFollower.accepts(live, over: newer, now: at.addingTimeInterval(40)),
                       "a reply that arrives after a later state")
        XCTAssertTrue(WorkoutFollower.accepts(newer, over: live, now: at.addingTimeInterval(40)))
        var other = live
        other.sessionId = "1-Monday-1"
        XCTAssertTrue(WorkoutFollower.accepts(other, over: newer, now: at.addingTimeInterval(40)), "another workout")
    }

    func testOnlyTheAppleWatchTakesThePhonesPause() async throws {
        var live = try fixture().cases[0].live
        XCTAssertTrue(live.takesCommands)
        XCTAssertEqual(live.deviceName, "Apple Watch")
        live.source = LiveWorkout.garmin
        XCTAssertFalse(live.takesCommands)
        XCTAssertEqual(live.deviceName, "Garmin")
        XCTAssertEqual(LiveWorkoutMessage.command(from: LiveWorkoutMessage.message(.pause)), .pause)
        XCTAssertNil(LiveWorkoutMessage.command(from: ["type": "request_sync"]))
    }

    func testTheLiveActivityOfAFollowedWorkoutOffersOnlyWhatTheWatchTakes() async throws {
        let f = try fixture()
        let live = f.cases[1].live
        let e = WorkoutSessionState()
        e.follow(live, session: f.session, now: try XCTUnwrap(live.moment))
        e.simulatedNow = live.moment
        let own = WorkoutLockScreen.state(e, session: f.session)
        XCTAssertTrue(own.canSkip && own.canPause)
        XCTAssertNil(own.device)
        let followed = WorkoutLockScreen.state(e, session: f.session, following: live)
        XCTAssertFalse(followed.canSkip, "the steps are the watch's to move on")
        XCTAssertTrue(followed.canPause)
        XCTAssertEqual(followed.device, "Apple Watch")
        var garmin = live
        garmin.source = LiveWorkout.garmin
        XCTAssertFalse(WorkoutLockScreen.state(e, session: f.session, following: garmin).canPause)
    }
}
