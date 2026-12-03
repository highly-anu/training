import type { ReactNode } from 'react'
import { ChevronLeft, Clock, ListChecks } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ModalityBadge } from '@/components/shared/ModalityBadge'
import { SessionExercises } from '@/components/session/SessionExercises'
import { formatLoad } from '@/lib/formatLoad'
import type { ExerciseAssignment, Session } from '@/api/types'

/**
 * A session found, picked or written, in full, before anything is saved: its
 * kind, name, minutes and where it comes from, every exercise in its blocks
 * with its prescription, then Add / Replace — and another of the kind
 * (frontend-design §7.6.1).
 */
export function SessionPreviewPanel({
  session, confirmLabel, note, onConfirm, onBack, onSearchAgain, searchAgainLabel = 'Search again', searching, error, extra,
}: {
  session: Session
  confirmLabel: string
  /** What it is when added; none when replacing. */
  note?: string
  onConfirm: () => void
  onBack: () => void
  /** Another of the kind; absent when the session was picked by hand. */
  onSearchAgain?: () => void
  searchAgainLabel?: string
  searching?: boolean
  error?: string | null
  /** More actions under the two every preview has (a written session's Change it, Keep). */
  extra?: ReactNode
}) {
  const exercises = session.exercises.filter((e) => e.exercise && !e.meta && !e.injury_skip)
  const row = (ea: ExerciseAssignment, i: number) => (
    <div key={i} className="space-y-0.5 py-1.5">
      <p className="text-sm font-medium">{ea.exercise?.name}</p>
      <p className="text-xs text-muted-foreground tabular-nums">{formatLoad(ea.load)}</p>
      {ea.load_note && <p className="text-[11px] italic text-muted-foreground">{ea.load_note}</p>}
    </div>
  )
  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4">
        <button type="button" onClick={onBack}
          className="flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded">
          <ChevronLeft className="size-3" /> Back
        </button>

        <div className="space-y-1.5">
          <ModalityBadge modality={session.modality} size="sm" />
          <h3 className="text-base font-semibold leading-snug">{session.archetype?.name}</h3>
          <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
            {session.archetype?.duration_estimate_minutes && (
              <span className="flex items-center gap-1"><Clock className="size-3.5" /> {session.archetype.duration_estimate_minutes} min</span>
            )}
            <span className="flex items-center gap-1">
              <ListChecks className="size-3.5" /> {exercises.length ? `${exercises.length} exercises` : 'Coach-led'}
            </span>
            {session.provenance?.borrowed && (
              <span>via {session.provenance.label ?? (session.provenance.package ?? '').replace(/_/g, ' ')}</span>
            )}
            {session.generated && <span>Written from your words</span>}
          </div>
          {session.generated?.why && <p className="text-xs text-muted-foreground">{session.generated.why}</p>}
          {note && <p className="text-[11px] text-muted-foreground">{note}</p>}
        </div>

        {exercises.length === 0 ? (
          <p className="rounded-lg border border-border/60 px-3 py-3 text-xs text-muted-foreground">
            No exercises listed — the session is coach-led.
          </p>
        ) : session.blocks?.length ? (
          <SessionExercises session={session} row={row} />
        ) : (
          <ol className="divide-y divide-border/60 rounded-lg border border-border/60 px-3">
            {exercises.map((ea, i) => <li key={i}>{row(ea, i)}</li>)}
          </ol>
        )}
      </div>

      <div className="border-t px-5 py-4 space-y-2 shrink-0">
        {error && <p role="alert" className="text-xs text-warn">{error}</p>}
        <Button className="w-full" onClick={onConfirm} disabled={searching}>{confirmLabel}</Button>
        {onSearchAgain && (
          <Button variant="outline" className="w-full" onClick={onSearchAgain} loading={searching}>
            {searchAgainLabel}
          </Button>
        )}
        {extra}
      </div>
    </div>
  )
}
