import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { apiClient } from './client'
import type { ManualSession } from '@/lib/sessionBuilder'
import type { CustomInjuryFlag, FatigueState, Session, TrainingLevel } from './types'

/** The settings one added session runs on (src/session_add.py). */
export interface AddConstraints {
  equipment: string[]
  injury_flags: string[]
  training_level: TrainingLevel
  session_time_minutes: number
  fatigue_state: FatigueState
}

export type AddOverrides = Partial<AddConstraints>

/** A change to the settings any client applies (src/refusals.apply_patch). */
export interface AddPatch { equipment_add?: string[] }

/** One session of the library, with whether the athlete can do it as written. */
export interface AddCandidate {
  archetype_id: string
  name: string
  modality: string
  category?: string | null
  minutes: number | null
  package: string | null
  packageName: string | null
  icon: string | null
  yours: boolean
  inProgram: boolean
  fits: boolean
  /** Longer than the session's time. */
  long: boolean
  reason?: { cause: string; text: string; fix?: { text: string; patch: AddPatch } }
  why?: string
}

/** Whether a session can be described now, and why not. */
export interface ComposeState {
  available: boolean
  reason: 'not_enabled' | 'no_model_key' | 'daily_limit' | null
  daily: number
  remaining: number
}

export interface AddOptions {
  constraints: AddConstraints
  /** The profile's own settings: what Reset returns to. */
  profile: AddConstraints
  differs: (keyof AddConstraints)[]
  assumed: { key: string; text: string }[]
  customInjuryFlags: CustomInjuryFlag[]
  day: { regions: string[]; text: string | null }
  sessions: AddCandidate[]
  kinds: { modality: string; count: number }[]
  packages: { id: string; name: string | null; count: number; yours: boolean; inProgram: boolean }[]
  compose: ComposeState
}

/** Where the session goes, and what the sheet changed for it. */
export interface AddTarget {
  weekIndex: number
  day: string
  phase?: string
  weekInPhase?: number
  overrides: AddOverrides
  customInjuryFlags?: CustomInjuryFlag[]
}

function body(t: AddTarget) {
  return {
    week_index: t.weekIndex, day: t.day,
    ...(t.phase ? { phase: t.phase } : {}),
    ...(t.weekInPhase ? { week_in_phase: t.weekInPhase } : {}),
    overrides: t.overrides,
    ...(t.customInjuryFlags ? { custom_injury_flags: t.customInjuryFlags } : {}),
  }
}

/** The library and the settings for one day. Asked again whenever the sheet's
 *  settings change; the last answer stays up while the next one loads. */
export function useAddOptions(target: AddTarget, enabled = true) {
  return useQuery({
    queryKey: ['sessions', 'add-options', target],
    queryFn: () => apiClient.post('/sessions/add-options', body(target)) as unknown as Promise<AddOptions>,
    enabled,
    placeholderData: keepPreviousData,
    staleTime: 30_000,
  })
}

export interface ComposeParams extends AddTarget {
  description: string
  intensity?: 'easy' | 'moderate' | 'hard'
  /** Another like the last one, or the last one changed. */
  previous?: { draft: ManualSession; feedback?: string }
}

export interface ComposeAnswer {
  session: Session
  /** The hand-built session it was read from: what Keep saves. */
  draft: ManualSession
  why: string
  compose: ComposeState
}

/** A session written from the athlete's words. Nothing is stored. */
export function useComposeSession() {
  return useMutation({
    mutationFn: (p: ComposeParams) =>
      apiClient.post('/sessions/compose', {
        ...body(p), description: p.description,
        ...(p.intensity ? { intensity: p.intensity } : {}),
        ...(p.previous ? { previous: p.previous } : {}),
      }, { timeout: 120_000 }) as unknown as Promise<ComposeAnswer>,
  })
}
