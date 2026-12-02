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

    enum CodingKeys: String, CodingKey {
        case philosophyId = "philosophy_id", trackId = "track_id", trackName = "track_name"
        case level, equipment, injuries, levels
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
