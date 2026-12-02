import { Spinner } from '@/components/ui/spinner'
import { useState, useMemo } from 'react'
import { Link } from 'react-router-dom'
import { Settings, CalendarDays, Flag, History, ShieldAlert } from 'lucide-react'
import { differenceInCalendarDays, differenceInWeeks, parseISO, format, addDays } from 'date-fns'
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from '@/components/ui/sheet'
import { Separator } from '@/components/ui/separator'
import { useProgramStore } from '@/store/programStore'
import { useRegeneratePreview } from '@/hooks/useRegeneratePreview'
import type { GeneratedProgram } from '@/api/types'
import { regenerateSource, tailResume } from '@/lib/programSource'
import { Button } from '@/components/ui/button'
import { TemporaryChangeSheet } from './TemporaryChangeSheet'
import { TemporaryChangeBanner } from './TemporaryChangeBanner'

interface ProgramSettingsSheetProps {
  program: GeneratedProgram
  /** Opens the injuries sheet (Program's own, which previews from the selected week). */
  onManageInjuries?: () => void
  injuryCount?: number
}

export function ProgramSettingsSheet({ program, onManageInjuries, injuryCount = 0 }: ProgramSettingsSheetProps) {
  const [open, setOpen] = useState(false)
  // The temporary-change sheet replaces this one: one sheet at a time.
  const [temporaryOpen, setTemporaryOpen] = useState(false)

  const eventDate = useProgramStore((s) => s.eventDate)
  const programStartDate = useProgramStore((s) => s.programStartDate)
  // Filter out synthetic _blended IDs that may have been stored by earlier versions
  const sourceGoalIds = useProgramStore((s) => s.sourceGoalIds).filter((id) => id !== '_blended')
  const sourceGoalWeights = useProgramStore((s) => s.sourceGoalWeights)
  const setEventDate = useProgramStore((s) => s.setEventDate)
  const regenerate = useRegeneratePreview()

  const today = new Date().toISOString().slice(0, 10)

  // Without a methodology on record there is nothing to rebuild the rest from.
  const canRebuild = sourceGoalIds.length > 0

  const daysToEvent = eventDate
    ? differenceInCalendarDays(parseISO(eventDate), new Date())
    : null
  const weeksToEvent = eventDate
    ? differenceInWeeks(parseISO(eventDate), new Date())
    : null

  // Which week index does "tomorrow" fall in, from the saved start date. Without
  // one there is no telling which days are behind the athlete, so nothing is
  // offered — reading it as week 0 rebuilt every week.
  const tomorrowWeekIdx = useMemo(() => {
    if (!programStartDate) return null
    const tomorrow = addDays(new Date(), 1)
    const days = differenceInCalendarDays(tomorrow, parseISO(programStartDate))
    return Math.max(0, Math.floor(days / 7))
  }, [programStartDate])

  const weeksRemainingFromTomorrow = tomorrowWeekIdx === null ? 0 : program.weeks.length - tomorrowWeekIdx
  const canRegenerateFromTomorrow = weeksRemainingFromTomorrow > 0

  function handleRebuildFromTomorrow() {
    if (tomorrowWeekIdx === null) return
    const resume = tailResume(program, tomorrowWeekIdx)
    // Generated, then shown in Program ▸ Preview; saved only on its Apply.
    regenerate.open({
      ...regenerateSource(sourceGoalIds, sourceGoalWeights, program),
      trackId: resume.trackId,
      ...(resume.lanes ? { lanes: resume.lanes } : {}),
      startPhaseId: resume.startPhaseId,
      constraints: resume.constraints,
      numWeeks: weeksRemainingFromTomorrow,
      weekInProgram: tomorrowWeekIdx + 1,
      // Today and the days before it in tomorrow's week stay as they are.
      keepBefore: format(addDays(new Date(), 1), 'yyyy-MM-dd'),
    }, tomorrowWeekIdx)
  }

  return (
    <>
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <button
          type="button"
          className="shrink-0 rounded-md p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground transition-colors"
          aria-label="Program settings"
        >
          <Settings className="size-4" />
        </button>
      </SheetTrigger>

      <SheetContent className="w-full sm:max-w-md overflow-y-auto">
        <SheetHeader className="mb-6">
          <SheetTitle>Program Settings</SheetTitle>
        </SheetHeader>

        {/* Program summary */}
        <div className="rounded-xl border bg-card p-4 space-y-2 mb-6">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
            Current Program
          </p>
          <p className="text-sm font-semibold">{program.goal?.name ?? 'Training Program'}</p>
          <p className="text-xs text-muted-foreground">
            {program.weeks.length} weeks · {program.constraints?.days_per_week ?? 4} days/week ·{' '}
            {program.constraints?.session_time_minutes ?? 60} min sessions
          </p>
        </div>

        <div className="space-y-5">
          {/* Event / goal date */}
          <div className="space-y-2">
            <label htmlFor="program-event-date" className="flex items-center gap-2 text-sm font-medium">
              <Flag className="size-3.5 text-muted-foreground" />
              Event / Goal Date
            </label>
            <p className="text-[11px] text-muted-foreground">
              Race day, expedition start, competition — sets a target endpoint visible on your dashboard.
            </p>
            <div className="flex items-center gap-2">
              <input
                id="program-event-date"
                type="date"
                value={eventDate ?? ''}
                min={today}
                onChange={(e) => setEventDate(e.target.value || null)}
                className="flex-1 h-9 rounded-md border border-border bg-background px-3 text-sm focus:outline-none focus:ring-1 focus:ring-primary"
              />
              {eventDate && (
                <button
                  type="button"
                  onClick={() => setEventDate(null)}
                  className="text-xs text-muted-foreground hover:text-foreground underline underline-offset-2 shrink-0"
                >
                  Clear
                </button>
              )}
            </div>

            {eventDate && daysToEvent !== null && (
              <div className={`rounded-lg border px-3 py-2 text-sm font-medium ${
                daysToEvent < 0
                  ? 'border-muted text-muted-foreground'
                  : daysToEvent < 14
                    ? 'border-warn/30 bg-warn/5 text-warn'
                    : 'border-done/30 bg-done/5 text-done'
              }`}>
                {daysToEvent < 0 ? (
                  <span>Event date has passed ({Math.abs(daysToEvent)} days ago)</span>
                ) : daysToEvent === 0 ? (
                  <span>Event is today!</span>
                ) : (
                  <span>
                    <span className="font-bold">{weeksToEvent}w {daysToEvent % 7}d</span> until{' '}
                    {format(parseISO(eventDate), 'MMM d, yyyy')}
                  </span>
                )}
              </div>
            )}
          </div>

          {/* Program start date */}
          <div className="space-y-2">
            <p className="flex items-center gap-2 text-sm font-medium">
              <CalendarDays className="size-3.5 text-muted-foreground" />
              Program Start Date
            </p>
            <p className="text-sm">
              {programStartDate ? format(parseISO(programStartDate), 'EEEE, MMM d, yyyy') : 'Not recorded'}
            </p>
            <p className="text-[11px] text-muted-foreground">
              Every session&apos;s date, and every linked workout, hangs on it, so it is set when a
              program is built. To start on another day, build a new program.
            </p>
          </div>

          <Separator />

          {/* A constraint for a period: travelling, a niggle. */}
          <div className="space-y-3">
            <p className="text-sm font-medium">For a while</p>
            <TemporaryChangeBanner />
            <Button variant="outline" className="w-full gap-2"
              onClick={() => { setOpen(false); setTemporaryOpen(true) }}>
              <History className="size-3.5" aria-hidden="true" />
              Add a temporary change
            </Button>
            <p className="text-[11px] text-muted-foreground">
              Change equipment, injuries, days or session length for a set period. The program stays the same
              program and goes back to normal after.
            </p>
          </div>

          {onManageInjuries && (
            <>
              <Separator />
              <div className="space-y-3">
                <p className="text-sm font-medium">Injuries</p>
                <Button variant="outline" className="w-full gap-2"
                  onClick={() => { setOpen(false); onManageInjuries() }}>
                  <ShieldAlert className="size-3.5" aria-hidden="true" />
                  Manage injuries{injuryCount > 0 ? ` (${injuryCount})` : ''}
                </Button>
                <p className="text-[11px] text-muted-foreground">
                  For good: the rest of the program is previewed with them from the week you are looking at.
                </p>
              </div>
            </>
          )}

          <Separator />

          {/* The rest of this program, rebuilt. A new program is started
              from the bottom of Program ▸ Overview, not from here. */}
          <div className="space-y-3">
            <p className="text-sm font-medium">Rebuild the rest</p>
            <button
              type="button"
              disabled={!canRebuild || !canRegenerateFromTomorrow || regenerate.isPending}
              onClick={handleRebuildFromTomorrow}
              className="w-full rounded-lg border-2 border-primary bg-primary/5 px-4 py-3 text-left transition-colors hover:bg-primary/10 disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <p className="flex items-center gap-2 text-sm font-semibold text-primary" aria-busy={regenerate.isPending || undefined}>
                {regenerate.isPending && <Spinner className="size-3.5" />}
                From tomorrow onwards
              </p>
              <p className="mt-0.5 text-[11px] text-muted-foreground">
                {tomorrowWeekIdx === null
                  ? 'Your program has no start date, so the days behind you are unknown. Start a new program instead.'
                  : canRegenerateFromTomorrow
                    ? `Keeps everything up to today. Rebuilds the remaining ${weeksRemainingFromTomorrow} week${weeksRemainingFromTomorrow !== 1 ? 's' : ''} with your current goal and constraints, and shows them before anything changes.`
                    : 'No weeks remaining to regenerate — your program is complete.'}
              </p>
            </button>
            {regenerate.error && (
              <p className="text-xs text-bad">
                {regenerate.error.message || 'Could not regenerate'}
              </p>
            )}
            <p className="text-[11px] text-muted-foreground">
              The plan you have now stays in{' '}
              <Link to="/program?tab=history" onClick={() => setOpen(false)} className="text-primary hover:underline">
                Program ▸ History
              </Link>
              , and everything you have logged stays attached to it.
            </p>
          </div>
        </div>
      </SheetContent>
    </Sheet>
    <TemporaryChangeSheet open={temporaryOpen} onOpenChange={setTemporaryOpen} program={program} />
    </>
  )
}
