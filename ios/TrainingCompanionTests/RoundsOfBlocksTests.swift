import XCTest
@testable import TrainingCompanion

/// Rounds of blocks (src/repeats.py): the server writes their rounds out as
/// steps, each saying its round and the rest after it. The engine both the
/// Apple Watch and the phone run keeps every round's result apart (a log key
/// a round) and rests where a step says; the upload merges the rounds into
/// their exercise; the phone's offline player unrolls the stored program as
/// the server does.
@MainActor
final class RoundsOfBlocksTests: XCTestCase {
    private let t0 = Date(timeIntervalSince1970: 1_800_000_000)
    private static let repo = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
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

    private func ex(_ json: String) throws -> WatchExercise {
        try JSONDecoder().decode(WatchExercise.self, from: Data(json.utf8))
    }

    /// A station of one minute in round `round` of 2; the last of a round rests a minute after it.
    private func station(_ id: String, round: Int, rest: Int? = nil) throws -> WatchExercise {
        let after = rest.map { #", "restAfterSec": \#($0)"# } ?? ""
        return try ex(#"{"exerciseId": "\#(id)", "name": "\#(id)", "slotType": "time_domain", "slotRole": "b1x1", "durationMinutes": 1, "logs": ["reps"], "round": \#(round), "rounds": 2, "repeatId": "b1", "focus": "Round \#(round) of 2"\#(after)}"#)
    }

    private func engine(_ exercises: [WatchExercise]) -> WorkoutSessionState {
        let e = WorkoutSessionState()
        e.muted = true
        e.simulatedNow = t0
        e.startSession(WatchSession(sessionId: "1-Monday-0", modalityId: "mixed_modal_conditioning",
                                    archetypeName: "Fight Gone Bad", estimatedMinutes: 20, isDeload: false,
                                    exercises: exercises))
        e.lastTickAt = t0
        return e
    }

    private func wait(_ e: WorkoutSessionState, _ seconds: Int) {
        let t = (e.lastTickAt ?? t0).addingTimeInterval(TimeInterval(seconds))
        e.catchUp(to: t)
        e.simulatedNow = t
    }

    func testTheStationsRunOnTheClockWithTheRestBetweenRounds() async throws {
        let cool = try ex(#"{"exerciseId": "push_up", "name": "Push-up", "slotType": "sets_reps", "sets": 1, "reps": "10"}"#)
        let steps = [try station("wall_ball", round: 1), try station("box_jump", round: 1, rest: 60),
                     try station("wall_ball", round: 2), try station("box_jump", round: 2), cool]
        let e = engine(steps)
        let s = e.session!
        e.start(0, steps[0], s.screen(for: steps[0]))
        wait(e, 60)
        XCTAssertEqual(e.phase, .timedWork(exerciseIndex: 1, secondsElapsed: 0), "the next station at once")
        wait(e, 60)
        guard case let .resting(ei, _, left) = e.phase else { return XCTFail("the rest between rounds: \(e.phase)") }
        XCTAssertEqual([ei, left], [1, 60])
        XCTAssertEqual(e.cueText, "Rest · up next wall_ball")
        wait(e, 60)
        XCTAssertEqual(e.phase, .timedWork(exerciseIndex: 2, secondsElapsed: 0), "round 2 starts by itself")
        wait(e, 120)
        XCTAssertEqual(e.phase, .active(exerciseIndex: 4, setIndex: 0), "no rest after the last round")
        XCTAssertEqual(e.outcomes["wall_ball#1"]?.durationSec, 60)
        XCTAssertEqual(e.outcomes["box_jump#1"]?.durationSec, 60, "kept before the rest")
        XCTAssertEqual(e.outcomes["wall_ball#2"]?.durationSec, 60)
        XCTAssertTrue(e.completedExerciseIds.isSuperset(of: ["wall_ball#1", "box_jump#1", "wall_ball#2", "box_jump#2"]))
    }

    func testTheForecastSaysTheRest() async throws {
        let steps = [try station("wall_ball", round: 1, rest: 60), try station("wall_ball", round: 2)]
        let e = engine(steps)
        e.start(0, steps[0], e.session!.screen(for: steps[0]))
        let events = e.forecast(limit: 3)
        XCTAssertEqual(events.map { Int($0.at.timeIntervalSince(t0)) }, [60, 120, 180])
        XCTAssertEqual(events.first?.text, "Rest · up next wall_ball")
    }

    func testEachRoundKeepsItsRepsAndTheUploadMergesThem() async throws {
        let steps = [try station("wall_ball", round: 1), try station("wall_ball", round: 2)]
        let e = engine(steps)
        e.setCount(steps[0], reps: 20)
        e.setCount(steps[1], reps: 17)
        XCTAssertEqual(e.setLogs["wall_ball#1"]?.first?.repsActual, 20)
        XCTAssertEqual(e.setLogs["wall_ball#2"]?.first?.repsActual, 17, "round 2 does not replace round 1")
        e.recordOutcome(steps[0].logKey, durationSec: 60)
        e.recordOutcome(steps[1].logKey, durationSec: 58)
        let merged = WatchLogKey.merged(sets: e.setLogs, outcomes: e.outcomes)
        XCTAssertEqual(merged.sets["wall_ball"]?.map(\.repsActual), [20, 17])
        XCTAssertEqual(merged.sets["wall_ball"]?.map(\.setIndex), [0, 1], "a set a round")
        XCTAssertEqual(merged.outcomes["wall_ball"]?.durationSec, 118)
        XCTAssertNil(merged.sets["wall_ball#1"])
        XCTAssertEqual(WatchLogKey.parse("wall_ball#2").exerciseId, "wall_ball")
        XCTAssertEqual(WatchLogKey.parse("wall_ball").round, nil)
    }

    func testAStepInNoRoundsIsKeptAsBefore() async throws {
        let squat = try ex(#"{"exerciseId": "back_squat", "name": "Back Squat", "slotType": "sets_reps", "sets": 1, "reps": "5"}"#)
        XCTAssertEqual(squat.logKey, "back_squat")
        let merged = WatchLogKey.merged(
            sets: ["back_squat": [WatchSetLog(setIndex: 3, repsActual: 5, weightKg: 100, rpe: nil, completed: true,
                                              durationSeconds: nil, startOffset: nil, endOffset: nil)]],
            outcomes: [:])
        XCTAssertEqual(merged.sets["back_squat"]?.first?.setIndex, 3, "its own set numbers")
    }

    func testTheLogFormAsksAStationsRepsARound() throws {
        let json = #"{"exercise": {"id": "wall_ball", "name": "Wall ball", "category": "conditioning"}, "slot_type": "amrap", "slot_role": "b1x1", "load": {"duration_minutes": 1, "time_minutes": 1, "max_reps": true, "repeat": {"id": "b1", "rounds": 3, "rest_sec": 60}}}"#
        let assignment = try JSONDecoder().decode(ProgramExerciseAssignment.self, from: Data(json.utf8))
        var draft = try XCTUnwrap(ExerciseLogDraft(index: 0, assignment: assignment, existing: nil))
        XCTAssertEqual(draft.fields, [.reps], "max reps: only its reps")
        XCTAssertTrue(draft.countsPerRound)
        XCTAssertEqual(draft.values.perRound.count, 3)
        draft.values.perRound = [20, nil, 17]
        let sets = draft.performance().sets
        XCTAssertEqual(sets.map(\.setIndex), [0, 2], "each round its own set")
        XCTAssertEqual(sets.map(\.repsActual), [20, 17])
    }

    /// `data/repeat_unroll_fixture.json`, written by `test_repeats.py --write`:
    /// a stored Fight Gone Bad session and the steps the server unrolls.
    func testTheOfflinePlayerUnrollsAsTheServerDoes() throws {
        let data = try Data(contentsOf: Self.repo.appendingPathComponent("data/repeat_unroll_fixture.json"))
        let object = try JSONSerialization.jsonObject(with: data) as? [String: Any] ?? [:]
        let sessionData = try JSONSerialization.data(withJSONObject: object["session"] ?? [:])
        let stored = try JSONDecoder().decode(ProgramSession.self, from: sessionData)
        let expected = object["steps"] as? [[String: Any]] ?? []
        let built = try XCTUnwrap(PlayerFallback.session(stored, key: "1-Monday-0"))
        XCTAssertEqual(built.exercises.count, expected.count)
        for (step, want) in zip(built.exercises, expected) {
            XCTAssertEqual(step.exerciseId, want["exerciseId"] as? String)
            XCTAssertEqual(step.slotRole, want["slotRole"] as? String)
            XCTAssertEqual(step.round, want["round"] as? Int, step.slotRole)
            XCTAssertEqual(step.rounds, want["rounds"] as? Int)
            XCTAssertEqual(step.repeatId, want["repeatId"] as? String)
            XCTAssertEqual(step.restAfterSec, want["restAfterSec"] as? Int, "\(step.slotRole) round \(step.round ?? 0)")
            XCTAssertEqual(step.focus, want["focus"] as? String)
        }
        XCTAssertEqual(built.exercises[1].slotType, "time_domain", "a station of max reps counts down")
        XCTAssertEqual(built.exercises[1].logs, ["reps"])
    }
}
