import Foundation

/// Why the server did not build a program, or what a warning beside one is
/// about (the server's `src/refusals.py`): its words, the athlete's choice
/// behind it, and a fix the phone applies without knowing the cause.
///
/// Every sentence here is the server's. The phone words nothing: it shows
/// `message`, offers `fixText` as a button and, when pressed, applies `patch`
/// to the draft's constraints and previews again.
struct Refusal: Decodable, Identifiable, Equatable {
    let code: String
    let message: String
    /// equipment · injury · level · proficiency · days · minutes · phase ·
    /// track · composition · method · request · engine
    let cause: String
    let severity: String
    let fixText: String?
    let patch: RefusalPatch?
    /// Other ways out, each a sentence and its patch (too few days: train
    /// more, or compress the program into the days there are).
    let alternatives: [Alternative]

    struct Alternative: Decodable, Equatable, Identifiable {
        let text: String
        /// What choosing it means, said under its button.
        let note: String?
        let patch: RefusalPatch
        var id: String { text }
    }

    var id: String { code + message }

    /// Whether what is in the way is the athlete's own to change.
    var isTheAthletes: Bool {
        ["equipment", "injury", "level", "proficiency", "days", "minutes", "phase"].contains(cause)
    }

    private enum CodingKeys: String, CodingKey {
        case code, message, cause, severity, fix, alternatives, suggestedFix = "suggested_fix"
    }
    private struct Fix: Decodable { let text: String?; let patch: RefusalPatch? }

    init(code: String, message: String, cause: String = "engine", severity: String = "error",
         fixText: String? = nil, patch: RefusalPatch? = nil, alternatives: [Alternative] = []) {
        self.code = code; self.message = message; self.cause = cause
        self.severity = severity; self.fixText = fixText; self.patch = patch
        self.alternatives = alternatives
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        code = try c.decodeIfPresent(String.self, forKey: .code) ?? ""
        message = try c.decode(String.self, forKey: .message)
        // A server from before the shape says neither: nothing to act on.
        cause = try c.decodeIfPresent(String.self, forKey: .cause) ?? "engine"
        severity = try c.decodeIfPresent(String.self, forKey: .severity) ?? "error"
        let fix = try? c.decodeIfPresent(Fix.self, forKey: .fix)
        fixText = fix?.text ?? (try? c.decodeIfPresent(String.self, forKey: .suggestedFix))
        patch = fix?.patch
        alternatives = (try? c.decodeIfPresent([Alternative].self, forKey: .alternatives)) ?? []
    }

    /// The reasons in a JSON value the program round-trips (`validation.errors`,
    /// `refusal.reasons`).
    static func list(_ value: JSONValue?) -> [Refusal] {
        guard let value, let data = try? JSONEncoder().encode(value) else { return [] }
        return (try? JSONDecoder().decode([Refusal].self, from: data)) ?? []
    }

    /// The reasons a non-2xx answer carries (`{detail, reasons}`), if any.
    static func reasons(in data: Data) -> [Refusal] {
        struct Body: Decodable { let reasons: [Refusal]? }
        return (try? JSONDecoder().decode(Body.self, from: data))?.reasons ?? []
    }
}

/// A change to the constraints that lifts a refusal — the phone's reading of
/// the server's `refusals.apply_patch`; change both.
struct RefusalPatch: Decodable, Equatable {
    var equipmentAdd: [String]?
    var injuryFlagsRemove: [String]?
    var trainingLevel: String?
    var daysPerWeek: Int?
    var sessionTimeMinutes: Int?
    var startPhase: String?
    var trackId: String?
    /// What the athlete says of themselves: movements learned, how many
    /// matching implements (by constraint key).
    var confirm: [String: JSONValue]?
    /// `{mode}`: how the program is fitted to the athlete's days.
    var scheduleFit: [String: String]?

    enum CodingKeys: String, CodingKey {
        case equipmentAdd = "equipment_add", injuryFlagsRemove = "injury_flags_remove"
        case trainingLevel = "training_level", daysPerWeek = "days_per_week"
        case sessionTimeMinutes = "session_time_minutes", startPhase = "start_phase"
        case trackId = "track_id", confirm, scheduleFit = "schedule_fit"
    }

    /// A patch only the builder's schedule step can honour properly (the
    /// athlete picks their days); the preview still applies it as a number.
    var touchesSchedule: Bool { daysPerWeek != nil || sessionTimeMinutes != nil }

    /// A patch that asks the athlete to vouch for something. Applied only on
    /// their tap, which is the confirmation.
    var asksToConfirm: Bool { !(confirm ?? [:]).isEmpty }

    func applied(to constraints: GenerateConstraints) -> GenerateConstraints {
        var c = constraints
        for id in equipmentAdd ?? [] where !c.equipment.contains(id) { c.equipment.append(id) }
        if let gone = injuryFlagsRemove { c.injuryFlags.removeAll { gone.contains($0) } }
        if let trainingLevel { c.trainingLevel = trainingLevel }
        if let daysPerWeek { c.daysPerWeek = daysPerWeek }
        if let sessionTimeMinutes { c.sessionTimeMinutes = sessionTimeMinutes }
        if let trackId {
            // Another track has its own phases: start at its first.
            c.trackId = trackId
            c.startPhase = nil
            c.trainingPhase = nil
            c.periodizationWeek = nil
        }
        if let startPhase { c.startPhase = startPhase; c.trainingPhase = nil }
        if let mode = scheduleFit?["mode"] {
            c.scheduleFit = mode == "as_written" ? nil : mode
            // A fit chosen afresh counts the method's weeks again.
            c.scheduleFitCounted = nil
            c.scheduleFitDays = nil
        }
        for (key, value) in confirm ?? [:] {
            if key == "mastered_exercises", case .array(let items) = value {
                for id in items.compactMap(\.stringValue) where !c.masteredExercises.contains(id) {
                    c.masteredExercises.append(id)
                }
            } else if case .int(let n) = value {
                c.setCount(n, for: key)
            }
        }
        return c
    }
}

extension GeneratedProgram {
    private func member(_ key: String, of name: String) -> JSONValue? {
        if case .object(let o)? = extra[name] { return o[key] }
        return nil
    }

    /// Why this draft was refused: the server's reasons (`refusal.reasons`,
    /// else the validation errors, which are the same entries).
    var refusals: [Refusal] {
        let own = Refusal.list(member("reasons", of: "refusal"))
        return own.isEmpty ? Refusal.list(member("errors", of: "validation")) : own
    }

    /// What the server warned of or noted on a draft it did build.
    var cautions: [Refusal] {
        Refusal.list(member("warnings", of: "validation")) + Refusal.list(member("info", of: "validation"))
    }
}

/// The words for a failed request, wherever one is shown: the server's own
/// reason when it gave one, else what the phone knows.
enum RefusalWords {
    static func message(for error: Error, fallback: String) -> String {
        if case APIError.refused(let reasons, _) = error, let first = reasons.first {
            return reasons.count == 1 ? first.message : reasons.map(\.message).joined(separator: "\n")
        }
        if case APIError.serverErrorDetail(_, let detail) = error, !detail.isEmpty { return detail }
        if error is APIClient.Busy { return APIClient.Busy().errorDescription ?? fallback }
        if error is URLError { return "No connection to the server. Check the network and try again." }
        if case APIError.unauthenticated = error { return "Sign in to build a program." }
        return fallback
    }

    /// The label a group of reasons is filed under.
    static func causeLabel(_ cause: String) -> String {
        switch cause {
        case "equipment": return "Equipment"
        case "injury": return "Injuries"
        case "level": return "Level"
        case "proficiency": return "What you have learned"
        case "days", "minutes", "schedule": return "Schedule"
        case "phase": return "Start phase"
        case "track": return "Track"
        case "composition": return "The tracks together"
        case "method": return "The method"
        case "combined": return "More than one thing"
        default: return "Something else"
        }
    }
}
