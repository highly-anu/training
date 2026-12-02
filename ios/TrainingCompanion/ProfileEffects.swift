import Foundation

/// How each profile choice bears on one track, before anything is generated
/// (`GET /philosophies/<id>/profile-effects`, the server's
/// `src/profile_effects.py`): every implement, every injury flag and every
/// level with the server's sentence. The phone shows the sentence beside the
/// choice and words nothing.
struct ProfileEffects: Decodable, Equatable {
    struct Choice: Decodable, Equatable, Identifiable {
        let id: String
        /// equipment: essential · used · unused — injuries: blocks · changes ·
        /// none — levels: written · other_track · not_written
        let status: String
        let text: String
    }

    let philosophyId: String
    let trackId: String
    let trackName: String
    let level: String?
    let equipment: [Choice]
    let injuries: [Choice]
    let levels: [Choice]
    /// How the track can be fitted to each number of days a week.
    let fit: Fit?

    /// One way a track runs on a number of days (`as_written`, `compress`,
    /// `stretch`), in the server's words.
    struct FitOption: Decodable, Equatable, Identifiable {
        let mode: String
        let text: String
        let note: String?
        /// As written it would be refused on these days.
        let refused: Bool?
        var id: String { mode }
    }

    struct Fit: Decodable, Equatable {
        let leastDays: Int?
        let writtenDays: Int?
        let byDays: [String: [FitOption]]
        enum CodingKeys: String, CodingKey {
            case leastDays = "least_days", writtenDays = "written_days", byDays = "by_days"
        }

        /// The ways it runs on `days` a week; stretch and condense are left
        /// out with an event date (the program would end after it, or before).
        func options(days: Int, hasEventDate: Bool) -> [FitOption] {
            (byDays[String(days)] ?? []).filter { !(hasEventDate && ["stretch", "condense"].contains($0.mode)) }
        }

        /// As written is refused on these days and another way is offered, so
        /// one has to be picked before the program can be built.
        func needsChoice(_ chosen: String?, days: Int, hasEventDate: Bool) -> Bool {
            let ways = options(days: days, hasEventDate: hasEventDate)
            guard ways.contains(where: { $0.mode == "as_written" && $0.refused == true }),
                  ways.contains(where: { $0.refused != true }) else { return false }
            return resolved(chosen, days: days, hasEventDate: hasEventDate) == nil
        }

        /// The fit a request should carry for a choice: nil for as written,
        /// and for a choice these days no longer offer.
        func resolved(_ chosen: String?, days: Int, hasEventDate: Bool) -> String? {
            guard let chosen, chosen != "as_written" else { return nil }
            return options(days: days, hasEventDate: hasEventDate).contains { $0.mode == chosen } ? chosen : nil
        }
    }

    enum CodingKeys: String, CodingKey {
        case philosophyId = "philosophy_id", trackId = "track_id", trackName = "track_name"
        case level, equipment, injuries, levels, fit
    }

    func equipment(_ id: String) -> Choice? { equipment.first { $0.id == id } }
    func injury(_ id: String) -> Choice? { injuries.first { $0.id == id } }
    func level(_ id: String) -> Choice? { levels.first { $0.id == id } }

    /// Whether the athlete's choice is in the track's way as it stands: an
    /// implement it cannot run without that is off, a flag that blocks it
    /// that is on. What the tile marks.
    func stops(equipment id: String, selected: Bool) -> Bool {
        !selected && equipment(id)?.status == "essential"
    }

    func stops(injury id: String, selected: Bool) -> Bool {
        selected && injury(id)?.status == "blocks"
    }

    /// The implements the track cannot run without that `selection` lacks.
    func missingEssentials(in selection: [String]) -> [Choice] {
        equipment.filter { $0.status == "essential" && !selection.contains($0.id) }
    }
}

extension AppState {
    /// One track's profile effects, kept for the session (static on the
    /// server; an athlete's own method is answered in their view). Nil when
    /// it could not be read: the toggles then show no second line.
    func profileEffects(philosophyId: String?, trackId: String?, level: String?) async -> ProfileEffects? {
        guard let philosophyId, let api else { return nil }
        let key = "\(philosophyId)|\(trackId ?? "")|\(level ?? "")"
        if let kept = ProfileEffectsCache.shared.kept[key] { return kept }
        guard let found = try? await api.fetchProfileEffects(philosophyId: philosophyId, trackId: trackId, level: level)
        else { return nil }
        ProfileEffectsCache.shared.kept[key] = found
        return found
    }
}

@MainActor
final class ProfileEffectsCache {
    static let shared = ProfileEffectsCache()
    var kept: [String: ProfileEffects] = [:]
}
