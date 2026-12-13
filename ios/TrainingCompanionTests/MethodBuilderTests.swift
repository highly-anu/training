import XCTest
@testable import TrainingCompanion

/// The method builder on the phone (roadmap 21.6): what `/api/methods` and a
/// build answer, read from the answers the server's own test recorded for the
/// web (`frontend/src/mocks/fixtures/methods.json`, written by
/// `test_package_builder.py --write`), the request a build is started with,
/// and the words the screens say.
final class MethodBuilderTests: XCTestCase {
    private static let repo = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()

    private func recorded(_ key: String) throws -> Data {
        let file = try Data(contentsOf: Self.repo.appendingPathComponent("frontend/src/mocks/fixtures/methods.json"))
        let all = try XCTUnwrap(JSONSerialization.jsonObject(with: file) as? [String: Any])
        return try JSONSerialization.data(withJSONObject: try XCTUnwrap(all[key]))
    }

    private func build(_ key: String) throws -> MethodBuild {
        struct Envelope: Decodable { let build: MethodBuild }
        return try JSONDecoder().decode(Envelope.self, from: recorded(key)).build
    }

    func testARunningBuildIsOpenAndSaysWhatItIsDoing() throws {
        let running = try build("running")
        XCTAssertTrue(running.isOpen)
        XCTAssertFalse(running.isDone)
        XCTAssertEqual(MethodBuildWords.headline(running), "Writing the method")
        XCTAssertEqual(MethodBuildWords.stepIndex(running), 1)
        XCTAssertEqual(running.progress.detail, "4 files written")
        XCTAssertNil(running.revise)
        XCTAssertFalse((running.description ?? "").isEmpty)
    }

    func testADoneBuildNamesItsMethod() throws {
        let done = try build("done")
        XCTAssertTrue(done.isDone)
        XCTAssertFalse(done.isOpen)
        XCTAssertEqual(done.result?.packageId, "ub544b040_stones")
        XCTAssertFalse((done.result?.summary ?? "").isEmpty)
        XCTAssertEqual(MethodBuildWords.stepIndex(done), MethodBuildWords.steps.count)
    }

    func testAFailedBuildCarriesTheServersWords() throws {
        let failed = try build("failed")
        XCTAssertFalse(failed.isOpen)
        XCTAssertFalse(failed.isDone)
        XCTAssertEqual(failed.error?.code, "budget")
        XCTAssertTrue((failed.error?.message ?? "").hasPrefix("This method took more tries"))
    }

    func testTheListHasTheMethodsAndTheOpenBuild() throws {
        let methods = try JSONDecoder().decode(MethodsAnswer.self, from: recorded("methods"))
        XCTAssertTrue(methods.available)
        XCTAssertTrue(methods.isShown)
        XCTAssertEqual(methods.methods.map(\.id), ["ub544b040_stones"])
        XCTAssertEqual(methods.methods.first?.inUse, false)
        XCTAssertNil(methods.openBuild)
        XCTAssertNil(MethodBuildWords.unavailableReason(methods))

        let running = try JSONDecoder().decode(MethodsAnswer.self, from: recorded("methodsWhileRunning"))
        XCTAssertEqual(running.openBuild?.id, "build-1")
        XCTAssertTrue(running.methods.isEmpty)
    }

    func testAServerThatCannotBuildStillShowsTheMethods() throws {
        let methods = try JSONDecoder().decode(MethodsAnswer.self, from: recorded("unavailable"))
        XCTAssertFalse(methods.available)
        XCTAssertTrue(methods.isShown)
        XCTAssertEqual(methods.methods.count, 1)
        XCTAssertEqual(MethodBuildWords.unavailableReason(methods), "Methods cannot be built right now.")
    }

    func testAnAccountWithoutTheBuilderSeesNothing() throws {
        let body = #"{"available": false, "reason": "not_enabled", "methods": [], "builds": [], "limits": {"daily": 5, "remaining": 5, "kept": 20}}"#
        let methods = try JSONDecoder().decode(MethodsAnswer.self, from: Data(body.utf8))
        XCTAssertFalse(methods.isShown)
        XCTAssertEqual(MethodBuildWords.unavailableReason(methods),
                       "Building your own method is not turned on for this account.")
    }

    func testTheDaysBuildsRunOut() throws {
        let body = #"{"available": true, "reason": null, "methods": [], "builds": [], "limits": {"daily": 5, "remaining": 0, "kept": 20}}"#
        let methods = try JSONDecoder().decode(MethodsAnswer.self, from: Data(body.utf8))
        XCTAssertEqual(MethodBuildWords.unavailableReason(methods), "You have used today's builds. Try again tomorrow.")
    }

    func testEveryStageHasItsWordsAndItsStep() throws {
        func at(_ status: String, _ stage: String?) throws -> MethodBuild {
            let progress = stage.map { #"{"stage": "\#($0)"}"# } ?? "{}"
            return try JSONDecoder().decode(MethodBuild.self,
                                            from: Data(#"{"id": "b", "status": "\#(status)", "progress": \#(progress)}"#.utf8))
        }
        XCTAssertEqual(MethodBuildWords.headline(try at("queued", nil)), "Waiting to start")
        XCTAssertEqual(MethodBuildWords.headline(try at("running", "researching")), "Reading about the method")
        XCTAssertEqual(MethodBuildWords.stepIndex(try at("running", "researching")), 0)
        XCTAssertEqual(MethodBuildWords.headline(try at("running", "fixing")), "Fixing what the checks found")
        XCTAssertEqual(MethodBuildWords.stepIndex(try at("running", "fixing")), 2)
        XCTAssertEqual(MethodBuildWords.stepIndex(try at("running", "installing")), 3)
        XCTAssertEqual(MethodBuildWords.stepIndex(try at("running", "a stage a newer server names")), 0)
    }

    func testTheFormsTextIsHeldToItsLength() {
        XCTAssertNotNil(MethodBuildWords.textProblem("  too short  ", length: MethodBuildWords.descriptionLength, what: "a description"))
        XCTAssertNil(MethodBuildWords.textProblem(String(repeating: "a", count: 20), length: MethodBuildWords.descriptionLength, what: "a description"))
        XCTAssertNotNil(MethodBuildWords.textProblem(String(repeating: "a", count: 8001), length: MethodBuildWords.descriptionLength, what: "a description"))
        XCTAssertNil(MethodBuildWords.textProblem("Longer walks.", length: MethodBuildWords.noteLength, what: "the change"))
    }

    func testANewMethodsRequestCarriesTheWordsAndTheAnswers() throws {
        let request = MethodBuildRequest(text: "  Three strength days and two runs.  ", pastedText: "  ", webSearch: true,
                                         answers: .init(days: 5, minutes: 45, level: "novice", equipment: ["barbell"]),
                                         revises: nil)
        let sent = try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(request)) as? [String: Any])
        XCTAssertEqual(sent["description"] as? String, "Three strength days and two runs.")
        XCTAssertEqual(sent["webSearch"] as? Bool, true)
        XCTAssertNil(sent["pastedText"])
        XCTAssertNil(sent["revise"])
        let answers = try XCTUnwrap(sent["answers"] as? [String: Any])
        XCTAssertEqual(answers["days"] as? Int, 5)
        XCTAssertEqual(answers["minutes"] as? Int, 45)
        XCTAssertEqual(answers["level"] as? String, "novice")
        XCTAssertEqual(answers["equipment"] as? [String], ["barbell"])
    }

    func testARevisionsRequestNamesTheMethodAndTheChange() throws {
        let request = MethodBuildRequest(text: "Make the walks longer.", pastedText: "ignored for a revision", webSearch: false,
                                         answers: .init(days: 4, minutes: 60, level: "intermediate", equipment: []),
                                         revises: "ub544b040_stones")
        let sent = try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(request)) as? [String: Any])
        XCTAssertNil(sent["description"])
        XCTAssertNil(sent["pastedText"])
        let revise = try XCTUnwrap(sent["revise"] as? [String: Any])
        XCTAssertEqual(revise["packageId"] as? String, "ub544b040_stones")
        XCTAssertEqual(revise["note"] as? String, "Make the walks longer.")
    }

    func testAStartIsABuildOrARefusalInWords() throws {
        let queued = try recorded("running")
        guard case .build(let build) = MethodBuildWords.start(status: 202, body: queued) else {
            return XCTFail("a 202 with a build is a build")
        }
        XCTAssertEqual(build.id, "build-1")

        // The one already running is where the screen goes, not an error.
        var running = try XCTUnwrap(JSONSerialization.jsonObject(with: queued) as? [String: Any])
        running["error"] = "build_running"
        let conflict = try JSONSerialization.data(withJSONObject: running)
        XCTAssertEqual(MethodBuildWords.start(status: 409, body: conflict), .build(build))

        let limit = Data(#"{"error": "daily_limit", "detail": "You have used today's builds. Try again tomorrow."}"#.utf8)
        XCTAssertEqual(MethodBuildWords.start(status: 429, body: limit),
                       .refused("You have used today's builds. Try again tomorrow."))
        XCTAssertEqual(MethodBuildWords.start(status: 404, body: Data(#"{"error": "not_found"}"#.utf8)),
                       .refused("That method is no longer among yours."))
        XCTAssertEqual(MethodBuildWords.start(status: 502, body: Data("<html>".utf8)),
                       .refused("The build could not be started. Try again."))
    }

    func testADeleteSaysWhyItWasRefused() {
        XCTAssertNil(MethodBuildWords.deleteRefusal(status: 200, body: Data("{}".utf8)))
        XCTAssertEqual(MethodBuildWords.deleteRefusal(status: 409, body: Data(#"{"error": "in_use"}"#.utf8)),
                       "Your program is built from this method. Start another program first.")
        XCTAssertEqual(MethodBuildWords.deleteRefusal(status: 500, body: Data()),
                       "The method could not be deleted. Try again.")
    }

    func testARenameTidiesTheNameAndSaysWhyItWasRefused() throws {
        XCTAssertEqual(MethodBuildWords.cleanName("  Stone   days \n"), "Stone days")
        XCTAssertNil(MethodBuildWords.cleanName("   "))
        XCTAssertNil(MethodBuildWords.cleanName(String(repeating: "x", count: MethodBuildWords.nameMax + 1)))
        let body = try JSONSerialization.jsonObject(with: MethodBuildWords.renameBody("Stone days")) as? [String: String]
        XCTAssertEqual(body, ["name": "Stone days"])
        XCTAssertNil(MethodBuildWords.renameRefusal(status: 200, body: Data("{}".utf8)))
        XCTAssertEqual(MethodBuildWords.renameRefusal(
            status: 422, body: Data(#"{"error": "invalid_edit", "problems": [{"message": "the method: a name is 1 to 80 characters"}]}"#.utf8)),
            "the method: a name is 1 to 80 characters")
        XCTAssertEqual(MethodBuildWords.renameRefusal(status: 404, body: Data()), "This method is no longer among yours.")
        XCTAssertEqual(MethodBuildWords.renameRefusal(status: 503, body: Data()), "The method could not be renamed. Try again.")
    }

    func testADebugLaunchNamesItsScreen() {
        XCTAssertEqual(MethodRoute.describe(revises: nil).id, "describe:")
        XCTAssertNotEqual(MethodRoute.describe(revises: "a").id, MethodRoute.build("a").id)
    }

    // MARK: - The question round (roadmap 21.13)

    /// `frontend/src/mocks/fixtures/method-questions.json`, written by `test_build_questions.py --write`.
    private func asked(_ key: String) throws -> MethodQuestionRound {
        let file = try Data(contentsOf: Self.repo.appendingPathComponent("frontend/src/mocks/fixtures/method-questions.json"))
        let all = try XCTUnwrap(JSONSerialization.jsonObject(with: file) as? [String: Any])
        return try JSONDecoder().decode(MethodQuestionRound.self,
                                        from: JSONSerialization.data(withJSONObject: try XCTUnwrap(all[key])))
    }

    private let answers = MethodBuildRequest.Answers(days: 3, minutes: 60, level: "intermediate", equipment: ["barbell"])

    func testTheRoundIsReadAsTheServerAnswersIt() throws {
        let round = try asked("model")
        XCTAssertEqual(round.questions.map(\.id), ["start_loads", "source", "not_built"])
        XCTAssertEqual(round.questions[0].options.first?.needsText, true)
        XCTAssertEqual(round.questions[2].freeOptions, true)
        XCTAssertNil(round.questions[0].freeOptions)
        XCTAssertFalse(round.known.isEmpty)
        XCTAssertFalse(round.assumed.isEmpty)
        XCTAssertEqual(round.source, "model")
        let list = try asked("list")
        XCTAssertEqual(list.questions.count, 4)
        XCTAssertTrue(list.questions[0].multi)
    }

    func testAQuestionTakesOneChoiceOrSeveralWhereItDoes() throws {
        let loads = try asked("model").questions[0]
        let one = MethodBuildWords.pick(nil, pressing: "conservative", in: loads)
        XCTAssertEqual(one.choices, ["conservative"])
        XCTAssertEqual(MethodBuildWords.pick(one, pressing: "typed", in: loads).choices, ["typed"])
        XCTAssertEqual(MethodBuildWords.pick(one, pressing: "conservative", in: loads).choices, [])
        let goal = try asked("list").questions[0]
        let two = MethodBuildWords.pick(MethodBuildWords.pick(nil, pressing: "size", in: goal), pressing: "strength", in: goal)
        XCTAssertEqual(two.choices, ["strength", "size"])       // in the question's order
        XCTAssertEqual(MethodBuildWords.pick(two, pressing: "size", in: goal).choices, ["strength"])
    }

    func testAnAnswerThatNeedsALineIsHeld() throws {
        let loads = try asked("model").questions[0]
        XCTAssertNil(MethodBuildWords.pickProblem(loads, nil))
        XCTAssertNotNil(MethodBuildWords.pickProblem(loads, MethodQuestionPick(choices: ["typed"], text: " ")))
        XCTAssertNil(MethodBuildWords.pickProblem(loads, MethodQuestionPick(choices: ["typed"], text: "squat 80")))
        XCTAssertNotNil(MethodBuildWords.pickProblem(
            loads, MethodQuestionPick(text: String(repeating: "x", count: MethodBuildWords.answerMax + 1))))
        XCTAssertFalse(MethodQuestionPick(text: "  ").isAnswered)
        XCTAssertTrue(MethodQuestionPick(text: "my own way").isAnswered)
    }

    func testTheRoundSendsWhatWasAnsweredAndAssumesTheRest() throws {
        let round = try asked("model")
        let (loads, source, nearest) = (round.questions[0], round.questions[1], round.questions[2])
        let picks = [loads.id: MethodQuestionPick(choices: ["typed"], text: " squat 80 "),
                     nearest.id: MethodQuestionPick(choices: ["a"])]
        let sent = MethodBuildWords.roundAnswers(round, picks: picks)
        XCTAssertEqual(sent.clarifications, [
            MethodClarification(id: loads.id, choices: ["typed"], text: "squat 80", said: nil),
            MethodClarification(id: nearest.id, choices: [], text: nil,
                                said: "\(nearest.options[0].label). \(nearest.options[0].description)"),
        ])
        XCTAssertEqual(sent.assumed, round.assumed.map(\.id) + [source.id])
        let skipped = MethodBuildWords.roundAnswers(round, picks: picks, skip: true)
        XCTAssertTrue(skipped.clarifications.isEmpty)
        XCTAssertEqual(skipped.assumed, round.assumed.map(\.id) + round.questions.map(\.id))
    }

    func testABuildCarriesTheRoundOnlyWhenThereIsSomethingToSay() throws {
        let plain = MethodBuildRequest(text: "Three strength days and two easy runs.", pastedText: "", webSearch: false,
                                       answers: answers, revises: nil)
        func keys(_ request: MethodBuildRequest) throws -> [String: Any] {
            try XCTUnwrap(JSONSerialization.jsonObject(with: JSONEncoder().encode(request)) as? [String: Any])
        }
        XCTAssertNil(try keys(plain.with(nil))["clarifications"])
        XCTAssertNil(try keys(plain.with(MethodRoundAnswers()))["assumed"])
        let round = MethodRoundAnswers(clarifications: [MethodClarification(id: "progression", choices: ["earned"])],
                                       assumed: ["length"])
        let sent = try keys(plain.with(round))
        let first = try XCTUnwrap((sent["clarifications"] as? [[String: Any]])?.first)
        XCTAssertEqual(first["id"] as? String, "progression")
        XCTAssertEqual(first["choices"] as? [String], ["earned"])
        XCTAssertNil(first["text"])
        XCTAssertNil(first["said"])
        XCTAssertEqual(sent["assumed"] as? [String], ["length"])
    }
}
