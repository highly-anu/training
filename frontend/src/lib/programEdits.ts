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

/** Removes a session the athlete added; a planned session is never removed. */
export function withSessionRemoved(
  program: GeneratedProgram, weekIndex: number, day: string, sessionIndex: number,
): GeneratedProgram {
  const weeks = program.weeks.map((week, i) => {
    if (i !== weekIndex) return week
    const sessions = [...(week.schedule[day] ?? [])]
    if (!sessions[sessionIndex]?.added) return week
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
