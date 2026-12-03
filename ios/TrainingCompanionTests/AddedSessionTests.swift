import XCTest
@testable import TrainingCompanion

/// A session the athlete adds on the fly (a rest day's mobility): the request
/// asks the server for an extra, the edit appends it marked `added`, a session is
/// removed (added or the program's own, `RemoveRule`), and the week's dots count it once it is done
/// (design-system §6.43; the server's rule is `analytics.context.Context.sessions`).
final class AddedSessionTests: XCTestCase {

    private func session(_ modality: String, added: Bool = false) -> ProgramSession {
        ProgramSession(modality: modality, archetype: nil, isDeload: false, exercises: [],
                       extra: added ? ["added": .bool(true)] : [:])
    }

    private var program: GeneratedProgram {
        GeneratedProgram(weeks: [ProgramWeek(weekNumber: 1, weekInPhase: 1, isDeload: false, phase: "base",
                                             schedule: ["Monday": [session("max_strength")]])])
    }

    func testTheServersAddedFlagDecodes() throws {
        let json = #"{"modality":"mobility","is_deload":false,"exercises":[],"added":true,"provenance":{"package":"kelly_starrett","borrowed":true,"label":"Kelly Starrett / Built to Move"}}"#
        let s = try JSONDecoder().decode(ProgramSession.self, from: Data(json.utf8))
        XCTAssertTrue(s.isAdded)
        XCTAssertEqual(ReplaceWorkoutSheet.borrowedLabel(s), "Kelly Starrett / Built to Move")
        let plain = try JSONDecoder().decode(ProgramSession.self, from: Data(#"{"modality":"mobility"}"#.utf8))
        XCTAssertFalse(plain.isAdded)
        XCTAssertNil(ReplaceWorkoutSheet.borrowedLabel(plain))
    }

    func testTheRequestAsksForAnExtra() throws {
        var request = GenerateSessionRequest(
            primarySources: [], modality: "mobility", phase: "base", weekInPhase: 1, isDeload: false,
            constraints: GenerateSessionConstraints(sessionTimeMinutes: 30, fatigueState: "normal"),
            archetypeId: nil)
        var json = try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(request)) as? [String: Any])
        XCTAssertNil(json["add"], "a replace sends no add")
        request.add = true
        request.currentArchetypeId = "btm_d08"
        json = try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(request)) as? [String: Any])
        XCTAssertEqual(json["add"] as? Bool, true)
        XCTAssertEqual(json["current_archetype_id"] as? String, "btm_d08")
    }

    func testAddingAppendsAMarkedSessionAndKeepsTheOthersPlace() {
        let out = ProgramEdits.addingSession(in: program, weekIndex: 0, day: "Monday", session: session("mobility"))
        let monday = out.weeks[0].schedule["Monday"] ?? []
        XCTAssertEqual(monday.map(\.modality), ["max_strength", "mobility"])
        XCTAssertTrue(monday[1].isAdded)
        XCTAssertFalse(monday[0].isAdded)
        let rest = ProgramEdits.addingSession(in: program, weekIndex: 0, day: "Friday", session: session("mobility"))
        XCTAssertEqual(rest.weeks[0].schedule["Friday"]?.count, 1, "a rest day's first")
        XCTAssertEqual(ProgramEdits.addingSession(in: program, weekIndex: 5, day: "Monday",
                                                  session: session("mobility")).weeks[0].schedule["Monday"]?.count, 1,
                       "no such week: unchanged")
    }

    func testASessionIsRemovedAddedOrPlanned() {
        let added = ProgramEdits.addingSession(in: program, weekIndex: 0, day: "Monday", session: session("mobility"))
        XCTAssertEqual(ProgramEdits.removingSession(in: added, weekIndex: 0, day: "Monday", sessionIndex: 1)
                        .weeks[0].schedule["Monday"]?.count, 1)
        XCTAssertEqual(ProgramEdits.removingSession(in: program, weekIndex: 0, day: "Monday", sessionIndex: 0)
                        .weeks[0].schedule["Monday"]?.count, 0, "the program's own session goes too")
        XCTAssertEqual(ProgramEdits.removingSession(in: program, weekIndex: 0, day: "Monday", sessionIndex: 4)
                        .weeks[0].schedule["Monday"]?.count, 1, "no such session: unchanged")
    }

    /// Not a done or linked session, not one behind the athlete, not one whose
    /// removal would shift a done session of its day (the web's `canRemoveSession`).
    func testWhichSessionsMayBeRemoved() throws {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = try XCTUnwrap(TimeZone(identifier: "UTC"))
        func day(_ d: Int) throws -> Date {
            try XCTUnwrap(calendar.date(from: DateComponents(year: 2026, month: 12, day: d)))
        }
        let start = try day(7)   // a Monday: week 0's Monday
        let two = ProgramEdits.addingSession(in: program, weekIndex: 0, day: "Monday", session: session("mobility"))
        func can(_ index: Int, today: Date, start: Date? = start, weekday: String = "Monday",
                 done: @escaping (Int) -> Bool = { _ in false }) -> Bool {
            RemoveRule.canRemove(program: two, start: start, weekIndex: 0, day: weekday, sessionIndex: index,
                                 today: today, doneOrLinked: done, calendar: calendar)
        }
        XCTAssertTrue(can(0, today: try day(7)), "the program's own, today")
        XCTAssertTrue(can(1, today: try day(5)), "an added one, ahead")
        XCTAssertFalse(can(0, today: try day(8)), "behind the athlete")
        XCTAssertFalse(can(0, today: try day(7), done: { $0 == 0 }), "done")
        XCTAssertFalse(can(0, today: try day(7), done: { $0 == 1 }), "a done session after it would shift")
        XCTAssertTrue(can(1, today: try day(7), done: { $0 == 0 }), "a done session before it stays put")
        XCTAssertTrue(can(0, today: try day(30), start: nil), "no start date: no dates to check")
        XCTAssertFalse(can(0, today: try day(7), weekday: "Tuesday"), "no session there")
    }

    func testRemovingTheProgramsOwnSessionWarns() {
        let planned = RemoveRule.words(session("max_strength"), day: "Monday")
        XCTAssertEqual(planned.title, "Remove this session from your program?")
        XCTAssertTrue(planned.message.contains("one session fewer"))
        XCTAssertEqual(planned.item, "Remove from Program")
        let added = RemoveRule.words(session("mobility", added: true), day: "Monday")
        XCTAssertEqual(added.title, "Remove this session?")
        XCTAssertTrue(added.message.contains("one you added"))
    }

    func testWeekDotsCountAnExtraOnceDone() {
        let week = ProgramWeek(weekNumber: 1, weekInPhase: 1, isDeload: false, phase: "base",
                               schedule: ["Monday": [session("max_strength")],
                                          "Friday": [session("mobility", added: true)]])
        XCTAssertEqual(WorkoutCompletion.weekDots(week, isComplete: { _ in false }).count, 1)
        let done = WorkoutCompletion.weekDots(week, isComplete: { $0.hasSuffix("Friday-0") })
        XCTAssertEqual(done.count, 2)
        XCTAssertTrue(done.last?.done ?? false)
    }
}
