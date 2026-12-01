// @vitest-environment jsdom
/**
 * The "…" menu's Move to: the week's own days always, a neighbouring week's
 * only for a session that is not done and not behind the athlete.
 */
import { describe, it, expect, afterEach, beforeEach } from 'vitest'
import { render, screen, cleanup, fireEvent } from '@testing-library/react'
import { addDays, format, startOfWeek } from 'date-fns'
import { WeekOverview } from './WeekOverview'
import { useProgramStore } from '@/store/programStore'
import { useProfileStore } from '@/store/profileStore'
import type { GeneratedProgram, Session } from '@/api/types'

afterEach(cleanup)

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
  it('lists next week\'s days with their dates, and moves the session there', () => {
    openMenu()
    expect(screen.getByText('Next week')).toBeTruthy()
    const tuesday = format(addDays(new Date(monday + 'T00:00'), 8), 'd MMM')
    fireEvent.click(screen.getByRole('menuitem', { name: new RegExp(`Tuesday\\s*${tuesday}`) }))
    const weeks = useProgramStore.getState().currentProgram!.weeks
    expect(weeks[0].schedule[today]).toEqual([])
    expect(weeks[1].schedule.Tuesday.map((s) => s.archetype?.name)).toEqual(['Squat day'])
  })

  it('keeps a done session in its week', () => {
    useProfileStore.setState({ sessionLogs: { [`1-${today}`]: [true] } })
    openMenu()
    expect(screen.getAllByRole('menuitem').length).toBeGreaterThan(6)
    expect(screen.queryByText('Next week')).toBeNull()
  })
})
