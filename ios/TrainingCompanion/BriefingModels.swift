import Combine
import Foundation

/// Before a session: today's numbers beside the earlier times the same
/// session was done (`GET /api/sessions/briefing`, src/briefing.py). Every
/// sentence is the server's; nothing here formats a number. Each field is
/// read on its own, so a document with a key this build does not know, or
/// one it lacks, still shows the rest.
struct SessionBriefing: Decodable, Equatable {
    var headline: String?
    var items: [Item]
    var pending: [Pending]
    /// The session's own facts for the brief's header; nil from an older server.
    var session: Session?
    /// The session block by block, each movement pointing at the item that
    /// follows it. Empty from an older server.
    var parts: [Part]

    struct Session: Decodable, Equatable {
        var name: String?
        var modality: String?
        var minutes: Int?
        var isDeload: Bool
        var isTest: Bool
        var icon: String?
        /// "Week 8 of 16 · Build".
        var weekText: String?
        var last: Last?
        var summary: Summary?

        struct Last: Decodable, Equatable {
            /// "Last done Thursday · RPE 7 · 142 bpm".
            var text: String
        }

        /// How many of the session's exercises go up, stay, go down, change
        /// stage or are new against their last time.
        struct Summary: Equatable {
            var counts: [Direction: Int]
            var text: String
        }

        private enum Keys: String, CodingKey {
            case name, modality, minutes, isDeload, isTest, icon, weekText, last, summary
        }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Keys.self)
            name = try? c.decodeIfPresent(String.self, forKey: .name)
            modality = try? c.decodeIfPresent(String.self, forKey: .modality)
            minutes = (try? c.decodeIfPresent(Double.self, forKey: .minutes)).map { Int($0.rounded()) }
            isDeload = (try? c.decodeIfPresent(Bool.self, forKey: .isDeload)) ?? false
            isTest = (try? c.decodeIfPresent(Bool.self, forKey: .isTest)) ?? false
            icon = try? c.decodeIfPresent(String.self, forKey: .icon)
            weekText = try? c.decodeIfPresent(String.self, forKey: .weekText)
            last = try? c.decodeIfPresent(Last.self, forKey: .last)
            if let raw = try? c.nestedContainer(keyedBy: SummaryKeys.self, forKey: .summary) {
                var counts: [Direction: Int] = [:]
                for direction in Direction.allCases {
                    if let key = SummaryKeys(rawValue: direction.rawValue),
                       let n = try? raw.decodeIfPresent(Int.self, forKey: key), n > 0 { counts[direction] = n }
                }
                if !counts.isEmpty {
                    summary = Summary(counts: counts, text: (try? raw.decodeIfPresent(String.self, forKey: .text)) ?? "")
                }
            }
        }

        private enum SummaryKeys: String, CodingKey { case up, same, down, changed, new, text }
    }

    /// Today against the last time: which way, in the order a summary reads.
    enum Direction: String, CaseIterable {
        case up, same, down, changed, new

        var symbol: String {
            switch self {
            case .up: return "arrow.up"
            case .same: return "equal"
            case .down: return "arrow.down"
            case .changed: return "arrow.left.arrow.right"
            case .new: return "sparkles"
            }
        }

        /// The word a count takes in the summary ("2 up").
        var word: String { self == .changed ? "new stage" : rawValue }
    }

    /// An exercise today against its last time (src/briefing.py `_change`).
    /// No direction where nothing compares: a clock to beat, a weight found
    /// on the day — the last time is still said.
    struct Change: Decodable, Equatable {
        var direction: Direction?
        /// "+2 a round", "Same", "First time".
        var text: String?
        var againstDay: String?
        var againstText: String?
        var againstStatus: Status?
        /// The last time is unconfirmed: its numbers are the plan's.
        var assumed: Bool

        private enum Keys: String, CodingKey { case direction, text, against, assumed }
        private enum AgainstKeys: String, CodingKey { case dayText, text, status }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Keys.self)
            direction = (try? c.decodeIfPresent(String.self, forKey: .direction)).flatMap(Direction.init(rawValue:))
            text = try? c.decodeIfPresent(String.self, forKey: .text)
            let against = try? c.nestedContainer(keyedBy: AgainstKeys.self, forKey: .against)
            againstDay = try? against?.decodeIfPresent(String.self, forKey: .dayText)
            againstText = try? against?.decodeIfPresent(String.self, forKey: .text)
            againstStatus = (try? against?.decodeIfPresent(String.self, forKey: .status)).flatMap(Status.init(rawValue:))
            assumed = (try? c.decodeIfPresent(Bool.self, forKey: .assumed)) ?? false
        }

        /// "Thursday · 10 × 10 · RPE 6".
        var againstLine: String? {
            guard let againstText, !againstText.isEmpty else { return nil }
            guard let day = againstDay, !day.isEmpty else { return againstText }
            return "\(day.prefix(1).uppercased() + day.dropFirst()) · \(againstText)"
        }
    }

    /// One block of the session (src/session_blocks.py), its movements joined
    /// to the briefing's items.
    struct Part: Decodable, Equatable, Identifiable {
        var id: String
        var stage: String
        var stageLabel: String
        var shape: String
        var headline: String?
        /// What ends a round: its rest, and what sends it round again.
        var foot: String?
        var movements: [Movement]

        struct Movement: Decodable, Equatable {
            var role: String
            var name: String
            var count: String?
            var exerciseId: String?
            var itemId: String?

            private enum Keys: String, CodingKey { case role, name, count, exerciseId, itemId }

            init(from decoder: Decoder) throws {
                let c = try decoder.container(keyedBy: Keys.self)
                role = try c.decode(String.self, forKey: .role)
                name = (try? c.decodeIfPresent(String.self, forKey: .name)) ?? ""
                count = (try? c.decodeIfPresent(String.self, forKey: .count))
                    ?? (try? c.decodeIfPresent(Int.self, forKey: .count)).map(String.init)
                exerciseId = try? c.decodeIfPresent(String.self, forKey: .exerciseId)
                itemId = try? c.decodeIfPresent(String.self, forKey: .itemId)
            }
        }

        private enum Keys: String, CodingKey { case id, stage, stageLabel, shape, headline, rest, again, movements }
        private enum RestKeys: String, CodingKey { case text }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Keys.self)
            id = try c.decode(String.self, forKey: .id)
            stage = (try? c.decodeIfPresent(String.self, forKey: .stage)) ?? "main"
            stageLabel = (try? c.decodeIfPresent(String.self, forKey: .stageLabel)) ?? ""
            shape = (try? c.decodeIfPresent(String.self, forKey: .shape)) ?? "sets"
            headline = try? c.decodeIfPresent(String.self, forKey: .headline)
            let rest = try? c.nestedContainer(keyedBy: RestKeys.self, forKey: .rest)
            let words = [try? rest?.decodeIfPresent(String.self, forKey: .text),
                         try? c.decodeIfPresent(String.self, forKey: .again)].compactMap { $0 }.filter { !$0.isEmpty }
            foot = words.isEmpty ? nil : words.joined(separator: " · ")
            movements = ((try? c.decodeIfPresent([Lossy<Movement>].self, forKey: .movements)) ?? []).compactMap(\.value)
        }
    }

    struct Item: Decodable, Equatable, Identifiable {
        var id: String
        var title: String
        var todayText: String
        var lines: [Line]
        var conditional: Bool
        var todayValues: [String: Double]
        /// Exercise by exercise: each one's line today and its own earlier
        /// ones. Empty from a server that does not send it yet.
        var exercises: [Exercise]
        var history: [Occurrence]
        var times: Int
        var metric: Metric?
        var cycleText: String?
        var cycleStep: Int?
        var cycleOf: Int?
        var suggestion: Suggestion?
        var standard: Standard?
        var notes: String?

        private enum Keys: String, CodingKey {
            case id, title, today, exercises, history, times, metric, cycle, suggestion, standard, notes
        }
        private enum TodayKeys: String, CodingKey { case text, lines, conditional, values }
        private enum CycleKeys: String, CodingKey { case text, step, of }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Keys.self)
            id = try c.decode(String.self, forKey: .id)
            title = (try? c.decodeIfPresent(String.self, forKey: .title)) ?? ""
            let today = try? c.nestedContainer(keyedBy: TodayKeys.self, forKey: .today)
            todayText = (try? today?.decodeIfPresent(String.self, forKey: .text)) ?? ""
            lines = ((try? today?.decodeIfPresent([Lossy<Line>].self, forKey: .lines)) ?? []).compactMap(\.value)
            conditional = (try? today?.decodeIfPresent(Bool.self, forKey: .conditional)) ?? false
            todayValues = (try? today?.decodeIfPresent([String: Double].self, forKey: .values)) ?? [:]
            history = ((try? c.decodeIfPresent([Lossy<Occurrence>].self, forKey: .history)) ?? []).compactMap(\.value)
            exercises = ((try? c.decodeIfPresent([Lossy<Exercise>].self, forKey: .exercises)) ?? []).compactMap(\.value)
            times = (try? c.decodeIfPresent(Int.self, forKey: .times)) ?? history.count
            metric = try? c.decodeIfPresent(Metric.self, forKey: .metric)
            let cycle = try? c.nestedContainer(keyedBy: CycleKeys.self, forKey: .cycle)
            cycleText = try? cycle?.decodeIfPresent(String.self, forKey: .text)
            cycleStep = try? cycle?.decodeIfPresent(Int.self, forKey: .step)
            cycleOf = try? cycle?.decodeIfPresent(Int.self, forKey: .of)
            suggestion = try? c.decodeIfPresent(Suggestion.self, forKey: .suggestion)
            standard = try? c.decodeIfPresent(Standard.self, forKey: .standard)
            notes = try? c.decodeIfPresent(String.self, forKey: .notes)
        }
    }

    struct Exercise: Decodable, Equatable, Identifiable {
        var id: String { exerciseId }
        var exerciseId: String
        var name: String
        var todayText: String
        /// Today's number in `metric`, when the plan has one.
        var todayValue: Double?
        var history: [Occurrence]
        /// Every earlier time, oldest first, each with its `value` in
        /// `metric`. Nil from a server that sends only `history`.
        var run: [Occurrence]?
        var times: Int?
        var timesText: String?
        var metric: Metric?
        var change: Change?

        private enum Keys: String, CodingKey { case exerciseId, name, today, history, run, times, timesText, metric, change }
        private enum TodayKeys: String, CodingKey { case text, value }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Keys.self)
            exerciseId = try c.decode(String.self, forKey: .exerciseId)
            name = (try? c.decodeIfPresent(String.self, forKey: .name)) ?? exerciseId
            let today = try? c.nestedContainer(keyedBy: TodayKeys.self, forKey: .today)
            todayText = (try? today?.decodeIfPresent(String.self, forKey: .text)) ?? ""
            todayValue = try? today?.decodeIfPresent(Double.self, forKey: .value)
            history = ((try? c.decodeIfPresent([Lossy<Occurrence>].self, forKey: .history)) ?? []).compactMap(\.value)
            run = (try? c.decodeIfPresent([Lossy<Occurrence>].self, forKey: .run))?.compactMap(\.value)
            times = try? c.decodeIfPresent(Int.self, forKey: .times)
            timesText = try? c.decodeIfPresent(String.self, forKey: .timesText)
            metric = try? c.decodeIfPresent(Metric.self, forKey: .metric)
            change = try? c.decodeIfPresent(Change.self, forKey: .change)
        }
    }

    struct Line: Decodable, Equatable {
        var exerciseId: String
        var name: String
        var text: String
    }

    struct Occurrence: Decodable, Equatable, Identifiable {
        var id: String { date + (sessionKey ?? "") + text }
        var date: String
        var dayText: String
        var text: String
        var status: Status
        var isDeload: Bool
        var sessionKey: String?
        var values: [String: Double]
        /// A run's point: this time's number in the run's metric.
        var value: Double?
        /// The effort logged that time, where one was.
        var rpe: Double?

        private enum Keys: String, CodingKey { case date, dayText, text, status, isDeload, sessionKey, values, value, rpe }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Keys.self)
            date = try c.decode(String.self, forKey: .date)
            dayText = (try? c.decodeIfPresent(String.self, forKey: .dayText)) ?? date
            text = (try? c.decodeIfPresent(String.self, forKey: .text)) ?? ""
            status = Status(rawValue: (try? c.decodeIfPresent(String.self, forKey: .status)) ?? "") ?? .logged
            isDeload = (try? c.decodeIfPresent(Bool.self, forKey: .isDeload)) ?? false
            sessionKey = try? c.decodeIfPresent(String.self, forKey: .sessionKey)
            values = (try? c.decodeIfPresent([String: Double].self, forKey: .values)) ?? [:]
            value = try? c.decodeIfPresent(Double.self, forKey: .value)
            rpe = try? c.decodeIfPresent(Double.self, forKey: .rpe)
        }
    }

    /// What an earlier occurrence was. A status this build does not know
    /// reads as logged.
    enum Status: String, Equatable {
        case clean, made, missed, logged, unconfirmed

        var label: String {
            switch self {
            case .clean: return "Clean"
            case .made: return "Made"
            case .missed: return "Missed"
            case .logged: return "Logged"
            case .unconfirmed: return "Not confirmed"
            }
        }

        var symbol: String {
            switch self {
            case .clean, .made: return "checkmark.circle.fill"
            case .missed: return "xmark.circle"
            case .logged: return "circle.fill"
            case .unconfirmed: return "questionmark.circle"
            }
        }
    }

    struct Metric: Decodable, Equatable {
        var id: String
        var label: String
        var unit: String
    }

    struct Suggestion: Decodable, Equatable {
        var kind: String
        var text: String
    }

    struct Standard: Decodable, Equatable {
        var id: String?
        var name: String?
        var best: String?
        var target: String?
    }

    struct Pending: Decodable, Equatable, Identifiable {
        var id: String { sessionKey }
        var sessionKey: String
        var date: String
        var text: String
    }

    struct SeriesPoint: Equatable, Identifiable {
        var id: String { "\(label)-\(planned)" }
        var label: String
        var value: Double
        var planned: Bool
        var isDeload: Bool
    }

    private enum Keys: String, CodingKey { case headline, items, pending, session, parts }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: Keys.self)
        headline = try? c.decodeIfPresent(String.self, forKey: .headline)
        items = ((try? c.decodeIfPresent([Lossy<Item>].self, forKey: .items)) ?? []).compactMap(\.value)
        pending = ((try? c.decodeIfPresent([Lossy<Pending>].self, forKey: .pending)) ?? []).compactMap(\.value)
        session = try? c.decodeIfPresent(Session.self, forKey: .session)
        parts = ((try? c.decodeIfPresent([Lossy<Part>].self, forKey: .parts)) ?? []).compactMap(\.value)
    }

    /// Whether there is anything beyond the prescription to say: an earlier
    /// occurrence, a suggestion, a cycle, a standard.
    var saysSomething: Bool {
        !pending.isEmpty || items.contains {
            $0.times > 0 || $0.suggestion != nil || $0.cycleText != nil || $0.standard != nil
        }
    }

    // MARK: - Rows

    /// One mark of a row's strip: an earlier time.
    struct Mark: Equatable {
        var value: Double?
        var status: Status
        var isDeload: Bool
    }

    /// The screen's unit (§6.61): one exercise — its name, today's numbers
    /// and every earlier time as one mark each. The dated lines, the chart,
    /// the standard and the note are the row's sheet.
    struct Row: Equatable, Identifiable {
        var id: String
        /// The item's name over its first row, when the item has several
        /// exercises; `headerDetail` is its cycle position.
        var header: String?
        var headerDetail: String?
        var name: String
        var todayText: String
        var todayValue: Double?
        /// Every earlier time, oldest first.
        var run: [Occurrence]
        var metric: Metric?
        /// "6 sessions", "First time"; an item of one exercise in a cycle,
        /// "Step 7 of 32".
        var caption: String
        /// The item's one suggestion, under its last row.
        var suggestion: Suggestion?
        /// Today against the last time, for the card's chip.
        var change: Change? = nil
        var item: Item

        var marks: [Mark] { run.map { Mark(value: $0.value, status: $0.status, isDeload: $0.isDeload) } }

        /// The marks a strip of `count` places draws: the newest.
        func marks(fitting count: Int) -> [Mark] { Array(marks.suffix(max(0, count))) }

        /// The sheet's chart: every earlier time's number, then today's as
        /// planned. Fewer than three points is a list, not a chart, and so
        /// is a run that never changes.
        var series: [SeriesPoint] {
            var out = run.compactMap { o in
                o.value.map { SeriesPoint(label: o.date, value: $0, planned: false, isDeload: o.isDeload) }
            }
            if let todayValue { out.append(SeriesPoint(label: "Today", value: todayValue, planned: true, isDeload: false)) }
            return out.count >= 3 && Set(out.map(\.value)).count > 1 ? out : []
        }

        /// One sentence for VoiceOver over the sheet's chart.
        var seriesSummary: String? {
            let s = series
            guard let first = s.first, let last = s.last, let metric else { return nil }
            let earlier = last.planned ? Array(s.dropLast()) : s
            guard let latest = earlier.last else { return nil }
            var text = "\(earlier.count) earlier sessions, from \(Self.number(first.value)) to \(Self.number(latest.value)) \(metric.unit)"
            if last.planned { text += "; today \(Self.number(last.value))" }
            return text + "."
        }

        /// The row read aloud as one element.
        var accessibilityLabel: String {
            var parts = ["\(name). Today: \(todayText)", caption]
            if !run.isEmpty, !caption.contains("session") {
                parts.append(run.count == 1 ? "1 earlier session" : "\(run.count) earlier sessions")
            }
            if let direction = change?.direction, let text = change?.text {
                parts.append(direction == .new || direction == .same || direction == .changed
                             ? text : "\(text) against last time")
            }
            if let last = run.last {
                parts.append("Last, \(last.dayText): \(last.text), \(last.status.label.lowercased())")
            }
            if let suggestion { parts.append(suggestion.text) }
            return parts.joined(separator: ". ")
        }

        static func number(_ v: Double) -> String { v == v.rounded() ? String(Int(v)) : String(format: "%.1f", v) }
    }

    /// How tall a strip's mark is, as a share of the strip: the run's lowest
    /// number a third, its highest the whole, so a small step still shows;
    /// a mark without a number, or a run that never moves, sits in between.
    static func markHeight(_ value: Double?, in values: [Double]) -> Double {
        guard let value, let lo = values.min(), let hi = values.max(), hi > lo else { return 0.6 }
        return 1.0 / 3 + (2.0 / 3) * (value - lo) / (hi - lo)
    }

    /// The rows of the screen, in the session's order. An item of one
    /// exercise is one row under the item's name, its cycle position the
    /// short caption ("Step 7 of 32" — the stages are the sheet's); an item of
    /// several is headed once. A session to confirm holds up every module
    /// of the day: that sentence is said by the first and not again.
    var rows: [Row] {
        var said = Set<String>()
        return items.flatMap { item -> [Row] in
            let several = item.exercises.count > 1
            let suggestion = item.suggestion.flatMap { $0.kind != "confirm_pending" || said.insert($0.text).inserted ? $0 : nil }
            let cycle: String? = item.cycleStep.flatMap { step in item.cycleOf.map { "Step \(step) of \($0)" } } ?? item.cycleText
            func caption(_ times: Int, _ text: String?) -> String {
                text ?? (times == 0 ? "First time" : times == 1 ? "1 session" : "\(times) sessions")
            }
            guard !item.exercises.isEmpty else {
                // A server that sends no exercises: the item is its own row.
                let key = item.metric?.id
                let run = item.history.map { o -> Occurrence in
                    var o = o; o.value = key.flatMap { o.values[$0] }; return o
                }
                return [Row(id: item.id, header: nil, headerDetail: nil, name: item.title,
                            todayText: item.lines.first?.text ?? item.todayText,
                            todayValue: key.flatMap { item.todayValues[$0] }, run: run, metric: item.metric,
                            caption: cycle ?? caption(item.times, nil), suggestion: suggestion, item: item)]
            }
            return item.exercises.enumerated().map { index, exercise in
                let key = exercise.metric?.id ?? (several ? nil : item.metric?.id)
                let run = exercise.run ?? exercise.history.map { o -> Occurrence in
                    var o = o; o.value = key.flatMap { o.values[$0] }; return o
                }
                return Row(id: "\(item.id)/\(exercise.exerciseId)",
                           header: several && index == 0 ? item.title : nil,
                           headerDetail: several && index == 0 ? item.cycleText : nil,
                           name: several ? exercise.name : item.title,
                           todayText: exercise.todayText.isEmpty ? item.todayText : exercise.todayText,
                           todayValue: exercise.todayValue ?? (exercise.run == nil ? key.flatMap { item.todayValues[$0] } : nil),
                           run: run, metric: exercise.metric ?? (several ? nil : item.metric),
                           caption: (several ? nil : cycle)
                               ?? caption(exercise.times ?? (several ? run.count : item.times), exercise.timesText),
                           suggestion: index == item.exercises.count - 1 ? suggestion : nil,
                           change: exercise.change, item: item)
            }
        }
    }

    // MARK: - Cards

    /// One movement on a card: followed by a row (its numbers, its earlier
    /// times), or — a warm-up, a module's preparation — only named.
    struct CardMovement: Equatable, Identifiable {
        var id: String
        var name: String
        var count: String?
        var row: Row?
    }

    /// The brief's page (§6.61): one part of the session.
    struct Card: Equatable, Identifiable {
        var id: String
        var stage: String
        var stageLabel: String
        var shape: String
        var headline: String?
        var foot: String?
        var movements: [CardMovement]

        var isMain: Bool { stage != "prep" && stage != "cooldown" }
    }

    /// The session as cards, in its own order: the server's parts, each
    /// movement with the row of the item that follows it. From a server that
    /// sends no parts, one card an item — the rows as they were listed.
    var cards: [Card] {
        let rows = self.rows
        guard !parts.isEmpty else {
            var out: [Card] = []
            for row in rows {
                let movement = CardMovement(id: row.id, name: row.name, count: nil, row: row)
                if let last = out.indices.last, out[last].id == row.item.id {
                    out[last].movements.append(movement)
                } else {
                    out.append(Card(id: row.item.id, stage: "main", stageLabel: "", shape: "sets",
                                    headline: row.item.exercises.count > 1 ? row.item.title : nil, foot: nil,
                                    movements: [movement]))
                }
            }
            return out
        }
        var byId: [String: Row] = [:]
        for row in rows { byId[row.id] = row }
        var placed: Set<String> = []
        var out = parts.enumerated().map { index, part in
            Card(id: "\(index)-\(part.id)", stage: part.stage, stageLabel: part.stageLabel, shape: part.shape,
                 headline: part.headline, foot: part.foot,
                 movements: part.movements.map { m in
                     let row = m.itemId.flatMap { item in
                         m.exerciseId.flatMap { byId["\(item)/\($0)"] } ?? byId[item]
                     }
                     if let row { placed.insert(row.id) }
                     return CardMovement(id: m.role, name: m.name.isEmpty ? (row?.name ?? "") : m.name,
                                         count: m.count, row: row)
                 })
        }
        // A row no part holds (an exercise stored without its slot's role) is
        // still part of the session: it closes the cards and is never dropped.
        let loose = rows.filter { !placed.contains($0.id) }
        if !loose.isEmpty {
            out.append(Card(id: "loose", stage: "main", stageLabel: "", shape: "sets", headline: nil, foot: nil,
                            movements: loose.map { CardMovement(id: $0.id, name: $0.name, count: nil, row: $0) }))
        }
        return out
    }

    /// The card the brief opens on: the first of the main work.
    static func firstMain(_ cards: [Card]) -> Int { cards.firstIndex(where: \.isMain) ?? 0 }

    /// "Main work · 2 of 4" — the pager's title, and what VoiceOver says of the page.
    static func pageTitle(_ cards: [Card], _ index: Int) -> String {
        guard cards.indices.contains(index) else { return "" }
        let label = cards[index].stageLabel
        return (label.isEmpty ? "Part" : label) + " · \(index + 1) of \(cards.count)"
    }
}

/// Loads one session's briefing and says how that went (§6.3): the view
/// shows loading, the failure with a retry, or the document.
@MainActor
final class SessionBriefingLoader: ObservableObject {
    @Published private(set) var briefing: SessionBriefing?
    @Published private(set) var isLoading = false
    @Published private(set) var error: String?
    private var loadedKey: String?

    func load(api: APIClient?, sessionKey: String, date: String?, force: Bool = false) async {
        let key = "\(sessionKey)|\(date ?? "")"
        guard let api, force || loadedKey != key || (briefing == nil && !isLoading) else { return }
        loadedKey = key
        isLoading = true
        defer { isLoading = false }
        do {
            briefing = try await api.fetchBriefing(sessionKey: sessionKey, date: date)
            error = nil
        } catch {
            if (error as? URLError)?.code == .cancelled { loadedKey = nil; return }
            self.error = "Your earlier sessions could not be read."
        }
    }
}
