import SwiftUI
import TipKit

/// What a program day or one of its sessions can do (design-system §6.43):
/// per session Move, Replace and — for one not done, today or later — Remove,
/// which asks first and warns when the session is the program's own; for today
/// or a later day, Add Session (an extra, counted once done).
/// One set of items, three ways in: the long press (`sessionActions`), the
/// visible "…" (`SessionActionsMenu`) and a rest day's `SessionAddButton`.
/// Today's cards and Program ▸ Calendar's day rows share them; the session
/// detail screen carries none of these.
struct SessionActionSet {
    let appState: AppState
    let weekIndex: Int
    let dayName: String
    /// One session's actions; nil for the whole day (a calendar row, a rest
    /// card), whose every session is offered.
    var sessionIndex: Int? = nil

    enum SheetKind: Identifiable {
        case add, move(Int), replace(Int)
        var id: String {
            switch self {
            case .add: return "add"
            case .move(let i): return "move-\(i)"
            case .replace(let i): return "replace-\(i)"
            }
        }
    }

    private var week: ProgramWeek? { appState.allWeeks[safe: weekIndex] }
    private var sessions: [ProgramSession] { week?.schedule[dayName] ?? [] }
    private var indices: [Int] {
        if let sessionIndex { return sessions.indices.contains(sessionIndex) ? [sessionIndex] : [] }
        return Array(sessions.indices)
    }
    var canAdd: Bool {
        appState.api != nil && appState.canAddSession(weekIndex: weekIndex, dayName: dayName)
    }
    /// Nothing to offer: a past rest day, or sessions none of which has an item.
    var isEmpty: Bool { !canAdd && !indices.contains(where: hasItems) }

    private func canMove(_ i: Int) -> Bool {
        !appState.moveTargets(weekIndex: weekIndex, dayName: dayName, sessionIndex: i).isEmpty
    }
    private func canRemove(_ i: Int) -> Bool {
        appState.canRemoveSession(weekIndex: weekIndex, dayName: dayName, sessionIndex: i)
    }
    private func hasItems(_ i: Int) -> Bool { canMove(i) || appState.api != nil || canRemove(i) }

    @ViewBuilder
    func items(_ sheet: Binding<SheetKind?>, removing: Binding<Int?>) -> some View {
        ForEach(indices, id: \.self) { i in
            if indices.count > 1 {
                Section(title(i)) { items(i, sheet, removing) }
            } else {
                items(i, sheet, removing)
            }
        }
        if canAdd {
            Button { sheet.wrappedValue = .add } label: { Label("Add Session", systemImage: "plus") }
        }
    }

    private func title(_ i: Int) -> String {
        sessions[i].archetype?.name ?? ModalityStyle.label(for: sessions[i].modality)
    }

    @ViewBuilder
    private func items(_ i: Int, _ sheet: Binding<SheetKind?>, _ removing: Binding<Int?>) -> some View {
        // Not for a session that is done, linked or behind the athlete (`MoveTargets`).
        if canMove(i) {
            Button { sheet.wrappedValue = .move(i) } label: { Label("Move to Another Day", systemImage: "arrow.left.arrow.right") }
        }
        if appState.api != nil {
            Button { sheet.wrappedValue = .replace(i) } label: { Label("Replace", systemImage: "arrow.2.circlepath") }
        }
        // Not a done or linked session, nor one behind the athlete (`RemoveRule`). It asks first.
        if canRemove(i) {
            Button(role: .destructive) {
                removing.wrappedValue = i
            } label: {
                Label(RemoveRule.words(sessions[i], day: dayName).item, systemImage: "trash")
            }
        }
    }

    /// The question before session `i` goes; nil when it is no longer there.
    func removeWords(_ i: Int) -> RemoveRule.Words? {
        sessions[safe: i].map { RemoveRule.words($0, day: dayName) }
    }

    func remove(_ i: Int) {
        appState.removeSession(weekIndex: weekIndex, day: dayName, sessionIndex: i)
    }

    @ViewBuilder
    func sheetView(_ kind: SheetKind) -> some View {
        switch kind {
        case .add:
            if let api = appState.api {
                AddSessionSheet(api: api, weekIndex: weekIndex, dayName: dayName)
            }
        case .move(let i):
            let groups = appState.moveTargets(weekIndex: weekIndex, dayName: dayName, sessionIndex: i)
            if !groups.isEmpty {
                // One week's days are a short choice; with a neighbouring week the list may be pulled up.
                MoveWorkoutSheet(weekIndex: weekIndex, fromDay: dayName, sessionIndex: i, groups: groups)
                    .appSheet(groups.count > 1 ? .flexible : .compact)
            }
        case .replace(let i):
            if let api = appState.api, let session = sessions[safe: i] {
                ReplaceWorkoutSheet(api: api, weekIndex: weekIndex, dayName: dayName, sessionIndex: i, session: session)
            }
        }
    }
}

// MARK: - Remove confirmation

/// Asks before a session goes: an added one plainly, the program's own with
/// what the program loses. Presented while `removing` names a session.
private struct SessionRemoveConfirmation: ViewModifier {
    let set: SessionActionSet
    @Binding var removing: Int?

    func body(content: Content) -> some View {
        let words = removing.flatMap(set.removeWords)
        content.confirmationDialog(
            words?.title ?? "",
            isPresented: Binding(get: { removing != nil }, set: { if !$0 { removing = nil } }),
            titleVisibility: .visible, presenting: removing
        ) { i in
            Button(words?.confirm ?? "Remove", role: .destructive) { set.remove(i) }
            Button("Cancel", role: .cancel) {}
        } message: { _ in
            Text(words?.message ?? "")
        }
    }
}

// MARK: - Long press

/// The shortcut: the same items on a long press of the card or row.
struct SessionActions: ViewModifier {
    let weekIndex: Int
    let dayName: String
    var sessionIndex: Int? = nil

    @EnvironmentObject var appState: AppState
    @State private var sheet: SessionActionSet.SheetKind?
    @State private var removing: Int?

    func body(content: Content) -> some View {
        let set = SessionActionSet(appState: appState, weekIndex: weekIndex, dayName: dayName, sessionIndex: sessionIndex)
        if set.isEmpty {
            content
        } else {
            content
                .contextMenu { set.items($sheet, removing: $removing) }
                .sheet(item: $sheet) { kind in
                    set.sheetView(kind).environmentObject(appState)
                }
                .modifier(SessionRemoveConfirmation(set: set, removing: $removing))
        }
    }
}

extension View {
    /// Long-press Move / Replace / Remove for a session (or every session of the
    /// day), and Add Session for today or a later day (`SessionActionSet`).
    func sessionActions(weekIndex: Int, dayName: String, sessionIndex: Int? = nil) -> some View {
        modifier(SessionActions(weekIndex: weekIndex, dayName: dayName, sessionIndex: sessionIndex))
    }
}

// MARK: - Visible controls

/// The "…" at the trailing edge of a session card or a day row: the same
/// items as the long press. Draws nothing when the day offers none.
struct SessionActionsMenu: View {
    let weekIndex: Int
    let dayName: String
    var sessionIndex: Int? = nil
    /// Whether this one may carry the tip (one per screen: today's first card).
    var showsTip = false

    @EnvironmentObject var appState: AppState
    @State private var sheet: SessionActionSet.SheetKind?
    @State private var removing: Int?
    private let tip = SessionActionsTip()

    var body: some View {
        let set = SessionActionSet(appState: appState, weekIndex: weekIndex, dayName: dayName, sessionIndex: sessionIndex)
        if !set.isEmpty {
            Menu {
                set.items($sheet, removing: $removing)
            } label: {
                Image(systemName: "ellipsis")
                    .font(.body.weight(.semibold))
                    .foregroundStyle(.secondary)
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .accessibilityLabel("Session actions")
            .popoverTip(showsTip ? tip : nil, arrowEdge: .trailing)
            .sheet(item: $sheet) { kind in
                set.sheetView(kind).environmentObject(appState)
            }
            .modifier(SessionRemoveConfirmation(set: set, removing: $removing))
            #if DEBUG
            // `SIMCTL_CHILD_TC_MOVE=<week index>-<Day>` opens that day's Move sheet (its first session's).
            .onAppear {
                if ProcessInfo.processInfo.environment["TC_MOVE"] == "\(weekIndex)-\(dayName)" {
                    sheet = .move(sessionIndex ?? 0)
                }
                // `SIMCTL_CHILD_TC_ADD=<week index>-<Day>[:describe|library|settings]` opens that day's Add Session sheet.
                if AddSessionDebugLaunch.day == "\(weekIndex)-\(dayName)" { sheet = .add }
                // `SIMCTL_CHILD_TC_REMOVE=<week index>-<Day>` asks to remove that day's session (its first).
                if ProcessInfo.processInfo.environment["TC_REMOVE"] == "\(weekIndex)-\(dayName)" {
                    removing = sessionIndex ?? 0
                }
            }
            #endif
        }
    }
}

/// A rest day's quiet "+ Add session", for today or a later day; nothing on
/// a day already behind the athlete.
struct SessionAddButton: View {
    let weekIndex: Int
    let dayName: String
    var title = "Add session"

    @EnvironmentObject var appState: AppState
    @State private var sheet: SessionActionSet.SheetKind?

    var body: some View {
        let set = SessionActionSet(appState: appState, weekIndex: weekIndex, dayName: dayName)
        if set.canAdd {
            Button {
                AppHaptics.light()
                sheet = .add
            } label: {
                Label(title, systemImage: "plus")
                    .font(.subheadline.weight(.medium))
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .foregroundStyle(AppColor.accent)
            .accessibilityLabel("Add session")
            .sheet(item: $sheet) { kind in
                set.sheetView(kind).environmentObject(appState)
            }
            #if DEBUG
            // A rest day has no "…": `SIMCTL_CHILD_TC_ADD` opens its sheet from here.
            .onAppear { if AddSessionDebugLaunch.day == "\(weekIndex)-\(dayName)" { sheet = .add } }
            #endif
        }
    }
}

/// Shown once, on today's first session.
struct SessionActionsTip: Tip {
    var title: Text { Text("Move, replace or add") }
    var message: Text? { Text("A session's actions are here. A long press on it opens the same menu.") }
    var image: Image? { Image(systemName: "hand.tap") }
    var options: [any TipOption] { [MaxDisplayCount(1)] }
}
