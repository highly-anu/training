import { apiClient } from './client'
import { useProgramStore } from '@/store/programStore'
import type { TemporaryChange } from './types'
import type { TemporaryChangeBody } from '@/lib/temporaryChange'

/** POST /programs/temporary-changes/preview (src/temporary_change.py). */
export interface TemporaryChangePreview {
  change: TemporaryChange
  window: { from: string; until: string | null; words: string }
  affected: boolean
  sessions: { total: number; changed: number; unfit: number }
  changes: { key: string; day: string; date: string; before: string | null; after: string | null; change: string }[]
  unfit: {
    key: string
    day: string
    date: string
    name: string
    reason: string
    canKeep: boolean
    alternatives: { archetype_id: string; name: string; minutes: number | null; why?: string }[]
  }[]
  needsChoices: string[]
  refused: boolean
  after: 'kept' | 'rebuilt' | 'rebuild_advised'
  afterText: string
  text: string
}

const HEAVY = { timeout: 120_000 }

/** What the change would do; stores nothing. */
export function previewTemporaryChange(body: TemporaryChangeBody): Promise<TemporaryChangePreview> {
  return apiClient.post('/programs/temporary-changes/preview', body, HEAVY) as unknown as Promise<TemporaryChangePreview>
}

/** Applies it on the server, which writes the period's days, and reads the
 *  program again: the server's copy is the program. */
export async function applyTemporaryChange(body: TemporaryChangeBody): Promise<void> {
  await apiClient.post('/programs/temporary-changes', { ...body, baseRevision: useProgramStore.getState().revision }, HEAVY)
  await useProgramStore.getState().loadFromServer()
}

/** Ends one now: its days from today on go back to the method's own. */
export async function endTemporaryChange(id: string): Promise<void> {
  await apiClient.delete(`/programs/temporary-changes/${encodeURIComponent(id)}`, HEAVY)
  await useProgramStore.getState().loadFromServer()
}

/** Extends or shortens one (`null`: until the athlete ends it). */
export async function moveTemporaryChange(id: string, until: string | null): Promise<void> {
  await apiClient.patch(`/programs/temporary-changes/${encodeURIComponent(id)}`,
                        { until, baseRevision: useProgramStore.getState().revision }, HEAVY)
  await useProgramStore.getState().loadFromServer()
}
