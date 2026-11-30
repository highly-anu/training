import { WORKOUT_ICONS, type WorkoutIconPath } from './workoutIcons.generated'

/** What `GET /api/icons` answers (src/session_icon.served). */
export interface ServedWorkoutIcons {
  version?: number
  box?: number
  icons?: { id: string; label?: string | null; d: string; fallback?: string | null }[]
}

// Icons the server knows and this build was made without: a session's icon
// is chosen on the server, so an icon added there after this build would
// otherwise draw nothing until the next one.
const served: Record<string, WorkoutIconPath> = {}
let version = 0

/** Keep every served icon this build does not carry. Returns whether one was new. */
export function registerWorkoutIcons(doc: ServedWorkoutIcons | undefined): boolean {
  let learned = false
  // The paths are drawn on a 0 0 100 100 box; another box is another client's.
  if (doc?.box !== undefined && doc.box !== 100) return false
  for (const icon of doc?.icons ?? []) {
    if (!icon?.id || !icon.d || icon.id in WORKOUT_ICONS || served[icon.id]?.d === icon.d) continue
    served[icon.id] = { label: icon.label ?? icon.id, d: icon.d }
    learned = true
  }
  if (learned) version += 1
  return learned
}

/** The glyph of a session's `icon`: the build's own, else the served one. */
export function workoutIconPath(icon: string | null | undefined): WorkoutIconPath | undefined {
  return icon ? WORKOUT_ICONS[icon] ?? served[icon] : undefined
}

/** Changes when a served icon is learned, for a memo's dependencies. */
export function workoutIconVersion(): number {
  return version
}
