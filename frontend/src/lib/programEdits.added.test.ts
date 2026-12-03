import { describe, it, expect } from 'vitest'
import { canRemoveSession, removeSessionWords, withSessionAdded, withSessionRemoved } from '@/lib/programEdits'
import type { GeneratedProgram, Session } from '@/api/types'

const session = (modality: string, extra: Partial<Session> = {}) =>
  ({ modality, archetype: { id: modality }, exercises: [], ...extra }) as unknown as Session

const program = {
  weeks: [{ week_number: 1, schedule: { Monday: [session('max_strength')], Tuesday: [] } }],
} as unknown as GeneratedProgram

// A session the athlete adds on the fly (a rest day's mobility), and removes.
describe('withSessionAdded', () => {
  it("goes after the day's others, marked added", () => {
    const out = withSessionAdded(program, 0, 'Monday', session('mobility'))
    expect(out.weeks[0].schedule.Monday.map((s) => s.modality)).toEqual(['max_strength', 'mobility'])
    expect(out.weeks[0].schedule.Monday[1].added).toBe(true)
    expect(out.weeks[0].schedule.Monday[0].added).toBeUndefined()
  })

  it("is an empty day's first", () => {
    const out = withSessionAdded(program, 0, 'Wednesday', session('mobility'))
    expect(out.weeks[0].schedule.Wednesday).toHaveLength(1)
  })

  it('leaves a program alone for a week it does not have', () => {
    expect(withSessionAdded(program, 3, 'Monday', session('mobility'))).toBe(program)
  })
})

describe('withSessionRemoved', () => {
  it('removes an added session', () => {
    const added = withSessionAdded(program, 0, 'Monday', session('mobility'))
    expect(withSessionRemoved(added, 0, 'Monday', 1).weeks[0].schedule.Monday).toHaveLength(1)
  })

  it("removes the program's own session too", () => {
    expect(withSessionRemoved(program, 0, 'Monday', 0).weeks[0].schedule.Monday).toHaveLength(0)
  })

  it('leaves the day alone for an index it does not have', () => {
    expect(withSessionRemoved(program, 0, 'Monday', 4)).toEqual(program)
  })
})

describe('canRemoveSession', () => {
  // 2026-12-07 is a Monday: week 0's Monday.
  const start = '2026-12-07'
  const two = withSessionAdded(program, 0, 'Monday', session('mobility'))
  const none = () => false

  it('lets a session of today or a later day go, added or planned', () => {
    expect(canRemoveSession(two, start, { weekIndex: 0, day: 'Monday', index: 0 }, '2026-12-07', none)).toBe(true)
    expect(canRemoveSession(two, start, { weekIndex: 0, day: 'Monday', index: 1 }, '2026-12-05', none)).toBe(true)
  })

  it('keeps a session on a day behind the athlete', () => {
    expect(canRemoveSession(two, start, { weekIndex: 0, day: 'Monday', index: 0 }, '2026-12-08', none)).toBe(false)
  })

  it('keeps a session that is done or linked, and one before a done session of its day', () => {
    const at = (index: number) => ({ weekIndex: 0, day: 'Monday', index })
    expect(canRemoveSession(two, start, at(0), '2026-12-07', (i) => i === 0)).toBe(false)
    expect(canRemoveSession(two, start, at(0), '2026-12-07', (i) => i === 1)).toBe(false)
    expect(canRemoveSession(two, start, at(1), '2026-12-07', (i) => i === 0)).toBe(true)
  })

  it('has no dates to check without a start date, and nothing to remove where no session is', () => {
    expect(canRemoveSession(two, null, { weekIndex: 0, day: 'Monday', index: 0 }, '2030-01-01', none)).toBe(true)
    expect(canRemoveSession(two, start, { weekIndex: 0, day: 'Tuesday', index: 0 }, '2026-12-07', none)).toBe(false)
  })
})

describe('removeSessionWords', () => {
  it('warns for a session of the program and not for an added one', () => {
    const planned = removeSessionWords(session('max_strength'), 'Monday')
    expect(planned.title).toBe('Remove this session from your program?')
    expect(planned.description).toContain('one session fewer')
    const added = removeSessionWords(session('mobility', { added: true }), 'Monday')
    expect(added.title).toBe('Remove this session?')
    expect(added.description).toContain('one you added')
  })
})
