import XCTest
@testable import TrainingCompanion

/// The server's temporary-change documents (data/temporary_change_fixture.json,
/// written by `test_temporary_change.py --write`) and the request the phone sends.
final class TemporaryChangeTests: XCTestCase {
    private func fixture() throws -> [String: TemporaryChangePreview] {
        let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent()
        let data = try Data(contentsOf: root.appendingPathComponent("data/temporary_change_fixture.json"))
        return try JSONDecoder().decode([String: TemporaryChangePreview].self, from: data)
    }

    func testAPeriodThatChangesSessionsDecodes() throws {
        let doc = try XCTUnwrap(fixture()["changed"])
        XCTAssertTrue(doc.affected)
        XCTAssertFalse(doc.refused)
        XCTAssertEqual(doc.sessions.changed, doc.changes.count)
        XCTAssertFalse(doc.text.isEmpty)
        XCTAssertTrue(doc.summary.contains("change"))
        XCTAssertTrue(doc.window.words.hasPrefix("until"))
    }

    func testAPeriodTheMethodCannotRunAsksForEachSession() throws {
        let doc = try XCTUnwrap(fixture()["refused"])
        XCTAssertTrue(doc.refused)
        XCTAssertEqual(doc.needsChoices, doc.unfit.map(\.key))
        XCTAssertTrue(doc.unfit.allSatisfy { !$0.reason.isEmpty && !$0.canKeep })
        XCTAssertTrue(doc.unfit.contains { !$0.alternatives.isEmpty })
        XCTAssertTrue(doc.summary.contains("cannot run"))
    }

    func testTheRequestSendsOnlyWhatDiffersFromTheProgram() throws {
        let base: [String: JSONValue] = ["equipment": .array([.string("barbell"), .string("kettlebell")]),
                                         "injury_flags": .array([]), "days_per_week": .int(4),
                                         "session_time_minutes": .int(60)]
        var same = TemporaryChangeRequest.differing(equipment: ["kettlebell", "barbell"], injuries: [], days: 4,
                                                    minutes: 60, from: base)
        XCTAssertFalse(same.changesAnything, "the same set in another order is no change")
        same.period = .open
        XCTAssertNil(same.body()["weeks"])

        var asked = TemporaryChangeRequest.differing(equipment: ["kettlebell"], injuries: ["wrist_injury"], days: 3,
                                                     minutes: 60, from: base)
        asked.period = .weeks(2)
        asked.standIns = ["1-Monday-0": TemporaryChangeRequest.rest]
        let body = asked.body(baseRevision: "7")
        let changes = try XCTUnwrap(body["changes"] as? [String: Any])
        XCTAssertEqual(changes["equipment"] as? [String], ["kettlebell"])
        XCTAssertEqual(changes["injury_flags"] as? [String], ["wrist_injury"])
        XCTAssertEqual(changes["days_per_week"] as? Int, 3)
        XCTAssertNil(changes["session_time_minutes"], "unchanged, so not sent")
        XCTAssertEqual(body["weeks"] as? Int, 2)
        XCTAssertEqual(body["baseRevision"] as? String, "7")
        XCTAssertEqual((body["stand_ins"] as? [String: String])?["1-Monday-0"], "rest")
    }

    func testLiveEntriesAreReadOffTheProgram() {
        let entry: JSONValue = .object(["id": .string("t1"), "from": .string("2026-12-02"), "until": .null,
                                        "text": .string("3 days a week · until you end it"), "active": .bool(true)])
        let program = GeneratedProgram(weeks: [], extra: ["temporary_changes": .array([entry])])
        let live = TemporaryChange.list(in: program)
        XCTAssertEqual(live.map(\.id), ["t1"])
        XCTAssertNil(live.first?.until)
        XCTAssertTrue(TemporaryChange.list(in: GeneratedProgram(weeks: [], extra: [:])).isEmpty)
    }
}
