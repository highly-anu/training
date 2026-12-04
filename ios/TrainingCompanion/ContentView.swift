import SwiftUI

struct ContentView: View {
    @EnvironmentObject var auth: AuthManager
    @StateObject private var sync = SyncManager()
    @StateObject private var appState = AppState()
    @StateObject private var router = AppRouter()
    @Environment(\.scenePhase) private var scenePhase

    /// A link opened while nobody was signed in, opened once someone is
    /// (a shared link survives the sign-in; it used to be dropped).
    @State private var keptLink: DeepLink? = nil

    var body: some View {
        signedInOrOut
            .onOpenURL { url in
                // .fit file import
                if url.pathExtension.lowercased() == "fit" {
                    if auth.isSignedIn { appState.pendingFITURL = url }
                    return
                }
                // trainingcompanion://today | session?key=… (widgets) | program |
                // analytics?section=… | profile | share?token=… — through the router (§6.9).
                guard let link = DeepLink.parse(url) else { return }
                if auth.isSignedIn {
                    router.open(link)
                } else if link.survivesSignIn {
                    keptLink = link
                }
            }
    }

    @ViewBuilder
    private var signedInOrOut: some View {
        if auth.isSignedIn {
            MainTabView()
                .environmentObject(router)
                .environmentObject(sync)
                .environmentObject(appState)
                .onAppear {
                    sync.configure(auth: auth, appState: appState)
                    appState.configure(auth: auth)
                    // Load everything except workouts immediately (Today tab needs program/profile/logs).
                    Task { await appState.loadAllExceptWorkouts() }
                    // HealthKit + Watch sync, then reload everything including workouts once.
                    Task {
                        do {
                            try await HealthKitManager.shared.requestPermissions()
                        } catch {
                            sync.lastError = "HealthKit: \(error.localizedDescription)"
                        }
                        await sync.syncAll()
                        await appState.loadAll()
                        presentRequestedWorkoutComplete()

                        // Near-real-time import: HealthKit wakes us when a new
                        // workout is written, instead of waiting for the ~6h
                        // background refresh. Observer queries must be
                        // re-registered every launch. Background delivery needs
                        // an entitlement, so a failure here is expected on
                        // builds without it and simply leaves the 6h path.
                        do {
                            try await HealthKitManager.shared.enableWorkoutBackgroundDelivery()
                        } catch {
                            AppLogger.shared.log(
                                "workout-import: background delivery unavailable — \(error.localizedDescription)")
                        }
                        HealthKitManager.shared.startWorkoutObserver {
                            await sync.importHealthWorkouts()
                            await appState.loadAll()
                        }
                    }
                    scheduleNextSync()
                    // A section asked for at launch (run_sim.sh ROUTE=…).
                    if let link = DeepLink.fromLaunchEnvironment() { router.open(link) }
                    if let kept = keptLink {
                        keptLink = nil
                        router.open(kept)
                    }
                }
                .onChange(of: router.pendingWorkoutComplete) { _, _ in
                    if !appState.importedWorkouts.isEmpty { presentRequestedWorkoutComplete() }
                }
                .sheet(isPresented: Binding(
                    get: { router.pendingCompare != nil },
                    set: { if !$0 { router.pendingCompare = nil } }
                )) {
                    NavigationStack {
                        PhilosophyCompareView(ids: router.pendingCompare ?? [])
                            .toolbar {
                                ToolbarItem(placement: .topBarTrailing) { Button("Done") { router.pendingCompare = nil } }
                            }
                    }
                    .environmentObject(appState)
                }
                // The "Workout complete" moment (§6.30): a workout stored since
                // the phone last looked, from any source.
                .sheet(item: Binding(
                    get: { appState.completedWorkout },
                    set: { if $0 == nil { appState.finishCompletedWorkout() } }
                )) { workout in
                    WorkoutCompleteSheet(workout: workout)
                        .id(workout.id)   // a fresh view, and fresh state, per workout
                        .environmentObject(appState)
                }
                .onChange(of: scenePhase) { _, phase in
                    // Also a workout noticed while the app was in the
                    // background (a watch upload wakes it), whose sheet could
                    // not come up then; the refresh may not be due.
                    if phase == .active {
                        Task {
                            await appState.refreshIfStale()
                            appState.noticeCompletedWorkout()
                            // Session logs saved while there was no connection.
                            await appState.flushSessionLogs()
                        }
                    }
                }
                .onReceive(NotificationCenter.default.publisher(for: .watchWorkoutStored)) { _ in
                    Task { await appState.refreshAfterWatchWorkout() }
                }
                // A shared link (design-system §6.63), over whatever tab is showing.
                .sheet(item: $router.pendingShare) { request in
                    SharedLinkView(token: request.token)
                        .environmentObject(appState)
                }
                .sheet(isPresented: Binding(
                    get: { appState.pendingFITURL != nil },
                    set: { if !$0 { appState.pendingFITURL = nil } }
                )) {
                    FITImportSheet()
                        .environmentObject(appState)
                }
        } else {
            AuthView()
        }
    }

    private func presentRequestedWorkoutComplete() {
        guard let request = router.pendingWorkoutComplete else { return }
        router.clearPendingWorkoutComplete()
        if request == AppRouter.workoutCompleteDemo {
            appState.presentCompletedWorkoutDemo()
        } else {
            appState.presentCompletedWorkout(id: request.isEmpty ? nil : request)
        }
    }
}

// MARK: - Main Tab View

/// Five tabs: Today, Program, Log, Analytics, Profile. Connections, devices,
/// sync status and sign-out live under Profile ▸ Settings — the old "Sync"
/// tab was a debug screen holding the only sign-out and the integration
/// toggles. Log (2026-10-01) is the record: recorded workouts, the
/// suggestions inbox, and what was logged against planned sessions.
struct MainTabView: View {
    @EnvironmentObject var router: AppRouter
    @EnvironmentObject var appState: AppState
    @Environment(\.scenePhase) private var scenePhase
    @ObservedObject private var kept = KeptWorkout.shared
    /// A watch's workout the phone follows (§6.68); the phone's own kept
    /// workout comes first.
    @ObservedObject private var follower = WorkoutFollower.shared
    @State private var resumed: WorkoutPlayerModel.Target? = nil
    @State private var showFollowed = false
    @Namespace private var playerZoom

    var body: some View {
        TabView(selection: $router.tab) {
            Tab("Today", systemImage: "sun.max", value: AppRouter.Tab.dashboard) { TodayView() }
            Tab("Program", systemImage: "calendar", value: AppRouter.Tab.program) { ProgramView() }
            Tab("Analytics", systemImage: "chart.bar.xaxis", value: AppRouter.Tab.analytics) { AnalyticsView() }
            Tab("Log", systemImage: "list.clipboard", value: AppRouter.Tab.log) { LogView() }
            Tab("Profile", systemImage: "person", value: AppRouter.Tab.profile) { ProfileView() }
        }
        .tabBarMinimizeBehavior(.onScrollDown)
        // The workout the player kept: the way back into it from any tab
        // (§6.45). It was a card on Today until 1.37.
        .tabViewBottomAccessory(isEnabled: kept.record != nil || follower.isFollowing) {
            if let record = kept.record {
                KeptWorkoutAccessory(record: record,
                                     open: { AppHaptics.medium(); resumed = record.target },
                                     discard: { kept.discard() })
                    .matchedTransitionSource(id: "kept-workout", in: playerZoom)
            } else if follower.isFollowing {
                FollowedWorkoutAccessory(follower: follower) { AppHaptics.medium(); showFollowed = true }
                    .matchedTransitionSource(id: "followed-workout", in: playerZoom)
            }
        }
        .fullScreenCover(isPresented: $showFollowed) {
            WorkoutFollowView(follower: follower) { showFollowed = false }
                .appZoom(from: "followed-workout", in: playerZoom)
        }
        .fullScreenCover(item: $resumed, onDismiss: { kept.refresh() }) { target in
            WorkoutPlayerView(player: .resumingIfKept(target), fallback: nil) { resumed = nil }
                .environmentObject(appState)
                .appZoom(from: "kept-workout", in: playerZoom)
        }
        .onChange(of: scenePhase) {
            if scenePhase == .active { kept.refresh() }
            follower.setActive(scenePhase == .active)
        }
        .task { follower.setActive(scenePhase == .active) }
        .onAppear { WorkoutFollowDebug.apply { showFollowed = true } }
    }
}

/// The tab bar's accessory while a workout is kept: its name and where it
/// stands, a tap back into the player, and the way to let it go.
struct KeptWorkoutAccessory: View {
    let record: ActiveWorkoutStore.Record
    let open: () -> Void
    let discard: () -> Void
    @Environment(\.tabViewBottomAccessoryPlacement) private var placement

    var body: some View {
        HStack(spacing: AppMetrics.gapSmall) {
            Button(action: open) {
                HStack(spacing: AppMetrics.gapSmall) {
                    Image(systemName: record.finished ? "checkmark.circle.fill" : "play.circle.fill")
                        .font(.title3)
                        .foregroundStyle(.tint)
                    if placement == .inline {
                        Text("\(record.finished ? "Review" : "Resume") · \(record.progressText)")
                            .font(.footnote.weight(.semibold))
                            .lineLimit(1)
                    } else {
                        VStack(alignment: .leading, spacing: 0) {
                            Text(record.target.title)
                                .font(.footnote.weight(.semibold))
                                .lineLimit(1)
                            Text("\(record.finished ? "Review" : "Resume") · \(record.progressText)")
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                                .lineLimit(1)
                        }
                    }
                    Spacer(minLength: 0)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("\(record.finished ? "Review" : "Resume") \(record.target.title), \(record.progressText)")
            Menu {
                Button("Discard workout", systemImage: "trash", role: .destructive, action: discard)
            } label: {
                Image(systemName: "ellipsis")
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .foregroundStyle(.secondary)
            .accessibilityLabel("Workout options")
        }
        .padding(.leading, AppMetrics.gapLarge)
        .padding(.trailing, AppMetrics.gapTight)
    }
}
