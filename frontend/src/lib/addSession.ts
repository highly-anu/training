/**
 * Adding a session: the sheet's pure half. The server says what fits and why
 * not (src/session_add.py); here are the filters over its answer, a fix
 * applied to this session's settings, and the words for what went wrong.
 * iOS twin: `AddSessionModels.swift` (`AddSessionWords`) — change both.
 */
import { TRAINING_LEVEL_LABELS } from '@/lib/gen/clientVocab'
import type { AddCandidate, AddConstraints, AddOverrides, AddPatch, ComposeState } from '@/api/sessions'

export const INTENSITIES = ['easy', 'moderate', 'hard'] as const
export type Intensity = (typeof INTENSITIES)[number]
export const INTENSITY_LABELS: Record<Intensity, string> = { easy: 'Easy', moderate: 'Moderate', hard: 'Hard' }

export const DESCRIPTION_MIN = 8
export const DESCRIPTION_MAX = 600
export const MINUTE_CHOICES = [15, 20, 30, 45, 60, 75, 90]

/** Which package's sessions the library shows. */
export type PackageFilter = 'all' | 'program' | 'yours' | string

export interface LibraryFilter {
  query: string
  kind: string | null
  pkg: PackageFilter
  onlyFits: boolean
}

export const NO_FILTER: LibraryFilter = { query: '', kind: null, pkg: 'all', onlyFits: true }

/** The library as filtered, in the server's order (what fits first, the
 *  sessions that load what the days around the day load after the others). */
export function filterLibrary(sessions: AddCandidate[], f: LibraryFilter): AddCandidate[] {
  const words = f.query.toLowerCase().split(/\s+/).filter(Boolean)
  return sessions.filter((s) => {
    if (f.onlyFits && !s.fits) return false
    if (f.kind && s.modality !== f.kind) return false
    if (f.pkg === 'program' && !s.inProgram) return false
    if (f.pkg === 'yours' && !s.yours) return false
    if (!['all', 'program', 'yours'].includes(f.pkg) && s.package !== f.pkg) return false
    const hay = `${s.name} ${s.packageName ?? ''} ${(s.category ?? '').replace(/_/g, ' ')} ${s.modality.replace(/_/g, ' ')}`.toLowerCase()
    return words.every((w) => hay.includes(w))
  })
}

/** The settings with a fix applied (the server's patch, as `refusals.apply_patch` reads it). */
export function applyFix(constraints: AddConstraints, overrides: AddOverrides, patch: AddPatch): AddOverrides {
  const out = { ...overrides }
  if (patch.equipment_add?.length) {
    const have = overrides.equipment ?? constraints.equipment
    out.equipment = [...have, ...patch.equipment_add.filter((e) => !have.includes(e))]
  }
  return out
}

/** "45 min · Intermediate · Kettlebell, rings · Knee": the settings in a line. */
export function settingsSummary(c: AddConstraints, equipmentLabel: (id: string) => string,
                                injuryLabel: (id: string) => string): string {
  const gear = c.equipment.filter((e) => e !== 'open_space').map(equipmentLabel)
  const shown = gear.slice(0, 3).join(', ') + (gear.length > 3 ? ` +${gear.length - 3}` : '')
  const injuries = c.injury_flags.map(injuryLabel)
  return [
    `${c.session_time_minutes} min`,
    TRAINING_LEVEL_LABELS[c.training_level] ?? c.training_level,
    gear.length ? shown : 'No equipment',
    injuries.length ? (injuries.length > 2 ? `${injuries.length} injuries` : injuries.join(', ')) : null,
  ].filter(Boolean).join(' · ')
}

/** Why a session cannot be described now; null when it can. */
export function composeUnavailable(c: ComposeState | undefined): string | null {
  if (!c || c.available) return null
  if (c.reason === 'daily_limit') return "You have used today's described sessions. Pick one from the library, or come back tomorrow."
  if (c.reason === 'no_model_key') return 'Sessions cannot be written from a description right now. Pick one from the library.'
  return null   // not_enabled: the tab is not offered at all
}

/** What is wrong with the words, said only after the first try. */
export function descriptionProblem(text: string): string | null {
  const n = text.trim().length
  if (n < DESCRIPTION_MIN) return 'Say a little more: what to work on, for how long, how hard.'
  if (n > DESCRIPTION_MAX) return `Keep it under ${DESCRIPTION_MAX} characters.`
  return null
}

/** A refused or failed request, in the server's sentence when it has one. */
export function addRefusal(error: unknown, fallback = 'That did not work. Try again.'): string {
  const e = (error ?? {}) as { status?: number; body?: { detail?: string; error?: string; busy?: boolean }; message?: string }
  if (e.body?.busy) return 'A session is still being written. Give it a moment.'
  if (e.body?.detail) return e.body.detail
  if (e.status === 429) return 'The server is busy. Try again in a moment.'
  if (!e.status) return 'The server could not be reached. Check your connection and try again.'
  return fallback
}

/** Starting points under the field, written from the day. */
export function exampleDescriptions(loaded: string[], minutes: number): string[] {
  const m = Math.min(minutes, 30)
  const out = [`${m} minutes of easy mobility for hips and shoulders`]
  if (loaded.includes('lower')) out.push('Upper body and trunk, moderate, nothing heavy for the legs')
  else if (loaded.includes('upper_push') || loaded.includes('upper_pull')) out.push('Legs and trunk, moderate, shoulders left alone')
  else out.push(`A ${minutes}-minute full-body strength session`)
  out.push('Short and hard conditioning, no running')
  return out
}
