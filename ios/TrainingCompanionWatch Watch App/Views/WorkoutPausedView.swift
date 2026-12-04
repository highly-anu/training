import SwiftUI

/// The workout paused (design-system §9.7): every clock stands — the
/// session's time, a rest, an interval, a hold — until Resume. What the
/// phone's player shows as PlayerPausedView and the Garmin as its Paused
/// menu; End Session is here too, so a workout can be closed from a pause.
struct WorkoutPausedView: View {
    let stepName: String?
    let onResume: () -> Void
    let onEnd: () -> Void

    @EnvironmentObject var sessionState: WorkoutSessionState

    var body: some View {
        ScrollView {
            VStack(spacing: 8) {
                Label("Paused", systemImage: "pause.circle.fill")
                    .font(.headline)
                    .foregroundStyle(.orange)
                Text(WatchSpecText.mmss(sessionState.elapsedSeconds))
                    .font(.title2.monospacedDigit().bold())
                    .accessibilityLabel("\(sessionState.elapsedSeconds / 60) minutes so far")
                if let stepName {
                    Text(stepName)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                Button(action: onResume) {
                    Label("Resume", systemImage: "play.fill").frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .tint(.green)
                .padding(.top, 4)
                Button(role: .destructive, action: onEnd) {
                    Label("End Session", systemImage: "xmark.circle").frame(maxWidth: .infinity)
                }
            }
            .padding(.horizontal)
        }
    }
}
