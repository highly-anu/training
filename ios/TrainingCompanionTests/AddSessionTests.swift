import XCTest
@testable import TrainingCompanion

/// Adding a session (design-system §6.69): the server's options and a written
/// session decode from the route's own fixture (`test_session_add.py --write`,
/// `test_session_compose.py --write`), the library filter keeps the server's
/// order, a fix changes this session's settings only, and only what differs
/// from the profile is sent.
final class AddSessionTests: XCTestCase {
    private static let repo = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()

    private struct Recorded: Decodable {
        let options: AddOptions
        let composed: ComposeAnswer
    }

    private func fixture() throws -> Recorded {
        let data = try Data(contentsOf: Self.repo.appendingPathComponent("data/add_session_fixture.json"))
        return try JSONDecoder().decode(Recorded.self, from: data)
    }

    func testTheOptionsDecode() throws {
        let options = try fixture().options
        XCTAssertFalse(options.sessions.isEmpty)
        XCTAssertTrue(options.sessions.contains(where: \.fits))
        let unfit = try XCTUnwrap(options.sessions.first { !$0.fits })
        XCTAssertFalse(try XCTUnwrap(unfit.reason).text.isEmpty)
        XCTAssertEqual(options.constraints, options.profile, "nothing was changed for this session")
        XCTAssertTrue(options.differs.isEmpty)
        XCTAssertFalse(options.kinds.isEmpty)
        XCTAssertFalse(options.packages.isEmpty)
    }

    func testAWrittenSessionDecodesAsAnAddedGeneratedOne() throws {
        let answer = try fixture().composed
        XCTAssertTrue(answer.session.isAdded)
        XCTAssertTrue(answer.session.isGenerated)
        XCTAssertEqual(answer.session.generatedWhy, answer.why)
        XCTAssertFalse(answer.session.blocks.isEmpty, "drawn in its blocks")
        XCTAssertNil(ReplaceWorkoutSheet.borrowedLabel(answer.session), "no package owns it")
        XCTAssertTrue(answer.session.archetype?.id.hasPrefix("gen_") ?? false)
        // The draft goes back as it came: Another, Change It and Keep send it whole.
        let sent = try JSONEncoder().encode(ComposeRequest.Previous(draft: answer.draft, feedback: "no swings"))
        let json = try XCTUnwrap(JSONSerialization.jsonObject(with: sent) as? [String: Any])
        XCTAssertEqual((json["draft"] as? [String: Any])?["name"] as? String, "Hips, shoulders and swings")
        XCTAssertEqual(json["feedback"] as? String, "no swings")
    }

    func testTheLibraryFilterKeepsTheServersOrder() throws {
        let sessions = try fixture().options.sessions
        var filter = AddLibraryFilter()
        XCTAssertEqual(filter.apply(sessions).map(\.id), sessions.filter(\.fits).map(\.id))
        filter.onlyFits = false
        XCTAssertEqual(filter.apply(sessions).count, sessions.count)
        filter.kind = sessions[0].modality
        XCTAssertTrue(filter.apply(sessions).allSatisfy { $0.modality == sessions[0].modality })
        filter.kind = nil
        filter.package = try XCTUnwrap(sessions[0].package)
        XCTAssertTrue(filter.apply(sessions).allSatisfy { $0.package == sessions[0].package })
        filter.package = "program"
        XCTAssertTrue(filter.apply(sessions).allSatisfy(\.inProgram))
        filter.package = "all"
        filter.query = "zzzz"
        XCTAssertTrue(filter.apply(sessions).isEmpty)
        filter.query = String(sessions[0].name.split(separator: " ")[0]).lowercased()
        XCTAssertTrue(filter.apply(sessions).contains { $0.id == sessions[0].id })
    }

    func testAFixAddsItsEquipmentOnceAndOnlyWhatDiffersIsSent() throws {
        let options = try fixture().options
        let row = try XCTUnwrap(options.sessions.first { $0.reason?.fix != nil })
        let patch = try XCTUnwrap(row.reason?.fix?.patch)
        let fixed = options.constraints.applying(patch)
        XCTAssertEqual(fixed.equipment, options.constraints.equipment + (patch.equipmentAdd ?? []))
        XCTAssertEqual(fixed.applying(patch), fixed)

        XCTAssertTrue(options.constraints.overrides(from: options.profile).isEmpty)
        let overrides = fixed.overrides(from: options.profile)
        XCTAssertEqual(overrides.equipment, fixed.equipment)
        XCTAssertNil(overrides.trainingLevel)
        let request = AddOptionsRequest(weekIndex: 2, day: "Friday", phase: "base", overrides: overrides)
        let json = try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(request)) as? [String: Any])
        XCTAssertEqual(json["week_index"] as? Int, 2)
        XCTAssertEqual(Array((json["overrides"] as? [String: Any] ?? [:]).keys), ["equipment"])
        var reordered = options.profile
        reordered.equipment.reverse()
        XCTAssertTrue(reordered.overrides(from: options.profile).isEmpty, "the same equipment in another order")
    }

    func testAnAddSendsTheSheetsSettings() throws {
        let settings = AddSettings(equipment: ["kettlebell"], injuryFlags: ["knee"], trainingLevel: "novice",
                                   sessionTimeMinutes: 20, fatigueState: "fresh")
        let json = try XCTUnwrap(JSONSerialization.jsonObject(
            with: JSONEncoder().encode(GenerateSessionConstraints(settings))) as? [String: Any])
        XCTAssertEqual(json["equipment"] as? [String], ["kettlebell"])
        XCTAssertEqual(json["injury_flags"] as? [String], ["knee"])
        XCTAssertEqual(json["training_level"] as? String, "novice")
        XCTAssertEqual(json["session_time_minutes"] as? Int, 20)
        // An older call that names none leaves them to the server.
        let bare = try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(
            GenerateSessionConstraints(sessionTimeMinutes: 30, fatigueState: "normal"))) as? [String: Any])
        XCTAssertNil(bare["equipment"])
    }

    func testTheWords() {
        let on = ComposeState(available: true, reason: nil, daily: 12, remaining: 3)
        XCTAssertNil(AddSessionWords.unavailable(on))
        XCTAssertTrue(AddSessionWords.describeOffered(on))
        let used = ComposeState(available: false, reason: "daily_limit", daily: 12, remaining: 0)
        XCTAssertTrue(AddSessionWords.unavailable(used)?.contains("today") ?? false)
        XCTAssertTrue(AddSessionWords.describeOffered(used))
        let off = ComposeState(available: false, reason: "not_enabled", daily: 12, remaining: 0)
        XCTAssertNil(AddSessionWords.unavailable(off))
        XCTAssertFalse(AddSessionWords.describeOffered(off), "the tab is not shown at all")
        XCTAssertFalse(AddSessionWords.describeOffered(nil))

        XCTAssertNotNil(AddSessionWords.descriptionProblem("legs"))
        XCTAssertNil(AddSessionWords.descriptionProblem("easy hips and shoulders"))
        XCTAssertTrue(AddSessionWords.examples(loaded: ["lower"], minutes: 45)[1].contains("nothing heavy for the legs"))
        XCTAssertTrue(AddSessionWords.examples(loaded: [], minutes: 45)[1].contains("45-minute"))

        let settings = AddSettings(equipment: ["kettlebell", "open_space"], injuryFlags: ["knee"],
                                   trainingLevel: "intermediate", sessionTimeMinutes: 45, fatigueState: "normal")
        XCTAssertEqual(AddSessionWords.summary(settings, equipment: { $0.uppercased() }, injury: { $0 + "!" }),
                       "45 min · Intermediate · KETTLEBELL · knee!")
    }

    func testARefusedComposeIsTheServersSentence() {
        let body = Data(#"{"detail":"Say what you want to train.","compose":{"available":true,"reason":null,"daily":12,"remaining":11}}"#.utf8)
        guard case .refused(let text, let state) = AddSessionWords.outcome(status: 422, body: body) else {
            return XCTFail("a 422 is a refusal")
        }
        XCTAssertEqual(text, "Say what you want to train.")
        XCTAssertEqual(state?.remaining, 11)
        guard case .refused(let fallback, _) = AddSessionWords.outcome(status: 503, body: Data()) else { return XCTFail() }
        XCTAssertFalse(fallback.isEmpty)
    }
}
