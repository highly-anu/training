import XCTest
@testable import TrainingCompanion

/// How each profile choice bears on a track, as the phone reads it:
/// `data/profile_effects_fixture.json` (recorded by `test_profile_effects.py
/// --write`: Starting Strength's novice progression) decoded, and which
/// choices the tiles mark.
final class ProfileEffectsTests: XCTestCase {

    private static let repo = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()

    private func fixture() throws -> ProfileEffects {
        let data = try Data(contentsOf: Self.repo.appendingPathComponent("data/profile_effects_fixture.json"))
        return try JSONDecoder().decode(ProfileEffects.self, from: data)
    }

    func testTheDocumentDecodesWithEveryChoiceAnswered() throws {
        let doc = try fixture()
        XCTAssertEqual(doc.trackId, "linear_progression")
        XCTAssertEqual(doc.level, "novice")
        XCTAssertEqual(doc.equipment("barbell")?.status, "essential")
        XCTAssertEqual(doc.equipment("rower")?.status, "unused")
        XCTAssertEqual(doc.injury("shoulder_impingement")?.status, "blocks")
        XCTAssertEqual(doc.level("intermediate")?.status, "other_track")
        XCTAssertFalse(try XCTUnwrap(doc.equipment("barbell")).text.isEmpty)
        XCTAssertNil(doc.equipment("no_such_thing"))
    }

    func testAChoiceIsMarkedOnlyWhenItStopsTheTrackAsItStands() throws {
        let doc = try fixture()
        XCTAssertTrue(doc.stops(equipment: "barbell", selected: false))
        XCTAssertFalse(doc.stops(equipment: "barbell", selected: true))
        XCTAssertFalse(doc.stops(equipment: "rower", selected: false), "an implement it does not use never stops it")
        XCTAssertTrue(doc.stops(injury: "shoulder_impingement", selected: true))
        XCTAssertFalse(doc.stops(injury: "shoulder_impingement", selected: false))
    }

    func testTheWaysATrackFitsTheDaysAreTheServers() throws {
        let fit = try XCTUnwrap(try fixture().fit)
        // Starting Strength under its three days: compress, or stretch (not with an event date).
        XCTAssertEqual(fit.options(days: 2, hasEventDate: false).map(\.mode), ["as_written", "compress", "stretch"])
        XCTAssertEqual(fit.options(days: 2, hasEventDate: true).map(\.mode), ["as_written", "compress"])
        XCTAssertEqual(fit.options(days: 2, hasEventDate: false).first?.refused, true)
        XCTAssertEqual(fit.options(days: 3, hasEventDate: false).map(\.mode), ["as_written"])
        XCTAssertEqual(fit.resolved("compress", days: 2, hasEventDate: false), "compress")
        XCTAssertNil(fit.resolved("compress", days: 3, hasEventDate: false), "a fit these days do not offer is let go")
        XCTAssertNil(fit.resolved("as_written", days: 2, hasEventDate: false), "as written sends nothing")
        // Refused as written: a way has to be picked; on its own days, none.
        XCTAssertTrue(fit.needsChoice(nil, days: 2, hasEventDate: false))
        XCTAssertFalse(fit.needsChoice("compress", days: 2, hasEventDate: false))
        XCTAssertFalse(fit.needsChoice(nil, days: 3, hasEventDate: false))
    }

    func testStretchIsNeverOfferedWithAnEventDate() throws {
        let fit = try JSONDecoder().decode(ProfileEffects.Fit.self, from: Data("""
        {"least_days": 5, "written_days": 6, "by_days": {"3": [
          {"mode": "as_written", "text": "Needs 5.", "refused": true},
          {"mode": "compress", "text": "Compress it into your 3 days.", "note": "Sessions share a day."},
          {"mode": "stretch", "text": "Stretch it over 21 weeks instead of 12.", "note": "Every session is kept."}]}}
        """.utf8))
        XCTAssertEqual(fit.options(days: 3, hasEventDate: false).map(\.mode), ["as_written", "compress", "stretch"])
        XCTAssertEqual(fit.options(days: 3, hasEventDate: true).map(\.mode), ["as_written", "compress"])
        XCTAssertNil(fit.resolved("stretch", days: 3, hasEventDate: true))
        XCTAssertEqual(fit.resolved("stretch", days: 3, hasEventDate: false), "stretch")
        XCTAssertTrue(fit.options(days: 6, hasEventDate: false).isEmpty)
        // Finishing sooner is the server's to offer, and never beside an event date either.
        let more = try JSONDecoder().decode(ProfileEffects.Fit.self, from: Data("""
        {"by_days": {"5": [{"mode": "as_written", "text": "Runs as written."},
          {"mode": "condense", "text": "Finish sooner: 3 weeks instead of 4.", "note": "The method allows it."}]}}
        """.utf8))
        XCTAssertEqual(more.options(days: 5, hasEventDate: false).map(\.mode), ["as_written", "condense"])
        XCTAssertEqual(more.options(days: 5, hasEventDate: true).map(\.mode), ["as_written"])
        XCTAssertEqual(more.resolved("condense", days: 5, hasEventDate: false), "condense")
    }

    func testTheEssentialsAnAthleteLacksAreNamed() throws {
        let doc = try fixture()
        XCTAssertEqual(Set(doc.missingEssentials(in: ["kettlebell", "barbell"]).map(\.id)), ["rack", "plates"])
        XCTAssertTrue(doc.missingEssentials(in: ["barbell", "rack", "plates"]).isEmpty)
    }
}
