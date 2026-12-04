import SwiftUI

@main
struct TrainingCompanionWatchApp: App {
    @StateObject private var connectivity = WatchConnectivityManager()
    @StateObject private var workoutManager = WorkoutManager()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(connectivity)
                .environmentObject(workoutManager)
                .environmentObject(workoutManager.sessionState)
                .task {
                    // The phone follows a workout: the watch's state out,
                    // the phone's Pause and Resume in.
                    workoutManager.onLive = { [weak connectivity, weak workoutManager] live in
                        connectivity?.sendLive(live) { workoutManager?.liveSendFailed() }
                    }
                    connectivity.liveState = { [weak workoutManager] in workoutManager?.liveState() }
                    connectivity.onLiveCommand = { [weak workoutManager] command in
                        switch command {
                        case .pause: workoutManager?.pause()
                        case .resume: workoutManager?.resume()
                        }
                    }
                    if !WatchDebugLaunch.skipHealth { await workoutManager.requestAuthorization() }
                    if let id = WatchDebugLaunch.session { connectivity.pendingDeepLinkSessionId = id }
                }
                .onOpenURL { url in
                    // Handle deep links from the watch widget.
                    // trainingcompanion://start?session=<sessionId>  → navigate to that session
                    // trainingcompanion://today                       → open session list (default)
                    guard let components = URLComponents(url: url, resolvingAgainstBaseURL: false),
                          components.host == "start",
                          let sessionId = components.queryItems?.first(where: { $0.name == "session" })?.value
                    else { return }
                    connectivity.pendingDeepLinkSessionId = sessionId
                }
        }
    }
}
