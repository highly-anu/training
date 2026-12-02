/**
 * API helpers for user-scoped profile and program data.
 * These endpoints are protected by JWT auth on the Flask backend.
 */
import { apiClient } from './client'
import type { CustomInjuryFlag, Day, DaySchedule, EquipmentId, HRConfig, InjuryFlagId, IntegrationSettings, Sex, TrainingLevel, GeneratedProgram, WeeklyLoad, PMCEntry } from './types'

export interface ServerProfile {
  trainingLevel: TrainingLevel
  equipment: EquipmentId[]
  injuryFlags: InjuryFlagId[]
  customInjuryFlags: CustomInjuryFlag[]
  activeGoalId: string | null
  dateOfBirth: string | null
  sex?: Sex | null
  /** IANA zone; dates FIT files that carry no local timestamp. */
  timezone?: string | null
  weeklySchedule?: Record<Day, DaySchedule> | null
  hrConfig?: HRConfig | null
  integrations?: IntegrationSettings | null
}

export interface ServerProgram {
  /** Opaque revision of the copy this was read from, echoed back on save so the
   *  server can reject a write based on a stale read (409) rather than letting
   *  it overwrite a program generated elsewhere since. */
  revision?: string | null
  /** Revision this edit was based on (sent, not stored). */
  baseRevision?: string | null
  /** Which archived program version the stored program currently is.
   *  Response-only: the server injects it on read (like `revision`) and it is
   *  never sent back, because iOS's Codable would strip it and the archive's
   *  skeleton hash would then have to learn to ignore it. */
  programVersionId?: string | null
  currentProgram: GeneratedProgram | null
  /** Response-only: PUT answers with the saved weeks' phase summary, which
   *  saveUserProgram leaves here for the store to show. Never sent. */
  phaseSummary?: GeneratedProgram['phase_summary']
  /** Sent with a previewed program's Start: a rebuild of the same block keeps
   *  the days already behind the athlete (the server's _keep_days_behind). */
  keepDaysBehind?: boolean
  /** Response-only: how many elapsed days the server put back, so the client
   *  reads the program again. Never sent. */
  keptDays?: number
  programStartDate: string | null
  eventDate: string | null
  sourceGoalIds: string[]
  sourceGoalWeights: Record<string, number>
}

export async function fetchProfile(): Promise<ServerProfile | null> {
  try {
    return await (apiClient.get('/profile') as unknown as Promise<ServerProfile>)
  } catch {
    return null
  }
}

export async function saveProfile(profile: Partial<ServerProfile>): Promise<void> {
  try {
    await apiClient.put('/profile', profile)
  } catch {
    // best-effort fire-and-forget
  }
}

/**
 * Throws when the request fails, rather than reporting a failure as "this
 * athlete has no program".
 *
 * Swallowing the error here meant a 500, a timeout or being offline rendered
 * the "No program yet — build your first program" empty state to someone whose
 * program was intact on the server; accepting that offer then PUT a new
 * program with `baseRevision: null`, which the optimistic-concurrency check
 * skips, overwriting the real one.
 */
export async function fetchUserProgram(): Promise<ServerProgram | null> {
  return await (apiClient.get('/user/program') as unknown as Promise<ServerProgram | null>)
}

/** Last program-save failure, or null when the most recent save succeeded. */
export let lastProgramSaveError: string | null = null

/**
 * Persist the program to the server.
 *
 * This used to swallow every error. A failed PUT then left the browser showing a
 * program the server had never received, while the phone and watch served the
 * previous one — three divergent states and no signal anywhere. One retry covers
 * a transient network blip; anything else is recorded and logged so it is
 * visible rather than silent.
 */
export async function saveUserProgram(program: ServerProgram): Promise<boolean> {
  const body = { ...program, baseRevision: program.revision ?? null }
  delete (body as { revision?: unknown }).revision
  delete (body as { phaseSummary?: unknown }).phaseSummary
  delete (body as { keptDays?: unknown }).keptDays

  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const res = (await apiClient.put('/user/program', body)) as unknown as {
        revision?: string
        phaseSummary?: GeneratedProgram['phase_summary']
        keptDays?: number
      }
      // Track the new revision so the next save is based on it.
      program.revision = res?.revision ?? program.revision
      program.phaseSummary = res?.phaseSummary
      program.keptDays = res?.keptDays ?? 0
      lastProgramSaveError = null
      return true
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err)
      // stale_revision: the stored program moved on. Retrying would clobber it.
      if (message.includes('stale_revision')) {
        lastProgramSaveError = 'stale_revision'
        console.warn('[program] save rejected — the server has a newer program. Reload to pick it up.')
        return false
      }
      // start_date_changed: an edit may not move the start date (only
      // starting a previewed program sets one). Retrying would be refused too.
      if (message.includes('start_date_changed')) {
        lastProgramSaveError = 'start_date_changed'
        console.warn('[program] save rejected — an edit cannot move the program\'s start date.')
        return false
      }
      // past_day_changed: a save may not rewrite a day behind the athlete (it
      // would switch the program's version and hide the block's links).
      if (message.includes('past_day_changed')) {
        lastProgramSaveError = 'past_day_changed'
        console.warn('[program] save rejected — it changed a day already behind the athlete.')
        return false
      }
      lastProgramSaveError = message
      if (attempt === 0) {
        await new Promise((r) => setTimeout(r, 800))
        continue
      }
      console.error('[program] save failed — the server still has the previous program:', message)
      return false
    }
  }
  return false
}

export async function fetchWeeklyLoad(): Promise<WeeklyLoad[]> {
  try {
    return await (apiClient.get('/health/load/weekly') as unknown as Promise<WeeklyLoad[]>)
  } catch {
    return []
  }
}

export async function fetchPMC(): Promise<PMCEntry[]> {
  try {
    return await (apiClient.get('/health/load/pmc') as unknown as Promise<PMCEntry[]>)
  } catch {
    return []
  }
}
