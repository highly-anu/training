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

    func testTheEssentialsAnAthleteLacksAreNamed() throws {
        let doc = try fixture()
        XCTAssertEqual(Set(doc.missingEssentials(in: ["kettlebell", "barbell"]).map(\.id)), ["rack", "plates"])
        XCTAssertTrue(doc.missingEssentials(in: ["barbell", "rack", "plates"]).isEmpty)
    }
}
