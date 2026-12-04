import SwiftUI

/// A watch's workout on the phone (design-system §6.70): the step, the rest
/// or the pause the watch is on, drawn with the player's own views from the
/// follower's engine (WorkoutFollower). The watch runs and records it; the
/// phone shows it, and pauses and resumes an Apple Watch's. Closing the
/// screen keeps following: it waits above the tab bar.
struct WorkoutFollowView: View {
    @ObservedObject var follower: WorkoutFollower
    var onClose: () -> Void = {}

    var body: some View {
        ZStack {
            Color(.systemBackground).ignoresSafeArea()
            if let session = follower.session, let live = follower.live {
                following(session, live)
            } else {
                // The watch ended it while the screen was open.
                ContentUnavailableView("Workout ended", systemImage: "checkmark.circle",
                                       description: Text("The watch finished this workout."))
                    .task { onClose() }
            }
        }
    }

    private func following(_ session: WatchSession, _ live: LiveWorkout) -> some View {
        let engine = follower.engine
        let index = min(engine.phase.exerciseIndex ?? live.step, max(0, session.exercises.count - 1))
        let ex = session.exercises[index]
        let tint = ModalityStyle.color(for: session.modalityId)
        return VStack(spacing: 0) {
            PlayerHeader(engine: engine, session: session, index: index, tint: tint,
                         leading: .init(systemImage: "chevron.down", label: "Close", run: onClose))
            Label("On your \(live.deviceName)", systemImage: "applewatch")
                .font(.caption.weight(.semibold))
                .foregroundStyle(.secondary)
                .padding(.top, AppMetrics.gapTight)
            if engine.isPaused {
                PlayerPausedView(engine: engine, exercise: ex, tint: tint, sending: follower.sending,
                                 resumeElsewhere: "Resume on your \(live.deviceName).",
                                 onResume: live.takesCommands ? { follower.togglePause() } : nil)
            } else if case let .resting(ei, cs, left) = engine.phase, ei < session.exercises.count {
                PlayerRestView(engine: engine, session: session, index: ei, completedSet: cs, left: left,
                               tint: tint, controls: false)
            } else {
                PlayerStepView(engine: engine, session: session, exercise: ex, index: index, tint: tint)
                Spacer(minLength: 0)
            }
            footer(live, paused: engine.isPaused)
        }
    }

    /// Pause, for a watch that hears the phone; else where the buttons are.
    @ViewBuilder
    private func footer(_ live: LiveWorkout, paused: Bool) -> some View {
        VStack(spacing: AppMetrics.gapSmall) {
            if follower.commandFailed {
                Label("Couldn't reach the watch. Try again, or use the watch.", systemImage: "exclamationmark.triangle")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
            }
            if live.takesCommands {
                if !paused {
                    AppFloatingControls {
                        Button {
                            AppHaptics.medium()
                            follower.togglePause()
                        } label: {
                            Group {
                                if follower.sending { ProgressView() } else { Label("Pause", systemImage: "pause.fill") }
                            }
                            .font(.headline)
                            .frame(maxWidth: .infinity, minHeight: 52)
                        }
                        .appButton(.secondary)
                        .disabled(follower.sending)
                    }
                }
            } else if !paused {
                Text("Sets, rests and Pause are on your \(live.deviceName).")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                    .multilineTextAlignment(.center)
            }
        }
        .padding()
    }
}

/// The tab bar's accessory while the phone follows a watch's workout: its
/// name and where it stands; a tap opens it (WorkoutFollowView).
struct FollowedWorkoutAccessory: View {
    @ObservedObject var follower: WorkoutFollower
    let open: () -> Void
    @Environment(\.tabViewBottomAccessoryPlacement) private var placement

    var body: some View {
        Button(action: open) {
            HStack(spacing: AppMetrics.gapSmall) {
                Image(systemName: follower.engine.isPaused ? "pause.circle.fill" : "applewatch.radiowaves.left.and.right")
                    .font(.title3)
                    .foregroundStyle(.tint)
                if placement == .inline {
                    Text(follower.progressText).font(.footnote.weight(.semibold)).lineLimit(1)
                } else {
                    VStack(alignment: .leading, spacing: 0) {
                        Text(follower.session?.archetypeName ?? "Workout")
                            .font(.footnote.weight(.semibold))
                            .lineLimit(1)
                        Text(follower.progressText)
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
        .padding(.horizontal, AppMetrics.gapLarge)
        .accessibilityLabel("\(follower.session?.archetypeName ?? "Workout"), \(follower.progressText)")
        .accessibilityHint("Opens the workout your watch is running")
    }
}
