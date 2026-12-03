// @vitest-environment jsdom
/**
 * Log ▸ Linking, session by session: a suggestion's Link confirms it, Unlink
 * sets the workout aside, a session's picker links across days, a day with no
 * session is not listed, and a linked session's day shows no other workout —
 * though the picker still offers it.
 */
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { render, screen, cleanup, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { LinkingTab } from '@/components/log/LinkingTab'
import { buildLinkingDays } from '@/lib/linking'
import { useBioStore } from '@/store/bioStore'
import type { GeneratedProgram, ImportedWorkout, PlannedSession } from '@/api/types'

vi.mock('@/api/client', () => ({
  apiClient: {
    get: vi.fn().mockResolvedValue(null),
    post: vi.fn().mockResolvedValue(null),
    put: vi.fn().mockResolvedValue(null),
    delete: vi.fn().mockResolvedValue(null),
  },
}))

const program = {
  weeks: [{
    week_number: 1,
    schedule: {
      Monday: [{ modality: 'aerobic_base', archetype: { name: 'Zone 2', duration_estimate_minutes: 45 }, exercises: [] }],
      Wednesday: [{ modality: 'max_strength', archetype: { name: 'Heavy Day', duration_estimate_minutes: 60 }, exercises: [] }],
    },
  }],
} as unknown as GeneratedProgram

const workout = (id: string, date: string, modality: string, minutes: number, activityType: string): ImportedWorkout => ({
  id, source: 'garmin', date, startTime: `${date}T07:00:00Z`, endTime: `${date}T08:00:00Z`,
  durationMinutes: minutes, activityType,
  inferredModalityId: modality as ImportedWorkout['inferredModalityId'], heartRate: {}, rawData: {},
})

const run = workout('run', '2026-10-05', 'aerobic_base', 44, 'Running')
const lift = workout('lift', '2026-10-06', 'max_strength', 58, 'Strength')

const oldRide = workout('ride', '2026-09-30', 'aerobic_base', 50, 'Cycling')
const oldSession: PlannedSession = {
  sessionUid: 'old:w0-Wednesday-0', programVersionId: 'old', date: '2026-09-30', weekIndex: 0, weekNumber: 1,
  dayName: 'Wednesday', sessionIndex: 0, sessionKey: '1-Wednesday-0', modality: 'aerobic_base',
  archetypeId: null, archetypeName: 'Old Long Ride', durationMinutes: 50, phase: null, isDeload: false,
}

function renderTab(matches = useBioStore.getState().workoutMatches) {
  const days = buildLinkingDays({
    workouts: [run, lift, oldRide], matches, pending: [], program,
    programStartDate: '2026-10-05', programVersionId: 'cur', history: [oldSession], today: '2026-10-07',
  })
  return render(<MemoryRouter><LinkingTab days={days} hasProgram onImport={() => {}} /></MemoryRouter>)
}

let confirmMatch: ReturnType<typeof vi.fn<(workoutId: string, sessionKey: string) => void>>
let rejectMatch: ReturnType<typeof vi.fn<(workoutId: string) => void>>

beforeEach(() => {
  confirmMatch = vi.fn<(workoutId: string, sessionKey: string) => void>()
  rejectMatch = vi.fn<(workoutId: string) => void>()
  useBioStore.setState({ workoutMatches: [], pendingMatches: [], sessionPerformanceLogs: {}, confirmMatch, rejectMatch })
})
afterEach(cleanup)

const monday = () => screen.getByRole('region', { name: 'Mon, Oct 5' })

describe('LinkingTab', () => {
  it('links a same-day suggestion', () => {
    renderTab()
    fireEvent.click(screen.getByRole('button', { name: 'Link Running to Zone 2' }))
    expect(confirmMatch).toHaveBeenCalledWith('run', '1-Monday-0', { sessionUid: 'cur:w0-Monday-0', markComplete: true })
  })

  it('lists only days with a session, and no workout as a row of its own', () => {
    renderTab()
    fireEvent.click(screen.getByRole('button', { name: /All days/ }))
    // Tuesday has a recording and no session.
    expect(screen.queryByRole('region', { name: 'Tue, Oct 6' })).toBeNull()
    expect(screen.queryByText('Strength')).toBeNull()
    expect(screen.getByRole('region', { name: 'Wed, Oct 7' })).toBeTruthy()
  })

  it('links across days from the session’s picker', () => {
    renderTab()
    fireEvent.click(screen.getByRole('button', { name: /All days/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Link a workout to Heavy Day' }))
    fireEvent.click(screen.getByRole('button', { name: 'Link Strength to Heavy Day' }))
    expect(confirmMatch).toHaveBeenCalledWith('lift', '1-Wednesday-0', { sessionUid: 'cur:w0-Wednesday-0', markComplete: true })
    expect(rejectMatch).not.toHaveBeenCalled()
  })

  it('links into an earlier program by its uid, leaving completion alone', () => {
    renderTab()
    // The ride's same-day suggestion: a bike session with no equipment on record is only suggested.
    fireEvent.click(screen.getByRole('button', { name: 'Link Cycling to Old Long Ride' }))
    expect(confirmMatch).toHaveBeenCalledWith('ride', '1-Wednesday-0', { sessionUid: 'old:w0-Wednesday-0', markComplete: false })
  })

  it('unlinks a link, shown once on the session’s day', () => {
    renderTab([{ importedWorkoutId: 'lift', sessionKey: '1-Wednesday-0', matchConfidence: 'manual', matchedAt: '' }])
    fireEvent.click(screen.getByRole('button', { name: /All days/ }))
    const unlink = screen.getAllByRole('button', { name: 'Unlink Strength from Heavy Day' })
    expect(unlink).toHaveLength(1)
    fireEvent.click(unlink[0])
    expect(rejectMatch).toHaveBeenCalledWith('lift')
  })

  it('hides the day’s other workout once the session is linked, and still offers it', () => {
    const jog = workout('jog', '2026-10-05', 'aerobic_base', 20, 'Walking')
    const matches = [{ importedWorkoutId: 'run', sessionKey: '1-Monday-0', matchConfidence: 'manual' as const, matchedAt: '' }]
    const days = buildLinkingDays({
      workouts: [run, jog], matches, pending: [], program,
      programStartDate: '2026-10-05', programVersionId: 'cur', today: '2026-10-07',
    })
    render(<MemoryRouter><LinkingTab days={days} hasProgram onImport={() => {}} /></MemoryRouter>)
    fireEvent.click(screen.getByRole('button', { name: /All days/ }))
    expect(monday().textContent).toContain('Running')
    expect(monday().textContent).not.toContain('Walking')

    fireEvent.click(screen.getByRole('button', { name: 'Link a different workout to Zone 2' }))
    fireEvent.click(screen.getByRole('button', { name: 'Link Walking to Zone 2' }))
    // The workout the session held is set aside, then the new one linked.
    expect(rejectMatch).toHaveBeenCalledWith('run')
    expect(confirmMatch).toHaveBeenCalledWith('jog', '1-Monday-0', { sessionUid: 'cur:w0-Monday-0', markComplete: true })
  })
})
