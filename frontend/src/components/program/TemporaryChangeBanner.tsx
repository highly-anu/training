import { useState } from 'react'
import { History } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/shared/ConfirmDialog'
import { useProgramStore } from '@/store/programStore'
import { endTemporaryChange, moveTemporaryChange } from '@/api/temporaryChanges'
import { dayWords, isoDay, refusalWords } from '@/lib/temporaryChange'
import type { TemporaryChange } from '@/api/types'

/**
 * The live temporary changes, where the athlete trains (Today, Program): what
 * holds, until when, and the ways to end it now or move its end. Renders
 * nothing without one. The line is the server's (`text`).
 */
export function TemporaryChangeBanner({ className }: { className?: string }) {
  const changes = useProgramStore((s) => s.currentProgram?.temporary_changes) ?? []
  const [ending, setEnding] = useState<TemporaryChange | null>(null)
  const [moving, setMoving] = useState<string | null>(null)
  const [newEnd, setNewEnd] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (changes.length === 0) return null

  async function run(action: () => Promise<void>, fallback: string) {
    setBusy(true)
    setError(null)
    try {
      await action()
      setMoving(null)
    } catch (err) {
      setError(refusalWords(err, fallback))
    }
    setBusy(false)
  }

  return (
    <div className={className}>
      <ul className="space-y-2">
        {changes.map((c) => (
          <li key={c.id} className="rounded-xl border bg-card px-4 py-3">
            <div className="flex flex-wrap items-center gap-3">
              <History className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
              <div className="min-w-0 flex-1">
                <p className="text-[11px] text-muted-foreground">
                  {c.active === false ? `Temporary change, from ${dayWords(c.from)}` : 'Temporary change'}
                </p>
                <p className="text-sm font-medium">{c.text ?? 'Changed settings'}</p>
              </div>
              <Button size="sm" variant="ghost" disabled={busy}
                onClick={() => { setNewEnd(c.until ?? isoDay(new Date())); setMoving(moving === c.id ? null : c.id) }}>
                Change end
              </Button>
              <Button size="sm" variant="outline" disabled={busy} onClick={() => setEnding(c)}>
                End now
              </Button>
            </div>
            {moving === c.id && (
              <div className="mt-3 flex flex-wrap items-end gap-2">
                <div className="flex flex-col gap-1">
                  <label htmlFor={`temporary-end-${c.id}`} className="text-xs text-muted-foreground">Ends</label>
                  <input
                    id={`temporary-end-${c.id}`}
                    type="date"
                    value={newEnd}
                    min={isoDay(new Date())}
                    onChange={(e) => setNewEnd(e.target.value)}
                    className="h-9 rounded-md border border-border bg-background px-3 text-sm focus:outline-none focus:ring-1 focus:ring-primary"
                  />
                </div>
                <Button size="sm" loading={busy} disabled={!newEnd || busy}
                  onClick={() => void run(() => moveTemporaryChange(c.id, newEnd), 'The end date could not be changed. Try again.')}>
                  Save
                </Button>
                {c.until !== null && (
                  <Button size="sm" variant="ghost" disabled={busy}
                    onClick={() => void run(() => moveTemporaryChange(c.id, null), 'The end date could not be changed. Try again.')}>
                    Keep it until I end it
                  </Button>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>
      {error && <p role="alert" className="mt-2 text-xs text-warn">{error}</p>}
      <ConfirmDialog
        open={ending !== null}
        onOpenChange={(open) => { if (!open) setEnding(null) }}
        title="End this temporary change?"
        description="From today your sessions go back to your method's own. The days behind you stay as they were."
        confirmLabel="End now"
        onConfirm={() => {
          const change = ending
          setEnding(null)
          if (change) void run(() => endTemporaryChange(change.id), 'The change could not be ended. Try again.')
        }}
      />
    </div>
  )
}
