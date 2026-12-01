import XCTest
@testable import TrainingCompanion

/// Moving a session (design-system §6.43): to another day of its week as
/// before, and to a neighbouring week only when it is not done or linked and
/// both days are today or later. The same cases as the web's
/// `lib/programEdits.moved.test.ts`.
final class SessionMoveTests: XCTestCase {

    private func session(_ name: String) -> ProgramSession {
        ProgramSession(modality: name, archetype: nil, isDeload: false, exercises: [],
                       extra: ["provenance": .string(name)])
    }

    private func week(_ number: Int, _ schedule: [String: [ProgramSession]]) -> ProgramWeek {
        ProgramWeek(weekNumber: number, weekInPhase: 1, isDeload: false, phase: "base", schedule: schedule,
                    extra: ["framework_id": .string("fw\(number)")])
    }

    /// Three weeks; the last two share a number, as a spliced regenerate may leave them.
    private var program: GeneratedProgram {
        GeneratedProgram(weeks: [week(1, ["Monday": [session("a"), session("b")], "Wednesday": [session("c")]]),
                                 week(2, ["Tuesday": [session("d")]]),
                                 week(2, [:])])
    }

    private var calendar: Calendar {
        var c = Calendar(identifier: .gregorian)
        c.timeZone = TimeZone(identifier: "UTC")!
        return c
    }
    private func day(_ s: String) -> Date {
        let f = DateFormatter()
        f.calendar = calendar; f.timeZone = calendar.timeZone; f.dateFormat = "yyyy-MM-dd"
        return f.date(from: s)!
    }
    /// The program starts on Monday 2026-11-30; today is that week's Wednesday.
    private var start: Date { day("2026-11-30") }
    private var today: Date { day("2026-12-02") }

    private func names(_ p: GeneratedProgram, _ w: Int, _ d: String) -> [String] {
        (p.weeks[w].schedule[d] ?? []).map(\.modality)
    }

    func testAMoveInsideTheWeekIsWhatItWas() {
        let out = ProgramEdits.movingSession(in: program, fromWeek: 0, fromDay: "Monday", index: 0,
                                             toWeek: 0, toDay: "Wednesday")
        XCTAssertEqual(names(out, 0, "Monday"), ["b"])
        XCTAssertEqual(names(out, 0, "Wednesday"), ["c", "a"])
        XCTAssertEqual(names(out, 1, "Tuesday"), ["d"])
    }

    func testAMoveToAnotherWeekGoesAsWrittenAfterThatDaysOthers() {
        let out = ProgramEdits.movingSession(in: program, fromWeek: 0, fromDay: "Wednesday", index: 0,
                                             toWeek: 1, toDay: "Tuesday")
        XCTAssertEqual(names(out, 0, "Wednesday"), [])
        XCTAssertEqual(names(out, 1, "Tuesday"), ["d", "c"])
        XCTAssertEqual(out.weeks[1].schedule["Tuesday"]?[1].extra["provenance"], .string("c"), "the session's own keys travel")
        XCTAssertEqual(out.weeks[0].extra["framework_id"], .string("fw1"), "both weeks keep theirs")
        XCTAssertEqual(out.weeks[1].extra["framework_id"], .string("fw2"))
    }

    func testWeeksAreAddressedByIndexNotNumber() {
        let out = ProgramEdits.movingSession(in: program, fromWeek: 1, fromDay: "Tuesday", index: 0,
                                             toWeek: 2, toDay: "Tuesday")
        XCTAssertEqual(names(out, 1, "Tuesday"), [])
        XCTAssertEqual(names(out, 2, "Tuesday"), ["d"])
    }

    func testAnAddressThatNamesNothingChangesNothing() {
        for (index, toWeek, toDay) in [(5, 1, "Monday"), (0, 9, "Monday"), (0, 0, "Monday")] {
            let out = ProgramEdits.movingSession(in: program, fromWeek: 0, fromDay: "Monday", index: index,
                                                 toWeek: toWeek, toDay: toDay)
            XCTAssertEqual(names(out, 0, "Monday"), ["a", "b"])
            XCTAssertEqual(out.weeks.map { $0.schedule.values.map(\.count).reduce(0, +) }, [3, 1, 0])
        }
    }

    private func groups(_ week: Int, _ dayName: String, today: Date? = nil, done: Bool = false,
                        start: Date?? = nil) -> [MoveTargets.Group] {
        MoveTargets.groups(program: program, start: start ?? self.start, fromWeek: week, fromDay: dayName,
                           today: today ?? self.today, doneOrLinked: done, calendar: calendar)
    }

    func testNextWeeksDaysAreOfferedToASessionTodayOrLater() {
        let g = groups(0, "Wednesday")
        XCTAssertEqual(g.map(\.title), ["Same week", "Next week"])
        XCTAssertEqual(g[0].days.map(\.day), ["Thursday", "Friday", "Saturday", "Sunday"], "its own week from today on")
        XCTAssertEqual(g[1].days.count, 7)
        XCTAssertEqual(g[1].days[1], MoveTargets.Day(weekIndex: 1, day: "Tuesday", date: day("2026-12-08"), sessions: 1))
    }

    func testTheWeekBeforeIsOfferedFromTodayOn() {
        let g = groups(1, "Tuesday")
        XCTAssertEqual(g.map(\.title), ["Same week", "Next week", "Week before"])
        XCTAssertEqual(g[2].days.map(\.day), ["Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
    }

    /// A move that rewrites a past day switches the program's version and the
    /// block's links stay behind (2026-11-30): not inside the week either.
    func testADoneOrPastSessionDoesNotMove() {
        XCTAssertEqual(groups(0, "Monday"), [], "Monday is behind the athlete")
        XCTAssertEqual(groups(0, "Wednesday", done: true), [])
    }

    func testWithoutAStartDateTheWeeksOtherDaysAreOffered() {
        let g = groups(0, "Wednesday", done: true, start: .some(nil))
        XCTAssertEqual(g.map(\.title), ["Same week"])
        XCTAssertEqual(g[0].days.count, 6)
    }

    func testNoWeekBehindTheAthleteAndNonePastTheProgram() {
        XCTAssertEqual(groups(2, "Friday", today: day("2026-12-14")).map(\.title), ["Same week"])
    }

    func testARowSaysItsDateWhereItHasOne() {
        let d = MoveTargets.Day(weekIndex: 1, day: "Tuesday", date: day("2026-12-08"), sessions: 2)
        XCTAssertEqual(MoveWorkoutSheet.caption(d, showsDate: false), "2 sessions")
        XCTAssertTrue(MoveWorkoutSheet.caption(d, showsDate: true).hasSuffix(" · 2 sessions"))
        XCTAssertEqual(MoveWorkoutSheet.caption(MoveTargets.Day(weekIndex: 0, day: "Friday", date: nil, sessions: 0),
                                                showsDate: true), "Rest day")
    }
}
