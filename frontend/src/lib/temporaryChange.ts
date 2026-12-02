/**
 * Temporary changes on the web (docs/logic/temporary_changes.md): what the
 * sheet sends and how it words its own controls. Every sentence about a
 * period — what it is, why a session cannot run — is the server's; iOS
 * `TemporaryChange.swift` is the same request and the same rules.
 */
import type { AthleteConstraints, EquipmentId, InjuryFlagId } from '@/api/types'

export type PeriodLength = '1w' | '2w' | '4w' | 'date' | 'open'

export const PERIOD_LENGTHS: readonly { id: PeriodLength; label: string }[] = [
  { id: '1w', label: '1 week' },
  { id: '2w', label: '2 weeks' },
  { id: '4w', label: '4 weeks' },
  { id: 'date', label: 'Until a date' },
  { id: 'open', label: 'Until I end it' },
]

export interface TemporaryDraft {
  length: PeriodLength
  until: string
  equipment: EquipmentId[]
  injuries: InjuryFlagId[]
  days: number
  minutes: number
}

export const REST = 'rest'
export const KEEP = 'keep'

export interface TemporaryChangeBody {
  weeks?: number
  until?: string
  changes: Partial<Pick<AthleteConstraints, 'equipment' | 'injury_flags' | 'days_per_week' | 'session_time_minutes'>>
  stand_ins?: Record<string, string>
  baseRevision?: string | null
}

const sameSet = (a: readonly string[], b: readonly string[]) =>
  a.length === b.length && [...a].sort().join('|') === [...b].sort().join('|')

/** The draft as the form opens: the program's own settings, two weeks. */
export function draftFrom(base: Partial<AthleteConstraints> | undefined, today: Date): TemporaryDraft {
  const until = new Date(today)
  until.setDate(until.getDate() + 13)
  return {
    length: '2w',
    until: isoDay(until),
    equipment: [...(base?.equipment ?? [])] as EquipmentId[],
    injuries: [...(base?.injury_flags ?? [])] as InjuryFlagId[],
    days: base?.days_per_week ?? 4,
    minutes: base?.session_time_minutes ?? 60,
  }
}

/** What differs from the program's own constraints, and nothing else: a
 *  toggle put back is no change; a set in another order is the same set. */
export function changesOf(draft: TemporaryDraft, base: Partial<AthleteConstraints> | undefined): TemporaryChangeBody['changes'] {
  const out: TemporaryChangeBody['changes'] = {}
  if (!sameSet(draft.equipment, base?.equipment ?? [])) out.equipment = draft.equipment
  if (!sameSet(draft.injuries, base?.injury_flags ?? [])) out.injury_flags = draft.injuries
  if (base?.days_per_week !== undefined && base.days_per_week !== draft.days) out.days_per_week = draft.days
  if (base?.session_time_minutes !== undefined && base.session_time_minutes !== draft.minutes) {
    out.session_time_minutes = draft.minutes
  }
  return out
}

export function bodyOf(
  draft: TemporaryDraft,
  base: Partial<AthleteConstraints> | undefined,
  standIns: Record<string, string> = {},
): TemporaryChangeBody {
  const period = draft.length === '1w' ? { weeks: 1 } : draft.length === '2w' ? { weeks: 2 }
    : draft.length === '4w' ? { weeks: 4 } : draft.length === 'date' ? { until: draft.until } : {}
  const answered = Object.fromEntries(Object.entries(standIns).filter(([, v]) => v))
  return { ...period, changes: changesOf(draft, base), ...(Object.keys(answered).length ? { stand_ins: answered } : {}) }
}

export function isoDay(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

/** A day of the period as its rows show it: "Wed 2 Dec". */
export function dayWords(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number)
  if (!y || !m || !d) return iso
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { weekday: 'short', day: 'numeric', month: 'short' })
}

/** One line for what the period does to its sessions. */
export function summaryOf(sessions: { total: number; changed: number; unfit: number }): string {
  const parts: string[] = []
  if (sessions.changed > 0) parts.push(`${sessions.changed} of ${sessions.total} session${sessions.total === 1 ? '' : 's'} change`)
  if (sessions.unfit > 0) parts.push(`${sessions.unfit} cannot run as written`)
  return parts.length ? parts.join(' · ') : 'Nothing in this period changes.'
}

/** What a changed session's row says it becomes. */
export function changeWords(row: { change: string; after: string | null }): string {
  if (row.change === 'removed') return 'Rest day'
  if (row.change === 'exercises') return 'Other movements'
  return row.after ?? 'Changed'
}

/** A refused request in words: the server's sentence, else what the code means. */
export function refusalWords(err: unknown, fallback: string): string {
  const e = err as { status?: number; message?: string }
  if (e?.status === 429) return 'The server is still working on an earlier request. Try again in a moment.'
  if (e?.message === 'choices_needed') return 'Pick a stand-in or a rest day for each session that cannot run.'
  if (e?.message === 'stale_revision') return 'Your program changed elsewhere. Reload and try again.'
  return e?.message && !/^Request failed|^Network Error/.test(e.message) ? e.message : fallback
}
