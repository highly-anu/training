import SwiftUI

/// Move's picker (design-system §6.43): the other days of the session's week,
/// then a neighbouring week's days with their dates where `MoveTargets`
/// offers them.
struct MoveWorkoutSheet: View {
    let weekIndex: Int
    let fromDay: String
    let sessionIndex: Int
    let groups: [MoveTargets.Group]

    @EnvironmentObject var appState: AppState
    @Environment(\.dismiss) private var dismiss

    @State private var selected: MoveTargets.Day?

    static func caption(_ day: MoveTargets.Day, showsDate: Bool) -> String {
        let count = day.sessions == 0 ? "Rest day" : "\(day.sessions) session\(day.sessions == 1 ? "" : "s")"
        guard showsDate, let date = day.date else { return count }
        return "\(date.formatted(.dateTime.day().month(.abbreviated))) · \(count)"
    }

    var body: some View {
        NavigationStack {
            List {
                ForEach(groups) { group in
                    if groups.count > 1 || group.title != "Same week" {
                        Section(group.title) { rows(group) }
                    } else {
                        rows(group)
                    }
                }
            }
            .navigationTitle("Move to Day")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Move") {
                        if let selected {
                            appState.moveSession(weekIndex: weekIndex, fromDay: fromDay, toDay: selected.day,
                                                 sessionIndex: sessionIndex, toWeekIndex: selected.weekIndex)
                        }
                        dismiss()
                    }
                    .disabled(selected == nil)
                }
            }
        }
        .onAppear {
            selected = groups.first?.days.first
        }
    }

    @ViewBuilder
    private func rows(_ group: MoveTargets.Group) -> some View {
        ForEach(group.days) { day in
            Button {
                selected = day
            } label: {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(day.day)
                            .foregroundStyle(.primary)
                        Text(Self.caption(day, showsDate: true))
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    if selected == day {
                        Image(systemName: "checkmark")
                            .foregroundStyle(AppColor.accent)
                    }
                }
            }
            .accessibilityAddTraits(selected == day ? .isSelected : [])
        }
    }
}
