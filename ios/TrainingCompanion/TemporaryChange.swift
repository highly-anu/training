import Foundation

// MARK: - Temporary changes (a constraint for a period, inside one program)
//
// The server's documents (src/temporary_change.py): a live entry on the
// program, and the preview of one — the period, each session it changes and
// each the method cannot run in it, with the sessions that could stand in.
// Every sentence is the server's; the phone words only its own controls.

/// A live temporary change, as `currentProgram.temporary_changes` serves it.
struct TemporaryChange: Decodable, Identifiable, Hashable {
    let id: String
    let from: String
    let until: String?
    /// "Kettlebell only · until 16 Dec".
    let text: String
    /// Whether its period has begun.
    let active: Bool

    enum CodingKeys: String, CodingKey { case id, from, until, text, active }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        from = try c.decode(String.self, forKey: .from)
        until = try c.decodeIfPresent(String.self, forKey: .until)
        text = (try? c.decode(String.self, forKey: .text)) ?? "Temporary change"
        active = (try? c.decode(Bool.self, forKey: .active)) ?? true
    }

    /// The program's live entries; empty for a program without any or a
    /// server that predates them.
    static func list(in program: GeneratedProgram?) -> [TemporaryChange] {
        guard let value = program?.extra["temporary_changes"],
              let data = try? JSONEncoder().encode(value) else { return [] }
        return (try? JSONDecoder().decode([TemporaryChange].self, from: data)) ?? []
    }
}

/// How long a change holds, as the sheet offers it.
enum TemporaryPeriod: Hashable {
    case weeks(Int)
    case until(Date)
    case open

    var body: [String: Any] {
        switch self {
        case .weeks(let n): return ["weeks": n]
        case .until(let date):
            let f = DateFormatter()
            f.locale = Locale(identifier: "en_US_POSIX")
            f.dateFormat = "yyyy-MM-dd"
            return ["until": f.string(from: date)]
        case .open: return [:]
        }
    }
}

/// What the athlete asks for: the period, what differs from the program's
/// own settings, and an answer for each session the method cannot run.
struct TemporaryChangeRequest: Hashable {
    var period: TemporaryPeriod = .weeks(2)
    var equipment: [String]? = nil
    var injuryFlags: [String]? = nil
    var daysPerWeek: Int? = nil
    var sessionMinutes: Int? = nil
    /// Session key → an alternative's archetype id, `rest` or `keep`.
    var standIns: [String: String] = [:]

    static let rest = "rest"
    static let keep = "keep"

    var changesAnything: Bool {
        equipment != nil || injuryFlags != nil || daysPerWeek != nil || sessionMinutes != nil
    }

    /// The request as the server reads it (`POST /programs/temporary-changes`).
    func body(baseRevision: String? = nil) -> [String: Any] {
        var changes: [String: Any] = [:]
        if let equipment { changes["equipment"] = equipment }
        if let injuryFlags { changes["injury_flags"] = injuryFlags }
        if let daysPerWeek { changes["days_per_week"] = daysPerWeek }
        if let sessionMinutes { changes["session_time_minutes"] = sessionMinutes }
        var out = period.body
        out["changes"] = changes
        if !standIns.isEmpty { out["stand_ins"] = standIns }
        if let baseRevision { out["baseRevision"] = baseRevision }
        return out
    }

    /// What differs from the program's own constraints, and nothing else: a
    /// toggle put back is no change. Sets are compared without their order.
    static func differing(equipment: [String], injuries: [String], days: Int, minutes: Int,
                          from base: [String: JSONValue]) -> TemporaryChangeRequest {
        var out = TemporaryChangeRequest()
        let baseEquipment = ProgramConstraintsDiff.strings(base["equipment"])
        if Set(equipment) != Set(baseEquipment) { out.equipment = equipment }
        if Set(injuries) != Set(ProgramConstraintsDiff.strings(base["injury_flags"])) { out.injuryFlags = injuries }
        if let stored = ProgramConstraintsDiff.int(base["days_per_week"]), stored != days { out.daysPerWeek = days }
        if let stored = ProgramConstraintsDiff.int(base["session_time_minutes"]), stored != minutes {
            out.sessionMinutes = minutes
        }
        return out
    }
}

/// `POST /programs/temporary-changes/preview`.
struct TemporaryChangePreview: Decodable, Hashable {
    struct Window: Decodable, Hashable {
        let from: String
        let until: String?
        let words: String
    }
    struct Counts: Decodable, Hashable {
        let total: Int
        let changed: Int
        let unfit: Int
    }
    struct Changed: Decodable, Hashable, Identifiable {
        let key: String
        let day: String
        let date: String
        let before: String?
        let after: String?
        let change: String
        var id: String { key }
    }
    struct Alternative: Decodable, Hashable, Identifiable {
        let archetypeId: String
        let name: String
        let minutes: Int?
        let why: String?
        var id: String { archetypeId }
        enum CodingKeys: String, CodingKey { case archetypeId = "archetype_id", name, minutes, why }
    }
    struct Unfit: Decodable, Hashable, Identifiable {
        let key: String
        let day: String
        let date: String
        let name: String
        let reason: String
        let canKeep: Bool
        let alternatives: [Alternative]
        var id: String { key }
    }

    let window: Window
    let affected: Bool
    let sessions: Counts
    let changes: [Changed]
    let unfit: [Unfit]
    let needsChoices: [String]
    let refused: Bool
    let after: String
    let afterText: String
    let text: String

    /// One line for what the period does to its sessions.
    var summary: String {
        var parts: [String] = []
        if sessions.changed > 0 {
            parts.append("\(sessions.changed) of \(sessions.total) session\(sessions.total == 1 ? "" : "s") change")
        }
        if sessions.unfit > 0 {
            parts.append("\(sessions.unfit) cannot run as written")
        }
        return parts.isEmpty ? "Nothing in this period changes." : parts.joined(separator: " · ")
    }
}

enum TemporaryChangeWords {
    /// A day of the period as its rows show it: "Wed 2 Dec".
    static func day(_ iso: String) -> String {
        let parse = DateFormatter()
        parse.locale = Locale(identifier: "en_US_POSIX")
        parse.dateFormat = "yyyy-MM-dd"
        guard let date = parse.date(from: iso) else { return iso }
        return date.formatted(.dateTime.weekday(.abbreviated).day().month(.abbreviated))
    }

    /// A stored day (YYYY-MM-DD) as a date; nil when there is none.
    static func date(_ iso: String?) -> Date? {
        guard let iso else { return nil }
        let parse = DateFormatter()
        parse.locale = Locale(identifier: "en_US_POSIX")
        parse.dateFormat = "yyyy-MM-dd"
        return parse.date(from: iso)
    }

    static func change(_ row: TemporaryChangePreview.Changed) -> String {
        switch row.change {
        case "removed": return "Rest day"
        case "added": return row.after ?? "Added"
        case "exercises": return "Other movements"
        default: return row.after ?? "Changed"
        }
    }
}
