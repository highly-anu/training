import { ConfirmDialog } from '@/components/shared/ConfirmDialog'
import { removeSessionWords } from '@/lib/programEdits'
import { useProgramStore } from '@/store/programStore'
import type { Session } from '@/api/types'

export interface RemoveTarget { weekIndex: number; day: string; index: number; session: Session }

/**
 * Asks before a session is removed (frontend-design §11.6): an added one just
 * goes; the program's own comes with what the program loses. Open while
 * `target` is set.
 */
export function RemoveSessionDialog({ target, onClose, onRemoved }: {
  target: RemoveTarget | null
  onClose: () => void
  onRemoved?: (target: RemoveTarget) => void
}) {
  const removeSession = useProgramStore((s) => s.removeSession)
  if (!target) return null
  const words = removeSessionWords(target.session, target.day)
  return (
    <ConfirmDialog
      open
      onOpenChange={(open) => { if (!open) onClose() }}
      title={words.title}
      description={words.description}
      confirmLabel={words.confirmLabel}
      destructive
      onConfirm={() => {
        removeSession(target.weekIndex, target.day, target.index)
        onRemoved?.(target)
        onClose()
      }}
    />
  )
}
