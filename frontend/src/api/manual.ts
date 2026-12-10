import { useMutation, useQuery, useQueryClient, keepPreviousData } from '@tanstack/react-query'
import { apiClient } from './client'
import { refreshAfterMethodChange } from './methods'
import { useProgramStore } from '@/store/programStore'
import type { SessionBlock } from './types'
import type { BuilderProblem, ManualSession } from '@/lib/sessionBuilder'
import type { ManualDay, ManualTrack, TrackProblem } from '@/lib/programBuilder'

/**
 * Sessions composed by hand (docs/roadmap.md item 24; src/manual_builder.py).
 * The server keeps them as one package of the athlete's and derives what is
 * drawn: the blocks, the minutes, the equipment, the first weeks in words.
 */

export interface DescribedSession extends ManualSession {
  id: string
  archetypeId: string
  minutes: number
  equipment: string[]
  /** The session as every client draws it (src/session_blocks.py). */
  preview: SessionBlock[]
  /** What moves, week by week, in the server's words. */
  forecast: { role: string; exercise: string; weeks: (string | null)[] }[]
}

export interface ManualSessionsAnswer {
  packageId: string
  sessions: DescribedSession[]
  limits: { sessions: number; blocks: number; movements: number }
}

export interface PreviewAnswer { ok: boolean; problems: BuilderProblem[]; session: DescribedSession | null }

export const manualKeys = {
  all: ['manual'] as const,
  sessions: ['manual', 'sessions'] as const,
  preview: (body: string, path = '/manual/preview') => ['manual', 'preview', path, body] as const,
  tracks: ['manual', 'tracks'] as const,
  trackPreview: (body: string) => ['manual', 'tracks', 'preview', body] as const,
}

export function useManualSessions(enabled = true) {
  return useQuery({
    queryKey: manualKeys.sessions,
    queryFn: () => apiClient.get('/manual/sessions') as unknown as Promise<ManualSessionsAnswer>,
    enabled,
  })
}

/**
 * The draft as the server reads it; asked again as the draft changes. `path`
 * is a method's session's own preview (as a save would write it into the
 * method), else a hand-built one's.
 */
export function useManualPreview(session: ManualSession, enabled: boolean, path = '/manual/preview') {
  const body = JSON.stringify(session)
  return useQuery({
    queryKey: manualKeys.preview(body, path),
    queryFn: () => apiClient.post(path, { session }) as unknown as Promise<PreviewAnswer>,
    enabled,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  })
}

/** Why a save or delete was refused: the problems, else one sentence. */
export function manualRefusal(error: unknown): { problems: BuilderProblem[]; message: string } {
  const e = (error ?? {}) as { status?: number; body?: { error?: string; detail?: string; problems?: BuilderProblem[]; busy?: boolean } }
  if (e.body?.problems?.length) return { problems: e.body.problems, message: e.body.problems[0].message }
  if (e.body?.error === 'in_track') return { problems: [], message: e.body.detail ?? 'A program of yours has this session on a day. Take it off there first.' }
  if (e.body?.error === 'in_use') return { problems: [], message: 'Your program has this session on a day. Remove it there first.' }
  if (e.body?.busy) return { problems: [], message: 'The server is busy with another save. Try again in a moment.' }
  if (e.body?.error === 'not_enabled') return { problems: [], message: 'Your own sessions are not available here.' }
  if (e.body?.error === 'stale') return { problems: [], message: 'This method changed since you opened the session. Close it and open it again.' }
  return { problems: [], message: e.body?.detail ?? 'The session could not be saved. Try again.' }
}

/**
 * Where the program has a session just saved, from the athlete's today on
 * (src/session_apply.py): the days its new version can go to, the first of
 * them, and how many are left alone and why.
 */
export interface ProgramAhead {
  uses: number
  firstDate: string | null
  skipped: Partial<Record<'done' | 'temporary' | 'stand_in' | 'laid_out', number>>
}

export interface SavedSession { session: DescribedSession; program?: ProgramAhead }

export function useSaveManualSession() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (session: ManualSession) => (session.id
      ? apiClient.put(`/manual/sessions/${session.id}`, { session })
      : apiClient.post('/manual/sessions', { session })) as unknown as Promise<SavedSession>,
    onSuccess: () => Promise.all([client.invalidateQueries({ queryKey: manualKeys.all }), refreshAfterMethodChange(client)]),
  })
}

export function useDeleteManualSession() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => apiClient.delete(`/manual/sessions/${id}`) as unknown as Promise<{ removed: boolean }>,
    onSuccess: () => Promise.all([client.invalidateQueries({ queryKey: manualKeys.all }), refreshAfterMethodChange(client)]),
  })
}

// ─── Programs laid out by hand (roadmap 24.4) ────────────────────────────────

export interface DescribedDay {
  day: string
  light: boolean
  minutes: number
  /** `from`: the package of a session that is another method's. */
  sessions: { id: string; name: string; modality: string; minutes: number; from?: string }[]
}

export interface DescribedPhase {
  id: string
  name: string
  kind: string
  weeks: number
  template: ManualDay[][]
  weeksDescribed: DescribedDay[][]
  firstWeek: number
  lastWeek: number
  /** The weeks of the program (1-based) that run light. */
  lighterWeeks: number[]
  sessionsPerWeek: number
  minutesPerWeek: number
}

export interface DescribedTrack extends Omit<ManualTrack, 'phases'> {
  id: string
  phases: DescribedPhase[]
  totalWeeks: number
  frameworkId: string
  equipment: string[]
  /** What moves, week of the program by week, in the server's words. */
  forecast: { session: string; exercise: string; weeks: { week: number; text: string | null; light: boolean }[] }[]
  /** The generate constraints that build the program as laid. */
  startWith: { days_per_week: number; session_time_minutes: number }
}

export interface ManualTracksAnswer {
  packageId: string
  tracks: DescribedTrack[]
  kinds: { id: string; label: string; excludesMaxEffort: boolean }[]
  limits: { tracks: number; phases: number; templateWeeks: number; daySessions: number; phaseWeeks: number }
}

export interface TrackPreviewAnswer { ok: boolean; problems: TrackProblem[]; track: DescribedTrack | null }

export function useManualTracks() {
  return useQuery({
    queryKey: manualKeys.tracks,
    queryFn: () => apiClient.get('/manual/tracks') as unknown as Promise<ManualTracksAnswer>,
  })
}

export function useManualTrackPreview(track: ManualTrack, enabled: boolean) {
  const body = JSON.stringify(track)
  return useQuery({
    queryKey: manualKeys.trackPreview(body),
    queryFn: () => apiClient.post('/manual/tracks/preview', { track }) as unknown as Promise<TrackPreviewAnswer>,
    enabled,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  })
}

/** Why a program's save or delete was refused: the problems, else one sentence. */
export function trackRefusal(error: unknown): { problems: TrackProblem[]; message: string } {
  const e = (error ?? {}) as { body?: { error?: string; detail?: string; problems?: TrackProblem[]; busy?: boolean } }
  if (e.body?.problems?.length) return { problems: e.body.problems, message: e.body.problems[0].message }
  if (e.body?.error === 'in_use') return { problems: [], message: 'Your program runs on this. Start another program first.' }
  if (e.body?.busy) return { problems: [], message: 'The server is busy with another save. Try again in a moment.' }
  if (e.body?.error === 'not_enabled') return { problems: [], message: 'Building programs is not turned on for this account.' }
  return { problems: [], message: e.body?.detail ?? 'The program could not be saved. Try again.' }
}

export function useSaveManualTrack() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (track: ManualTrack) => (track.id
      ? apiClient.put(`/manual/tracks/${track.id}`, { track })
      : apiClient.post('/manual/tracks', { track })) as unknown as Promise<{ track: DescribedTrack }>,
    onSuccess: () => Promise.all([client.invalidateQueries({ queryKey: manualKeys.tracks }), refreshAfterMethodChange(client)]),
  })
}

export function useDeleteManualTrack() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => apiClient.delete(`/manual/tracks/${id}`) as unknown as Promise<{ removed: boolean }>,
    onSuccess: () => Promise.all([client.invalidateQueries({ queryKey: manualKeys.tracks }), refreshAfterMethodChange(client)]),
  })
}

/**
 * Use a saved session as it is now on the program's days ahead
 * (POST /manual/sessions/<id>/apply): under the loaded revision, then the
 * program is read again.
 */
export function useApplyManualSession() {
  return useMutation({
    mutationFn: (id: string) => apiClient.post(`/manual/sessions/${encodeURIComponent(id)}/apply`,
      { baseRevision: useProgramStore.getState().revision }, { timeout: 120_000 }) as unknown as Promise<{ applied: unknown[] }>,
    onSettled: () => { void useProgramStore.getState().loadFromServer() },
  })
}

/** Why the new version did not reach the program, in one sentence. */
export function applyRefusal(error: unknown): string {
  const e = (error ?? {}) as { status?: number; body?: { detail?: string; busy?: boolean } }
  if (e.body?.detail === 'stale_revision') return 'Your program changed since it was loaded. It has been read again: try once more.'
  if (e.body?.busy) return 'The server is busy with another request. Try again in a moment.'
  return e.body?.detail ?? 'The program could not be changed. Try again.'
}

// ─── A session of one of the athlete's methods (src/method_sessions.py) ──────

/**
 * One session of a method of the athlete's, as the edit dialog reads it.
 * `losses`: what saving it unchanged would change for the program, in the
 * server's words (empty: nothing); `refusal`: why it is not edited here.
 */
export interface MethodSessionAnswer {
  packageId: string
  revision: number
  session: DescribedSession
  losses: string[]
  refusal: string | null
}

export const methodSessionPreviewPath = (packageId: string, id: string) =>
  `/methods/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(id)}/preview`

export const methodSessionKey = (packageId: string, id: string) => ['manual', 'method', packageId, id] as const

export function useMethodSession(packageId: string | null, id: string) {
  return useQuery({
    queryKey: methodSessionKey(packageId ?? '', id),
    queryFn: () => apiClient.get(`/methods/${encodeURIComponent(packageId ?? '')}/sessions/${encodeURIComponent(id)}`) as unknown as Promise<MethodSessionAnswer>,
    enabled: !!packageId,
    // Read afresh each time the dialog opens, never under an open one: the draft keeps the revision it read.
    staleTime: 0,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  })
}

/** Write the session into the method as its next revision (every gate), under the revision it was read at. */
export function useSaveMethodSession(packageId: string, id: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ session, revision }: { session: ManualSession; revision: number }) =>
      apiClient.put(`/methods/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(id)}`,
        { session, revision }) as unknown as Promise<SavedSession & { revision: number }>,
    onSuccess: () => Promise.all([client.invalidateQueries({ queryKey: methodSessionKey(packageId, id) }),
      refreshAfterMethodChange(client)]),
  })
}

/** Use the method's session as it is now on the program's days ahead; a composed day is composed again. */
export function useApplyMethodSession(packageId: string) {
  return useMutation({
    mutationFn: (id: string) => apiClient.post(`/methods/${encodeURIComponent(packageId)}/sessions/${encodeURIComponent(id)}/apply`,
      { baseRevision: useProgramStore.getState().revision }, { timeout: 120_000 }) as unknown as Promise<{ applied: unknown[] }>,
    onSettled: () => { void useProgramStore.getState().loadFromServer() },
  })
}
