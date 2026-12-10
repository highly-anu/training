import { useMemo } from 'react'
import type { Exercise } from '@/api/types'
import { useManualPreview } from '@/api/manual'
import { useDebounce } from '@/hooks/useDebounce'
import { fromWire, isBlank, suggestModality, toWire, type BuilderProblem, type DraftSession } from '@/lib/sessionBuilder'

/**
 * The server's reading of a session draft: what it would be sent as, its
 * preview (asked 350 ms after the last edit) and the problems the server
 * finds. `extra` adds a refused save's problems, once each.
 */
export function useDraftPreview(draft: DraftSession, catalog: Record<string, Exercise>, extra: BuilderProblem[] = [],
  previewPath?: string) {
  const suggested = suggestModality(draft, catalog)
  const modality = draft.modality || suggested || ''
  const wire = useMemo(() => ({ ...toWire(draft), modality }), [draft, modality])
  const asked = useDebounce(wire, 350)
  const blank = isBlank(draft)
  const preview = useManualPreview(asked, !isBlank(fromWire(asked)), previewPath)
  const shown = blank ? null : preview.data ?? null
  // While the draft is unsaved the server's reading is the truth; a refused save adds the gate's.
  const problems: BuilderProblem[] = [...(shown?.problems ?? []), ...extra]
    .filter((p, i, all) => all.findIndex((q) => q.message === p.message && q.block === p.block && q.movement === p.movement) === i)
  return { wire, modality, blank, preview, shown, problems }
}
