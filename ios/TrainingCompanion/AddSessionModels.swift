import Foundation

// Adding a session (design-system §6.69): what the server says can be added
// to a day and on which settings (`POST /sessions/add-options`,
// src/session_add.py), and a session written from the athlete's own words
// (`POST /sessions/compose`, src/session_composer.py). The server says what
// fits and why not; nothing here computes a fit. Web twin: `lib/addSession.ts`
// and `api/sessions.ts` — change the words in both.

/// The settings one added session runs on.
struct AddSettings: Codable, Equatable {
    var equipment: [String]
    var injuryFlags: [String]
    var trainingLevel: String
    var sessionTimeMinutes: Int
    var fatigueState: String

    enum CodingKeys: String, CodingKey {
        case equipment
        case injuryFlags = "injury_flags"
        case trainingLevel = "training_level"
        case sessionTimeMinutes = "session_time_minutes"
        case fatigueState = "fatigue_state"
    }

    /// What differs from `base`, as the overrides the server lays over the profile.
    func overrides(from base: AddSettings) -> AddOverrides {
        AddOverrides(
            equipment: Set(equipment) == Set(base.equipment) ? nil : equipment,
            injuryFlags: Set(injuryFlags) == Set(base.injuryFlags) ? nil : injuryFlags,
            trainingLevel: trainingLevel == base.trainingLevel ? nil : trainingLevel,
            sessionTimeMinutes: sessionTimeMinutes == base.sessionTimeMinutes ? nil : sessionTimeMinutes,
            fatigueState: fatigueState == base.fatigueState ? nil : fatigueState)
    }
}

/// Only what the sheet changed is sent; the server reads the rest off the profile.
struct AddOverrides: Encodable, Equatable {
    var equipment: [String]? = nil
    var injuryFlags: [String]? = nil
    var trainingLevel: String? = nil
    var sessionTimeMinutes: Int? = nil
    var fatigueState: String? = nil

    var isEmpty: Bool { self == AddOverrides() }

    enum CodingKeys: String, CodingKey {
        case equipment
        case injuryFlags = "injury_flags"
        case trainingLevel = "training_level"
        case sessionTimeMinutes = "session_time_minutes"
        case fatigueState = "fatigue_state"
    }
}

/// One session of the library, with whether the athlete can do it as written.
struct AddCandidate: Decodable, Identifiable, Equatable {
    struct Fix: Decodable, Equatable {
        struct Patch: Decodable, Equatable {
            let equipmentAdd: [String]?
            enum CodingKeys: String, CodingKey { case equipmentAdd = "equipment_add" }
        }
        let text: String
        let patch: Patch
    }
    struct Reason: Decodable, Equatable {
        let cause: String
        let text: String
        let fix: Fix?
    }

    let archetypeId: String
    let name: String
    let modality: String
    let category: String?
    let minutes: Int?
    let package: String?
    let packageName: String?
    let icon: String?
    let yours: Bool
    let inProgram: Bool
    let fits: Bool
    /// Longer than the session's time.
    let long: Bool
    let reason: Reason?
    let why: String?

    var id: String { archetypeId }

    enum CodingKeys: String, CodingKey {
        case archetypeId = "archetype_id"
        case name, modality, category, minutes, package, packageName, icon, yours, inProgram, fits, long, reason, why
    }
}

/// Whether a session can be described now, and why not.
struct ComposeState: Decodable, Equatable {
    let available: Bool
    let reason: String?
    let daily: Int
    let remaining: Int
}

struct AddOptions: Decodable {
    struct Day: Decodable { let regions: [String]; let text: String? }
    struct Kind: Decodable, Identifiable { let modality: String; let count: Int; var id: String { modality } }
    struct Package: Decodable, Identifiable {
        let id: String; let name: String?; let count: Int; let yours: Bool; let inProgram: Bool
    }
    struct Assumed: Decodable, Identifiable { let key: String; let text: String; var id: String { key } }

    let constraints: AddSettings
    /// The profile's own settings: what Reset returns to.
    let profile: AddSettings
    let differs: [String]
    let assumed: [Assumed]
    let day: Day
    let sessions: [AddCandidate]
    let kinds: [Kind]
    let packages: [Package]
    let compose: ComposeState
}

/// Where the session goes, and what the sheet changed for it.
struct AddOptionsRequest: Encodable {
    let weekIndex: Int
    let day: String
    var phase: String? = nil
    var weekInPhase: Int? = nil
    var overrides = AddOverrides()

    enum CodingKeys: String, CodingKey {
        case weekIndex = "week_index"
        case day, phase
        case weekInPhase = "week_in_phase"
        case overrides
    }
}

struct ComposeRequest: Encodable {
    struct Previous: Encodable {
        let draft: JSONValue
        var feedback: String? = nil
    }
    let description: String
    var intensity: String? = nil
    let weekIndex: Int
    let day: String
    var phase: String? = nil
    var overrides = AddOverrides()
    /// Another like the last one, or the last one changed.
    var previous: Previous? = nil

    enum CodingKeys: String, CodingKey {
        case description, intensity
        case weekIndex = "week_index"
        case day, phase, overrides, previous
    }
}

struct ComposeAnswer: Decodable {
    let session: ProgramSession
    /// The hand-built session it was read from: what Keep saves.
    let draft: JSONValue
    let why: String
    let compose: ComposeState
}

/// What became of a compose request: a session, or the server's sentence.
enum ComposeOutcome {
    case composed(ComposeAnswer)
    case refused(String, ComposeState?)
}

/// Which sessions of the library are shown.
struct AddLibraryFilter: Equatable {
    /// "all", "program", "yours" or a package id.
    var package = "all"
    var kind: String? = nil
    var onlyFits = true
    var query = ""

    /// The library as filtered, in the server's order (what fits first; the
    /// sessions that load what the days around the day load after the others).
    func apply(_ sessions: [AddCandidate]) -> [AddCandidate] {
        let words = query.lowercased().split(separator: " ").map(String.init)
        return sessions.filter { s in
            if onlyFits && !s.fits { return false }
            if let kind, s.modality != kind { return false }
            switch package {
            case "all": break
            case "program": if !s.inProgram { return false }
            case "yours": if !s.yours { return false }
            default: if s.package != package { return false }
            }
            let hay = [s.name, s.packageName ?? "", (s.category ?? "").replacingOccurrences(of: "_", with: " "),
                       s.modality.replacingOccurrences(of: "_", with: " ")].joined(separator: " ").lowercased()
            return words.allSatisfy { hay.contains($0) }
        }
    }
}

extension AddSettings {
    /// The settings with a fix applied (the server's patch, as `refusals.apply_patch` reads it).
    func applying(_ patch: AddCandidate.Fix.Patch) -> AddSettings {
        var out = self
        for item in patch.equipmentAdd ?? [] where !out.equipment.contains(item) { out.equipment.append(item) }
        return out
    }
}

enum AddSessionWords {
    static let intensities = ["easy", "moderate", "hard"]
    static let minuteChoices = [15, 20, 30, 45, 60, 75, 90]
    static let fatigue: [(id: String, label: String)] = [
        ("fresh", "Fresh"), ("normal", "Normal"), ("accumulated", "Tired"), ("overreached", "Run down")]
    static let descriptionLength = 8...600
    static let extra = "An extra: it counts once you do it, and you can remove it."

    /// "45 min · Intermediate · Kettlebell, rings · Knee": the settings in a line.
    static func summary(_ s: AddSettings, equipment: (String) -> String, injury: (String) -> String) -> String {
        let gear = s.equipment.filter { $0 != "open_space" }.map(equipment)
        let shown = gear.prefix(3).joined(separator: ", ") + (gear.count > 3 ? " +\(gear.count - 3)" : "")
        let injuries = s.injuryFlags.map(injury)
        var parts = ["\(s.sessionTimeMinutes) min", s.trainingLevel.capitalized, gear.isEmpty ? "No equipment" : shown]
        if !injuries.isEmpty { parts.append(injuries.count > 2 ? "\(injuries.count) injuries" : injuries.joined(separator: ", ")) }
        return parts.joined(separator: " · ")
    }

    /// Why a session cannot be described now; nil when it can — and when it is
    /// not offered at all (`not_enabled`: the tab is not shown).
    static func unavailable(_ c: ComposeState?) -> String? {
        guard let c, !c.available else { return nil }
        switch c.reason {
        case "daily_limit": return "You have used today's described sessions. Pick one from the library, or come back tomorrow."
        case "no_model_key": return "Sessions cannot be written from a description right now. Pick one from the library."
        default: return nil
        }
    }

    static func describeOffered(_ c: ComposeState?) -> Bool { c != nil && c?.reason != "not_enabled" }

    /// What is wrong with the words, said only after the first try.
    static func descriptionProblem(_ text: String) -> String? {
        let n = text.trimmingCharacters(in: .whitespacesAndNewlines).count
        if n < descriptionLength.lowerBound { return "Say a little more: what to work on, for how long, how hard." }
        if n > descriptionLength.upperBound { return "Keep it under \(descriptionLength.upperBound) characters." }
        return nil
    }

    /// Starting points under the field, written from the day.
    static func examples(loaded: [String], minutes: Int) -> [String] {
        var out = ["\(min(minutes, 30)) minutes of easy mobility for hips and shoulders"]
        if loaded.contains("lower") { out.append("Upper body and trunk, moderate, nothing heavy for the legs") }
        else if loaded.contains("upper_push") || loaded.contains("upper_pull") { out.append("Legs and trunk, moderate, shoulders left alone") }
        else { out.append("A \(minutes)-minute full-body strength session") }
        out.append("Short and hard conditioning, no running")
        return out
    }

    /// A failed request, in the server's sentence when it has one.
    static func message(_ error: Error, fallback: String = "That did not work. Try again.") -> String {
        switch error {
        case APIError.serverErrorDetail(_, let text): return text
        case is URLError: return "The server could not be reached. Check your connection and try again."
        default: return fallback
        }
    }

    /// A compose answer, read off its status and body.
    static func outcome(status: Int, body: Data) -> ComposeOutcome {
        if (200..<300).contains(status), let answer = try? JSONDecoder().decode(ComposeAnswer.self, from: body) {
            return .composed(answer)
        }
        struct Refused: Decodable { let detail: String?; let compose: ComposeState? }
        let refused = try? JSONDecoder().decode(Refused.self, from: body)
        return .refused(refused?.detail ?? "That session could not be written. Try other words.", refused?.compose)
    }
}

extension GenerateSessionConstraints {
    /// The settings of one added session, as the sheet shows them.
    init(_ settings: AddSettings) {
        self.init(sessionTimeMinutes: settings.sessionTimeMinutes, fatigueState: settings.fatigueState,
                  equipment: settings.equipment, injuryFlags: settings.injuryFlags,
                  trainingLevel: settings.trainingLevel)
    }
}

extension ProgramSession {
    /// Written from the athlete's own words (src/session_composer.py).
    var isGenerated: Bool {
        if case .object? = extra["generated"] { return true }
        return false
    }

    /// The reason the writer gave for it.
    var generatedWhy: String? {
        guard case .object(let o)? = extra["generated"] else { return nil }
        return o["why"]?.stringValue
    }
}
