import Foundation

// MARK: - Archetypes

struct AppArchetype: Codable, Identifiable {
    let id: String
    let name: String
    let modality: String
    let category: String
    let durationEstimateMinutes: Int?

    enum CodingKeys: String, CodingKey {
        case id, name, modality, category
        case durationEstimateMinutes = "duration_estimate_minutes"
    }
}

// MARK: - Exercises

struct AppExercise: Codable, Identifiable {
    let id: String
    let name: String
    let category: String?
    let movementPatterns: [String]?
    let notes: String?
    let difficulty: String?
    let equipment: [String]?
    /// Concept or exercise ids the athlete should know first.
    let requires: [String]?
    let unlocks: [String]?
    let effort: String?

    enum CodingKeys: String, CodingKey {
        case id, name, category, notes, difficulty, equipment, requires, unlocks, effort
        case movementPatterns = "movement_patterns"
    }
}

/// A package's demo and coaching notes for one exercise
/// (`GET /api/exercises/<id>/media`, merged from `exercise_media.yaml`).
/// Every field is optional and decoded on its own, so one odd entry cannot
/// blank the sheet.
struct ExerciseMedia: Decodable {
    struct Animation: Decodable {
        let type: String?
        let gifUrl: String?
        let gifAlt: String?
        let gifSource: String?

        enum CodingKeys: String, CodingKey {
            case type
            case gifUrl    = "gif_url"
            case gifAlt    = "gif_alt"
            case gifSource = "gif_source"
        }
    }

    let animation: Animation?
    let description: String?
    let coachingFocus: String?
    let cuePoints: [String]?
    let commonErrors: [String]?
    let musclesPrimary: [String]?
    let musclesSecondary: [String]?

    enum CodingKeys: String, CodingKey {
        case animation, description
        case coachingFocus    = "coaching_focus"
        case cuePoints        = "cue_points"
        case commonErrors     = "common_errors"
        case musclesPrimary   = "muscles_primary"
        case musclesSecondary = "muscles_secondary"
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        animation        = try? c.decodeIfPresent(Animation.self, forKey: .animation)
        description      = try? c.decodeIfPresent(String.self, forKey: .description)
        coachingFocus    = try? c.decodeIfPresent(String.self, forKey: .coachingFocus)
        cuePoints        = try? c.decodeIfPresent([String].self, forKey: .cuePoints)
        commonErrors     = try? c.decodeIfPresent([String].self, forKey: .commonErrors)
        musclesPrimary   = try? c.decodeIfPresent([String].self, forKey: .musclesPrimary)
        musclesSecondary = try? c.decodeIfPresent([String].self, forKey: .musclesSecondary)
    }

    /// The demo, when the package ships one (`type: gif`).
    var gifURL: URL? {
        guard animation?.type == "gif", let s = animation?.gifUrl else { return nil }
        return URL(string: s)
    }

    var isEmpty: Bool {
        gifURL == nil && (description ?? "").isEmpty && (coachingFocus ?? "").isEmpty
            && (cuePoints ?? []).isEmpty && (commonErrors ?? []).isEmpty
    }
}

// MARK: - Benchmarks

struct BenchmarkStandards: Codable {
    let entry: Double?
    let intermediate: Double?
    let advanced: Double?
    let elite: Double?
}

/// One standard from `GET /api/standards` (the type keeps the wire's
/// "benchmark" name; everything the athlete reads says "standard").
///
/// Every key but the id and name is optional and decoded on its own: this
/// used to require `higher_is_better`, a key the server has never sent, so the
/// whole list failed to decode and Profile ▸ Benchmarks showed nothing.
struct AppBenchmark: Codable, Identifiable {
    let id: String
    let name: String
    let category: String
    /// The group's name and place — the same on the web and here.
    let categoryName: String?
    let categoryOrder: Int?
    let unit: String?
    let standards: BenchmarkStandards?
    /// The thresholds as the server prints them ("4:30", "1.5×BW").
    let standardsText: [String: String]
    let lowerIsBetter: Bool
    /// The modality it measures; its ladder is drawn in that colour.
    let domain: String?
    let metricType: String?
    /// What a result field reads: "m:ss", "seconds", "×BW", "reps"…
    let inputHint: String?
    let notes: String?
    let testProtocol: String?
    /// A run standard: the distance an imported run's fastest window reads as.
    let bestEffort: BestEffort?

    struct BestEffort: Codable {
        let km: Double
        let label: String
    }

    enum CodingKeys: String, CodingKey {
        case id, name, category, categoryName, categoryOrder, unit, standards, standardsText
        case lowerIsBetter = "lower_is_better"
        case domain, metricType, inputHint, notes, testProtocol, bestEffort
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(String.self, forKey: .id)
        name = (try? c.decodeIfPresent(String.self, forKey: .name)) ?? id
        category = (try? c.decodeIfPresent(String.self, forKey: .category)) ?? "other"
        categoryName = try? c.decodeIfPresent(String.self, forKey: .categoryName)
        categoryOrder = try? c.decodeIfPresent(Int.self, forKey: .categoryOrder)
        unit = try? c.decodeIfPresent(String.self, forKey: .unit)
        standards = try? c.decodeIfPresent(BenchmarkStandards.self, forKey: .standards)
        standardsText = ((try? c.decodeIfPresent([String: String].self, forKey: .standardsText)) ?? nil) ?? [:]
        lowerIsBetter = ((try? c.decodeIfPresent(Bool.self, forKey: .lowerIsBetter)) ?? nil) ?? false
        domain = try? c.decodeIfPresent(String.self, forKey: .domain)
        metricType = try? c.decodeIfPresent(String.self, forKey: .metricType)
        inputHint = try? c.decodeIfPresent(String.self, forKey: .inputHint)
        notes = try? c.decodeIfPresent(String.self, forKey: .notes)
        testProtocol = try? c.decodeIfPresent(String.self, forKey: .testProtocol)
        bestEffort = try? c.decodeIfPresent(BestEffort.self, forKey: .bestEffort)
    }

    /// The thresholds as text, entry → elite; a number with the unit for a
    /// server that predates `standardsText`.
    var thresholdTexts: [String: String] {
        guard standardsText.isEmpty, let s = standards else { return standardsText }
        let pairs: [(String, Double?)] = [("entry", s.entry), ("intermediate", s.intermediate),
                                          ("advanced", s.advanced), ("elite", s.elite)]
        return Dictionary(uniqueKeysWithValues: pairs.compactMap { level, v in
            v.map { (level, "\(AnalyticsProgressTab.number($0))\(unit ?? "")") }
        })
    }

    /// The group heading: the server's name, or the id made readable.
    var groupName: String { categoryName ?? category.replacingOccurrences(of: "_", with: " ").capitalized }
}

// MARK: - Philosophies

/// A methodology's comparable facts (`GET /philosophies/glance`): the same
/// keys for every one, so the builder's cards can be read against each other.
struct PhilosophyGlance: Decodable, Identifiable {
    struct Span: Decodable { let min: Int?; let ideal: Int? }
    let id: String
    let levels: [String]?
    let weeks: Span?
    let daysPerWeek: Span?
    let sessionMinutes: Span?

    /// "12 wk · 3 days/wk · 30 min": the ideal of each, what it has of them.
    var facts: [String] {
        [weeks?.ideal.map { "\($0) wk" },
         daysPerWeek?.ideal.map { "\($0) \($0 == 1 ? "day" : "days")/wk" },
         sessionMinutes?.ideal.map { "\($0) min" }].compactMap { $0 }
    }
}

struct PhilosophyCard: Codable, Identifiable {
    let id: String
    let name: String
    let description: String?
    let notes: String?
    let bias: [String]?
    let corePrinciples: [String]?
    let intensityModel: String?
    /// `progression_philosophy` in philosophy.yaml (`load_based`, `time_based`, …).
    let progressionPhilosophy: String?

    /// Ways to follow this methodology, each an ordered list of its own
    /// phases (philosophy.yaml `tracks`). Nil from a server that predates them.
    let tracks: [PhilosophyTrack]?
    let primaryTrackId: String?
    /// The track a request that names none gets at each level (Starting
    /// Strength: novice → Linear Progression, intermediate → Texas Method).
    let trackForLevel: [String: String]?

    /// What a card shows under the name. Packages write a folded `notes`
    /// paragraph; none has a `description`.
    var summary: String? { description ?? notes }

    /// The default track: `primary_track_id`, else the first.
    var primaryTrack: PhilosophyTrack? {
        let all = tracks ?? []
        return all.first { $0.id == primaryTrackId } ?? all.first
    }

    /// The named track, else the one written for the athlete's level
    /// (`track_for_level`, as the server picks it), else the primary one.
    func track(_ id: String?, level: String? = nil) -> PhilosophyTrack? {
        if let id, let match = tracks?.first(where: { $0.id == id }) { return match }
        if let level, let byLevel = trackForLevel?[level],
           let match = tracks?.first(where: { $0.id == byLevel }) { return match }
        return primaryTrack
    }

    enum CodingKeys: String, CodingKey {
        case id, name, description, notes, bias, tracks
        case corePrinciples = "core_principles"
        case intensityModel = "intensity_model"
        case progressionPhilosophy = "progression_philosophy"
        case primaryTrackId = "primary_track_id"
        case trackForLevel = "track_for_level"
    }
}

/// One way to follow a methodology: an ordered list of its own phases.
/// The server's half is `src/phases.py`.
struct PhilosophyTrack: Codable, Identifiable, Hashable {
    let id: String
    let name: String
    let description: String?
    let phases: [PhilosophyPhase]
    var entryRequirements: TrackEntryRequirements? = nil
    /// A track the app made up rather than the source (the fidelity record's
    /// invention): the builders label it as the app's own.
    var invention: TrackInvention? = nil
    /// The level its sessions are written for; a level below does them
    /// scaled (src/level_scaling.py). Nil for a track done as written.
    var authoredLevel: String? = nil

    /// "Written for Elite · scaled for Novice" below the authored level, the
    /// web's `scaledFor`; nil at or above it, or for a track not scaled.
    func scaledFor(level: String?) -> String? {
        let order = ClientVocab.trainingLevels
        guard let authored = authoredLevel, let level,
              let at = order.firstIndex(of: level), let top = order.firstIndex(of: authored), at < top
        else { return nil }
        func label(_ id: String) -> String { id.prefix(1).uppercased() + id.dropFirst() }
        return "Written for \(label(authored)) · scaled for \(label(level))"
    }

    struct TrackInvention: Codable, Hashable {
        let id: String
        let text: String
    }

    /// Every phase's default length, summed — the track run end to end.
    var totalWeeks: Int { phases.reduce(0) { $0 + $1.weeks } }

    // The server's keys are snake_case and `fetchPhilosophies` decodes with a
    // plain JSONDecoder: without these the requirements never decoded and a
    // contract track could not be confirmed from the phone.
    enum CodingKeys: String, CodingKey {
        case id, name, description, phases, invention
        case entryRequirements = "entry_requirements"
        case authoredLevel = "authored_level"
    }
}

struct TrackEntryRequirements: Codable, Hashable {
    let trainingLevels: [String]
    let masteredExercises: [String]
    var masteredExercisesByLevel: [String: [String]]? = nil
    /// Each required movement's name, by exercise id.
    var exerciseNames: [String: String]? = nil
    let kettlebellCount: Int
    /// Lifts that may start from the weight last made (optional; else the
    /// first session works up to one).
    var startingLoads: [StartingLoad]? = nil
    /// What the track's loaded blocks need more than one of, matching (a pair
    /// of bells); the athlete confirms each `countKey`.
    var implements: [TrackImplement]? = nil
    /// Choices the athlete makes for the track (Wildman's swing minutes),
    /// each with its default; sent as `contract_options`.
    var options: [TrackOption]? = nil

    struct TrackOption: Codable, Hashable, Identifiable {
        let id: String
        let label: String
        let `default`: String
        let choices: [Choice]

        struct Choice: Codable, Hashable, Identifiable {
            let id: String
            let label: String
            var description: String? = nil
        }
    }

    /// What the track asks the athlete to confirm they have; a server that
    /// predates `implements` said only `kettlebell_count`.
    var neededImplements: [TrackImplement] {
        if let implements { return implements }
        return kettlebellCount >= 2
            ? [TrackImplement(equipment: "kettlebell", count: kettlebellCount, countKey: "kettlebell_count",
                              number: "two", plural: "kettlebells")]
            : []
    }

    struct TrackImplement: Codable, Hashable {
        let equipment: String
        let count: Int
        /// The constraint that says how many the athlete has: `<equipment>_count`.
        let countKey: String
        /// "two", "kettlebells": "I have two appropriate matching kettlebells".
        let number: String
        let plural: String
    }

    struct StartingLoad: Codable, Hashable, Identifiable {
        let id: String
        let name: String
    }

    enum CodingKeys: String, CodingKey {
        case trainingLevels = "training_levels"
        case masteredExercises = "mastered_exercises"
        case masteredExercisesByLevel = "mastered_exercises_by_level"
        case exerciseNames = "exercise_names"
        case kettlebellCount = "kettlebell_count"
        case startingLoads = "starting_loads"
        case implements, options
    }
}

/// A phase as its methodology names and describes it. `kind` is the shared
/// vocabulary the engine and the colours key on (data/commons/phase_kinds.yaml);
/// the words are the methodology's own and are only ever shown for it.
struct PhilosophyPhase: Codable, Identifiable, Hashable {
    let id: String
    let name: String
    let kind: String
    let weeks: Int
    let frameworkId: String?
    let focus: String?
    let description: String?
    let adaptations: [String]?
    let intensity: String?
    let repeatable: Bool?

    enum CodingKeys: String, CodingKey {
        case id, name, kind, weeks, focus, description, adaptations, intensity, repeatable
        case frameworkId = "framework_id"
    }
}

// MARK: - User Profile

struct CustomInjuryFlag: Codable, Identifiable {
    let id: String
    let description: String
}

struct PerformanceEntry: Codable {
    let value: Double
    let date: String  // "YYYY-MM-DD"
}

enum SessionType: String, Codable, CaseIterable {
    case rest, short, long, mobility
}

struct DaySchedule: Codable {
    var session1: SessionType
    var session2: SessionType
    var session3: SessionType
    var session4: SessionType
}

typealias WeeklySchedule = [String: DaySchedule]

// Top-level keys must be camelCase to match the server's GET /api/profile response.
// Do NOT add CodingKeys here — Swift encodes camelCase by default, which is what
// the server expects on PUT and returns on GET.
//
// Results on the standards are not part of the profile: they are read from
// GET /api/standards/results (AppState.standardResults).
struct HRConfig: Codable {
    var maxHROverride: Int?
    var zoneBoundaries: [Double]?  // 4 upper-boundary fractions, e.g. [0.60, 0.70, 0.80, 0.90]
}

/// Whether a source may import automatically. Mirrors `integrations` in the
/// server profile (see `default_integrations()` in api.py).
struct IntegrationSource: Codable {
    var enabled: Bool
}

struct IntegrationSettings: Codable {
    /// Master switch over every source.
    var autoImport: Bool
    var sources: [String: IntegrationSource]

    static let `default` = IntegrationSettings(
        autoImport: true,
        sources: [
            "garmin": IntegrationSource(enabled: true),
            "strava": IntegrationSource(enabled: true),
            "appleHealth": IntegrationSource(enabled: true),
        ]
    )

    func allows(_ source: String) -> Bool {
        autoImport && (sources[source]?.enabled ?? true)
    }
}

struct UserProfile: Codable {
    var trainingLevel: String
    var equipment: [String]
    var injuryFlags: [String]
    var customInjuryFlags: [CustomInjuryFlag]
    var dateOfBirth: String?
    var weeklySchedule: WeeklySchedule?
    var hrConfig: HRConfig?
    /// Present so a save from this app does not drop it. The server merges
    /// per-key now, but round-tripping what we read is still the honest thing
    /// for a client to do.
    var activeGoalId: String?
    var integrations: IntegrationSettings?
    /// "male" | "female" | nil — which standards' tables apply.
    var sex: String?
    /// IANA zone, e.g. "Europe/Zurich". The server dates a FIT file by it when
    /// the file carries no local timestamp; filled from the device when unset.
    var timezone: String?

    static let `default` = UserProfile(
        trainingLevel: "intermediate",
        equipment: [],
        injuryFlags: [],
        customInjuryFlags: [],
        dateOfBirth: nil,
        weeklySchedule: nil,
        hrConfig: nil,
        activeGoalId: nil,
        integrations: nil,
        sex: nil,
        timezone: nil
    )
}

// MARK: - Session Logs

/// What the athlete logged for one exercise of a session — the web's
/// `ExercisePerformance`: sets for sets × reps (and hold) slots, the slot's
/// own currency — rounds, seconds, kilometres — for the rest, which is what
/// the analytics primitives read. Written through `PUT /health/sessions/<key>`
/// as `{exercises: {<exercise id>: …}}`; the server merges per exercise.
struct ExercisePerformanceLog: Codable, Equatable {
    var weightKg: Double? = nil
    var sets: [WatchSetLog]
    var rounds: Int?
    var durationSec: Int?
    var distanceKm: Double?
    var rpe: Int?
    var notes: String?
    /// A skill practised clean — every rep owned. Movements earned counts
    /// these where the package asks (`require_clean`).
    var clean: Bool? = nil
    /// A loaded lift of a training contract (Starting Strength): made or
    /// missed at `weightKg` — what moves its weight on or repeats it.
    var made: Bool? = nil

    init(sets: [WatchSetLog] = [], rounds: Int? = nil, durationSec: Int? = nil,
         distanceKm: Double? = nil, rpe: Int? = nil, notes: String? = nil) {
        self.sets = sets
        self.rounds = rounds
        self.durationSec = durationSec
        self.distanceKm = distanceKm
        self.rpe = rpe
        self.notes = notes
    }

    private enum CodingKeys: String, CodingKey { case sets, rounds, durationSec, distanceKm, rpe, notes, clean, weightKg, made }

    /// Rows were written by three clients over time; a malformed set is
    /// dropped and a number stored as 1800.0 reads as 1800.
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        sets = ((try? c.decodeIfPresent([Lossy<WatchSetLog>].self, forKey: .sets)) ?? [])?.compactMap(\.value) ?? []
        rounds = Self.whole(c, .rounds)
        durationSec = Self.whole(c, .durationSec)
        distanceKm = try? c.decodeIfPresent(Double.self, forKey: .distanceKm)
        rpe = Self.whole(c, .rpe)
        notes = try? c.decodeIfPresent(String.self, forKey: .notes)
        clean = try? c.decodeIfPresent(Bool.self, forKey: .clean)
        weightKg = try? c.decodeIfPresent(Double.self, forKey: .weightKg)
        made = try? c.decodeIfPresent(Bool.self, forKey: .made)
    }

    private static func whole(_ c: KeyedDecodingContainer<CodingKeys>, _ key: CodingKeys) -> Int? {
        if let i = try? c.decodeIfPresent(Int.self, forKey: key) { return i }
        if let d = try? c.decodeIfPresent(Double.self, forKey: key) { return Int(d.rounded()) }
        return nil
    }

    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(sets, forKey: .sets)
        try c.encodeIfPresent(rounds, forKey: .rounds)
        try c.encodeIfPresent(durationSec, forKey: .durationSec)
        try c.encodeIfPresent(distanceKm, forKey: .distanceKm)
        try c.encodeIfPresent(rpe, forKey: .rpe)
        try c.encodeIfPresent(clean, forKey: .clean)
        try c.encodeIfPresent(notes, forKey: .notes)
        try c.encodeIfPresent(weightKg, forKey: .weightKg)
        try c.encodeIfPresent(made, forKey: .made)
    }

    var isEmpty: Bool {
        sets.isEmpty && rounds == nil && durationSec == nil && distanceKm == nil
    }
}

struct SessionLogEntry: Codable, Identifiable {
    var id: String { sessionKey }
    let sessionKey: String
    let completedAt: String?
    let source: String?
    let notes: String?
    let fatigueRating: Int?
    let avgHR: Int?
    let peakHR: Int?
    let matchedWorkoutId: String?
    /// Per exercise, what was logged (`GET /health/sessions/recent` carries it).
    var exercises: [String: ExercisePerformanceLog]
    /// What the log was logged against, from the `planned_sessions` row its
    /// `session_uid` names (`GET /health/sessions/recent` annotates it). Set
    /// for logs of earlier programs too, whose keys resolve to nothing in the
    /// current one — so the Log tab can still say what the session was.
    let plannedName: String?
    let plannedModality: String?
    let plannedDate: String?           // YYYY-MM-DD
    let programVersionId: String?
    let weekIndex: Int?
    let dayName: String?
    /// The server's verdict on whether this log is the active program's, by
    /// its dates as well as its uid (`src/session_scope.py`). `false` for a
    /// log of an earlier program whose key happens to exist in this one — a
    /// March log keyed "6-Monday-0" used to mark an October program's week 6
    /// done. `nil` from an older server or for a log made on the phone.
    let inCurrentProgram: Bool?

    init(sessionKey: String, completedAt: String?, source: String?, notes: String?,
         fatigueRating: Int?, avgHR: Int?, peakHR: Int?, matchedWorkoutId: String?,
         exercises: [String: ExercisePerformanceLog] = [:],
         plannedName: String? = nil, plannedModality: String? = nil, plannedDate: String? = nil,
         programVersionId: String? = nil, weekIndex: Int? = nil, dayName: String? = nil,
         inCurrentProgram: Bool? = nil) {
        self.sessionKey = sessionKey
        self.completedAt = completedAt
        self.source = source
        self.notes = notes
        self.fatigueRating = fatigueRating
        self.avgHR = avgHR
        self.peakHR = peakHR
        self.matchedWorkoutId = matchedWorkoutId
        self.exercises = exercises
        self.plannedName = plannedName
        self.plannedModality = plannedModality
        self.plannedDate = plannedDate
        self.programVersionId = programVersionId
        self.weekIndex = weekIndex
        self.dayName = dayName
        self.inCurrentProgram = inCurrentProgram
    }

    enum CodingKeys: String, CodingKey {
        case sessionKey = "session_key"
        case completedAt = "completed_at"
        case source, notes, exercises
        case fatigueRating = "fatigue_rating"
        case avgHR = "avg_hr"
        case peakHR = "peak_hr"
        case matchedWorkoutId = "matched_workout_id"
        case plannedName = "planned_name"
        case plannedModality = "planned_modality"
        case plannedDate = "planned_date"
        case programVersionId = "program_version_id"
        case weekIndex = "week_index"
        case dayName = "day_name"
        case inCurrentProgram = "in_current_program"
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        sessionKey = try c.decode(String.self, forKey: .sessionKey)
        completedAt = try? c.decodeIfPresent(String.self, forKey: .completedAt)
        source = try? c.decodeIfPresent(String.self, forKey: .source)
        notes = try? c.decodeIfPresent(String.self, forKey: .notes)
        fatigueRating = try? c.decodeIfPresent(Int.self, forKey: .fatigueRating)
        avgHR = try? c.decodeIfPresent(Int.self, forKey: .avgHR)
        peakHR = try? c.decodeIfPresent(Int.self, forKey: .peakHR)
        matchedWorkoutId = try? c.decodeIfPresent(String.self, forKey: .matchedWorkoutId)
        exercises = (try? c.decodeIfPresent([String: Lossy<ExercisePerformanceLog>].self, forKey: .exercises))??
            .compactMapValues(\.value) ?? [:]
        plannedName = try? c.decodeIfPresent(String.self, forKey: .plannedName)
        plannedModality = try? c.decodeIfPresent(String.self, forKey: .plannedModality)
        plannedDate = try? c.decodeIfPresent(String.self, forKey: .plannedDate)
        programVersionId = try? c.decodeIfPresent(String.self, forKey: .programVersionId)
        weekIndex = try? c.decodeIfPresent(Int.self, forKey: .weekIndex)
        dayName = try? c.decodeIfPresent(String.self, forKey: .dayName)
        inCurrentProgram = try? c.decodeIfPresent(Bool.self, forKey: .inCurrentProgram)
    }
}

/// MARK: - Imported Workout (.fit / Apple Health)

struct ImportedWorkout: Codable, Identifiable {
    let id: String
    let source: String
    let date: String             // YYYY-MM-DD
    let startTime: String?
    /// Required by the server: `workouts.end_time` is NOT NULL. Omitting it
    /// made every upload fail — first as a swallowed KeyError, then as a
    /// constraint violation. Every producer knows the value; send it.
    let endTime: String?
    let durationMinutes: Double?
    let activityType: String
    let inferredModalityId: String?
    let heartRate: WorkoutHRData?
    let calories: Double?
    let distance: WorkoutDistance?
    let gpsTrack: [GPSPoint]?
    let elevation: WorkoutElevation?
    /// The server's analysis, on `GET /health/workouts/<id>` only — never
    /// sent back (nil encodes as absent).
    var analysis: WorkoutAnalysis? = nil

    enum CodingKeys: String, CodingKey {
        case id, source, date, calories, distance, elevation, analysis
        case startTime = "startTime"
        case endTime = "endTime"
        case durationMinutes = "durationMinutes"
        case activityType = "activityType"
        case inferredModalityId = "inferredModalityId"
        case heartRate = "heartRate"
        case gpsTrack = "gpsTrack"
    }
}

/// One workout analysed on the server (src/analytics/workout_analysis.py):
/// zones, TRIMP, training effect, recovery, decoupling and best efforts —
/// the numbers the web shows for the same workout. `AnalyticsEngine` is only
/// the fallback when a server predates it or the fetch fails.
struct WorkoutAnalysis: Codable, Equatable {
    struct Zones: Codable, Equatable {
        let method: String
        let pct: [Int]
        let minutes: [Double]
    }
    struct Decoupling: Codable, Equatable {
        let pct: Double
        let label: String
    }
    struct Effort: Codable, Equatable {
        let label: String
        let km: Double
        let seconds: Double
        let secPerKm: Double
    }
    let maxHr: Int
    let maxHrSource: String
    let zoneBoundaries: [Double]
    let zones: Zones?
    let trimp: Int?
    let trainingEffect: String?
    let recoveryHours: Int?
    let decoupling: Decoupling?
    let bestEfforts: [Effort]
    /// What the matched session's programming makes of this recording
    /// (src/analytics/hr_plan.py): heart rate counts only where an exercise
    /// prescribes zones. Nil when the workout is linked to no session, or
    /// from an older server.
    var planned: Planned? = nil

    struct Planned: Equatable {
        var track: Bool
        /// whole | exercises | none — what counts.
        var mode: String
        /// declared | slots | modality — what decided.
        var source: String?
        /// whole | timeline | untimed | unrecorded | none — how it was counted.
        var timing: String
        /// Z1…Z5: the planned minutes of the exercises that count.
        var plannedMinutes: [Double]
        /// Z1…Z5: the recorded minutes that count.
        var zoneMinutes: [Double]
        var countedMinutes: Double
        /// The slots that prescribe load or effort instead ("main: heavy").
        var notZoned: [String]
        var slots: [Slot]
        var sessionName: String?
        var modality: String?

        /// One slot: what it prescribes and, where the watch timed its
        /// exercises, what it recorded.
        struct Slot: Codable, Equatable, Identifiable {
            var role: String
            var intensity: String?
            var zones: [Int]
            /// zones | load
            var prescribes: String
            var exercises: [String]
            var plannedMinutes: Double
            /// Z1…Z5 inside the watch's times for its exercises; nil when untimed.
            var recordedMinutes: [Double]?
            var counted: Bool
            var id: String { role }
        }

        var counts: Bool { timing == "whole" || timing == "timeline" }
    }

    /// The zone split as the charts take it.
    var distribution: HRZoneDistribution? {
        guard let z = zones, z.pct.count == 5 else { return nil }
        return HRZoneDistribution(z1: Double(z.pct[0]), z2: Double(z.pct[1]), z3: Double(z.pct[2]),
                                  z4: Double(z.pct[3]), z5: Double(z.pct[4]), method: z.method)
    }

    var effect: TrainingEffect? { trainingEffect.flatMap(TrainingEffect.init(rawValue:)) }

    var efforts: [BestEffort] {
        bestEfforts.map { e in
            let s = Int(e.secPerKm.rounded())
            return BestEffort(label: e.label, timeSeconds: e.seconds,
                              paceStr: String(format: "%d:%02d /km", s / 60, s % 60),
                              isPersonalRecord: false)
        }
    }
}

/// Identity is the deterministic id from `WorkoutID`, never the contents:
/// navigation must treat the trimmed list row and the re-fetched full row as
/// the same workout, and a synthesised `==` would compare tracks that run to
/// tens of thousands of points.
extension ImportedWorkout: Hashable {
    static func == (lhs: ImportedWorkout, rhs: ImportedWorkout) -> Bool { lhs.id == rhs.id }
    func hash(into hasher: inout Hasher) { hasher.combine(id) }
}

/// A confirmed link between an imported workout and a planned session.
///
/// Mirrors a `workout_matches` row. `confidence` is "auto" | "manual" | a
/// stringified number, depending on which writer created it; the only value
/// with meaning here is "rejected", which `fetchWorkoutMatches` filters out.
struct WorkoutMatch {
    let workoutId: String
    let sessionKey: String
    let confidence: String
    /// False when the server dated the match outside the active program: the
    /// key ("6-Monday-0") names a session of an earlier block.
    var inCurrentProgram: Bool = true
}

/// One row of `GET /health/snapshot`'s `matches`, as the server emits it.
/// The writers have disagreed on the confidence column's type — this app once
/// wrote the number 1.0, the web writes "manual", the server "auto" — so it
/// is read as a string or a number and compared only against "rejected".
struct WorkoutMatchRecord: Decodable, Equatable {
    let importedWorkoutId: String
    let sessionKey: String
    let sessionUid: String?
    let matchConfidence: String
    let matchedAt: String?
    /// The server's `session_scope` verdict; absent from older servers.
    var inCurrentProgram: Bool? = nil

    enum CodingKeys: String, CodingKey { case importedWorkoutId, sessionKey, sessionUid, matchConfidence, matchedAt, inCurrentProgram }

    init(importedWorkoutId: String, sessionKey: String, sessionUid: String? = nil,
         matchConfidence: String, matchedAt: String? = nil) {
        self.importedWorkoutId = importedWorkoutId
        self.sessionKey = sessionKey
        self.sessionUid = sessionUid
        self.matchConfidence = matchConfidence
        self.matchedAt = matchedAt
    }

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        importedWorkoutId = try c.decode(String.self, forKey: .importedWorkoutId)
        sessionKey = try c.decode(String.self, forKey: .sessionKey)
        sessionUid = try? c.decodeIfPresent(String.self, forKey: .sessionUid)
        if let s = try? c.decodeIfPresent(String.self, forKey: .matchConfidence) {
            matchConfidence = s
        } else if let d = try? c.decodeIfPresent(Double.self, forKey: .matchConfidence) {
            matchConfidence = String(d)
        } else {
            matchConfidence = ""
        }
        matchedAt = try? c.decodeIfPresent(String.self, forKey: .matchedAt)
        inCurrentProgram = try? c.decodeIfPresent(Bool.self, forKey: .inCurrentProgram)
    }

    /// The app's match, or nil for a rejected decision.
    var asMatch: WorkoutMatch? {
        guard matchConfidence != "rejected" else { return nil }
        return WorkoutMatch(workoutId: importedWorkoutId, sessionKey: sessionKey, confidence: matchConfidence,
                            inCurrentProgram: inCurrentProgram ?? true)
    }
}

/// Decodes to nil instead of failing, so one bad element of a server list
/// does not throw the whole list away.
struct Lossy<T: Decodable>: Decodable {
    let value: T?
    init(from decoder: Decoder) throws {
        value = try? T(from: decoder)
    }
}

struct WorkoutHRData: Codable {
    let avg: Int?
    let max: Int?
    let samples: [HRSample]

    init(avg: Int?, max: Int?, samples: [HRSample]) {
        self.avg = avg
        self.max = max
        self.samples = samples
    }

    private enum CodingKeys: String, CodingKey { case avg, max, samples }

    /// Averages may arrive as 142 or 142.0 depending on which path wrote the
    /// row; a summary carries no samples at all.
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        avg = Self.wholeNumber(c, .avg)
        max = Self.wholeNumber(c, .max)
        samples = (try? c.decodeIfPresent([Lossy<HRSample>].self, forKey: .samples))??.compactMap(\.value) ?? []
    }

    private static func wholeNumber(_ c: KeyedDecodingContainer<CodingKeys>, _ key: CodingKeys) -> Int? {
        if let i = try? c.decodeIfPresent(Int.self, forKey: key) { return i }
        if let d = try? c.decodeIfPresent(Double.self, forKey: key) { return Int(d.rounded()) }
        return nil
    }
}

struct HRSample: Codable {
    let timestamp: String
    let bpm: Int
}

struct GPSPoint: Codable {
    let lat: Double
    let lng: Double
    let altitude: Double?
    let timestamp: String
    let bpm: Int?
    let speed: Double?   // m/s
}

struct WorkoutDistance: Codable {
    let value: Double
    let unit: String
}

struct WorkoutElevation: Codable {
    let gain: Double?
    let loss: Double?
}

// MARK: - Daily Bio Log

struct DailyBioLog: Codable, Identifiable {
    var id: String { date }
    let date: String  // "YYYY-MM-DD"
    let restingHR: Double?
    let hrv: Double?
    let sleepDurationMin: Int?
    let deepSleepMin: Int?
    let remSleepMin: Int?
    let lightSleepMin: Int?
    let awakeMins: Int?
    let sleepStart: String?
    let sleepEnd: String?
    let spo2Avg: Double?
    let respiratoryRateAvg: Double?
    let notes: String?
    let source: String?

    enum CodingKeys: String, CodingKey {
        case date
        case restingHR = "resting_hr"
        case hrv
        case sleepDurationMin = "sleep_duration_min"
        case deepSleepMin = "deep_sleep_min"
        case remSleepMin = "rem_sleep_min"
        case lightSleepMin = "light_sleep_min"
        case awakeMins = "awake_mins"
        case sleepStart = "sleep_start"
        case sleepEnd = "sleep_end"
        case spo2Avg = "spo2_avg"
        case respiratoryRateAvg = "respiratory_rate_avg"
        case notes, source
    }
}

// MARK: - Readiness (API-computed)

struct ReadinessResult: Codable {
    let score: Int
    let status: String   // "green" | "yellow" | "red"
    let flags: [String]
    let components: ReadinessComponents
    /// Where resting HR, HRV and sleep came from; absent from servers older
    /// than the wellness merge (src/wellness.merge_for_scoring).
    var sources: ReadinessSources? = nil
    /// The watch's recovery readings the score used — Body Battery stands in
    /// for missing HRV, and recovery time left caps the score
    /// (api._score_watch_recovery). Absent without a reading from today or
    /// yesterday, and from older servers.
    var watch: ReadinessWatch? = nil
    /// The score's parts with their maxima, in the server's words — the
    /// readiness detail lays them out (§6.37). Absent from older servers.
    var parts: [ReadinessPart]? = nil
    /// Set when recovery time still left capped the score below its parts' sum.
    var cappedAt: Int? = nil
}

struct ReadinessPart: Codable, Equatable, Identifiable {
    let id: String
    let label: String
    let points: Int
    let max: Int
}

struct ReadinessWatch: Codable, Equatable {
    var bodyBattery: Int? = nil
    var recoveryLeftH: Double? = nil
}

/// `daily_bio` is the Apple Health relay and the check-ins; `garmin_ciq` the
/// Connect IQ watch's heart-rate low; `garmin_watch` (recovery only) the
/// watch's Body Battery and recovery time. Nil when nothing fed that component.
struct ReadinessSources: Codable, Equatable {
    let rhr: String?
    let hrv: String?
    let sleep: String?
    var recovery: String? = nil
}

/// One day's reading from the Connect IQ watch (GET /health/wellness/latest).
/// Snake case, as daily_wellness stores it. `restingHR` is the watch profile's
/// zone setting, not the day's value, so nothing shows it.
struct WellnessReading: Decodable, Equatable {
    let date: String
    var hrMin: Int? = nil
    var restingHR7dAvg: Int? = nil
    var bodyBatteryMax: Int? = nil
    var recoveryTimeH: Int? = nil
    var readAt: String? = nil
    var model: String? = nil

    enum CodingKeys: String, CodingKey {
        case date
        case hrMin = "hr_min"
        case restingHR7dAvg = "resting_hr_7d_avg"
        case bodyBatteryMax = "body_battery_max"
        case recoveryTimeH = "recovery_time_h"
        case readAt = "read_at"
        case model
    }
}

struct ReadinessComponents: Codable {
    let rhr: Int
    let hrv: Int
    let sleep: Int
    let fatigue: Int
}

// MARK: - Constraint Definitions

struct EquipmentProfileDef: Codable, Identifiable {
    let id: String
    let name: String
    let description: String?
    let available: [String]?
}

struct InjuryFlagDef: Codable, Identifiable {
    let id: String
    let name: String
    let description: String?
    let excludedMovementPatterns: [String]?

    enum CodingKeys: String, CodingKey {
        case id, name, description
        case excludedMovementPatterns = "excluded_movement_patterns"
    }
}

// MARK: - Program Generation

struct GenerateProgramRequest: Encodable {
    /// The methodology the program is generated from. Programs have been
    /// philosophy-driven since the goals layer was removed (2026-04-25); the
    /// builder picks this from `GET /api/philosophies`. A blend sends
    /// `philosophyIds` + `philosophyWeights` instead (the web's shape).
    let philosophyId: String?
    let philosophyIds: [String]?
    let philosophyWeights: [String: Double]?
    /// Two or more tracks composed into one program (ProgramComposition.swift);
    /// wins over the philosophy fields on the server.
    let lanes: [ProgramLane]?
    let constraints: GenerateConstraints
    let numWeeks: Int?
    /// `week_number` of the first generated week: a partial regenerate passes
    /// the kept head's length + 1 so the tail continues the numbering.
    let weekInProgram: Int?
    let startDate: String?
    let eventDate: String?
    /// Would tell the server this generate is a commit. The app no longer
    /// asks: every generate is a draft the preview shows and the
    /// revision-checked PUT saves (the builder used to send true and throw
    /// the answer away, so a refusal silently kept the old program).
    var persist: Bool = false

    init(philosophyId: String? = nil, philosophyIds: [String]? = nil, philosophyWeights: [String: Double]? = nil,
         lanes: [ProgramLane]? = nil,
         constraints: GenerateConstraints, numWeeks: Int?, weekInProgram: Int? = nil,
         startDate: String?, eventDate: String?, persist: Bool = false) {
        self.philosophyId = philosophyId
        self.philosophyIds = philosophyIds
        self.philosophyWeights = philosophyWeights
        self.lanes = lanes
        self.constraints = constraints
        self.numWeeks = numWeeks
        self.weekInProgram = weekInProgram
        self.startDate = startDate
        self.eventDate = eventDate
        self.persist = persist
    }

    enum CodingKeys: String, CodingKey {
        // The backend requires `philosophy_id` (or `philosophy_ids` with
        // weights) and answers 400 to anything else (see _generate_program_inner).
        case philosophyId = "philosophy_id"
        case philosophyIds = "philosophy_ids"
        case philosophyWeights = "philosophy_weights"
        case lanes
        case constraints
        case numWeeks = "num_weeks"
        case weekInProgram = "week_in_program"
        case startDate = "start_date"
        case eventDate = "event_date"
        case persist
    }
}

struct GenerateConstraints: Encodable {
    var trainingLevel: String = "intermediate"
    var daysPerWeek: Int = 4
    var sessionTimeMinutes: Int = 60
    var equipment: [String] = []
    var injuryFlags: [String] = []
    var masteredExercises: [String] = []
    var kettlebellCount: Int? = nil
    /// A training contract's lift → the weight last made on it (Starting Strength).
    var startingLoadsKg: [String: Double]? = nil
    var phase: String? = nil
    /// The legacy start: a phase kind, which the server maps to the first
    /// phase of that kind in the track. `startPhase` wins when both are set.
    var trainingPhase: String? = nil
    /// The track to run (a `PhilosophyTrack.id`); nil is the methodology's
    /// primary track.
    var trackId: String? = nil
    /// The track phase to start at (a `PhilosophyPhase.id`); nil is the
    /// track's first phase. The server no longer defaults to 'base'.
    var startPhase: String? = nil
    /// Week within the phase a partial regenerate continues from.
    var periodizationWeek: Int? = nil
    var preferredDays: [String]? = nil
    /// How many matching ones the athlete has of an implement a track needs
    /// more than one of, other than the kettlebell (`kettlebellCount`), by its
    /// constraint key: `dumbbell_count` (src/implements.py).
    var implementCounts: [String: Int] = [:]
    /// A track option's id → the athlete's choice (`TrackEntryRequirements.options`);
    /// an option left out takes its default.
    var contractOptions: [String: String] = [:]
    /// How a method written for more days than the athlete trains is run
    /// (the server's `src/schedule_fit.py`): nil is as written, "compress"
    /// the same weeks on fewer days. Sent as `schedule_fit: {mode}`.
    var scheduleFit: String? = nil
    /// `calendar` once the program exists: a stretched program's weeks are its
    /// own, and a rebuild of its rest counts them, not the method's
    /// (`schedule_fit.counted`). Nil on a first request.
    var scheduleFitCounted: String? = nil
    /// The days a week those weeks were counted on (`schedule_fit.days`): a
    /// rebuild on other days is re-counted from them by the server.
    var scheduleFitDays: Int? = nil

    /// How many of the implement `key` names the athlete has said they have.
    func count(for key: String) -> Int {
        key == CodingKeys.kettlebellCount.rawValue ? (kettlebellCount ?? 0) : (implementCounts[key] ?? 0)
    }

    mutating func setCount(_ n: Int, for key: String) {
        if key == CodingKeys.kettlebellCount.rawValue { kettlebellCount = n } else { implementCounts[key] = n }
    }

    enum CodingKeys: String, CodingKey {
        case trainingLevel = "training_level"
        case daysPerWeek = "days_per_week"
        case sessionTimeMinutes = "session_time_minutes"
        case equipment
        case injuryFlags = "injury_flags"
        case masteredExercises = "mastered_exercises"
        case kettlebellCount = "kettlebell_count"
        case startingLoadsKg = "starting_loads_kg"
        case phase
        case trainingPhase = "training_phase"
        case trackId = "track_id"
        case startPhase = "start_phase"
        case periodizationWeek = "periodization_week"
        case preferredDays = "preferred_days"
        case contractOptions = "contract_options"
        case scheduleFit = "schedule_fit"
    }

    private struct ImplementKey: CodingKey {
        var stringValue: String
        var intValue: Int? { nil }
        init(stringValue: String) { self.stringValue = stringValue }
        init?(intValue: Int) { nil }
    }

    /// The keys the synthesized encoder wrote (a nil optional left out), then
    /// each implement's count under its own key.
    func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(trainingLevel, forKey: .trainingLevel)
        try c.encode(daysPerWeek, forKey: .daysPerWeek)
        try c.encode(sessionTimeMinutes, forKey: .sessionTimeMinutes)
        try c.encode(equipment, forKey: .equipment)
        try c.encode(injuryFlags, forKey: .injuryFlags)
        try c.encode(masteredExercises, forKey: .masteredExercises)
        try c.encodeIfPresent(kettlebellCount, forKey: .kettlebellCount)
        try c.encodeIfPresent(startingLoadsKg, forKey: .startingLoadsKg)
        try c.encodeIfPresent(phase, forKey: .phase)
        try c.encodeIfPresent(trainingPhase, forKey: .trainingPhase)
        try c.encodeIfPresent(trackId, forKey: .trackId)
        try c.encodeIfPresent(startPhase, forKey: .startPhase)
        try c.encodeIfPresent(periodizationWeek, forKey: .periodizationWeek)
        try c.encodeIfPresent(preferredDays, forKey: .preferredDays)
        if !contractOptions.isEmpty { try c.encode(contractOptions, forKey: .contractOptions) }
        if let scheduleFit {
            var fit: [String: JSONValue] = ["mode": .string(scheduleFit)]
            if let scheduleFitCounted { fit["counted"] = .string(scheduleFitCounted) }
            if let scheduleFitDays, scheduleFitCounted != nil { fit["days"] = .int(scheduleFitDays) }
            try c.encode(fit, forKey: .scheduleFit)
        }
        var extra = encoder.container(keyedBy: ImplementKey.self)
        for (key, n) in implementCounts where CodingKeys(rawValue: key) == nil {
            try extra.encode(n, forKey: ImplementKey(stringValue: key))
        }
    }
}

// MARK: - Equipment item list (used in profile + builder)

struct EquipmentItem: Identifiable {
    let id: String
    let label: String
    let group: String
}

extension EquipmentItem {
    /// Every item, filed under its Profile section: the one list
    /// (data/commons/constraints/equipment.yaml, through ClientVocab.swift — the
    /// web's sections are the same data). It used to be a copy here, and offered
    /// `dip_bar`, `assault_bike` and `foam_roller`, which no archetype names.
    static let all: [EquipmentItem] = ClientVocab.equipmentSections.flatMap { section in
        section.items.compactMap { id in
            ClientVocab.equipment.first { $0.id == id }.map {
                EquipmentItem(id: $0.id, label: $0.label, group: section.name)
            }
        }
    }
}


// MARK: - Array safe subscript

extension Array {
    subscript(safe index: Int) -> Element? {
        indices.contains(index) ? self[index] : nil
    }
}


// MARK: - Progression Review

struct ProgressionReview: Codable {
    let periodKey: String
    let periodType: String
    let generatedAt: String?
    let overallScore: Int?
    let readinessTrend: String
    let avgReadiness: Int?
    let compliancePct: Int
    let exerciseFindings: [ExerciseFinding]
    let flags: [String]
    let recommendations: [String]
    let adjustments: [ProgressionAdjustment]
    // What the server says about its own number (`src/analytics/review.py`);
    // absent from a server that predates it.
    let scoreBreakdown: ScoreBreakdown?
    let scoreStatus: ScoreStatus?
    /// What the compliance covers: "2 of 2 sessions so far · week 1".
    let scopeLabel: String?
    /// Measures of the methodology with no data yet, and how to start them.
    let pendingMeasures: [PendingMeasure]?
    /// The section's job in one line.
    let purpose: String?

    enum CodingKeys: String, CodingKey {
        case scoreBreakdown  = "score_breakdown"
        case scoreStatus     = "score_status"
        case scopeLabel      = "scope_label"
        case pendingMeasures = "pending_measures"
        case purpose
        case periodKey       = "period_key"
        case periodType      = "period_type"
        case generatedAt     = "generated_at"
        case overallScore    = "overall_score"
        case readinessTrend  = "readiness_trend"
        case avgReadiness    = "avg_readiness"
        case compliancePct   = "compliance_pct"
        case exerciseFindings = "exercise_findings"
        case flags, recommendations, adjustments
    }
}

struct ExerciseFinding: Codable, Identifiable {
    let exerciseId: String
    let name: String
    let metricType: String
    let expectedValue: Double?
    let actualValue: Double?
    let unit: String
    let status: String   // "ahead" | "on_track" | "behind" | "stalled" | "insufficient_data"
    let trend: String    // "improving" | "stable" | "declining"
    let changeSummary: String
    /// What the measure counts, in the analytics vocabulary's words.
    let description: String?
    /// How far a measure without a trend is from one: "1 of 2 sessions logged…".
    let waitingFor: String?

    var id: String { exerciseId }

    enum CodingKeys: String, CodingKey {
        case exerciseId    = "exercise_id"
        case name
        case metricType    = "metric_type"
        case expectedValue = "expected_value"
        case actualValue   = "actual_value"
        case unit, status, trend
        case changeSummary = "change_summary"
        case description
        case waitingFor    = "waiting_for"
    }
}

/// How the review's score was made: sessions done, plus lift and skill
/// trends once any measure has one.
struct ScoreBreakdown: Codable, Equatable {
    /// "trends" (the score is the measures' trends) | "collecting" (none has a
    /// trend yet: no score) | "not_started"; older servers sent
    /// "compliance_only" | "compliance_and_trends"
    let basis: String
    let summary: String
    let parts: [ScorePart]
    let completed: Int
    let scheduled: Int
    let measured: Int
    let waiting: Int
    /// Each measure behind the trends part: its points when counted, else how
    /// far it is from a trend. Nil from an older server.
    let measures: [ScoreMeasure]?
}

struct ScoreMeasure: Codable, Equatable, Identifiable {
    let id: String
    let name: String
    let status: String?
    let points: Int?
    let detail: String?
}

struct ScorePart: Codable, Equatable, Identifiable {
    let id: String
    let label: String
    let value: Int
    let weight: Double
    let points: Int
}

/// The band the score falls in, why, and every band — the server's, so both
/// clients use one set of labels.
struct ScoreStatus: Codable, Equatable {
    let id: String        // "on_track" | "mixed" | "off_track"
    let label: String
    let reason: String
    let bands: [ScoreBand]
    /// The measures per status, worst first — the Score card's symbols and
    /// numbers; `reason` says the same in words. Nil from an older server.
    let counts: [ScoreCount]?
}

struct ScoreCount: Codable, Equatable, Identifiable {
    let status: String    // "stalled" | "behind" | "on_track" | "ahead"
    let count: Int
    let label: String     // "stalled", "on track"
    var id: String { status }
}

struct ScoreBand: Codable, Equatable, Identifiable {
    let id: String
    let label: String
    let min: Int
}

struct PendingMeasure: Codable, Equatable, Identifiable {
    let id: String
    let label: String
    let description: String?
    let reason: String
    let needs: [MeasureNeed]
}

struct MeasureNeed: Codable, Equatable {
    let label: String
    let `where`: String
}

struct ProgressionAdjustment: Codable, Identifiable {
    let type: String
    let target: String
    let direction: String
    let reason: String
    let magnitude: String?

    var id: String { "\(type)-\(target)" }
}

extension WorkoutDistance {
    /// Distance worth showing.
    ///
    /// A strength or mobility session recorded on a watch still carries a
    /// distance field, and it is noise: "0.0 km" under a flexibility workout
    /// tells the athlete nothing and crowds out the numbers that do. The
    /// threshold is in kilometres, so a mile-unit record is converted first.
    var isMeaningful: Bool {
        let km = unit.lowercased().hasPrefix("mi") ? value * 1.609344 : value
        return km > 0.1
    }
}


// MARK: - Program history (GET /api/programs/history)

/// One activation of one program: what was in force, and when.
///
/// The server used to keep a single program row per athlete and overwrite it, so
/// a replaced plan left nothing behind and a workout dated inside one could
/// never be matched to what had actually been planned for that day.
struct ProgramHistoryEntry: Codable, Identifiable {
    let activationId: Int
    let versionId: String
    let lineageId: String
    let label: String
    let goalName: String?
    let sourceGoalIds: [String]
    let effectiveFrom: String
    let effectiveTo: String?
    let isActive: Bool
    let startDate: String?
    let weekCount: Int
    let sessionCount: Int
    let matchedCount: Int
    let loggedCount: Int

    var id: Int { activationId }

    /// What to call this block on screen.
    var displayName: String {
        if let goalName, !goalName.isEmpty { return goalName }
        let ids = sourceGoalIds.map { $0.replacingOccurrences(of: "_", with: " ").capitalized }
        return ids.isEmpty ? "Program" : ids.joined(separator: " + ")
    }
}

/// A session as it was planned, flattened onto the calendar day it fell on.
struct PlannedSessionRecord: Codable, Identifiable {
    let sessionUid: String
    let date: String
    let weekIndex: Int
    let weekNumber: Int?
    let dayName: String
    let sessionIndex: Int
    let sessionKey: String
    let modality: String
    let archetypeId: String?
    let archetypeName: String?
    let durationMinutes: Int
    let phase: String?
    let isDeload: Bool
    /// False for weeks a plan never reached, because it was replaced first.
    let wasEffective: Bool?
    let matchedWorkoutId: String?
    let completedAt: String?

    var id: String { sessionUid }
}

struct ProgramHistoryDetail: Codable {
    let versionId: String
    let startDate: String
    let weekCount: Int
    let activations: [ProgramHistoryEntry]
    let sessions: [PlannedSessionRecord]
}

extension ImportedWorkout {
    /// Where a record came from, in the athlete's language rather than the
    /// database's.
    static func sourceLabel(_ source: String) -> String {
        switch source {
        case "garmin":           return "Garmin"
        case "fit_file":         return "FIT file"
        case "apple_watch_live": return "Apple Watch"
        case "apple_health":     return "Apple Health"
        case "strava":           return "Strava"
        case "manual":           return "Manual"
        default:                 return source.replacingOccurrences(of: "_", with: " ").capitalized
        }
    }

    /// What the device recorded — never the name of the session it was matched
    /// to. The watch pipeline's placeholder activity types fall back to the
    /// inferred modality. Shared by the workouts list and the Today card.
    var recordedTitle: String {
        let raw = activityType
        let placeholders = ["apple_watch_live", "watch", "workout"]
        if !placeholders.contains(raw.lowercased()) && !raw.hasPrefix("watch_") {
            return Self.activityLabel(raw)
        }
        if let modality = inferredModalityId {
            return ModalityStyle.label(for: modality)
        }
        return "Workout"
    }

    /// An activity type as a person reads it. Device identifiers
    /// ("cross_country_skiing", "TRAIL_RUNNING") are title-cased; a name
    /// already written by a person — the watch records the archetype's,
    /// "KB Movement Skill Session (Wildman)" — is kept as written, because
    /// `capitalized` turned KB into "Kb" and ME into "Me".
    nonisolated static func activityLabel(_ raw: String) -> String {
        let spaced = raw.replacingOccurrences(of: "_", with: " ")
        let isIdentifier = raw == raw.lowercased() || raw == raw.uppercased()
        return isIdentifier ? spaced.capitalized : spaced
    }
}

// MARK: - Match suggestions

/// A weak server-side match waiting for the athlete's decision. Keys are
/// camelCase on the wire (`GET /api/health/matches/suggestions`).
struct MatchSuggestion: Codable, Identifiable {
    let importedWorkoutId: String
    let sessionKey: String
    let sessionUid: String?
    let score: Double
    let createdAt: String
    var id: String { importedWorkoutId }
}

// MARK: - Sheet items

/// A session plus the program-relative key and index a sheet needs to log
/// against it. Identity is the key, so re-rendering does not re-present.
struct SessionWithKey: Identifiable {
    var id: String { key }
    let session: ProgramSession
    let key: String
    var dateLabel: String = ""
    var sessionIndex: Int = 0
}

extension WorkoutAnalysis.Planned: Codable {
    private enum CodingKeys: String, CodingKey {
        case track, mode, source, timing, plannedMinutes, zoneMinutes, countedMinutes,
             notZoned, slots, sessionName, modality
    }

    /// Each key on its own, so one the server adds or changes never loses
    /// the workout's whole analysis.
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        track = (try? c.decodeIfPresent(Bool.self, forKey: .track)) ?? false
        mode = (try? c.decodeIfPresent(String.self, forKey: .mode)) ?? (track ? "whole" : "none")
        source = try? c.decodeIfPresent(String.self, forKey: .source)
        timing = (try? c.decodeIfPresent(String.self, forKey: .timing)) ?? (track ? "whole" : "none")
        plannedMinutes = (try? c.decodeIfPresent([Double].self, forKey: .plannedMinutes)) ?? []
        zoneMinutes = (try? c.decodeIfPresent([Double].self, forKey: .zoneMinutes)) ?? []
        countedMinutes = (try? c.decodeIfPresent(Double.self, forKey: .countedMinutes)) ?? 0
        notZoned = (try? c.decodeIfPresent([String].self, forKey: .notZoned)) ?? []
        slots = (try? c.decodeIfPresent([Slot].self, forKey: .slots)) ?? []
        sessionName = try? c.decodeIfPresent(String.self, forKey: .sessionName)
        modality = try? c.decodeIfPresent(String.self, forKey: .modality)
    }
}
