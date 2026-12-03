import { Tip } from '@/components/shared/Tip'
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { format, parseISO } from 'date-fns'
import { Activity, CheckCircle2, CornerDownRight, Link2, Unlink } from 'lucide-react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { EmptyState } from '@/components/shared/EmptyState'
import { WorkoutIcon } from '@/components/icons/WorkoutIcon'
import { MODALITY_COLORS } from '@/lib/modalityColors'
import { COMPLETION } from '@/lib/completionColors'
import { formatActivityType } from '@/lib/activityType'
import { announce } from '@/lib/announce'
import { sourceShortLabel } from '@/lib/workoutSource'
import {
  dayToLink, dismissKey, linkCandidates, sessionDays, sessionRows,
  type LinkCandidate, type LinkingDay, type LinkSession, type LinkSuggestion, type SessionRow,
} from '@/lib/linking'
import { useBioStore } from '@/store/bioStore'
import { dismissLink } from '@/hooks/useDismissedLinks'
import type { ImportedWorkout } from '@/api/types'

/**
 * Log ▸ Linking: giving each planned session its recording. One card per day
 * that has a planned session — the current program's and every earlier
 * program's — and a row per session, the session first: the workout linked to
 * it, the one suggested for it, or nothing yet (`lib/linking.ts` builds the
 * days and the rows; the phone's `LogLinkingTab` is the same screen,
 * frontend-design §11.10).
 *
 * A workout is never a row of its own, so a day whose session has its
 * recording shows no other workout of that day. Another workout is a choice
 * the athlete makes: a row's Link workout… (Change… once it has one, Other…
 * beside a suggestion) lists that day's workouts, then the unlinked ones of
 * the days around it.
 */

type Filter = 'open' | 'all'

const dayLabel = (date: string) => format(parseISO(date), 'EEE, MMM d')
const timeOf = (w: ImportedWorkout) => {
  try { return format(parseISO(w.startTime), 'HH:mm') } catch { return '' }
}
const workoutName = (w: ImportedWorkout) => formatActivityType(w.activityType)

// ── Lines ──────────────────────────────────────────────────────────────────────

function SessionLine({ session, complete, onOpen }: {
  session: LinkSession
  complete: boolean
  onOpen: () => void
}) {
  const colors = MODALITY_COLORS[session.modality]
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`Open ${session.name}`}
      className="flex w-full items-center gap-2 min-w-0 rounded text-left hover:text-primary transition-colors"
    >
      <WorkoutIcon icon={session.icon} modality={session.modality} className="size-4 shrink-0" />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-medium truncate">{session.name}</span>
        <span className="block text-[11px] text-muted-foreground truncate">
          Wk {session.weekNumber} · {colors?.label ?? session.modality} · ~{session.durationMinutes} min
        </span>
      </span>
      {complete && <CheckCircle2 className={cn('size-3.5 shrink-0', COMPLETION.text)} aria-label="Logged complete" />}
    </button>
  )
}

/** A workout as one line. Linked to a session it shows that session's icon, so the pair reads as one. */
function WorkoutLine({ workout, onDate, linkedTo, note }: {
  workout: ImportedWorkout
  /** The day it is listed under; another date is said. */
  onDate: string
  linkedTo?: LinkSession
  note?: string
}) {
  return (
    <span className="flex items-center gap-2 min-w-0">
      {linkedTo?.icon
        ? <WorkoutIcon icon={linkedTo.icon} modality={linkedTo.modality} className="size-3.5 shrink-0" />
        : <Activity className="size-3.5 shrink-0 text-muted-foreground" />}
      <span className="min-w-0">
        <span className="block text-sm font-medium truncate">{workoutName(workout)}</span>
        <span className="block text-[11px] text-muted-foreground truncate">
          {workout.date !== onDate && <span className="font-medium text-foreground/70">{dayLabel(workout.date)} · </span>}
          {timeOf(workout)} · {workout.durationMinutes} min
          {workout.heartRate.avg != null && ` · ${Math.round(workout.heartRate.avg)} bpm`}
          {' · '}{sourceShortLabel(workout.source)}
          {note && ` · ${note}`}
        </span>
      </span>
    </span>
  )
}

// ── One session of a day ───────────────────────────────────────────────────────

interface RowActions {
  isComplete: (s: LinkSession) => boolean
  onLink: (w: ImportedWorkout, s: LinkSession) => void
  onUnlink: (w: ImportedWorkout, s: LinkSession) => void
  onDismiss: (p: LinkSuggestion) => void
  onPick: (row: SessionRow) => void
  onOpenWorkout: (w: ImportedWorkout) => void
  onOpenSession: (s: LinkSession) => void
}

function SessionRowView({ row, day, actions }: { row: SessionRow; day: LinkingDay; actions: RowActions }) {
  const { session, linked, suggestion } = row
  const workout = linked ?? suggestion?.workout
  const recorded = day.workouts.length

  return (
    <li className="grid grid-cols-1 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] gap-x-3 gap-y-1.5 items-center rounded-lg border border-border/40 bg-card/60 px-3 py-2">
      <SessionLine session={session} complete={actions.isComplete(session)} onOpen={() => actions.onOpenSession(session)} />

      {workout ? (
        <div className="flex items-center gap-2 min-w-0">
          {linked
            ? <CheckCircle2 className={cn('size-4 shrink-0', COMPLETION.text)} aria-label="Linked" />
            : <CornerDownRight className="size-4 shrink-0 text-muted-foreground" aria-label="Suggested" />}
          <button
            type="button"
            onClick={() => actions.onOpenWorkout(workout)}
            aria-label={`Open workout ${workoutName(workout)}`}
            className="min-w-0 rounded text-left hover:text-primary transition-colors"
          >
            <WorkoutLine workout={workout} onDate={day.date} linkedTo={linked ? session : undefined} />
          </button>
        </div>
      ) : (
        <p className="text-[11px] text-muted-foreground">
          {recorded === 0 ? 'No workout linked' : recorded === 1 ? '1 workout recorded this day' : `${recorded} workouts recorded this day`}
        </p>
      )}

      <div className="flex items-center gap-1 sm:justify-end">
        {linked ? (
          <>
            <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => actions.onPick(row)}
              aria-label={`Link a different workout to ${session.name}`}>
              Change…
            </Button>
            <Tip label="Unlink"><Button size="icon" variant="ghost" className="size-7 text-muted-foreground hover:text-bad"
              onClick={() => actions.onUnlink(linked, session)}
              aria-label={`Unlink ${workoutName(linked)} from ${session.name}`}>
              <Unlink className="size-3.5" />
            </Button></Tip>
          </>
        ) : suggestion ? (
          <>
            <Button size="sm" className="h-7 px-2.5 text-xs" onClick={() => actions.onLink(suggestion.workout, session)}
              aria-label={`Link ${workoutName(suggestion.workout)} to ${session.name}`}>
              <Link2 className="size-3 mr-1" />Link
            </Button>
            <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => actions.onDismiss(suggestion)}
              aria-label={`Not ${workoutName(suggestion.workout)} for ${session.name}`}>
              Not this
            </Button>
            <Button size="sm" variant="ghost" className="h-7 px-2 text-xs" onClick={() => actions.onPick(row)}
              aria-label={`Link a different workout to ${session.name}`}>
              Other…
            </Button>
          </>
        ) : (
          <Button size="sm" variant="outline" className="h-7 px-2.5 text-xs" onClick={() => actions.onPick(row)}
            aria-label={`Link a workout to ${session.name}`}>
            Link workout…
          </Button>
        )}
      </div>
    </li>
  )
}

// ── The picker ─────────────────────────────────────────────────────────────────

/** The workouts a session can be given by hand: its own day's first, then the unlinked ones around it. */
function WorkoutPicker({ row, days, onPick, onClose }: {
  row: SessionRow | null
  days: LinkingDay[]
  onPick: (w: ImportedWorkout, row: SessionRow) => void
  onClose: () => void
}) {
  const candidates = useMemo(
    () => (row ? linkCandidates(days, row) : { sameDay: [], otherDays: [] }),
    [days, row]
  )
  const group = (title: string, list: LinkCandidate[], onDate: string) => list.length > 0 && (
    <section aria-label={title} className="space-y-1">
      <h3 className="text-[10px] font-semibold text-muted-foreground uppercase tracking-wider">{title}</h3>
      <ul className="space-y-1">
        {list.map((c) => (
          <li key={c.workout.id}>
            <button
              type="button"
              onClick={() => row && onPick(c.workout, row)}
              aria-label={`Link ${workoutName(c.workout)} to ${row?.session.name}`}
              className="flex w-full items-center gap-2 rounded-lg border border-border/40 bg-card/60 px-3 py-2 text-left hover:border-primary/50 hover:bg-primary/5 transition-colors"
            >
              <span className="min-w-0 flex-1"><WorkoutLine workout={c.workout} onDate={onDate} note={c.note} /></span>
              <span className="text-xs font-medium text-primary shrink-0">Link</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )

  return (
    <Dialog open={row != null} onOpenChange={(open) => { if (!open) onClose() }}>
      <DialogContent className="max-h-[85vh] overflow-y-auto">
        {row && (
          <>
            <DialogHeader>
              <DialogTitle>Link a workout to {row.session.name}</DialogTitle>
              <DialogDescription>
                {row.linked
                  ? `${dayLabel(row.session.date)}. Picking one unlinks ${workoutName(row.linked)}.`
                  : `${dayLabel(row.session.date)}. That day's workouts first, then unlinked ones from the days around it.`}
              </DialogDescription>
            </DialogHeader>
            {candidates.sameDay.length + candidates.otherDays.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                Nothing else was recorded on {dayLabel(row.session.date)} or the days around it.
              </p>
            ) : (
              <div className="space-y-4">
                {group(dayLabel(row.session.date), candidates.sameDay, row.session.date)}
                {group('Other days', candidates.otherDays, row.session.date)}
              </div>
            )}
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

// ── Tab ────────────────────────────────────────────────────────────────────────

export function LinkingTab({ days, hasProgram, programLabels = {}, onImport }: {
  days: LinkingDay[]
  hasProgram: boolean
  /** Program version id → its name, for earlier programs' days. */
  programLabels?: Record<string, string>
  onImport: () => void
}) {
  const navigate = useNavigate()
  const confirmMatch = useBioStore((s) => s.confirmMatch)
  const rejectMatch = useBioStore((s) => s.rejectMatch)
  const dismissSuggestion = useBioStore((s) => s.dismissSuggestion)
  const sessionLogs = useBioStore((s) => s.sessionPerformanceLogs)
  const [filter, setFilter] = useState<Filter>('open')
  /** The session being given a workout by hand, by its key: the row is read from the days as they are now. */
  const [picking, setPicking] = useState<{ date: string; key: string } | null>(null)

  const completeKeys = useMemo(
    () => new Set(Object.values(sessionLogs).filter((l) => l.completedAt).map((l) => l.sessionKey)),
    [sessionLogs]
  )
  const isComplete = (s: LinkSession) => (s.historical ? Boolean(s.completedAt) : completeKeys.has(s.legacyKey))

  const all = useMemo(() => sessionDays(days, true), [days])
  const openCount = all.filter(dayToLink).length
  const visible = filter === 'open' ? all.filter(dayToLink) : all
  const pickingRow = useMemo(() => {
    if (!picking) return null
    const day = all.find((d) => d.date === picking.date)
    return (day && sessionRows(day).find((r) => r.session.key === picking.key)) ?? null
  }, [all, picking])

  function link(w: ImportedWorkout, s: LinkSession) {
    // The uid pins the session, so a link across days or into a finished
    // program lands where it was made; an earlier program's session leaves
    // this program's completion marks alone.
    confirmMatch(w.id, s.legacyKey, { sessionUid: s.uid, markComplete: !s.historical })
    announce(`${workoutName(w)} linked to ${s.name}.`)
  }

  function pick(w: ImportedWorkout, row: SessionRow) {
    // The workout the session held is set aside, as an unlink leaves it.
    if (row.linked && row.linked.id !== w.id) rejectMatch(row.linked.id)
    link(w, row.session)
    setPicking(null)
  }

  function dismiss(p: LinkSuggestion) {
    if (p.fromPending) dismissSuggestion(p.workout.id)
    dismissLink(dismissKey(p.workout.id, p.session.key))
  }

  if (!hasProgram) {
    return (
      <div className="max-w-2xl mx-auto px-8 py-12">
        <EmptyState
          icon={<Link2 className="size-8 opacity-40" />}
          title="No program to link to"
          description="Linking gives the planned sessions of your programs their recorded workouts. Build a program first."
        />
      </div>
    )
  }

  const filters: { id: Filter; label: string }[] = [
    { id: 'open', label: openCount > 0 ? `To link (${openCount})` : 'To link' },
    { id: 'all',  label: `All days (${all.length})` },
  ]
  const actions: RowActions = {
    isComplete,
    onLink: link,
    onUnlink: (w, s) => { rejectMatch(w.id); announce(`${workoutName(w)} unlinked from ${s.name}.`) },
    onDismiss: dismiss,
    onPick: (row) => setPicking({ date: row.session.date, key: row.session.key }),
    onOpenWorkout: (w) => navigate(`/log/${encodeURIComponent(w.id)}`, { state: { workout: w } }),
    onOpenSession: (s) => navigate(s.historical && s.programVersionId
      ? `/program/history/${encodeURIComponent(s.programVersionId)}`
      : `/program/${s.weekNumber}/${s.dayName}`),
  }

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-8 py-8 space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex items-center gap-1">
          {filters.map((f) => (
            <button
              key={f.id}
              type="button"
              aria-pressed={filter === f.id}
              onClick={() => setFilter(f.id)}
              className={cn(
                'px-2.5 py-1 text-[11px] rounded border transition-colors',
                filter === f.id ? 'bg-primary/15 border-primary/40 text-primary' : 'border-border text-muted-foreground hover:bg-muted'
              )}
            >
              {f.label}
            </button>
          ))}
        </div>
        <p className="text-[11px] text-muted-foreground">
          Days with a planned session. A suggestion stays within its day; Link workout… reaches the days around it.
        </p>
      </div>

      {visible.length === 0 ? (
        <EmptyState
          icon={<CheckCircle2 className="size-8 opacity-40" />}
          title={all.length === 0 ? 'Nothing to link yet' : 'Nothing waiting'}
          description={all.length === 0
            ? 'Each day’s planned sessions show here, with the workouts recorded for them, once the program has started.'
            : 'Every recorded workout has its session.'}
          action={all.length === 0 ? { label: 'Import a file', onClick: onImport }
            : { label: 'Show all days', onClick: () => setFilter('all') }}
        />
      ) : (
        visible.map((day) => {
          const programLabel = day.programVersionId ? programLabels[day.programVersionId] : undefined
          const waiting = dayToLink(day)
          return (
            <section
              key={day.date}
              aria-label={dayLabel(day.date)}
              className={cn('rounded-xl border p-2.5 sm:p-3 space-y-2',
                waiting ? 'border-warn/30 bg-warn/[0.03]' : 'border-border bg-card/40')}
            >
              <header className="flex items-center gap-2">
                <h3 className="text-sm font-semibold">{dayLabel(day.date)}</h3>
                {day.historical && (
                  <span className="text-[10px] rounded border border-border px-1.5 py-px text-muted-foreground truncate">
                    {programLabel ? `Earlier program · ${programLabel}` : 'Earlier program'}
                  </span>
                )}
                {waiting && (
                  <span className="text-[10px] rounded border border-warn/40 px-1.5 py-px text-warn">to link</span>
                )}
              </header>
              <ul className="space-y-1.5">
                {sessionRows(day).map((row) => (
                  <SessionRowView key={`${row.session.key}|${row.linked?.id ?? ''}`} row={row} day={day} actions={actions} />
                ))}
              </ul>
            </section>
          )
        })
      )}

      <WorkoutPicker row={pickingRow} days={days} onPick={pick} onClose={() => setPicking(null)} />
    </div>
  )
}
