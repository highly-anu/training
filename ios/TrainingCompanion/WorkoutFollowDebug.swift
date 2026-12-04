import Foundation

/// Launch switches for looking at a followed watch workout on the simulator,
/// where no watch sends one — debug builds only (WorkoutPlayerDebug's
/// neighbour). Pass them as `SIMCTL_CHILD_<name>`:
///
/// - `TC_FOLLOW=<sessionKey>` — follow that session of today as if a watch
///   had started it ten minutes ago; `TC_FOLLOW_DATE=<yyyy-MM-dd>` for
///   another day's.
/// - `TC_FOLLOW_SOURCE=garmin` — as the Garmin's (the Apple Watch's otherwise).
/// - `TC_FOLLOW_STEP=<n>` — on step n; `TC_FOLLOW_STATE=rest|paused` — in a
///   rest after its first set, or paused.
/// - `TC_FOLLOW_OPEN=1` — and open its screen (the accessory otherwise);
///   alone, it opens the workout a watch or the server reports.
enum WorkoutFollowDebug {
    #if DEBUG
    private static let env = ProcessInfo.processInfo.environment
    #else
    private static let env: [String: String] = [:]
    #endif

    private static var taken = false

    @MainActor static func apply(open: @escaping () -> Void) {
        guard !taken else { return }
        guard let key = env["TC_FOLLOW"], !key.isEmpty else {
            // No made-up state: open whatever a watch (or the server) says.
            guard env["TC_FOLLOW_OPEN"] == "1" else { return }
            taken = true
            Task { @MainActor in
                for _ in 0..<40 where !WorkoutFollower.shared.isFollowing {
                    try? await Task.sleep(nanoseconds: 250_000_000)
                }
                if WorkoutFollower.shared.isFollowing { open() }
            }
            return
        }
        taken = true
        let now = Date()
        let iso = ISO8601DateFormatter()
        let df = DateFormatter()
        df.dateFormat = "yyyy-MM-dd"
        let state = env["TC_FOLLOW_STATE"]
        var live = LiveWorkout(sessionId: key, date: env["TC_FOLLOW_DATE"] ?? df.string(from: now),
                               source: env["TC_FOLLOW_SOURCE"] == LiveWorkout.garmin ? LiveWorkout.garmin : LiveWorkout.appleWatch,
                               startedAt: iso.string(from: now.addingTimeInterval(-600)), at: iso.string(from: now),
                               status: state == "paused" ? LiveWorkout.paused : LiveWorkout.running,
                               elapsedSec: 600, step: env["TC_FOLLOW_STEP"].flatMap(Int.init) ?? 0)
        live.setsDone = 1
        if state == "rest" {
            live.resting = true
            live.restLeftSec = 75
            live.restTotalSec = 120
        }
        Task { @MainActor in
            // The signed-in client arrives with the first sync configuration.
            for _ in 0..<40 where WorkoutFollower.shared.api == nil {
                try? await Task.sleep(nanoseconds: 250_000_000)
            }
            await WorkoutFollower.shared.receive(live)
            if env["TC_FOLLOW_OPEN"] == "1", WorkoutFollower.shared.isFollowing { open() }
        }
    }
}
