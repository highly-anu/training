import XCTest
@testable import TrainingCompanion

/// The developer's API target and the deep links that let a simulator be
/// driven to any section from the command line.
final class APITargetAndDeepLinkTests: XCTestCase {

    private func scratchDefaults() throws -> UserDefaults {
        let name = "APITargetTests.\(UUID().uuidString)"
        let d = try XCTUnwrap(UserDefaults(suiteName: name))
        addTeardownBlock { d.removePersistentDomain(forName: name) }
        return d
    }

    func testResolvePrefersEnvironmentThenOverrideThenProduction() throws {
        let d = try scratchDefaults()
        XCTAssertEqual(APITarget.resolve(environment: [:], defaults: d, production: "https://prod/api", simulator: false), "https://prod/api")
        APITarget.setOverride("http://localhost:8000/api", defaults: d)
        XCTAssertEqual(APITarget.resolve(environment: [:], defaults: d, production: "https://prod/api", simulator: false), "http://localhost:8000/api")
        XCTAssertEqual(APITarget.resolve(environment: ["API_BASE_URL": "http://127.0.0.1:9000/api"], defaults: d,
                                         production: "https://prod/api", simulator: false),
                       "http://127.0.0.1:9000/api", "the launch environment wins for one launch")
        APITarget.setOverride("   ", defaults: d)
        XCTAssertEqual(APITarget.resolve(environment: [:], defaults: d, production: "https://prod/api", simulator: false), "https://prod/api",
                       "a blank override is no override")
        XCTAssertNil(d.string(forKey: APITarget.overrideDefaultsKey))
    }

    /// A simulator reads production only when asked to: with nothing chosen it
    /// talks to the local server (the quota outage of 2026-11-27).
    func testASimulatorDefaultsToTheLocalServer() throws {
        let d = try scratchDefaults()
        func target(_ env: [String: String] = [:]) -> String {
            APITarget.resolve(environment: env, defaults: d, production: "https://prod/api", simulator: true)
        }
        XCTAssertEqual(target(), APITarget.localBaseURL)
        XCTAssertEqual(target(["API_BASE_URL": "https://prod/api"]), "https://prod/api", "asked for in the launch")

        APITarget.choose(local: false, defaults: d, simulator: true)
        XCTAssertEqual(d.string(forKey: APITarget.overrideDefaultsKey), APITarget.productionBaseURL,
                       "production is stored as itself, so it stays chosen")
        APITarget.choose(local: true, defaults: d, simulator: true)
        XCTAssertNil(d.string(forKey: APITarget.overrideDefaultsKey))
        XCTAssertEqual(target(), APITarget.localBaseURL)
    }

    func testADeviceDefaultsToProduction() throws {
        let d = try scratchDefaults()
        APITarget.choose(local: true, defaults: d, simulator: false)
        XCTAssertEqual(APITarget.resolve(environment: [:], defaults: d, production: "https://prod/api", simulator: false),
                       APITarget.localBaseURL)
        APITarget.choose(local: false, defaults: d, simulator: false)
        XCTAssertNil(d.string(forKey: APITarget.overrideDefaultsKey))
        XCTAssertEqual(APITarget.resolve(environment: [:], defaults: d, production: "https://prod/api", simulator: false),
                       "https://prod/api")
    }

    func testLocalMeansThisMachine() {
        XCTAssertTrue(APITarget.isLocal("http://localhost:8000/api"))
        XCTAssertTrue(APITarget.isLocal("http://127.0.0.1:8000/api"))
        XCTAssertTrue(APITarget.isLocal("http://cesars-mac.local:8000/api"))
        XCTAssertFalse(APITarget.isLocal("https://training-api.fly.dev/api"))
        XCTAssertFalse(APITarget.isLocal("not a url"))
    }

    func testDeepLinksRouteToTabsAndSections() throws {
        func parse(_ s: String) -> DeepLink? { DeepLink.parse(URL(string: s)!) }
        XCTAssertEqual(parse("trainingcompanion://today"), .tab(.dashboard))
        XCTAssertEqual(parse("trainingcompanion://session?key=3-Monday-0"), .session("3-Monday-0"),
                       "the widget's link opens that session")
        XCTAssertEqual(parse("trainingcompanion://program"), .tab(.program))
        XCTAssertEqual(parse("trainingcompanion://profile"), .tab(.profile))
        XCTAssertEqual(parse("trainingcompanion://profile?section=equipment"), .profile(.equipment))
        XCTAssertEqual(parse("trainingcompanion://log"), .tab(.log))
        XCTAssertEqual(parse("trainingcompanion://log?section=activity"), .log(.activity))
        XCTAssertEqual(parse("trainingcompanion://log?section=sessions"), .logActivity(.sessions),
                       "Sessions was a section; it is Activity's type now")
        XCTAssertEqual(parse("trainingcompanion://log?section=workouts"), .logActivity(.workouts))
        XCTAssertEqual(parse("trainingcompanion://log?section=linking"), .log(.linking))
        XCTAssertEqual(parse("trainingcompanion://log?section=suggestions"), .log(.linking))  // the old name
        XCTAssertEqual(parse("trainingcompanion://profile?section=nope"), .tab(.profile))
        XCTAssertEqual(parse("trainingcompanion://analytics"), .tab(.analytics))
        // Program merged into Progress on 2026-10-23; the old link lands there.
        XCTAssertEqual(parse("trainingcompanion://analytics?section=program"), .analytics(.progress))
        XCTAssertEqual(parse("trainingcompanion://analytics?section=Recovery"), .analytics(.recovery))
        XCTAssertEqual(parse("trainingcompanion://program?section=overview"), .program(.overview))
        XCTAssertEqual(parse("trainingcompanion://program?section=overview&phase=2"), .programPhase("2"),
                       "Overview pushes the third phase's screen")
        XCTAssertEqual(parse("trainingcompanion://program?section=overview&phase=Compare"), .programPhase("compare"))
        XCTAssertEqual(parse("trainingcompanion://program?section=overview&phase=-1"), .program(.overview),
                       "a phase that names nothing lands on the section")
        XCTAssertEqual(parse("trainingcompanion://program?section=overview&phase=base"), .program(.overview))
        XCTAssertEqual(parse("trainingcompanion://program"), .tab(.program))
        XCTAssertEqual(parse("trainingcompanion://analytics?section=load"), .analytics(.load))
        XCTAssertEqual(parse("trainingcompanion://analytics?section=progress&measure=bar_load"),
                       .analyticsDetail(.measure("bar_load")), "Progress pushes that measure's screen")
        XCTAssertEqual(parse("trainingcompanion://analytics?section=progress&exercise=back_squat"),
                       .analyticsDetail(.exercise("back_squat")))
        XCTAssertEqual(parse("trainingcompanion://analytics?section=recovery&open=resting-hr"),
                       .analyticsDetail(.restingHR), "Recovery pushes the resting-HR screen")
        XCTAssertEqual(parse("trainingcompanion://analytics?open=readiness"), .analyticsDetail(.readiness))
        XCTAssertEqual(parse("trainingcompanion://analytics?open=pmc"), .analyticsDetail(.pmc))
        XCTAssertEqual(parse("trainingcompanion://analytics?open=shapes"), .analyticsDetail(.sessionShapes))
        XCTAssertEqual(parse("trainingcompanion://analytics?open=workouts"), .analyticsDetail(.sessionShapes),
                       "Session shapes are Workouts since 2026-10-23")
        XCTAssertEqual(parse("trainingcompanion://analytics?open=movement"), .analyticsDetail(.movement))
        XCTAssertEqual(AppRouter.AnalyticsDetail.movement.section, .progress, "parked, but still Progress's")
        XCTAssertEqual(AppRouter.AnalyticsDetail.sessionShapes.section, .progress)
        XCTAssertEqual(AppRouter.AnalyticsDetail.exercise("back_squat").section, .progress)
        // Every card's detail (design-system §6.37), and the section each belongs to.
        let cards: [(String, AppRouter.AnalyticsDetail, AnalyticsTab)] = [
            ("score", .score, .progress), ("scorecard", .scorecard, .progress), ("intensity", .intensity, .progress),
            ("load-focus", .loadFocus, .load), ("mix", .mix, .load), ("weekly", .weekly, .load),
            ("block-load", .blockLoad, .blocks)]
        for (open, detail, section) in cards {
            XCTAssertEqual(parse("trainingcompanion://analytics?open=\(open)"), .analyticsDetail(detail), open)
            XCTAssertEqual(detail.section, section, open)
        }
        XCTAssertEqual(parse("trainingcompanion://analytics?section=recovery&open=nope"), .analytics(.recovery))
        XCTAssertEqual(parse("trainingcompanion://analytics?section=progress&measure="), .analytics(.progress),
                       "an empty id lands on the section")
        XCTAssertEqual(parse("trainingcompanion://analytics?section=blocks"), .analytics(.blocks))
        XCTAssertEqual(parse("trainingcompanion://analytics?section=overview"), .analytics(.load), "the old name of Load")
        XCTAssertEqual(parse("trainingcompanion://analytics?section=development"), .analytics(.blocks), "the web's old name of Blocks")
        XCTAssertEqual(parse("trainingcompanion://analytics?section=nope"), .tab(.analytics), "an unknown section still opens the tab")
        XCTAssertNil(parse("https://example.com/analytics"), "only our scheme")
        XCTAssertNil(parse("trainingcompanion://settings"), "no such destination")
    }

    func testLaunchEnvironmentRoute() {
        XCTAssertEqual(DeepLink.fromLaunchEnvironment(["TC_ROUTE": "trainingcompanion://analytics?section=program"]),
                       .analytics(.progress))
        XCTAssertNil(DeepLink.fromLaunchEnvironment([:]))
        XCTAssertNil(DeepLink.fromLaunchEnvironment(["TC_ROUTE": "not a url at all"]))
    }

    @MainActor
    func testRouterOpensADeepLink() async {
        let router = AppRouter()
        router.open(.analytics(.blocks))
        XCTAssertEqual(router.tab, .analytics)
        XCTAssertEqual(router.analyticsSection, .blocks)
        router.open(.tab(.profile))
        XCTAssertEqual(router.tab, .profile)
        router.open(.analyticsDetail(.exercise("back_squat")))
        XCTAssertEqual(router.tab, .analytics)
        XCTAssertEqual(router.analyticsSection, .progress)
        XCTAssertEqual(router.pendingAnalyticsDetail, .exercise("back_squat"))
        router.open(.analyticsDetail(.sleep))
        XCTAssertEqual(router.analyticsSection, .recovery, "a Recovery detail opens Recovery")
        router.open(.programPhase("compare"))
        XCTAssertEqual(router.tab, .program)
        XCTAssertEqual(router.programSection, .overview)
        XCTAssertEqual(router.pendingProgramPhase, "compare")
    }
}
