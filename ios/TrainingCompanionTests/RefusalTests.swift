import XCTest
@testable import TrainingCompanion

/// Why a program was refused, as the phone reads it: the server's reasons
/// decoded (`data/refusal_fixture.json`, recorded by `test_refusals.py
/// --write`), a fix applied to the draft's constraints, and the words shown
/// when a request fails.
final class RefusalTests: XCTestCase {

    private static let repo = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()

    private struct Recorded: Decodable { let status: Int; let reasons: [Refusal] }

    private func fixture() throws -> [String: Recorded] {
        let data = try Data(contentsOf: Self.repo.appendingPathComponent("data/refusal_fixture.json"))
        return try JSONDecoder().decode([String: Recorded].self, from: data)
    }

    private func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try JSONDecoder().decode(T.self, from: Data(json.utf8))
    }

    func testEveryRecordedRefusalDecodesWithItsCause() throws {
        let recorded = try fixture()
        XCTAssertEqual(Set(recorded.keys),
                       ["equipment", "injury", "level", "proficiency", "days", "minutes", "track", "request"])
        for (cause, answer) in recorded {
            let first = try XCTUnwrap(answer.reasons.first, cause)
            XCTAssertEqual(first.cause, cause)
            XCTAssertFalse(first.message.isEmpty)
            XCTAssertEqual(first.severity, "error")
        }
    }

    func testTheAthletesOwnRefusalsOfferAFixTheirPatchCarries() throws {
        let recorded = try fixture()
        let equipment = try XCTUnwrap(recorded["equipment"]?.reasons.first)
        XCTAssertTrue(Set(equipment.patch?.equipmentAdd ?? []).isSuperset(of: ["barbell", "rack", "plates"]))
        XCTAssertNotNil(equipment.fixText)
        XCTAssertEqual(recorded["days"]?.reasons.first?.patch?.daysPerWeek, 5)
        XCTAssertNotNil(recorded["minutes"]?.reasons.first?.patch?.sessionTimeMinutes)
        XCTAssertEqual(recorded["injury"]?.reasons.first?.patch?.injuryFlagsRemove, ["shoulder_impingement"])
        XCTAssertNotNil(recorded["level"]?.reasons.first?.patch?.trackId)
        XCTAssertTrue(recorded["proficiency"]?.reasons.first?.patch?.asksToConfirm ?? false)
        // Nothing the athlete chose: no fix to offer.
        XCTAssertNil(recorded["track"]?.reasons.first?.patch)
        XCTAssertFalse(try XCTUnwrap(recorded["request"]?.reasons.first).isTheAthletes)
    }

    func testAPatchChangesOnlyWhatItNames() throws {
        var c = GenerateConstraints()
        c.equipment = ["kettlebell"]
        c.injuryFlags = ["a", "b"]
        c.masteredExercises = ["swing"]
        c.startPhase = "base"
        c.periodizationWeek = 3

        let patch = try decode(RefusalPatch.self, """
        {"equipment_add": ["barbell", "kettlebell"], "injury_flags_remove": ["a"], "days_per_week": 5,
         "session_time_minutes": 45, "training_level": "novice",
         "confirm": {"kettlebell_count": 2, "dumbbell_count": 2, "mastered_exercises": ["jerk", "swing"]}}
        """)
        let out = patch.applied(to: c)
        XCTAssertEqual(out.equipment, ["kettlebell", "barbell"])
        XCTAssertEqual(out.injuryFlags, ["b"])
        XCTAssertEqual(out.daysPerWeek, 5)
        XCTAssertEqual(out.sessionTimeMinutes, 45)
        XCTAssertEqual(out.trainingLevel, "novice")
        XCTAssertEqual(out.kettlebellCount, 2)
        XCTAssertEqual(out.implementCounts["dumbbell_count"], 2)
        XCTAssertEqual(out.masteredExercises, ["swing", "jerk"])
        XCTAssertEqual(out.startPhase, "base", "a patch that names no phase leaves it")
        XCTAssertTrue(patch.touchesSchedule)
        XCTAssertTrue(patch.asksToConfirm)
        XCTAssertEqual(c.equipment, ["kettlebell"], "the input is left alone")
    }

    func testTooFewDaysOffersCompressingAsAnotherWayOut() throws {
        let days = try XCTUnwrap(try fixture()["days"]?.reasons.first)
        let other = try XCTUnwrap(days.alternatives.first)
        XCTAssertEqual(other.patch.scheduleFit, ["mode": "compress"])
        XCTAssertTrue(other.text.contains("Compress"))

        var c = GenerateConstraints()
        c.daysPerWeek = 3
        let out = other.patch.applied(to: c)
        XCTAssertEqual(out.scheduleFit, "compress")
        XCTAssertEqual(out.daysPerWeek, 3, "the athlete's days stay theirs")
        let sent = try JSONSerialization.jsonObject(with: JSONEncoder().encode(out)) as? [String: Any]
        XCTAssertEqual(sent?["schedule_fit"] as? [String: String], ["mode": "compress"])
        let plain = try JSONSerialization.jsonObject(with: JSONEncoder().encode(c)) as? [String: Any]
        XCTAssertNil(plain?["schedule_fit"], "as written sends nothing")
    }

    func testAStretchedProgramsRebuildCountsItsOwnWeeks() throws {
        let program: [String: JSONValue] = ["days_per_week": .int(3),
            "schedule_fit": .object(["mode": .string("stretch"), "counted": .string("calendar"), "days": .int(3)])]
        let c = ProgramConstraintsDiff.merged(program: program, profile: .default, weekInPhase: 5, phase: "base")
        let sent = try JSONSerialization.jsonObject(with: JSONEncoder().encode(c)) as? [String: Any]
        let fit = sent?["schedule_fit"] as? [String: Any]
        // Whole: the mode, that its weeks are its own, and the days they were counted on.
        XCTAssertEqual(fit?["mode"] as? String, "stretch")
        XCTAssertEqual(fit?["counted"] as? String, "calendar")
        XCTAssertEqual(fit?["days"] as? Int, 3)
        // A first request (the refusal's "Stretch it" pressed) says only the mode.
        let first = try decode(RefusalPatch.self, #"{"schedule_fit": {"mode": "stretch"}}"#).applied(to: GenerateConstraints())
        let asked = try JSONSerialization.jsonObject(with: JSONEncoder().encode(first)) as? [String: Any]
        XCTAssertEqual(asked?["schedule_fit"] as? [String: String], ["mode": "stretch"])
    }

    func testARebuildKeepsTheProgramsFit() {
        let program: [String: JSONValue] = ["days_per_week": .int(3), "schedule_fit": .object(["mode": .string("compress")])]
        let c = ProgramConstraintsDiff.merged(program: program, profile: .default, weekInPhase: 2, phase: "base")
        XCTAssertEqual(c.scheduleFit, "compress")
    }

    func testAnotherTrackStartsAtItsOwnFirstPhase() throws {
        var c = GenerateConstraints()
        c.trackId = "double_bell_practice"
        c.startPhase = "practice"
        c.periodizationWeek = 4
        let out = try decode(RefusalPatch.self, #"{"track_id": "general_practice"}"#).applied(to: c)
        XCTAssertEqual(out.trackId, "general_practice")
        XCTAssertNil(out.startPhase)
        XCTAssertNil(out.periodizationWeek)
    }

    func testADraftsReasonsAreItsRefusalElseItsValidationErrors() throws {
        let own = try decode(GeneratedProgram.self, """
        {"weeks": [], "refusal": {"reasons": [{"code": "X", "message": "Needs a barbell.", "cause": "equipment",
           "severity": "error", "suggested_fix": "Add a barbell.",
           "fix": {"text": "Add a barbell.", "patch": {"equipment_add": ["barbell"]}}}]},
         "validation": {"feasible": false, "errors": [{"code": "X", "message": "Needs a barbell."}],
           "warnings": [], "info": []}}
        """)
        XCTAssertEqual(own.refusals.map(\.cause), ["equipment"])
        XCTAssertEqual(own.refusals.first?.patch?.equipmentAdd, ["barbell"])

        // A server from before the shape: the message is shown, nothing is offered.
        let older = try decode(GeneratedProgram.self, """
        {"weeks": [], "validation": {"feasible": false, "errors": [
           {"code": "INSUFFICIENT_DAYS", "message": "Needs 6 days.", "suggested_fix": "Train 6 days."}],
           "warnings": [], "info": []}}
        """)
        let reason = try XCTUnwrap(older.refusals.first)
        XCTAssertEqual(reason.message, "Needs 6 days.")
        XCTAssertEqual(reason.cause, "engine")
        XCTAssertEqual(reason.fixText, "Train 6 days.")
        XCTAssertNil(reason.patch)
    }

    func testWarningsAndNotesAreReadFromABuiltDraft() throws {
        let built = try decode(GeneratedProgram.self, """
        {"weeks": [], "validation": {"feasible": true, "errors": [],
           "warnings": [{"code": "EQUIPMENT_MISSING", "message": "'Row' needs a rower.", "cause": "equipment",
                         "severity": "warning", "fix": {"text": "Add rower.", "patch": {"equipment_add": ["rower"]}}}],
           "info": [{"code": "INJURY_ACTIVE", "message": "With Knee marked…", "cause": "injury", "severity": "info"}]}}
        """)
        XCTAssertEqual(built.cautions.map(\.cause), ["equipment", "injury"])
        XCTAssertEqual(built.cautions.first?.patch?.equipmentAdd, ["rower"])
    }

    func testAFailedRequestSaysTheServersReason() {
        let reasons = [Refusal(code: "TRACK_NOT_FOUND", message: "This method has no such track.", cause: "track")]
        XCTAssertEqual(RefusalWords.message(for: APIError.refused(reasons, 422), fallback: "x"),
                       "This method has no such track.")
        XCTAssertEqual(RefusalWords.message(for: APIError.serverErrorDetail(500, "It broke."), fallback: "x"), "It broke.")
        XCTAssertEqual(RefusalWords.message(for: APIError.serverError(500), fallback: "Could not build."), "Could not build.")
        XCTAssertTrue(RefusalWords.message(for: APIClient.Busy(), fallback: "x").contains("earlier request"))
        XCTAssertTrue(RefusalWords.message(for: URLError(.notConnectedToInternet), fallback: "x").contains("connection"))
    }

    func testAStatusBodyIsReadForItsReasons() {
        let body = Data(#"{"detail": "No such track.", "reasons": [{"code": "TRACK_NOT_FOUND", "message": "No such track.", "cause": "track", "severity": "error", "suggested_fix": null}]}"#.utf8)
        guard case APIError.refused(let reasons, 422) = APIClient.refusal(422, body, "x") else {
            return XCTFail("a body with reasons is a refusal")
        }
        XCTAssertEqual(reasons.first?.cause, "track")
        guard case APIError.serverErrorDetail(500, "Could not build") = APIClient.refusal(500, Data("<html>".utf8), "Could not build") else {
            return XCTFail("a body with nothing to read keeps the fallback")
        }
    }

    func testTheImpactsUnblockingFixCarriesItsPatch() throws {
        let impact = try decode(ConstraintImpact.self, """
        {"feasible": false, "reference_generates": true, "lifts": {}, "lifted": ["equipment"],
         "refused": {"detail": "Needs a barbell.", "reasons": [
            {"code": "X", "message": "Needs a barbell.", "cause": "equipment", "severity": "error"}]},
         "unblocked_by": [{"cause": "equipment", "kind": "equipment", "text": "Add barbell to your equipment.",
                           "patch": {"equipment_add": ["barbell"]}}]}
        """)
        XCTAssertEqual(impact.unblockedBy.first?.patch?.equipmentAdd, ["barbell"])
        XCTAssertEqual(impact.refusals.first?.cause, "equipment")

        let change = try decode(ConstraintChangeResult.self, """
        {"affected": true, "comparable": true, "sessions": {"total": 6, "changed": 6}, "changes": [],
         "refused": true, "reasons": [{"code": "X", "message": "Needs a barbell.", "cause": "equipment"}]}
        """)
        XCTAssertTrue(change.refused)
        XCTAssertEqual(change.reasons.first?.message, "Needs a barbell.")
    }
}
