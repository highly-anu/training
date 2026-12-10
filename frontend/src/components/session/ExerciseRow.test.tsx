// @vitest-environment jsdom
/**
 * The session row must offer a logger for every slot type that has a currency,
 * not only sets × reps. OutcomeLogger was written for rounds, minutes and km
 * and then never mounted — ExerciseRow rendered a logger only when
 * `load.sets > 0`, so every rounds/duration/distance analytics primitive had
 * zero coverage by construction. This pins the dispatch.
 */
import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, screen, cleanup, fireEvent } from '@testing-library/react'
import { useBioStore } from '@/store/bioStore'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ExerciseRow } from '@/components/session/ExerciseRow'
import type { ExerciseAssignment } from '@/api/types'

vi.mock('@/api/client', () => ({
  apiClient: {
    get: vi.fn().mockResolvedValue(null),
    post: vi.fn().mockResolvedValue(null),
    put: vi.fn().mockResolvedValue(null),
    delete: vi.fn().mockResolvedValue(null),
  },
}))

function renderRow(assignment: Record<string, unknown>) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } })
  return render(
    <QueryClientProvider client={qc}>
      <ExerciseRow assignment={assignment as unknown as ExerciseAssignment} index={0} sessionKey="1-Monday-0" />
    </QueryClientProvider>,
  )
}

afterEach(cleanup)

describe('ExerciseRow logger dispatch', () => {
  it('offers minutes and km for a time_domain slot', () => {
    renderRow({
      exercise: { id: 'zone2_run', name: 'Zone 2 Run', category: 'aerobic' },
      load: { time_minutes: 45 },
      slot_type: 'time_domain',
    })
    expect(screen.getByLabelText('Min for zone2_run')).toBeInTheDocument()
    expect(screen.getByLabelText('km for zone2_run')).toBeInTheDocument()
  })

  it('offers rounds for an amrap slot', () => {
    renderRow({
      exercise: { id: 'cindy', name: 'Cindy', category: 'conditioning' },
      load: { time_minutes: 20 },
      slot_type: 'amrap',
    })
    expect(screen.getByLabelText('Rounds for cindy')).toBeInTheDocument()
  })

  it('keeps the set logger, and no outcome inputs, for sets × reps', () => {
    renderRow({
      exercise: { id: 'squat', name: 'Squat', category: 'barbell' },
      load: { sets: 3, reps: 5 },
      slot_type: 'sets_reps',
    })
    expect(screen.queryByLabelText('Log outcome')).toBeNull()
  })

  it('logs reps beside minutes for a kettlebell in a timed slot — cadence is reps per minute', () => {
    renderRow({
      exercise: { id: 'kb_jerk_single', name: 'KB Jerk', category: 'kettlebell', movement_patterns: ['vertical_push', 'ballistic'] },
      load: { duration_minutes: 6 },
      slot_type: 'time_domain',
    })
    expect(screen.getByLabelText('Min for kb_jerk_single')).toBeInTheDocument()
    expect(screen.getByLabelText('Reps for kb_jerk_single')).toBeInTheDocument()
    expect(screen.queryByLabelText('km for kb_jerk_single')).toBeNull()
  })

  it('logs a hold in seconds for an isometric in a skill-practice slot', () => {
    renderRow({
      exercise: { id: 'handstand_hold', name: 'Handstand Hold', category: 'bodyweight', movement_patterns: ['isometric'] },
      load: { duration_minutes: 10 },
      slot_type: 'skill_practice',
    })
    const input = screen.getByLabelText('Hold s for handstand_hold')
    fireEvent.change(input, { target: { value: '35' } })
    fireEvent.blur(input)
    const set0 = useBioStore.getState().sessionPerformanceLogs['1-Monday-0']?.exercises.handstand_hold?.sets[0]
    expect(set0?.durationSeconds).toBe(35)
    expect(set0?.completed).toBe(true)
  })

  it('logs seconds per set for an isometric practised in sets (Ido\'s ladders prescribe sets: 3)', () => {
    renderRow({
      exercise: { id: 'tuck_sit', name: 'Tuck Sit', category: 'skill', movement_patterns: ['isometric'] },
      load: { sets: 3, duration_minutes: 10 },
      slot_type: 'skill_practice',
    })
    fireEvent.click(screen.getByLabelText('Log set details'))
    expect(screen.getByText('Sec')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Seconds for set 1'), { target: { value: '20' } })
    const set0 = useBioStore.getState().sessionPerformanceLogs['1-Monday-0']?.exercises.tuck_sit?.sets[0]
    expect(set0?.durationSeconds).toBe(20)
  })

  it('ticks a skill clean, and only skills offer it', () => {
    renderRow({
      exercise: { id: 'balance_frog_stance', name: 'Frog Stance', category: 'skill', movement_patterns: ['isometric'] },
      load: { sets: 3, duration_minutes: 10 },
      slot_type: 'skill_practice',
    })
    fireEvent.click(screen.getByLabelText('Clean: balance_frog_stance'))
    expect(useBioStore.getState().sessionPerformanceLogs['1-Monday-0']?.exercises.balance_frog_stance?.clean).toBe(true)
    cleanup()
    renderRow({ exercise: { id: 'squat', name: 'Squat', category: 'barbell' }, load: { sets: 3, reps: 5 }, slot_type: 'sets_reps' })
    expect(screen.queryByLabelText('Clean: squat')).toBeNull()
  })

  it('logs seconds, not reps, per set of a static hold', () => {
    renderRow({
      exercise: { id: 'copenhagen', name: 'Copenhagen Plank', category: 'rehab', movement_patterns: ['isometric'] },
      load: { sets: 3, hold_seconds: 30 },
      slot_type: 'static_hold',
    })
    fireEvent.click(screen.getByLabelText('Log set details'))
    expect(screen.getByText('Sec')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText('Seconds for set 1'), { target: { value: '40' } })
    const set0 = useBioStore.getState().sessionPerformanceLogs['1-Monday-0']?.exercises.copenhagen?.sets[0]
    expect(set0?.durationSeconds).toBe(40)
    expect(set0?.repsActual).toBeUndefined()
  })

  it('logs a station of max reps a round in rounds of blocks, each round its own set', () => {
    useBioStore.setState({ sessionPerformanceLogs: {} })
    renderRow({
      exercise: { id: 'wall_ball', name: 'Wall ball', category: 'conditioning' },
      load: { time_minutes: 1, duration_minutes: 1, max_reps: true, repeat: { id: 'b2', rounds: 3, rest_sec: 60 } },
      slot_type: 'amrap',
    })
    expect(screen.queryByLabelText('Rounds for wall_ball')).toBeNull()
    for (const k of [1, 2, 3]) expect(screen.getByLabelText(`Reps, round ${k}, for wall_ball`)).toBeInTheDocument()
    const second = screen.getByLabelText('Reps, round 2, for wall_ball')
    fireEvent.change(second, { target: { value: '17' } })
    fireEvent.blur(second)
    const first = screen.getByLabelText('Reps, round 1, for wall_ball')
    fireEvent.change(first, { target: { value: '20' } })
    fireEvent.blur(first)
    const sets = useBioStore.getState().sessionPerformanceLogs['1-Monday-0'].exercises.wall_ball.sets
    expect(sets.map((x) => [x.setIndex, x.repsActual])).toEqual([[0, 20], [1, 17]])
  })

  it('gives sets in rounds of blocks a set a round', () => {
    renderRow({
      exercise: { id: 'push_press', name: 'Push press', category: 'barbell' },
      load: { sets: 1, reps: 10, repeat: { id: 'b2', rounds: 3 } },
      slot_type: 'sets_reps',
    })
    expect(screen.getAllByRole('button', { name: /^Set \d+ pending$/ })).toHaveLength(3)
  })

  it('logs nothing for a slot with no currency', () => {
    renderRow({
      exercise: { id: 'cat_cow', name: 'Cat Cow', category: 'mobility' },
      load: {},
      slot_type: 'mobility_flow',
    })
    expect(screen.queryByLabelText('Log outcome')).toBeNull()
  })

  it('records module quality, actual bell and effort without losing completed rounds', () => {
    renderRow({ exercise: { id: 'swing', name: 'Swing', category: 'kettlebell' },
      slot_type: 'emom', load: { module_id: 'swing', advances_module: true, conditional: true,
        target_rounds: 10, reps_per_round: 6, time_minutes: 10, work_sec: 60 } })
    const rounds = screen.getByLabelText('Rounds for swing')
    fireEvent.change(rounds, { target: { value: '10' } })
    fireEvent.blur(rounds)
    const bell = screen.getByLabelText('Bell kg for swing')
    fireEvent.change(bell, { target: { value: '16' } })
    fireEvent.blur(bell)
    const effort = screen.getByLabelText('RPE for swing')
    fireEvent.change(effort, { target: { value: '6' } })
    fireEvent.blur(effort)
    fireEvent.click(screen.getByLabelText('Clean: swing'))
    const logged = useBioStore.getState().sessionPerformanceLogs['1-Monday-0']?.exercises.swing
    expect(logged).toMatchObject({ rounds: 10, weightKg: 16, rpe: 6, clean: true })
    expect(screen.getByText(/Forecast: advance only after/)).toBeInTheDocument()
    expect(screen.getByText(/6 reps \/ round/)).toBeInTheDocument()
  })
})
