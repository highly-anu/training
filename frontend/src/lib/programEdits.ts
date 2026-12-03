import { format } from 'date-fns'
import type { ExerciseAssignment, GeneratedProgram, Session } from '@/api/types'
import { programDayDate } from '@/lib/programDates'

/**
 * Index-addressed edits to a program's weeks, shared by the active program
 * (programStore, which then saves) and the preview's draft (previewStore,
 * which does not). Each returns a new program, or the same one when the
 * address names nothing.
 */

export function withSessionReplaced(
  program: GeneratedProgram, weekIndex: number, day: string, sessionIndex: number, newSession: Session,
): GeneratedProgram {
  const weeks = program.weeks.map((week, i) => {
    if (i !== weekIndex) return week
    const sessions = [...(week.schedule[day] ?? [])]
    if (sessionIndex < 0 || sessionIndex >= sessions.length) return week
    sessions[sessionIndex] = newSession
    return { ...week, schedule: { ...week.schedule, [day]: sessions } }
  })
  return { ...program, weeks }
}

/** A session the athlete adds on the fly, after the day's others (an empty
 *  day's first). Indices already on the day keep their place, so logs and
 *  links keyed by them still point at their sessions. */
export function withSessionAdded(
  program: GeneratedProgram, weekIndex: number, day: string, newSession: Session, at?: number,
): GeneratedProgram {
  if (weekIndex < 0 || weekIndex >= program.weeks.length) return program
  const weeks = program.weeks.map((week, i) => {
    if (i !== weekIndex) return week
    const sessions = [...(week.schedule[day] ?? [])]
    // `at` is an undone removal going back to its own place.
    sessions.splice(at === undefined ? sessions.length : Math.max(0, Math.min(at, sessions.length)), 0,
      { ...newSession, added: true })
    return { ...week, schedule: { ...week.schedule, [day]: sessions } }
  })
  return { ...program, weeks }
}

/** Removes a session from its day: one the athlete added, or the program's own.
 *  Whether it may go is `canRemoveSession`; the clients ask first. */
export function withSessionRemoved(
  program: GeneratedProgram, weekIndex: number, day: string, sessionIndex: number,
): GeneratedProgram {
  const weeks = program.weeks.map((week, i) => {
    if (i !== weekIndex) return week
    const sessions = [...(week.schedule[day] ?? [])]
    if (sessionIndex < 0 || sessionIndex >= sessions.length) return week
    sessions.splice(sessionIndex, 1)
    return { ...week, schedule: { ...week.schedule, [day]: sessions } }
  })
  return { ...program, weeks }
}

const WEEK_DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

export interface SessionAddress { weekIndex: number; day: string; index: number }

/** A session moved to another day — of its own week or of another — as
 *  written, after that day's others, so indices already there keep their
 *  place. Weeks are addressed by index: a week number may repeat. */
export function withSessionMoved(
  program: GeneratedProgram, from: SessionAddress, to: { weekIndex: number; day: string },
): GeneratedProgram {
  const session = program.weeks[from.weekIndex]?.schedule[from.day]?.[from.index]
  if (!session || !program.weeks[to.weekIndex]) return program
  if (from.weekIndex === to.weekIndex && from.day === to.day) return program
  const weeks = program.weeks.map((week, i) => {
    if (i !== from.weekIndex && i !== to.weekIndex) return week
    const schedule = { ...week.schedule }
    if (i === from.weekIndex) {
      schedule[from.day] = (schedule[from.day] ?? []).filter((_, k) => k !== from.index)
    }
    if (i === to.weekIndex) schedule[to.day] = [...(schedule[to.day] ?? []), session]
    return { ...week, schedule }
  })
  return { ...program, weeks }
}

export interface MoveWeekTargets {
  weekIndex: number
  label: 'Next week' | 'Week before'
  days: { day: string; date: string; sessions: number }[]
}

/**
 * Where a session may move: the other days of its own week (`own`) and the
 * days of the week after and before (`others`). Only a session that is not
 * done or linked moves, from today or later to today or later. A move that
 * rewrites a day behind the athlete makes the history switch the program's
 * version, and every link and log of the block stays on the old one
 * (program_history's carry_over_until) — on 2026-11-30 one such move inside a
 * week took 31 links off an athlete's program. A program without a start date
 * has no dates to check: its week's other days are all offered, no other week.
 * `today` is the athlete's day, yyyy-MM-dd. The iOS copy is MoveTargets.
 */
export function moveTargets(
  program: GeneratedProgram | null, startDate: string | null,
  from: { weekIndex: number; day: string }, today: string, doneOrLinked: boolean,
): { own: string[]; others: MoveWeekTargets[] } {
  const none = { own: [], others: [] }
  if (!program?.weeks[from.weekIndex] || !WEEK_DAYS.includes(from.day)) return none
  if (!startDate) return { own: WEEK_DAYS.filter((d) => d !== from.day), others: [] }
  const dateOf = (weekIndex: number, day: string) =>
    format(programDayDate(startDate, weekIndex, WEEK_DAYS.indexOf(day))!, 'yyyy-MM-dd')
  if (doneOrLinked || dateOf(from.weekIndex, from.day) < today) return none
  const open = (weekIndex: number) => WEEK_DAYS
    .map((day) => ({
      day, date: dateOf(weekIndex, day), sessions: program.weeks[weekIndex].schedule[day]?.length ?? 0,
    }))
    .filter((d) => d.date >= today)
  const others: MoveWeekTargets[] = []
  for (const [weekIndex, label] of [
    [from.weekIndex + 1, 'Next week'], [from.weekIndex - 1, 'Week before'],
  ] as const) {
    if (!program.weeks[weekIndex]) continue
    const days = open(weekIndex)
    if (days.length) others.push({ weekIndex, label, days })
  }
  return { own: open(from.weekIndex).map((d) => d.day).filter((d) => d !== from.day), others }
}

/**
 * Whether a session may be removed. Not one that is done or linked; not one on
 * a day behind the athlete (the save would be refused: `past_day_changed`); and
 * not one with a done or linked session after it on its day — those are keyed
 * by their place, which the removal would shift. A program without a start date
 * has no dates to check. `today` is the athlete's day, yyyy-MM-dd. The iOS copy
 * is RemoveRule: change both.
 */
export function canRemoveSession(
  program: GeneratedProgram | null, startDate: string | null,
  at: SessionAddress, today: string, doneOrLinked: (index: number) => boolean,
): boolean {
  const sessions = program?.weeks[at.weekIndex]?.schedule[at.day] ?? []
  if (!sessions[at.index] || !WEEK_DAYS.includes(at.day)) return false
  for (let i = at.index; i < sessions.length; i++) if (doneOrLinked(i)) return false
  if (!startDate) return true
  return format(programDayDate(startDate, at.weekIndex, WEEK_DAYS.indexOf(at.day))!, 'yyyy-MM-dd') >= today
}

/** What the confirmation says before a session goes: an added one just goes,
 *  the program's own comes with a warning. The iOS copy is RemoveRule.words. */
export function removeSessionWords(session: Session, day: string): {
  title: string; description: string; confirmLabel: string; item: string
} {
  const name = session.archetype?.name ?? session.modality.replace(/_/g, ' ')
  return session.added
    ? {
        title: 'Remove this session?',
        description: `${name} is one you added. It comes off ${day}; the rest of your program stays as it is.`,
        confirmLabel: 'Remove',
        item: 'Remove…',
      }
    : {
        title: 'Remove this session from your program?',
        description: `${name} is part of your program. Removing it leaves ${day} with one session fewer than the program is written with. To train it another day, move it instead.`,
        confirmLabel: 'Remove from program',
        item: 'Remove…',
      }
}

export function withExerciseReplaced(
  program: GeneratedProgram, weekIndex: number, day: string, sessionIndex: number,
  exerciseIndex: number, assignment: ExerciseAssignment,
): GeneratedProgram {
  const weeks = program.weeks.map((week, i) => {
    if (i !== weekIndex) return week
    const sessions = [...(week.schedule[day] ?? [])]
    const session = sessions[sessionIndex]
    if (!session || exerciseIndex < 0 || exerciseIndex >= session.exercises.length) return week
    const exercises = [...session.exercises]
    exercises[exerciseIndex] = assignment
    sessions[sessionIndex] = { ...session, exercises }
    return { ...week, schedule: { ...week.schedule, [day]: sessions } }
  })
  return { ...program, weeks }
}
