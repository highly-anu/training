// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, act, waitFor, fireEvent, cleanup } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import type { GeneratedProgram } from '@/api/types'
import type { TemporaryChangePreview } from '@/api/temporaryChanges'

const preview = vi.fn()
const apply = vi.fn()
const end = vi.fn()
const move = vi.fn()
vi.mock('@/api/temporaryChanges', () => ({
  previewTemporaryChange: (...a: unknown[]) => preview(...a),
  applyTemporaryChange: (...a: unknown[]) => apply(...a),
  endTemporaryChange: (...a: unknown[]) => end(...a),
  moveTemporaryChange: (...a: unknown[]) => move(...a),
}))

import { TemporaryChangeSheet } from './TemporaryChangeSheet'
import { TemporaryChangeBanner } from './TemporaryChangeBanner'
import { useProgramStore } from '@/store/programStore'

const program = {
  constraints: { equipment: ['kettlebell'], injury_flags: [], days_per_week: 4, session_time_minutes: 60 },
  weeks: [],
} as unknown as GeneratedProgram

const doc: TemporaryChangePreview = {
  change: { id: 't1', from: '2026-12-02', until: '2026-12-15' },
  window: { from: '2026-12-02', until: '2026-12-15', words: 'until 15 Dec' },
  affected: true,
  sessions: { total: 6, changed: 1, unfit: 1 },
  changes: [{ key: '2-Monday-0', day: 'Monday', date: '2026-12-07', before: 'Fran', after: 'Helen', change: 'session' }],
  unfit: [{ key: '2-Wednesday-0', day: 'Wednesday', date: '2026-12-09', name: 'Swing Practice',
            reason: 'Needs kettlebell, which you will not have.', canKeep: false,
            alternatives: [{ archetype_id: 'floreio', name: 'Floreio', minutes: 35 }] }],
  needsChoices: ['2-Wednesday-0'],
  refused: false,
  after: 'kept',
  afterText: 'The days after the period stay as planned.',
  text: '3 days a week · until 15 Dec',
}

function wrap(ui: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>)
}

afterEach(cleanup)

beforeEach(() => {
  preview.mockReset(); apply.mockReset(); end.mockReset(); move.mockReset()
  useProgramStore.setState({ currentProgram: null })
})

describe('TemporaryChangeSheet', () => {
  it('previews only once something differs, and applies only once every session has an answer', async () => {
    preview.mockResolvedValue(doc)
    apply.mockResolvedValue(undefined)
    const onOpenChange = vi.fn()
    wrap(<TemporaryChangeSheet open onOpenChange={onOpenChange} program={program} />)

    const previewButton = screen.getByRole('button', { name: 'Preview the period' }) as HTMLButtonElement
    expect(previewButton.disabled).toBe(true)
    fireEvent.click(screen.getByLabelText('Less: Training days a week'))
    expect(previewButton.disabled).toBe(false)
    await act(async () => { fireEvent.click(previewButton) })
    expect(preview).toHaveBeenCalledWith({ weeks: 2, changes: { days_per_week: 3 } })

    expect(await screen.findByText('3 days a week · until 15 Dec')).toBeTruthy()
    expect(screen.getByText('1 of 6 sessions change · 1 cannot run as written')).toBeTruthy()
    expect(screen.getByText('Needs kettlebell, which you will not have.')).toBeTruthy()
    expect(screen.getByText('Instead of Fran')).toBeTruthy()
    const applyButton = screen.getByRole('button', { name: 'Apply until 15 Dec' }) as HTMLButtonElement
    expect(applyButton.disabled).toBe(true)
    expect(apply).not.toHaveBeenCalled()
  })

  it('says why a preview was refused', async () => {
    preview.mockRejectedValue(Object.assign(new Error('Another temporary change covers part of this period. End it first.'),
                                            { status: 409 }))
    wrap(<TemporaryChangeSheet open onOpenChange={() => {}} program={program} />)
    fireEvent.click(screen.getByLabelText('Less: Training days a week'))
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Preview the period' })) })
    expect((await screen.findByRole('alert')).textContent).toMatch(/Another temporary change/)
  })
})

describe('TemporaryChangeBanner', () => {
  it('draws nothing without a live change', () => {
    const { container } = wrap(<TemporaryChangeBanner />)
    expect(container.textContent).toBe('')
  })

  it('shows the server\'s line, and ends the change only after asking', async () => {
    end.mockResolvedValue(undefined)
    useProgramStore.setState({ currentProgram: { ...program, temporary_changes: [
      { id: 't1', from: '2026-12-02', until: '2026-12-15', text: 'Kettlebell only · until 15 Dec', active: true },
    ] } as GeneratedProgram })
    wrap(<TemporaryChangeBanner />)
    expect(screen.getByText('Kettlebell only · until 15 Dec')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'End now' }))
    expect(end).not.toHaveBeenCalled()
    const confirm = (await screen.findAllByRole('button', { name: 'End now' })).at(-1)!
    await act(async () => { fireEvent.click(confirm) })
    await waitFor(() => expect(end).toHaveBeenCalledWith('t1'))
  })

  it('moves the end date', async () => {
    move.mockResolvedValue(undefined)
    useProgramStore.setState({ currentProgram: { ...program, temporary_changes: [
      { id: 't1', from: '2026-12-02', until: '2026-12-15', text: 'Kettlebell only · until 15 Dec', active: true },
    ] } as GeneratedProgram })
    wrap(<TemporaryChangeBanner />)
    fireEvent.click(screen.getByRole('button', { name: 'Change end' }))
    fireEvent.change(screen.getByLabelText('Ends'), { target: { value: '2026-12-20' } })
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Save' })) })
    expect(move).toHaveBeenCalledWith('t1', '2026-12-20')
    fireEvent.click(screen.getByRole('button', { name: 'Change end' }))
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Keep it until I end it' })) })
    expect(move).toHaveBeenCalledWith('t1', null)
  })
})
