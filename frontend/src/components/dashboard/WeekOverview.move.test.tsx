// @vitest-environment jsdom
/**
 * The "…" menu's Move to — the week's days still ahead and one item a
 * neighbouring week — and where a session can be added.
 */
import { describe, it, expect, afterEach, afterAll, beforeEach, vi } from 'vitest'
import { render, screen, cleanup, fireEvent } from '@testing-library/react'
import { format, startOfWeek } from 'date-fns'
import { WeekOverview } from './WeekOverview'
import { useProgramStore } from '@/store/programStore'
import { useProfileStore } from '@/store/profileStore'
import type { GeneratedProgram, Session } from '@/api/types'

afterEach(cleanup)

// A Wednesday: days behind and days ahead in the session's own week, whatever day the suite runs.
vi.useFakeTimers({ toFake: ['Date'] })
vi.setSystemTime(new Date(2026, 11, 2, 12))
afterAll(() => { vi.useRealTimers() })

const today = format(new Date(), 'EEEE')
const monday = format(startOfWeek(new Date(), { weekStartsOn: 1 }), 'yyyy-MM-dd')
const session = (name: string) =>
  ({ modality: 'max_strength', archetype: { id: name, name }, exercises: [] }) as unknown as Session
const program = {
  weeks: [
    { week_number: 1, schedule: { [today]: [session('Squat day')] } },
    { week_number: 2, schedule: {} },
  ],
} as unknown as GeneratedProgram

beforeEach(() => {
  useProgramStore.setState({ currentProgram: program, programStartDate: monday, revision: null })
  useProfileStore.setState({ sessionLogs: {} })
})

function openMenu() {
  render(<WeekOverview weekData={useProgramStore.getState().currentProgram!.weeks[0]} weekIndex={0} />)
  fireEvent.keyDown(screen.getByRole('button', { name: 'Actions for Squat day' }), { key: 'Enter' })
}

describe('Move to', () => {
  it('offers next week as one item, which puts the session on its Monday', () => {
    openMenu()
    fireEvent.click(screen.getByRole('menuitem', { name: 'Next week' }))
    const weeks = useProgramStore.getState().currentProgram!.weeks
    expect(weeks[0].schedule[today]).toEqual([])
    expect(weeks[1].schedule.Monday.map((s) => s.archetype?.name)).toEqual(['Squat day'])
  })

  it('pulls a session of next week back to the first day still ahead', () => {
    const next = { weeks: [{ week_number: 1, schedule: {} }, { week_number: 2, schedule: { Friday: [session('Squat day')] } }] }
    useProgramStore.setState({ currentProgram: next as unknown as GeneratedProgram })
    render(<WeekOverview weekData={useProgramStore.getState().currentProgram!.weeks[1]} weekIndex={1} />)
    fireEvent.keyDown(screen.getByRole('button', { name: 'Actions for Squat day' }), { key: 'Enter' })
    fireEvent.click(screen.getByRole('menuitem', { name: 'Week before' }))
    const weeks = useProgramStore.getState().currentProgram!.weeks
    expect(weeks[1].schedule.Friday).toEqual([])
    expect(weeks[0].schedule[today].map((s) => s.archetype?.name)).toEqual(['Squat day'])
  })

  it('offers its own week from today on, never a day behind the athlete', () => {
    openMenu()
    const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    const before = days.slice(0, days.indexOf(today))
    const items = screen.getAllByRole('menuitem').map((el) => el.textContent)
    expect(before).toEqual(['Monday', 'Tuesday'])
    for (const day of before) expect(items).not.toContain(day)
    for (const day of days.slice(days.indexOf(today) + 1)) expect(items).toContain(day)
  })

  it('does not move a done session at all', () => {
    useProfileStore.setState({ sessionLogs: { [`1-${today}`]: [true] } })
    openMenu()
    expect(screen.queryByText('Move to')).toBeNull()
    expect(screen.queryByText('Next week')).toBeNull()
    expect(screen.queryByRole('button', { name: /Move Squat day to another day/ })).toBeNull()
  })
})

describe('Add a session', () => {
  it('is offered in the header of today and later days, never a day behind', () => {
    render(<WeekOverview weekData={useProgramStore.getState().currentProgram!.weeks[0]} weekIndex={0} />)
    for (const day of ['Monday', 'Tuesday']) {
      expect(screen.queryByRole('button', { name: `Add a session to ${day}` })).toBeNull()
    }
    for (const day of ['Wednesday', 'Thursday', 'Sunday']) {
      expect(screen.getByRole('button', { name: `Add a session to ${day}` })).toBeTruthy()
    }
  })

  it('makes a rest day ahead a button, and leaves one behind as it was', () => {
    render(<WeekOverview weekData={useProgramStore.getState().currentProgram!.weeks[0]} weekIndex={0} />)
    expect(screen.getByRole('button', { name: 'Rest day. Add a session to Thursday' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Rest day. Add a session to Monday' })).toBeNull()
    // Today has a session: its header carries the "+", the card is not a rest day.
    expect(screen.queryByRole('button', { name: 'Rest day. Add a session to Wednesday' })).toBeNull()
  })

  it('reaches every day of next week', () => {
    render(<WeekOverview weekData={useProgramStore.getState().currentProgram!.weeks[1]} weekIndex={1} />)
    expect(screen.getAllByRole('button', { name: /^Add a session to / })).toHaveLength(7)
    expect(screen.getAllByRole('button', { name: /^Rest day\. Add a session to / })).toHaveLength(7)
  })
})
