import SwiftUI
import Combine

// MARK: - Builder State

@MainActor
final class BuilderState: ObservableObject {
    // Step 1
    @Published var selectedPhilosophyId: String? = nil {
        didSet {
            guard oldValue != selectedPhilosophyId else { return }
            selectedTrackId = nil
            startPhaseId = nil
            lengthSetFor = nil
        }
    }

    // Step 2
    /// The track to run; nil is the methodology's primary track.
    @Published var selectedTrackId: String? = nil
    /// The phase to start at; nil is the track's first.
    @Published var startPhaseId: String? = nil
    @Published var numWeeks: Int = 12
    /// The track whose length `numWeeks` was last set from, so the default
    /// is applied once per track and never over the athlete's own choice.
    var lengthSetFor: String? = nil
    @Published var eventDate: Date? = nil
    /// The track cannot be built as written on the days picked and no other
    /// way is chosen yet (§6.66): the Schedule step holds Next until one is.
    @Published var needsFitChoice = false
    /// Raised when Next is pressed with no way chosen; the step scrolls to the choice.
    @Published var fitChoiceNudge = 0
    @Published var startDate: Date = Date()

    // Step 3
    @Published var constraints = GenerateConstraints()

    /// The describe form's words for a method of the athlete's own, kept
    /// while the builder is open so a failed build is not typed again.
    struct MethodDraft {
        var description = ""
        var pastedText = ""
        var webSearch = false
    }
    @Published var methodDraft = MethodDraft()

    // Generation
    @Published var isGenerating = false
    @Published var generationError: String? = nil
    @Published var didSucceed = false
    /// The generated draft, pushed as Program ▸ Preview; started from there.
    @Published var preview: PreviewDraft? = nil

    /// A blend: two or more tracks composed into one program
    /// (ProgramComposition.swift). One lane is the single-methodology path
    /// above, kept in `selectedPhilosophyId`.
    @Published var lanes: [BuilderLane] = [] {
        didSet {
            let single = lanes.count == 1 ? lanes[0].philosophyId : nil
            if selectedPhilosophyId != single { selectedPhilosophyId = single }
        }
    }
    var isComposed: Bool { lanes.count > 1 }

    var isStep1Valid: Bool { !lanes.isEmpty }

    /// What the chosen track asks before it runs — any of them, in a blend.
    func requirements(in philosophies: [PhilosophyCard]) -> TrackEntryRequirements? {
        if isComposed {
            return .merged(lanes.compactMap { track(of: $0, in: philosophies)?.entryRequirements },
                           level: constraints.trainingLevel)
        }
        return track(in: philosophies.first { $0.id == selectedPhilosophyId })?.entryRequirements
    }

    func requiredSkills(in philosophies: [PhilosophyCard]) -> [String] {
        let r = requirements(in: philosophies)
        return r?.masteredExercisesByLevel?[constraints.trainingLevel] ?? r?.masteredExercises ?? []
    }

    /// Whether the athlete meets them: the review step says what is missing,
    /// and the builder's bar offers no preview until nothing is.
    func entryReady(in philosophies: [PhilosophyCard]) -> Bool {
        guard let r = requirements(in: philosophies) else { return true }
        return r.trainingLevels.contains(constraints.trainingLevel)
            && Set(requiredSkills(in: philosophies)).isSubset(of: Set(constraints.masteredExercises))
            && r.neededImplements.allSatisfy { constraints.count(for: $0.countKey) >= $0.count }
    }
    var isStep3Valid: Bool { !constraints.equipment.isEmpty }

    /// Up to four methodologies; picking one again removes it (and any
    /// further track of it).
    func toggle(_ philosophy: PhilosophyCard) {
        if lanes.contains(where: { $0.philosophyId == philosophy.id }) {
            lanes.removeAll { $0.philosophyId == philosophy.id }
        } else if Set(lanes.map(\.philosophyId)).count < 4 {
            lanes.append(BuilderLane(philosophyId: philosophy.id))
        }
    }

    /// Start from a shared program's recipe: its tracks, where each starts,
    /// its length and a contract's options. A method the athlete does not have
    /// is left out (the link's sheet offers the build only once none is missing).
    func apply(_ start: BuilderStart, philosophies: [PhilosophyCard]) {
        let known = start.lanes.filter { lane in philosophies.contains { $0.id == lane.philosophyId } }
        guard !known.isEmpty else { return }
        lanes = known
        if known.count == 1 {
            // After `lanes`: picking the philosophy clears the track and phase.
            selectedTrackId = known[0].trackId
            startPhaseId = known[0].startPhaseId
            lengthSetFor = track(in: philosophies.first { $0.id == known[0].philosophyId })?.id
        } else {
            lengthSetFor = "lanes:" + known.map { "\($0.philosophyId)/\(track(of: $0, in: philosophies)?.id ?? "")" }.joined(separator: ",")
        }
        if let weeks = start.numWeeks, weeks > 0 { numWeeks = weeks }
        for (option, choice) in start.contractOptions { constraints.contractOptions[option] = choice }
    }

    /// The track a lane runs: its pick, else the one for the athlete's level.
    func track(of lane: BuilderLane, in philosophies: [PhilosophyCard]) -> PhilosophyTrack? {
        philosophies.first { $0.id == lane.philosophyId }?.track(lane.trackId, level: constraints.trainingLevel)
    }

    /// A composition runs as long as its longest track.
    func applyLength(ofLanes philosophies: [PhilosophyCard]) {
        let key = "lanes:" + lanes.map { "\($0.philosophyId)/\(track(of: $0, in: philosophies)?.id ?? "")" }.joined(separator: ",")
        guard lengthSetFor != key else { return }
        lengthSetFor = key
        let longest = lanes.compactMap { track(of: $0, in: philosophies)?.totalWeeks }.max()
        if let longest, longest > 0 { numWeeks = longest }
    }

    /// The track the program will run: the picked one, else the one written
    /// for the athlete's level, else the primary — as the server picks it.
    func track(in philosophy: PhilosophyCard?) -> PhilosophyTrack? {
        philosophy?.track(selectedTrackId, level: constraints.trainingLevel)
    }

    /// A multi-phase track runs all its phases, so its length becomes the
    /// default duration — once per track. A single repeatable block keeps the
    /// athlete's choice.
    func applyLength(of track: PhilosophyTrack?) {
        guard let track, lengthSetFor != track.id else { return }
        lengthSetFor = track.id
        if track.phases.count > 1 { numWeeks = track.totalWeeks }
    }
}

/// One track of a blend in the builder: a methodology's track, its weight
/// (5–95, normalised when sent) and where it starts.
struct BuilderLane: Identifiable, Hashable {
    let id = UUID()
    let philosophyId: String
    var trackId: String? = nil
    var weight: Double = 50
    var startPhaseId: String? = nil
}

/// A generated program not yet started, and the request that made it —
/// what the builder and the settings sheet push as the preview.
struct PreviewDraft: Identifiable, Hashable {
    let id = UUID()
    let request: GenerateProgramRequest
    let draft: GeneratedProgram
    static func == (a: PreviewDraft, b: PreviewDraft) -> Bool { a.id == b.id }
    func hash(into h: inout Hasher) { h.combine(id) }
}
