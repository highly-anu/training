import { describe, it, expect } from 'vitest'
import { moveTargets, withSessionMoved } from '@/lib/programEdits'
import type { GeneratedProgram, Session } from '@/api/types'

const session = (name: string) =>
  ({ modality: name, archetype: { id: name }, exercises: [] }) as unknown as Session

// Three weeks from Monday 2026-11-30; the middle two share a week number, as a
// spliced regenerate may leave them.
const program = {
  weeks: [
    { week_number: 1, schedule: { Monday: [session('a'), session('b')], Wednesday: [session('c')] } },
    { week_number: 2, schedule: { Tuesday: [session('d')] } },
    { week_number: 2, schedule: {} },
  ],
} as unknown as GeneratedProgram
const START = '2026-11-30'
const names = (p: GeneratedProgram, w: number, day: string) =>
  (p.weeks[w].schedule[day] ?? []).map((s) => s.modality)

describe('withSessionMoved', () => {
  it('moves inside a week as the store always did: off its day, after the other day\'s', () => {
    const out = withSessionMoved(program, { weekIndex: 0, day: 'Monday', index: 0 }, { weekIndex: 0, day: 'Wednesday' })
    expect(names(out, 0, 'Monday')).toEqual(['b'])
    expect(names(out, 0, 'Wednesday')).toEqual(['c', 'a'])
    expect(out.weeks[1]).toBe(program.weeks[1])
  })

  it('moves to another week as written, after that day\'s others', () => {
    const out = withSessionMoved(program, { weekIndex: 0, day: 'Wednesday', index: 0 }, { weekIndex: 1, day: 'Tuesday' })
    expect(names(out, 0, 'Wednesday')).toEqual([])
    expect(names(out, 1, 'Tuesday')).toEqual(['d', 'c'])
    expect(out.weeks[1].schedule.Tuesday[1]).toBe(program.weeks[0].schedule.Wednesday[0])
    expect(out.weeks[2]).toBe(program.weeks[2])
  })

  it('addresses weeks by index, not by a number two weeks share', () => {
    const out = withSessionMoved(program, { weekIndex: 1, day: 'Tuesday', index: 0 }, { weekIndex: 2, day: 'Tuesday' })
    expect(names(out, 1, 'Tuesday')).toEqual([])
    expect(names(out, 2, 'Tuesday')).toEqual(['d'])
  })

  it('leaves the program alone for an address that names nothing', () => {
    expect(withSessionMoved(program, { weekIndex: 0, day: 'Monday', index: 5 }, { weekIndex: 1, day: 'Monday' })).toBe(program)
    expect(withSessionMoved(program, { weekIndex: 0, day: 'Monday', index: 0 }, { weekIndex: 9, day: 'Monday' })).toBe(program)
    expect(withSessionMoved(program, { weekIndex: 0, day: 'Monday', index: 0 }, { weekIndex: 0, day: 'Monday' })).toBe(program)
  })
})

describe('moveTargets', () => {
  // Today is Wednesday of the first week.
  const TODAY = '2026-12-02'
  const others = (...args: Parameters<typeof moveTargets>) => moveTargets(...args).others

  it('offers the days of its own week from today on', () => {
    expect(moveTargets(program, START, { weekIndex: 0, day: 'Friday' }, TODAY, false).own)
      .toEqual(['Wednesday', 'Thursday', 'Saturday', 'Sunday'])
  })

  it('offers every day of next week to a session today or later', () => {
    const groups = others(program, START, { weekIndex: 0, day: 'Wednesday' }, TODAY, false)
    expect(groups.map((g) => g.label)).toEqual(['Next week'])
    expect(groups[0].weekIndex).toBe(1)
    expect(groups[0].days.map((d) => d.day)).toHaveLength(7)
    expect(groups[0].days[1]).toEqual({ day: 'Tuesday', date: '2026-12-08', sessions: 1 })
  })

  it('offers the week before from today on, to pull a session forward', () => {
    const groups = others(program, START, { weekIndex: 1, day: 'Tuesday' }, TODAY, false)
    expect(groups.map((g) => g.label)).toEqual(['Next week', 'Week before'])
    expect(groups[1].days.map((d) => d.day)).toEqual(['Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'])
  })

  // A move that rewrites a past day switches the program's version, and the
  // block's links stay behind (2026-11-30).
  it('moves no session behind the athlete, done or linked — not inside its week either', () => {
    const none = { own: [], others: [] }
    expect(moveTargets(program, START, { weekIndex: 0, day: 'Monday' }, TODAY, false)).toEqual(none)
    expect(moveTargets(program, START, { weekIndex: 0, day: 'Wednesday' }, TODAY, true)).toEqual(none)
  })

  it('offers no week wholly behind the athlete, and none past the program', () => {
    // Two weeks on: the week before is all past.
    expect(others(program, START, { weekIndex: 2, day: 'Friday' }, '2026-12-14', false)).toEqual([])
  })

  it('has no dates to check without a start date: the week\'s other days, no other week', () => {
    const out = moveTargets(program, null, { weekIndex: 0, day: 'Wednesday' }, TODAY, true)
    expect(out.own).toHaveLength(6)
    expect(out.others).toEqual([])
  })
})
