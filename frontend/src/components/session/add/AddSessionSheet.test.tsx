// @vitest-environment jsdom
/**
 * Adding a session: the library says what fits and why not, a fix changes this
 * session's settings, a described session is written and shown in full — and
 * nothing is saved before Add.
 */
import { describe, it, expect, afterEach, vi, beforeEach } from 'vitest'
import { render, screen, cleanup, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import fixture from '@/mocks/fixtures/add-session.json'
import { AddSessionSheet } from './AddSessionSheet'
import { useProgramStore } from '@/store/programStore'
import type { WeekData } from '@/api/types'

const OPTIONS = fixture.options
const COMPOSED = fixture.composed
const FITS = OPTIONS.sessions.find((s) => s.fits)!
const FIXABLE = OPTIONS.sessions.find((s) => s.reason?.fix)!
const FOUND = { ...COMPOSED.session, generated: undefined, provenance: { package: FITS.package, borrowed: true, label: FITS.packageName },
                archetype: { ...COMPOSED.session.archetype, id: FITS.archetype_id, name: FITS.name } }

let compose = { available: true, reason: null as string | null, daily: 12, remaining: 12 }
const post = vi.fn((url: string, _body?: unknown) => {
  if (url === '/sessions/add-options') return Promise.resolve({ ...OPTIONS, compose })
  if (url === '/sessions/generate') return Promise.resolve(FOUND)
  if (url === '/sessions/compose') return Promise.resolve(COMPOSED)
  if (url === '/manual/sessions') return Promise.resolve({ session: {} })
  return Promise.reject(new Error(url))
})
vi.mock('@/api/client', () => ({
  apiClient: {
    get: vi.fn((url: string) => Promise.resolve(url === '/methods' ? { available: true, reason: null, methods: [], builds: [] } : [])),
    post: (...a: unknown[]) => post(...(a as [string, unknown])),
  },
}))

const week = { week_number: 1, phase: 'base', week_in_phase: 1, schedule: { Friday: [] } } as unknown as WeekData

beforeEach(() => { post.mockClear(); compose = { available: true, reason: null, daily: 12, remaining: 12 } })
afterEach(cleanup)

function wrap(onAdd?: (s: unknown) => void) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={qc}>
    <AddSessionSheet open onOpenChange={() => {}} weekIndex={0} weekData={week} day="Friday" onAdd={onAdd} />
  </QueryClientProvider>)
}
const bodyOf = (url: string, nth = 0) => post.mock.calls.filter((c) => c[0] === url)[nth]?.[1] as Record<string, unknown>

describe('AddSessionSheet', () => {
  it('opens on Describe with the settings from the profile, and asks for the day', async () => {
    wrap()
    expect(await screen.findByRole('tab', { name: 'Describe' })).toBeTruthy()
    expect(screen.getByText('From your profile')).toBeTruthy()
    expect(bodyOf('/sessions/add-options')).toMatchObject({ week_index: 0, day: 'Friday', phase: 'base', overrides: {} })
    expect(screen.getByText(/12 of 12 left today/)).toBeTruthy()
  })

  it('writes a described session and shows it in full before anything is saved', async () => {
    const add = vi.fn()
    useProgramStore.setState({ addSession: add } as never)
    wrap()
    const field = await screen.findByLabelText('What do you want to do?')
    fireEvent.click(screen.getByRole('button', { name: /Write the session/ }))
    expect(screen.getByRole('alert').textContent).toMatch(/Say a little more/)
    expect(bodyOf('/sessions/compose')).toBeUndefined()
    fireEvent.change(field, { target: { value: 'Thirty easy minutes for hips and shoulders' } })
    fireEvent.click(screen.getByRole('button', { name: /Write the session/ }))
    expect(await screen.findByText(COMPOSED.session.archetype.name)).toBeTruthy()
    expect(screen.getByText('Written from your words')).toBeTruthy()
    expect(screen.getByText(COMPOSED.why)).toBeTruthy()
    expect(bodyOf('/sessions/compose')).toMatchObject({ description: 'Thirty easy minutes for hips and shoulders', day: 'Friday' })
    expect(add).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Add session' }))
    expect(add).toHaveBeenCalledWith(0, 'Friday', expect.objectContaining({ added: true, generated: expect.anything() }))
  })

  it('Another and Change it send the last draft back; Keep saves it to My sessions', async () => {
    wrap()
    fireEvent.change(await screen.findByLabelText('What do you want to do?'), { target: { value: 'Easy hips and shoulders please' } })
    fireEvent.click(screen.getByRole('button', { name: /Write the session/ }))
    fireEvent.click(await screen.findByRole('button', { name: 'Another' }))
    await waitFor(() => expect(bodyOf('/sessions/compose', 1)).toBeTruthy())
    expect(bodyOf('/sessions/compose', 1).previous).toEqual({ draft: COMPOSED.draft })
    fireEvent.click(await screen.findByRole('button', { name: 'Change it' }))
    fireEvent.change(screen.getByLabelText('What should change?'), { target: { value: 'no swings' } })
    fireEvent.click(screen.getByRole('button', { name: 'Write it again' }))
    await waitFor(() => expect(bodyOf('/sessions/compose', 2)).toBeTruthy())
    expect(bodyOf('/sessions/compose', 2).previous).toEqual({ draft: COMPOSED.draft, feedback: 'no swings' })
    fireEvent.click(await screen.findByRole('button', { name: 'Keep in My sessions' }))
    expect(await screen.findByRole('button', { name: /Kept in My sessions/ })).toBeTruthy()
    expect(bodyOf('/manual/sessions')).toEqual({ session: COMPOSED.draft })
  })

  it('lists what fits; the rest says why, and its fix changes this session only', async () => {
    wrap()
    fireEvent.mouseDown(await screen.findByRole('tab', { name: 'Library' }))
    expect(await screen.findByText(FITS.name)).toBeTruthy()
    expect(screen.queryByText(FIXABLE.name)).toBeNull()
    fireEvent.click(screen.getByRole('switch', { name: 'Only what fits' }))
    expect(screen.getByText(FIXABLE.name)).toBeTruthy()
    expect(screen.getAllByText(FIXABLE.reason!.text).length).toBeGreaterThan(0)
    fireEvent.click(screen.getAllByRole('button', { name: FIXABLE.reason!.fix!.text })[0])
    await waitFor(() => expect(bodyOf('/sessions/add-options', 1)).toBeTruthy())
    const equipment = (bodyOf('/sessions/add-options', 1).overrides as { equipment: string[] }).equipment
    expect(equipment).toEqual([...OPTIONS.constraints.equipment, ...FIXABLE.reason!.fix!.patch.equipment_add])
  })

  it('a picked session is filled on the sheet\'s settings and goes to a draft when one is given', async () => {
    const onAdd = vi.fn()
    wrap(onAdd)
    fireEvent.mouseDown(await screen.findByRole('tab', { name: 'Library' }))
    fireEvent.click((await screen.findByText(FITS.name)).closest('button')!)
    expect(await screen.findByRole('button', { name: 'Add session' })).toBeTruthy()
    expect(bodyOf('/sessions/generate')).toMatchObject({
      add: true, archetype_id: FITS.archetype_id, modality: FITS.modality, constraints: OPTIONS.constraints })
    expect(screen.getByText(new RegExp(`via ${FITS.packageName!.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')}`))).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Add session' }))
    expect(onAdd).toHaveBeenCalledWith(expect.objectContaining({ modality: FOUND.modality }))
  })

  it('offers only the library where describing is not turned on, and says when today\'s are used', async () => {
    compose = { available: false, reason: 'not_enabled', daily: 12, remaining: 0 }
    wrap()
    expect(await screen.findByText(FITS.name)).toBeTruthy()
    expect(screen.queryByRole('tab', { name: 'Describe' })).toBeNull()
    cleanup()
    compose = { available: false, reason: 'daily_limit', daily: 12, remaining: 0 }
    wrap()
    expect((await screen.findByRole('alert')).textContent).toMatch(/used today's described sessions/)
    expect((screen.getByRole('button', { name: /Write the session/ }) as HTMLButtonElement).disabled).toBe(true)
  })
})
