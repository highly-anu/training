import Combine
import CoreLocation
import Foundation
import HealthKit
import WatchKit

@MainActor
final class WorkoutManager: NSObject, ObservableObject {

    let sessionState = WorkoutSessionState()

    @Published var isWorkoutActive = false

    private let healthStore = HKHealthStore()
    private var workoutSession: HKWorkoutSession?
    private var workoutBuilder: HKLiveWorkoutBuilder?
    private var activeSession: WatchSession?
    private var maxHR: Int = 190

    private var elapsedTimer: Timer?
    /// The metronome's own beat: the 1 Hz tick is too slow for 70 RPM.
    private var metronomeTimer: Timer?
    private var metronomeInterval: TimeInterval = 0

    // GPS
    private var locationManager: CLLocationManager?
    private var routeBuilder: HKWorkoutRouteBuilder?
    private var gpsPoints: [(location: CLLocation, bpm: Int)] = []

    // Timestamped HR samples for per-exercise correlation and rich HR timeline
    private var hrTimestampedSamples: [(t: Int, b: Int)] = []

    // Session start time (used to compute integer offsets for samples)
    private var workoutStartedAt: Date?

    /// Where the workout stands, handed to the phone at each move so it can
    /// follow (WorkoutLive.swift); the app sets it to the connectivity
    /// manager's send. The key of the state sent last, and when a failed
    /// send may be tried again.
    var onLive: ((LiveWorkout) -> Void)?
    private var sentLiveKey: String?
    private var liveRetryAt: Date?

    // MARK: - Authorization

    func requestAuthorization() async {
        guard HKHealthStore.isHealthDataAvailable() else { return }
        let shareTypes: Set<HKSampleType> = [
            HKObjectType.workoutType(),
            HKObjectType.quantityType(forIdentifier: .heartRate)!,
            HKObjectType.quantityType(forIdentifier: .activeEnergyBurned)!,
            HKObjectType.quantityType(forIdentifier: .distanceWalkingRunning)!,
            HKObjectType.quantityType(forIdentifier: .distanceCycling)!,
            HKObjectType.quantityType(forIdentifier: .runningSpeed)!,
            HKObjectType.quantityType(forIdentifier: .stepCount)!,
            HKSeriesType.workoutRoute(),
        ]
        let readTypes: Set<HKObjectType> = [
            HKObjectType.workoutType(),
            HKObjectType.quantityType(forIdentifier: .heartRate)!,
            HKObjectType.quantityType(forIdentifier: .activeEnergyBurned)!,
            HKObjectType.quantityType(forIdentifier: .distanceWalkingRunning)!,
            HKObjectType.quantityType(forIdentifier: .distanceCycling)!,
            HKObjectType.quantityType(forIdentifier: .runningSpeed)!,
            HKObjectType.quantityType(forIdentifier: .stepCount)!,
        ]
        try? await healthStore.requestAuthorization(toShare: shareTypes, read: readTypes)
    }

    // MARK: - Start workout

    func startWorkout(session: WatchSession, maxHR: Int = 190) async {
        activeSession = session
        self.maxHR = maxHR
        workoutStartedAt = Date()
        gpsPoints = []
        hrTimestampedSamples = []
        sessionState.cues = WatchCueOutput.shared
        sessionState.startSession(session)
        startElapsedTimer()
        isWorkoutActive = true
        sentLiveKey = nil
        liveRetryAt = nil
        sendLiveIfMoved()

        guard HKHealthStore.isHealthDataAvailable() else { return }
        let config = HKWorkoutConfiguration()
        let kind = WatchActivityKind.of(modalityId: session.modalityId, family: session.modalityDisplay?.family)
        config.activityType = hkActivityType(for: kind)
        config.locationType = kind.outdoor ? .outdoor : .unknown

        do {
            let hkSession = try HKWorkoutSession(healthStore: healthStore,
                                                  configuration: config)
            let builder = hkSession.associatedWorkoutBuilder()
            builder.dataSource = HKLiveWorkoutDataSource(healthStore: healthStore,
                                                          workoutConfiguration: config)
            hkSession.delegate = self
            builder.delegate = self
            workoutSession = hkSession
            workoutBuilder = builder

            // Route builder for GPS persistence in HealthKit store
            if config.locationType == .outdoor {
                routeBuilder = HKWorkoutRouteBuilder(healthStore: healthStore, device: nil)
            }

            try await builder.beginCollection(at: Date())
            hkSession.startActivity(with: Date())
        } catch {
            // Simulator or capability issue — continue without HK session
        }
    }

    // MARK: - End workout

    func endWorkout() async {
        stopElapsedTimer()
        setMetronome(0)
        sendLiveEnded()
        workoutSession?.end()
        var completedWorkout: HKWorkout?
        if let builder = workoutBuilder {
            try? await builder.endCollection(at: Date())
            completedWorkout = try? await builder.finishWorkout()
        }
        // Commit GPS route to HealthKit store
        if let route = routeBuilder, let workout = completedWorkout {
            _ = try? await route.finishRoute(with: workout, metadata: nil)
        } else {
            routeBuilder?.discard()
        }
        locationManager?.stopUpdatingLocation()
        workoutSession = nil
        workoutBuilder = nil
        routeBuilder = nil
        isWorkoutActive = false
    }

    // MARK: - Pause

    /// Pause the whole workout: every clock of the engine and the session's
    /// time stand, and HealthKit's workout with them — as the phone's Pause
    /// and the Garmin's START. The watch's own pause (both buttons pressed)
    /// comes in through the session's delegate and holds the engine the same.
    func pause() {
        guard isWorkoutActive, !sessionState.isPaused else { return }
        sessionState.pauseWorkout()
        workoutSession?.pause()
        setMetronome(0)
        sendLiveIfMoved()
    }

    func resume() {
        guard sessionState.isPaused else { return }
        sessionState.resumeWorkout()
        workoutSession?.resume()
        sendLiveIfMoved()
    }

    func togglePause() {
        sessionState.isPaused ? resume() : pause()
    }

    // MARK: - Live state (the phone follows)

    /// The workout as the phone needs it to stand where the watch does; nil
    /// when none is running.
    func liveState() -> LiveWorkout? {
        guard isWorkoutActive, let session = activeSession, let startedAt = workoutStartedAt else { return nil }
        return sessionState.live(sessionId: session.sessionId, date: Self.day(startedAt),
                                 source: LiveWorkout.appleWatch, startedAt: startedAt)
    }

    /// Sent when the workout moved — a step, a set, a round, a rest, a
    /// clock started, pause — never for a second of a clock: the phone's
    /// engine counts those itself.
    private func sendLiveIfMoved() {
        guard let live = liveState(), live.moveKey != sentLiveKey else { return }
        if let retry = liveRetryAt, retry > Date() { return }
        liveRetryAt = nil
        sentLiveKey = live.moveKey
        onLive?(live)
    }

    /// The send did not reach the phone: the same state goes again, a few
    /// seconds on at the earliest.
    func liveSendFailed() {
        guard sentLiveKey != Self.endedKey else { return }
        sentLiveKey = nil
        liveRetryAt = Date().addingTimeInterval(5)
    }

    private static let endedKey = "ended"

    /// The end, once — saved, discarded or finished alike.
    private func sendLiveEnded() {
        guard sentLiveKey != Self.endedKey, let session = activeSession, let startedAt = workoutStartedAt else { return }
        sentLiveKey = Self.endedKey
        let iso = ISO8601DateFormatter()
        onLive?(LiveWorkout(sessionId: session.sessionId, date: Self.day(startedAt), source: LiveWorkout.appleWatch,
                            startedAt: iso.string(from: startedAt), at: iso.string(from: Date()),
                            status: LiveWorkout.ended, elapsedSec: sessionState.elapsedSeconds,
                            step: session.exercises.count))
    }

    private static func day(_ date: Date) -> String {
        let df = DateFormatter()
        df.dateFormat = "yyyy-MM-dd"
        return df.string(from: date)
    }

    // MARK: - Summary

    /// Everything the session recorded. Takes the session rather than reading
    /// `activeSession`, so it never comes back empty: the callers used to
    /// fall back to a summary built by hand that had no outcomes and no
    /// Results answer.
    func buildSummary(for session: WatchSession, startedAt: Date) -> WatchWorkoutSummary {
        let iso = ISO8601DateFormatter()
        let now = Date()
        let df  = DateFormatter()
        df.dateFormat = "yyyy-MM-dd"

        // Subsample HR: keep ≤ 600 points
        let hrRaw = hrTimestampedSamples
        let hrStride = max(1, hrRaw.count / 600)
        let hrSubsampled = stride(from: 0, to: hrRaw.count, by: hrStride).map { hrRaw[$0] }
        let hrPoints = hrSubsampled.isEmpty ? nil : hrSubsampled.map { HRSamplePoint(t: $0.t, b: $0.b) }

        // Subsample GPS: already distance-filtered; cap at 400 points
        let gpsRaw = gpsPoints
        let gpsStride = max(1, gpsRaw.count / 400)
        let gpsSubsampled = stride(from: 0, to: gpsRaw.count, by: gpsStride).map { gpsRaw[$0] }
        let gpsTrackPoints: [GPSTrackPoint]? = gpsSubsampled.isEmpty ? nil : gpsSubsampled.map { point in
            let tOffset = Int(point.location.timestamp.timeIntervalSince(startedAt))
            return GPSTrackPoint(
                lat: point.location.coordinate.latitude,
                lng: point.location.coordinate.longitude,
                alt: point.location.altitude > 0 ? point.location.altitude : nil,
                t: tOffset,
                b: point.bpm > 0 ? point.bpm : nil
            )
        }

        // Per-exercise timeline: each step's window (the shared engine's)
        let exerciseTimeline = sessionState.exerciseTimeline(startedAt: workoutStartedAt ?? startedAt,
                                                             hrSamples: hrTimestampedSamples)

        // Pace: metres per second → seconds per km
        let dist = sessionState.distanceMeters
        let durationSecs = now.timeIntervalSince(startedAt)
        let paceSecsPerKm: Double? = dist > 100 ? (durationSecs / (dist / 1000.0)) : nil

        return WatchWorkoutSummary(
            sessionId:          session.sessionId,
            date:               df.string(from: startedAt),
            startedAt:          iso.string(from: startedAt),
            endedAt:            iso.string(from: now),
            durationMinutes:    max(1, Int(durationSecs / 60)),
            avgHR:              sessionState.avgHR > 0 ? sessionState.avgHR : nil,
            peakHR:             sessionState.peakHR > 0 ? sessionState.peakHR : nil,
            setLogs:            sessionState.setLogs,
            exercisesCompleted: sessionState.completedExerciseIds.count,
            source:             "apple_watch_live",
            hrSamples:          hrPoints,
            gpsTrack:           gpsTrackPoints,
            distanceMeters:     dist > 0 ? dist : nil,
            elevationGainMeters: sessionState.floorsAscended > 0 ? sessionState.floorsAscended * 3.0 : nil,
            cadenceAvg:         sessionState.currentCadence > 0 ? sessionState.currentCadence : nil,
            paceSecsPerKm:      paceSecsPerKm,
            exerciseTimeline:   exerciseTimeline,
            outcomes:           sessionState.outcomes.isEmpty ? nil : sessionState.outcomes,
            standardResults:    sessionState.standardDecisions(session)
        )
    }

    // MARK: - Metronome

    /// A haptic beat at the step's pace (its targetRpm, else the package's
    /// metronome_rpm) while it is paced — an interval's work phase, or a
    /// timed step — the metronome is on and the clock is not paused: the
    /// Garmin's syncMetronome.
    private func syncMetronome() {
        var interval: TimeInterval = 0
        if let session = activeSession, sessionState.metronomeOn, !sessionState.isTimerPaused, !sessionState.isPaused,
           let i = sessionState.phase.exerciseIndex, i < session.exercises.count {
            let ex = session.exercises[i]
            let screen = session.screen(for: ex)
            if let rpm = WatchSpecText.rpm(ex, screen), rpm > 0 {
                let paced: Bool
                switch sessionState.phase {
                case let .emomInterval(_, _, isWork, _): paced = isWork
                case .timedWork: paced = screen.template == .timed
                default: paced = false
                }
                if paced { interval = 60.0 / Double(rpm) }
            }
        }
        setMetronome(interval)
    }

    private func setMetronome(_ interval: TimeInterval) {
        guard interval != metronomeInterval else { return }
        metronomeTimer?.invalidate()
        metronomeTimer = nil
        metronomeInterval = interval
        guard interval > 0 else { return }
        let timer = Timer(timeInterval: interval, repeats: true) { _ in
            WKInterfaceDevice.current().play(.click)
        }
        RunLoop.main.add(timer, forMode: .common)
        metronomeTimer = timer
    }

    // MARK: - Heart rate by zone

    /// Seconds spent in each of the five zones (the summary's heart-rate
    /// page), from the timestamped samples and the athlete's max HR.
    func zoneSeconds() -> [Int] {
        var out = [Int](repeating: 0, count: 5)
        let samples = hrTimestampedSamples
        guard samples.count > 1 else { return out }
        for (a, b) in zip(samples, samples.dropFirst()) {
            let z = HRZoneCalculator.zone(for: a.b, maxHR: maxHR)
            out[max(1, min(5, z)) - 1] += max(0, min(b.t - a.t, 60))
        }
        return out
    }

    // MARK: - Helpers

    private func startElapsedTimer() {
        elapsedTimer?.invalidate()
        let timer = Timer(timeInterval: 1, repeats: true) { [weak self] _ in
            Task { @MainActor [weak self] in
                guard let self else { return }
                self.sessionState.tick()
                self.syncMetronome()
                self.sendLiveIfMoved()
            }
        }
        RunLoop.main.add(timer, forMode: .common)
        elapsedTimer = timer
    }

    private func stopElapsedTimer() {
        elapsedTimer?.invalidate()
        elapsedTimer = nil
    }

    private func hkActivityType(for kind: WatchActivityKind) -> HKWorkoutActivityType {
        switch kind {
        case .running: return .running
        case .hiking: return .hiking
        case .flexibility: return .flexibility
        case .functionalStrength: return .functionalStrengthTraining
        case .crossTraining: return .crossTraining
        case .traditionalStrength: return .traditionalStrengthTraining
        }
    }

    // HR zone lookup from current session exercise
    private func zoneBounds(for exerciseIndex: Int) -> (Int?, Int?) {
        guard let session = activeSession,
              exerciseIndex < session.exercises.count else { return (nil, nil) }
        let ex = session.exercises[exerciseIndex]
        return (ex.prescribedZoneLower, ex.prescribedZoneUpper)
    }
}

// MARK: - HKWorkoutSessionDelegate

extension WorkoutManager: HKWorkoutSessionDelegate {
    nonisolated func workoutSession(_ workoutSession: HKWorkoutSession,
                                    didChangeTo toState: HKWorkoutSessionState,
                                    from fromState: HKWorkoutSessionState, date: Date) {
        Task { @MainActor [weak self] in
            guard let self else { return }
            // The watch's own pause and resume (both buttons pressed) hold
            // and release the engine as the app's Pause does.
            if toState == .paused, !self.sessionState.isPaused {
                self.sessionState.pauseWorkout()
                self.setMetronome(0)
                self.sendLiveIfMoved()
            } else if toState == .running, fromState == .paused, self.sessionState.isPaused {
                self.sessionState.resumeWorkout()
                self.sendLiveIfMoved()
            }
            guard toState == .running else { return }
            // Start GPS only for outdoor sessions
            if self.routeBuilder != nil, self.locationManager == nil {
                let mgr = CLLocationManager()
                mgr.delegate = self
                mgr.desiredAccuracy = kCLLocationAccuracyBestForNavigation
                mgr.distanceFilter = 5
                mgr.startUpdatingLocation()
                self.locationManager = mgr
            }
        }
    }
    nonisolated func workoutSession(_ workoutSession: HKWorkoutSession,
                                    didFailWithError error: Error) {}
}

// MARK: - HKLiveWorkoutBuilderDelegate

extension WorkoutManager: HKLiveWorkoutBuilderDelegate {
    nonisolated func workoutBuilderDidCollectEvent(_ workoutBuilder: HKLiveWorkoutBuilder) {}

    nonisolated func workoutBuilder(_ workoutBuilder: HKLiveWorkoutBuilder,
                                    didCollectDataOf collectedTypes: Set<HKSampleType>) {
        for type in collectedTypes {
            guard let qty = type as? HKQuantityType else { continue }
            let stats = workoutBuilder.statistics(for: qty)
            Task { @MainActor [weak self] in self?.process(stats, for: qty) }
        }
    }

    @MainActor
    private func process(_ stats: HKStatistics?, for type: HKQuantityType) {
        guard let stats else { return }
        let startedAt = workoutStartedAt ?? Date()
        switch type.identifier {
        case HKQuantityTypeIdentifier.heartRate.rawValue:
            let bpm = Int(stats.mostRecentQuantity()?.doubleValue(
                for: HKUnit.count().unitDivided(by: .minute())) ?? 0)
            guard bpm > 0 else { return }
            let tOffset = Int(Date().timeIntervalSince(startedAt))
            hrTimestampedSamples.append((t: tOffset, b: bpm))
            // A zone is held while the step works — a set, a timed step, an
            // interval's work — never in a rest (it used to be read only
            // between sets, so timed and interval work never alerted).
            let (lower, upper): (Int?, Int?)
            switch sessionState.phase {
            case _ where sessionState.isPaused:
                (lower, upper) = (nil, nil)   // nothing is held to a zone while paused
            case let .active(ei, _), let .timedWork(ei, _), let .emomInterval(ei, _, true, _),
                 let .amrapRunning(ei, _):
                (lower, upper) = zoneBounds(for: ei)
            default:
                (lower, upper) = (nil, nil)
            }
            sessionState.updateHR(bpm, maxHR: maxHR,
                                   prescribedLower: lower, prescribedUpper: upper)
        case HKQuantityTypeIdentifier.activeEnergyBurned.rawValue:
            let cal = Int(stats.sumQuantity()?.doubleValue(for: .kilocalorie()) ?? 0)
            sessionState.updateCalories(cal)
        case HKQuantityTypeIdentifier.distanceWalkingRunning.rawValue,
             HKQuantityTypeIdentifier.distanceCycling.rawValue:
            let meters = stats.sumQuantity()?.doubleValue(for: .meter()) ?? 0
            if meters > 0 { sessionState.updateDistance(meters) }
        case HKQuantityTypeIdentifier.runningSpeed.rawValue:
            let mps = stats.mostRecentQuantity()?.doubleValue(for: .meter().unitDivided(by: .second())) ?? 0
            if mps > 0 { sessionState.updateSpeed(mps) }
        default:
            break
        }
    }
}

// MARK: - CLLocationManagerDelegate

extension WorkoutManager: CLLocationManagerDelegate {
    nonisolated func locationManager(_ manager: CLLocationManager,
                                     didUpdateLocations locations: [CLLocation]) {
        Task { @MainActor [weak self] in
            guard let self else { return }
            let currentBPM = self.sessionState.currentHR
            for location in locations {
                self.gpsPoints.append((location: location, bpm: currentBPM))
            }
            if let routeBuilder = self.routeBuilder {
                try? await routeBuilder.insertRouteData(locations)
            }
        }
    }
}
