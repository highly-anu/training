import { announce } from '@/lib/announce'
import { DoneMark } from '@/components/shared/DoneMark'
import { createContext, useContext, useEffect, useRef, useState, useMemo, type ReactNode } from 'react'
import { format, differenceInCalendarDays, parseISO } from 'date-fns'
import { GripVertical, Check, CheckCircle2, Circle, BatteryCharging, Activity, MoreHorizontal, Plus } from 'lucide-react'
import {
  DndContext,
  DragOverlay,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  KeyboardSensor,
  PointerSensor,
  type DragEndEvent,
  type DragStartEvent,
} from '@dnd-kit/core'
import { cn } from '@/lib/utils'
import { dropTargetCoordinates } from '@/lib/dndKeyboard'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel,
  DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { WorkoutIcon } from '@/components/icons/WorkoutIcon'
import { MODALITY_COLORS } from '@/lib/modalityColors'
import { formatLoad } from '@/lib/formatLoad'
import { useProfileStore } from '@/store/profileStore'
import { useBioStore } from '@/store/bioStore'
import { useProgramStore } from '@/store/programStore'
import { hasSessionMatch, sessionKeyVariants } from '@/lib/sessionMatching'
import type { Session, WeekData, WorkoutMatch } from '@/api/types'
import { COMPLETION } from '@/lib/completionColors'
import { moveTargets, removeSessionWords, type MoveWeekTargets } from '@/lib/programEdits'
import { RemoveSessionDialog, type RemoveTarget } from '@/components/session/RemoveSession'
import { useRemoveRule } from '@/lib/useRemoveRule'
import { programDayDate } from '@/lib/programDates'
import { Tip } from '@/components/shared/Tip'
import { AddSessionSheet } from '@/components/session/add/AddSessionSheet'

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
const DAY_ABB = ['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN']

// ─── helpers ─────────────────────────────────────────────────────────────────

function mainExercises(session: Session) {
  const all = session.exercises.filter(
    ea => !ea.meta && ea.exercise && !(ea as { injury_skip?: boolean }).injury_skip
  )
  // The server says which slots open and close the session (its blocks'
  // stage); a program from an older server falls back to the old role names.
  const side = new Set((session.blocks ?? [])
    .filter(b => b.stage === 'prep' || b.stage === 'cooldown').flatMap(b => b.roles))
  const mains = all.filter(ea => session.blocks
    ? !side.has(ea.slot_role ?? '')
    : !['warm_up', 'cooldown', 'joint_prep'].includes(ea.slot_role ?? ''))
  return mains.length > 0 ? mains : all
}

// ─── Session mini-card ────────────────────────────────────────────────────────

interface SessionCardProps {
  session: Session
  day: string
  isComplete: boolean
  hasWorkout: boolean
  /** The drag handle, when the card can be dragged. */
  handle?: ReactNode
  onOpen: () => void
  onToggleComplete: () => void
  /** The neighbouring weeks this session may move to (`moveTargets`): one menu item each. */
  otherWeeks?: MoveWeekTargets[]
  /** The other days of its own week it may move to; every one when not given. */
  ownDays?: string[]
  onMove: (toDay: string, toWeek?: MoveWeekTargets) => void
  /** Asks to remove the session; none when it may not go (`canRemoveSession`). */
  onRemove?: () => void
}

/**
 * One session in its day's column. Nothing waits for a hover
 * (docs/frontend-design.md §11.10): the card is a button that opens its day,
 * the complete toggle and the "…" menu are always there, and the menu holds
 * every action the drag does — Move to a day — for a keyboard and a thumb.
 * Only the drag handle may wait for a pointer (`.reveal`), and it is a
 * focusable button the keyboard can pick the card up with.
 */
function SessionCard({
  session,
  day,
  isComplete,
  hasWorkout,
  handle,
  onOpen,
  onToggleComplete,
  otherWeeks = [],
  ownDays = DAYS.filter((d) => d !== day),
  onMove,
  onRemove,
}: SessionCardProps) {
  const colors = MODALITY_COLORS[session.modality]
  const exercises = mainExercises(session)
  const shown = exercises.slice(0, 2)
  const extra = exercises.length - shown.length
  const duration = session.archetype?.duration_estimate_minutes
  const name = session.archetype?.name ?? session.modality.replace(/_/g, ' ')
  /** Remove was chosen in the menu: asked once the menu has closed. */
  const removeAsked = useRef(false)

  return (
    <div
      className={cn(
        'reveal-host relative rounded-lg border overflow-hidden transition-[color,background-color,border-color,box-shadow] h-full flex flex-col',
        'hover:border-primary/40 hover:shadow-sm',
        isComplete
          ? cn(COMPLETION.border, COMPLETION.bg)
          : 'border-border bg-card'
      )}
    >
      {/* Colored top bar */}
      <div
        className="h-0.5 w-full shrink-0"
        style={{ backgroundColor: colors?.hex ?? 'var(--primary)' }}
      />

      {/* The card opens its day: one button under the content, so the
          controls above it stay their own. */}
      <button
        type="button"
        onClick={onOpen}
        aria-label={`Open ${name}, ${day}`}
        className="absolute inset-0 rounded-lg focus-visible:-outline-offset-2"
      />

      <div className="pointer-events-none relative p-2 pb-7 space-y-1.5 flex-1 flex flex-col">
        {/* Workout icon and workout indicator on their own row: the columns
            are narrow, and the name needs their whole width */}
        {(session.icon || hasWorkout) && (
          <div className="flex items-center gap-1 pr-5">
            <WorkoutIcon icon={session.icon} modality={session.modality} className="size-4" />
            {hasWorkout && <Activity className="size-3 text-blue-700 dark:text-blue-300 shrink-0" />}
          </div>
        )}

        {/* Archetype name */}
        <p className="text-xs font-medium leading-snug text-foreground">{name}</p>

        {/* Modality, beside the name rather than over it */}
        <p
          className="text-[10px] font-semibold uppercase tracking-wide leading-tight"
          style={{ color: colors?.hex ?? 'inherit' }}
        >
          {session.modality.replace(/_/g, ' ')}
        </p>

        {/* Duration */}
        {duration != null && duration > 0 && (
          <p className="text-[10px] text-muted-foreground">~{duration} min</p>
        )}

        {/* Exercises */}
        {shown.length > 0 && (
          <div className="space-y-0.5 border-t border-border/40 pt-1.5">
            {shown.map((ea, i) => (
              <div key={i}>
                <p className="text-[10px] font-medium text-foreground leading-tight truncate">
                  {ea.exercise!.name}
                </p>
                {ea.load && Object.keys(ea.load).length > 0 && (
                  <p className="text-[9px] text-muted-foreground font-mono leading-tight truncate">
                    {formatLoad(ea.load)}
                  </p>
                )}
              </div>
            ))}
            {extra > 0 && (
              <p className="text-[9px] text-muted-foreground">+{extra} more</p>
            )}
          </div>
        )}
      </div>

      {/* On touch each control gets a 44 px target (globals.css), and two of
          them side by side would share it: a tap on "…" completed the session.
          There the menu takes the card's left corner and the toggle its right. */}
      <div className="absolute bottom-1 right-1 flex items-center gap-0.5 pointer-coarse:left-1 pointer-coarse:justify-between">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button
              type="button"
              aria-label={`Actions for ${name}`}
              className="rounded p-0.5 text-muted-foreground transition-colors hover:text-foreground data-[state=open]:text-foreground"
            >
              <MoreHorizontal className="size-3.5" />
            </button>
          </DropdownMenuTrigger>
          {/* Remove's dialog opens once the menu has closed. Opened beside it, the dialog
              took the menu's `pointer-events: none` on the body for the page's own and
              put it back on closing: nothing could be clicked until a reload. */}
          <DropdownMenuContent
            align="end"
            className="max-h-[min(28rem,var(--radix-dropdown-menu-content-available-height))] w-44 overflow-y-auto"
            onCloseAutoFocus={() => {
              if (!removeAsked.current) return
              removeAsked.current = false
              onRemove?.()
            }}
          >
            <DropdownMenuItem onSelect={onOpen}>Open</DropdownMenuItem>
            <DropdownMenuItem onSelect={onToggleComplete}>
              {isComplete ? 'Mark not done' : 'Mark complete'}
            </DropdownMenuItem>
            {(ownDays.length > 0 || otherWeeks.length > 0) && (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuLabel>Move to</DropdownMenuLabel>
                {ownDays.map((d) => (
                  <DropdownMenuItem key={d} onSelect={() => onMove(d)}>{d}</DropdownMenuItem>
                ))}
                {ownDays.length > 0 && otherWeeks.length > 0 && <DropdownMenuSeparator />}
                {/* One item a neighbouring week: the session lands on its first open day
                    (next week's Monday) and is moved on from there, in that week. */}
                {otherWeeks.map((week) => (
                  <DropdownMenuItem key={week.weekIndex} onSelect={() => onMove(week.days[0].day, week)}>
                    {week.label}
                  </DropdownMenuItem>
                ))}
              </>
            )}
            {onRemove && (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuItem destructive onSelect={() => { removeAsked.current = true }}>
                  {removeSessionWords(session, day).item}
                </DropdownMenuItem>
              </>
            )}
          </DropdownMenuContent>
        </DropdownMenu>

        <button
          type="button"
          onClick={onToggleComplete}
          className={cn(
            'rounded-full p-0.5 transition-colors',
            isComplete ? COMPLETION.text : 'text-muted-foreground hover:text-foreground'
          )}
          aria-label={isComplete ? 'Mark not done' : 'Mark complete'}
          aria-pressed={isComplete}
        >
          <DoneMark done={isComplete} doneIcon={<CheckCircle2 className="size-3.5" />} openIcon={<Circle className="size-3.5" />} />
        </button>
      </div>

      {handle}
    </div>
  )
}

// ─── Draggable session wrapper ────────────────────────────────────────────────

interface DraggableSessionProps extends Omit<SessionCardProps, 'handle'> {
  dragId: string
}

function DraggableSession({ dragId, ...card }: DraggableSessionProps) {
  // A session that may not move (done, linked or behind the athlete) is not picked up.
  const fixed = card.ownDays?.length === 0 && !card.otherWeeks?.length
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, transform, isDragging } = useDraggable({
    id: dragId,
    disabled: fixed,
  })

  return (
    <div
      ref={setNodeRef}
      style={
        transform
          ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` }
          : undefined
      }
      className={cn('flex-1 flex flex-col min-h-0', isDragging && 'opacity-30')}
    >
      <SessionCard
        {...card}
        handle={fixed ? undefined :
          // The pointer's shortcut for the menu's Move to. Not on touch: its
          // target would cover the card's corner, and the menu moves the session.
          <button
            type="button"
            ref={setActivatorNodeRef}
            {...attributes}
            {...listeners}
            aria-label={`Move ${card.session.archetype?.name ?? 'session'} to another day`}
            className="reveal absolute top-1.5 right-1 rounded p-0.5 cursor-grab touch-none text-muted-foreground hover:text-foreground active:cursor-grabbing pointer-coarse:hidden"
          >
            <GripVertical className="size-3.5" />
          </button>
        }
      />
    </div>
  )
}

// ─── Droppable day column ─────────────────────────────────────────────────────

interface DroppableDayProps {
  weekIndex: number
  day: string
  /** Opens Add a session for this day; none for a day behind the athlete. */
  onAdd?: () => void
  dayAbb: string
  isToday: boolean
  isSelected: boolean
  isComplete: boolean
  hasSessions: boolean
  children: React.ReactNode
  onHeaderClick: () => void
}

function DroppableDay({
  weekIndex,
  day,
  onAdd,
  dayAbb,
  isToday,
  isSelected,
  isComplete,
  hasSessions,
  children,
  onHeaderClick,
}: DroppableDayProps) {
  // While a session is in the air only the days it may land on take a drop.
  const allowed = useContext(DropScope)
  const dropId = `${weekIndex}|${day}`
  const { setNodeRef, isOver } = useDroppable({ id: dropId, disabled: allowed != null && !allowed.has(dropId) })

  return (
    <div
      ref={setNodeRef}
      className={cn(
        'flex flex-col gap-1.5 rounded-xl border p-1.5 min-h-[160px] transition-all',
        isOver
          ? 'border-primary/60 bg-primary/5 ring-1 ring-primary/20'
          : isSelected
            ? 'border-primary/40 bg-primary/5'
            : isComplete
              ? cn('border-done/20', COMPLETION.bg)
              : 'border-border bg-card/40'
      )}
    >
      {/* Day header: the day, and at its right the "+" that adds a session */}
      <div className="flex items-center gap-0.5">
      <button
        type="button"
        onClick={onHeaderClick}
        className={cn(
          'flex min-w-0 flex-1 items-center justify-between rounded-md px-1.5 py-1 text-[10px] font-bold tracking-widest uppercase transition-colors',
          isComplete
            ? cn(COMPLETION.text, 'hover:bg-done/10')
            : isToday
              ? 'text-primary hover:bg-primary/10'
              : 'text-muted-foreground hover:bg-muted'
        )}
      >
        <span>{dayAbb}</span>
        {isToday && (
          <span className="text-[8px] font-medium text-primary bg-primary/15 rounded px-1 py-0.5">
            today
          </span>
        )}
        <DoneMark done={isComplete && !isToday} doneIcon={<Check className={cn('size-2.5', COMPLETION.text)} />} />
      </button>
      {onAdd && (
        <Tip label="Add a session">
          <button
            type="button"
            onClick={onAdd}
            aria-label={`Add a session to ${day}`}
            className="shrink-0 rounded-md p-1 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          >
            <Plus className="size-3" />
          </button>
        </Tip>
      )}
      </div>

      {/* Sessions or rest */}
      <div className="flex flex-col gap-1 flex-1">
        {hasSessions ? (
          children
        ) : onAdd ? (
          // A pointer's shortcut for the header's "+": the battery turns into a plus.
          <button
            type="button"
            onClick={onAdd}
            aria-label={`Rest day. Add a session to ${day}`}
            className="group flex flex-1 flex-col items-center justify-center gap-1.5 rounded-lg select-none text-muted-foreground/40 transition-colors hover:bg-muted/60 hover:text-foreground focus-visible:text-foreground"
          >
            <BatteryCharging className="size-[30px] group-hover:hidden group-focus-visible:hidden" />
            <Plus className="hidden size-[30px] group-hover:block group-focus-visible:block" />
            <span className="text-[10px] group-hover:hidden group-focus-visible:hidden">rest</span>
            <span className="hidden text-[10px] group-hover:block group-focus-visible:block">add session</span>
          </button>
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center gap-1.5 select-none">
            <BatteryCharging className="size-[30px] text-muted-foreground/40" />
            <span className="text-[10px] text-muted-foreground/40">rest</span>
          </div>
        )}
      </div>
    </div>
  )
}

// ─── Ghost card for DragOverlay ───────────────────────────────────────────────

function DragGhost({ session }: { session: Session }) {
  const colors = MODALITY_COLORS[session.modality]
  const duration = session.archetype?.duration_estimate_minutes

  return (
    <div className="rounded-lg border border-primary/40 bg-card shadow-2xl overflow-hidden w-[130px] rotate-2 opacity-95">
      <div className="h-0.5 w-full" style={{ backgroundColor: colors?.hex ?? 'var(--primary)' }} />
      <div className="p-2 space-y-1">
        <WorkoutIcon icon={session.icon} modality={session.modality} className="size-4" />
        <p className="text-xs font-medium leading-snug">
          {session.archetype?.name ?? session.modality.replace(/_/g, ' ')}
        </p>
        <p
          className="text-[10px] font-semibold uppercase tracking-wide"
          style={{ color: colors?.hex ?? 'inherit' }}
        >
          {session.modality.replace(/_/g, ' ')}
        </p>
        {duration != null && duration > 0 && (
          <p className="text-[10px] text-muted-foreground">~{duration} min</p>
        )}
      </div>
    </div>
  )
}

// ─── One drag across the weeks on screen ─────────────────────────────────────

/** The drop ids (`<week index>|<Day>`) the session in the air may land on; null when none is. */
const DropScope = createContext<Set<string> | null>(null)
/** Whether a `WeekDndScope` already surrounds this grid. */
const InScope = createContext(false)

interface Address { weekIndex: number; day: string }

/** Where a session may move, read from the stores (`moveTargets`). */
function useMoveRule() {
  const program = useProgramStore(s => s.currentProgram)
  const startDate = useProgramStore(s => s.programStartDate)
  const versionId = useProgramStore(s => s.programVersionId)
  const sessionLogs = useProfileStore(s => s.sessionLogs)
  const matches = useBioStore(s => s.workoutMatches)
  return (weekIndex: number, day: string, si: number) => {
    const weekNumber = program?.weeks[weekIndex]?.week_number ?? 1
    const done = sessionLogs[`${weekNumber}-${day}`]?.[si] === true
      || hasSessionMatch(matches, sessionKeyVariants(`${weekNumber}-${day}`, si), versionId)
    // Today is read at the time of asking: a tab left open overnight must not offer yesterday.
    return moveTargets(program, startDate, { weekIndex, day }, format(new Date(), 'yyyy-MM-dd'), done)
  }
}

const parseDrag = (id: string | number) => {
  const [week, day, index] = String(id).split('|')
  return { weekIndex: parseInt(week, 10), day, index: parseInt(index, 10) }
}
const parseDrop = (id: string | number): Address => {
  const [week, day] = String(id).split('|')
  return { weekIndex: parseInt(week, 10), day }
}
/** "Tuesday", or "Tuesday, next week" when the day is in another week than the session's. */
const dayWords = (from: Address, to: Address) =>
  to.weekIndex === from.weekIndex ? to.day
    : `${to.day}, ${to.weekIndex > from.weekIndex ? 'next week' : 'the week before'}`

interface WeekDndScopeProps {
  children: ReactNode
  /** After a drop moved a session. */
  onMoved?: (from: Address, to: Address) => void
}

/**
 * The drag shared by every week grid inside it, so a session can be dropped on
 * a day of the week after or before (Today shows two weeks). A grid alone
 * makes its own.
 */
export function WeekDndScope({ children, onMoved }: WeekDndScopeProps) {
  const program = useProgramStore(s => s.currentProgram)
  const moveSession = useProgramStore(s => s.moveSession)
  const targetsFor = useMoveRule()
  const [activeDragId, setActiveDragId] = useState<string | null>(null)

  const sessionOf = (id: string | number) => {
    const { weekIndex, day, index } = parseDrag(id)
    return program?.weeks[weekIndex]?.schedule[day]?.[index] ?? null
  }
  /** The days a dragged session may land on, as drop ids. */
  const allowedFor = (id: string | number) => {
    const { weekIndex, day, index } = parseDrag(id)
    if (isNaN(index)) return new Set<string>()
    const targets = targetsFor(weekIndex, day, index)
    return new Set([
      ...targets.own.map((d) => `${weekIndex}|${d}`),
      ...targets.others.flatMap((week) => week.days.map((d) => `${week.weekIndex}|${d.day}`)),
    ])
  }
  // The session's own day stays a drop target, so a short drag ends where it began
  // (a drop there is refused below) instead of on the nearest column that takes one.
  const ownDay = (id: string) => id.slice(0, id.lastIndexOf('|'))
  const allowed = useMemo(
    () => (activeDragId ? new Set([...allowedFor(activeDragId), ownDay(activeDragId)]) : null),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [activeDragId, program],
  )

  function handleDragEnd(e: DragEndEvent) {
    setActiveDragId(null)
    const { active, over } = e
    // A drop on a day behind the athlete is not a move (`moveTargets`).
    if (!over || !allowedFor(active.id).has(String(over.id))) return
    const from = parseDrag(active.id)
    const to = parseDrop(over.id)
    moveSession(from.weekIndex, from.day, to.day, from.index, to.weekIndex)
    onMoved?.(from, to)
  }

  // A drag starts after 4 px, so a click on the handle is not one; the
  // keyboard steps from day to day (`lib/dndKeyboard`).
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: dropTargetCoordinates }),
  )
  const nameOf = (id: string | number) => sessionOf(id)?.archetype?.name ?? 'Session'
  const activeSession = activeDragId ? sessionOf(activeDragId) : null

  return (
    <DndContext
      sensors={sensors}
      onDragStart={(e: DragStartEvent) => setActiveDragId(String(e.active.id))}
      onDragEnd={handleDragEnd}
      onDragCancel={() => setActiveDragId(null)}
      accessibility={{
        screenReaderInstructions: {
          draggable: 'To move this session to another day, press Space or Enter, choose the day with the arrow keys, and press Space to drop it. Escape puts it back.',
        },
        announcements: {
          onDragStart: ({ active }) => `Picked up ${nameOf(active.id)}.`,
          onDragOver: ({ active, over }) =>
            (over ? `${nameOf(active.id)} is over ${dayWords(parseDrag(active.id), parseDrop(over.id))}.` : undefined),
          onDragEnd: ({ active, over }) => {
            const from = parseDrag(active.id)
            return over && allowedFor(active.id).has(String(over.id))
              ? `${nameOf(active.id)} moved to ${dayWords(from, parseDrop(over.id))}.`
              : `${nameOf(active.id)} stays on ${from.day}.`
          },
          onDragCancel: ({ active }) => `Move cancelled. ${nameOf(active.id)} stays on ${parseDrag(active.id).day}.`,
        },
      }}
    >
      <InScope.Provider value={true}>
        <DropScope.Provider value={allowed}>{children}</DropScope.Provider>
      </InScope.Provider>
      <DragOverlay dropAnimation={null}>
        {activeSession && <DragGhost session={activeSession} />}
      </DragOverlay>
    </DndContext>
  )
}

// ─── Public component ─────────────────────────────────────────────────────────

interface WeekOverviewProps {
  weekData: WeekData | undefined
  weekIndex: number
  selectedDay?: string | null
  onDaySelect?: (day: string | null) => void
}

export function WeekOverview(props: WeekOverviewProps) {
  const inScope = useContext(InScope)
  const { weekIndex, selectedDay, onDaySelect } = props
  if (inScope) return <WeekGrid {...props} />
  return (
    <WeekDndScope onMoved={(from, to) => {
      // The selection follows a session moved off the selected day.
      // A session moved to another week leaves it where it is, as the menu's move does.
      if (from.weekIndex === weekIndex && to.weekIndex === weekIndex && selectedDay === from.day) {
        onDaySelect?.(to.day)
      }
    }}>
      <WeekGrid {...props} />
    </WeekDndScope>
  )
}

function WeekGrid({ weekData, weekIndex, selectedDay, onDaySelect }: WeekOverviewProps) {
  const programStartDate = useProgramStore(s => s.programStartDate)
  const programVersionId = useProgramStore(s => s.programVersionId)
  const sessionLogs = useProfileStore(s => s.sessionLogs)
  const setSessionLog = useProfileStore(s => s.setSessionLog)
  const upsertSessionPerformance = useBioStore(s => s.upsertSessionPerformance)
  const clearSessionCompletion = useBioStore(s => s.clearSessionCompletion)
  const getPerformanceLog = useBioStore(s => s.getPerformanceLog)
  const workoutMatches = useBioStore(s => s.workoutMatches)
  const moveSession = useProgramStore(s => s.moveSession)
  const currentProgram = useProgramStore(s => s.currentProgram)
  const targetsFor = useMoveRule()
  const mayRemove = useRemoveRule()
  const [removeTarget, setRemoveTarget] = useState<RemoveTarget | null>(null)

  function hasLinkedWorkout(weekNum: number, day: string, si: number, matches: WorkoutMatch[]): boolean {
    return hasSessionMatch(
      matches, sessionKeyVariants(`${weekNum}-${day}`, si), programVersionId
    )
  }

  // Which program week index contains today? Only that week shows the "today" chip.
  const todayDayName = useMemo(() => format(new Date(), 'EEEE'), [])
  const isCurrentCalendarWeek = useMemo(() => {
    if (!programStartDate) return false
    const daysSinceStart = differenceInCalendarDays(new Date(), parseISO(programStartDate))
    return Math.floor(daysSinceStart / 7) === weekIndex
  }, [programStartDate, weekIndex])

  // A session is added to today or a later day only: a past day would switch
  // the program's version (src/program_history.carry_over_until).
  const [addDay, setAddDay] = useState<string | null>(null)
  const canAdd = (dayIndex: number) => {
    const date = programDayDate(programStartDate, weekIndex, dayIndex)
    return !!date && !!currentProgram && format(date, 'yyyy-MM-dd') >= format(new Date(), 'yyyy-MM-dd')
  }

  // On a phone the week is wider than the screen: open it with today in view.
  const strip = useRef<HTMLDivElement>(null)
  const todayColumn = isCurrentCalendarWeek ? DAYS.indexOf(todayDayName as (typeof DAYS)[number]) : -1
  useEffect(() => {
    const el = strip.current
    if (!el || todayColumn < 0 || el.scrollWidth <= el.clientWidth) return
    const column = el.scrollWidth / DAYS.length
    el.scrollLeft = Math.max(0, column * todayColumn - (el.clientWidth - column) / 2)
  }, [todayColumn, weekIndex])

  return (
    <>
      {/* Seven columns do not fit a phone: there the week scrolls sideways, opened on today. */}
      {/* The padding keeps the selected day's ring inside the strip's clip. */}
      <div ref={strip} className="-m-1 overflow-x-auto p-1 sm:m-0 sm:overflow-visible sm:p-0">
      <div className="grid min-w-[40rem] grid-cols-7 gap-1.5 sm:min-w-0">
        {DAYS.map((day, i) => {
          const sessions = weekData?.schedule[day] ?? []
          const dayKey = `${weekData?.week_number}-${day}`
          const dayLogs = sessionLogs[dayKey]
          const isToday = isCurrentCalendarWeek && day === todayDayName
          const isSelected = selectedDay === day
          const isDayComplete =
            sessions.length > 0 &&
            sessions.every((_, idx) => dayLogs?.[idx] === true)

          return (
            <DroppableDay
              key={day}
              weekIndex={weekIndex}
              day={day}
              dayAbb={DAY_ABB[i]}
              isToday={isToday}
              isSelected={isSelected}
              isComplete={isDayComplete}
              hasSessions={sessions.length > 0}
              onAdd={weekData && canAdd(i) ? () => setAddDay(day) : undefined}
              onHeaderClick={() => {
                if (sessions.length > 0) onDaySelect?.(isSelected ? null : day)
              }}
            >
              {sessions.map((session, si) => {
                const sessionIsComplete = dayLogs?.[si] === true
                const sessionHasWorkout = hasLinkedWorkout(weekData?.week_number ?? 1, day, si, workoutMatches)
                const targets = targetsFor(weekIndex, day, si)
                return (
                  <DraggableSession
                    key={si}
                    dragId={`${weekIndex}|${day}|${si}`}
                    session={session}
                    day={day}
                    isComplete={sessionIsComplete}
                    hasWorkout={sessionHasWorkout}
                    onOpen={() => onDaySelect?.(isSelected ? null : day)}
                    otherWeeks={targets.others}
                    ownDays={targets.own}
                    onRemove={mayRemove(weekIndex, day, si)
                      ? () => setRemoveTarget({ weekIndex, day, index: si, session })
                      : undefined}
                    onMove={(toDay, toWeek) => {
                      const name = session.archetype?.name ?? 'Session'
                      // Asked again at the time of the move, as a drop is.
                      const now = targetsFor(weekIndex, day, si)
                      if (toWeek) {
                        if (!now.others.some((w) => w.weekIndex === toWeek.weekIndex && w.days.some((d) => d.day === toDay))) return
                        // The selection stays: the session left this week's grid.
                        moveSession(weekIndex, day, toDay, si, toWeek.weekIndex)
                        announce(`${name} moved to ${toDay}, ${toWeek.label.toLowerCase()}.`)
                      } else {
                        if (!now.own.includes(toDay)) return
                        moveSession(weekIndex, day, toDay, si)
                        // The selection follows a session moved off the selected day.
                        if (selectedDay === day) onDaySelect?.(toDay)
                        announce(`${name} moved to ${toDay}.`)
                      }
                    }}
                    onToggleComplete={() => {
                      const current = sessionLogs[dayKey] ?? []
                      const next = [...current]
                      next[si] = !next[si]
                      setSessionLog(dayKey, next)
                      announce(next[si] ? `${session.archetype?.name ?? 'Session'} marked complete.` : 'Session marked not done.')
                      if (next[si]) {
                        upsertSessionPerformance({
                          sessionKey: `${dayKey}-${si}`,
                          exercises: {},
                          notes: '',
                          completedAt: new Date().toISOString(),
                        })
                      } else {
                        // The upsert cannot clear completed_at: undo is its own call (as SessionPanel).
                        clearSessionCompletion(`${dayKey}-${si}`)
                        if (si === 0 && getPerformanceLog(dayKey)?.completedAt) clearSessionCompletion(dayKey)
                      }
                    }}
                  />
                )
              })}
            </DroppableDay>
          )
        })}
      </div>
      </div>

      <RemoveSessionDialog
        target={removeTarget}
        onClose={() => setRemoveTarget(null)}
        onRemoved={(removed) => {
          announce(`${removed.session.archetype?.name ?? 'Session'} removed from ${removed.day}.`)
          // The day's last session gone: nothing of it is left to show.
          if (selectedDay === removed.day && (weekData?.schedule[removed.day]?.length ?? 0) <= 1) onDaySelect?.(null)
        }}
      />

      {addDay && weekData && currentProgram && (
        <AddSessionSheet open onOpenChange={(o) => !o && setAddDay(null)}
          weekIndex={weekIndex} weekData={weekData} day={addDay} />
      )}
    </>
  )
}
