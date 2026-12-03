// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import sessionsFixture from '@/mocks/fixtures/manual-sessions.json'
import tracksFixture from '@/mocks/fixtures/manual-tracks.json'
import { useProgramBuilderStore } from '@/store/programBuilderStore'
import { usePreviewStore } from '@/store/previewStore'
import { placeSession } from '@/lib/programBuilder'
import { TipProvider } from '@/components/shared/Tip'
import { ProgramBuilderPanel } from './ProgramBuilderPanel'

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn() }))
vi.mock('@/api/client', () => ({ apiClient: api }))

const [first, second] = sessionsFixture.list.sessions
const saved = tracksFixture.list.tracks[0]

function Where() {
  const at = useLocation()
  return <p data-testid="where">{at.pathname}{at.search}</p>
}

function mount(node: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/dev?tab=program']}>
        <TipProvider>
          <Routes>
            <Route path="/dev" element={node} />
            <Route path="*" element={<Where />} />
          </Routes>
        </TipProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const LIBRARY = [
  { id: 'cf_fran', name: 'Fran', modality: 'mixed_modal_conditioning', _package: 'crossfit', duration_estimate_minutes: 20,
    blocks: [{ id: 'fran', stage: 'main', stageLabel: 'Main work', movements: [{ role: 'fran', name: 'Thruster', exercises: [] }] }] },
  { id: 'kb_snatch', name: 'Snatch practice', modality: 'power', _package: 'wildman_kettlebell', duration_estimate_minutes: 30 },
  // The athlete's own package is theirs already: never listed twice.
  { id: first.id, name: first.name, modality: first.modality, _package: sessionsFixture.list.packageId, duration_estimate_minutes: 40 },
]
const METHODS = [{ id: 'crossfit', name: 'CrossFit' }, { id: 'wildman_kettlebell', name: 'Wildman Kettlebell' }]

beforeEach(() => {
  useProgramBuilderStore.getState().reset()
  usePreviewStore.getState().clear()
  api.get.mockImplementation((url: string) => Promise.resolve(
    url === '/manual/sessions' ? sessionsFixture.list : url === '/manual/tracks' ? tracksFixture.list
      : url === '/archetypes' ? LIBRARY : url === '/philosophies' ? METHODS : {}))
  api.post.mockImplementation((url: string) => Promise.resolve(
    url === '/manual/tracks/preview' ? tracksFixture.preview
      : url === '/programs/generate' ? { validation: { feasible: true }, weeks: [{ schedule: {} }] }
        : { track: saved }))
  api.put.mockResolvedValue({ track: saved })
  api.delete.mockResolvedValue({ removed: true })
})
afterEach(() => { cleanup(); vi.clearAllMocks() })

const cell = (day: string, week = 1) => screen.getByRole('group', { name: `${day}, week ${week}` })
const field = (day: string, week = 1) => screen.getByRole('combobox', { name: `Add a session to week ${week}, ${day}` }) as HTMLInputElement
/** The builder is drawn: its shelf stays put away until asked for. */
const ready = () => screen.findByRole('button', { name: 'Browse sessions' })
async function openShelf() {
  fireEvent.click(await ready())
  return screen.getByRole('region', { name: 'Your sessions' })
}

describe('Dev Lab ▸ Program builder', () => {
  it('starts without the shelf; opened, the focus is in its search, and Escape puts it away', async () => {
    mount(<ProgramBuilderPanel />)
    const browse = await ready()
    expect(browse.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByRole('region', { name: 'Your sessions' })).toBeNull()
    fireEvent.click(browse)
    const search = screen.getByRole('searchbox', { name: 'Search all sessions' })
    expect(document.activeElement).toBe(search)
    expect(browse.getAttribute('aria-expanded')).toBe('true')
    fireEvent.change(search, { target: { value: 'fran' } })
    fireEvent.keyDown(search, { key: 'Escape' })
    expect((search as HTMLInputElement).value).toBe('')
    fireEvent.keyDown(search, { key: 'Escape' })
    expect(screen.queryByRole('region', { name: 'Your sessions' })).toBeNull()
    expect(document.activeElement).toBe(browse)
  })

  it('finds a session as a day is typed into, places it with Enter, and moves on when the day is full', async () => {
    mount(<ProgramBuilderPanel />)
    await ready()
    await waitFor(() => expect(api.get.mock.calls.some(([url]) => url === '/archetypes')).toBe(true))
    const monday = field('Monday')
    monday.focus()
    expect(screen.queryByRole('listbox')).toBeNull()
    fireEvent.change(monday, { target: { value: 'fra' } })
    const options = within(await screen.findByRole('listbox')).getAllByRole('option')
    expect(options.map((o) => o.textContent)).toEqual(['FranCrossFit · 20 min'])
    fireEvent.keyDown(monday, { key: 'Enter' })
    expect(within(cell('Monday')).getByText('Fran')).toBeTruthy()
    expect(screen.queryByRole('listbox')).toBeNull()
    // The day has room for one more: the field is still where the typing goes.
    expect(document.activeElement).toBe(field('Monday'))
    expect(field('Monday').value).toBe('')
    fireEvent.change(field('Monday'), { target: { value: first.name.slice(0, 4) } })
    const list = () => within(screen.getByRole('listbox')).getAllByRole('option')
    const next = within(await screen.findByRole('listbox')).getAllByRole('option')
    expect(next[0].textContent).toContain(first.name)
    expect(next[0].getAttribute('aria-selected')).toBe('true')
    if (next.length > 1) {
      fireEvent.keyDown(field('Monday'), { key: 'ArrowDown' })
      expect(list()[1].getAttribute('aria-selected')).toBe('true')
      fireEvent.keyDown(field('Monday'), { key: 'ArrowUp' })
    }
    fireEvent.keyDown(field('Monday'), { key: 'Enter' })
    expect(within(cell('Monday')).getByText(/One session of both/)).toBeTruthy()
    // Full: no field left on Monday, so the focus is on Tuesday's.
    await waitFor(() => expect(document.activeElement).toBe(field('Tuesday')))
  })

  it('says when nothing matches, and Escape closes the list, then empties the field', async () => {
    mount(<ProgramBuilderPanel />)
    await ready()
    const monday = field('Monday')
    monday.focus()
    fireEvent.change(monday, { target: { value: 'zzzz' } })
    expect(await screen.findByText('No session matches. Try fewer words.')).toBeTruthy()
    fireEvent.keyDown(monday, { key: 'Escape' })
    expect(screen.queryByText('No session matches. Try fewer words.')).toBeNull()
    expect(monday.value).toBe('zzzz')
    fireEvent.keyDown(monday, { key: 'Escape' })
    expect(monday.value).toBe('')
  })

  it('from an empty field, the arrow keys move between days and Backspace takes the last session off', async () => {
    const store = useProgramBuilderStore.getState()
    const p = store.draft.phases[0].uid
    store.edit((d) => placeSession(placeSession(d, p, { week: 0, day: 1 }, first.id), p, { week: 0, day: 1 }, second.id))
    mount(<ProgramBuilderPanel />)
    await ready()
    fireEvent.click(screen.getByRole('button', { name: /Add week/ }))
    await waitFor(() => expect(document.activeElement).toBe(field('Monday', 2)))
    fireEvent.keyDown(field('Monday', 2), { key: 'ArrowUp' })
    expect(document.activeElement).toBe(field('Monday'))
    // Tuesday is full and has no field: right of Monday is Wednesday.
    fireEvent.keyDown(field('Monday'), { key: 'ArrowRight' })
    expect(document.activeElement).toBe(field('Wednesday'))
    fireEvent.keyDown(field('Wednesday'), { key: 'ArrowLeft' })
    expect(document.activeElement).toBe(field('Monday'))
    // Removing from the full day by its menu's twin: the field comes back, focused.
    store.edit((d) => placeSession(d, p, { week: 0, day: 0 }, first.id))
    await waitFor(() => expect(within(cell('Monday')).getByText(first.name)).toBeTruthy())
    fireEvent.keyDown(field('Monday'), { key: 'Backspace' })
    await waitFor(() => expect(within(cell('Monday')).getByText('Rest')).toBeTruthy())
    expect(document.activeElement).toBe(field('Monday'))
  })

  it('keeps a day to few tab stops, and saves with ⌘/Ctrl+Enter from any field', async () => {
    const store = useProgramBuilderStore.getState()
    store.edit((d) => ({ ...placeSession(d, d.phases[0].uid, { week: 0, day: 0 }, first.id), name: 'Block' }))
    mount(<ProgramBuilderPanel />)
    await ready()
    const stops = [...cell('Monday').querySelectorAll<HTMLElement>('input, button')].filter((el) => el.tabIndex >= 0)
    expect(stops[0]).toBe(field('Monday'))
    expect(stops).toHaveLength(3)
    expect(cell('Tuesday').querySelectorAll('input, button')).toHaveLength(1)
    fireEvent.keyDown(screen.getByPlaceholderText('Strength block'), { key: 'Enter' })
    await waitFor(() => expect(document.activeElement).toBe(field('Monday')))
    fireEvent.keyDown(field('Wednesday'), { key: 'Enter', ctrlKey: true })
    await waitFor(() => expect(api.post.mock.calls.some(([url]) => url === '/manual/tracks')).toBe(true))
  })

  it('lists the saved sessions to lay out', async () => {
    mount(<ProgramBuilderPanel />)
    const shelf = await openShelf()
    expect(within(shelf).getByText(first.name)).toBeTruthy()
    expect(within(shelf).getByText(second.name)).toBeTruthy()
  })

  it('offers every other session, by name, method or movement, and links the athlete\'s own to the session builder', async () => {
    mount(<ProgramBuilderPanel />)
    await openShelf()
    const all = screen.getByRole('region', { name: 'All sessions' })
    expect(await within(all).findByText('Fran')).toBeTruthy()
    expect(within(all).getByText('CrossFit · 20 min')).toBeTruthy()
    expect(within(all).queryByText(first.name)).toBeNull()
    fireEvent.change(within(all).getByLabelText('Search all sessions'), { target: { value: 'thruster' } })
    await waitFor(() => expect(within(all).queryByText('Snatch practice')).toBeNull())
    expect(within(all).getByText('Fran')).toBeTruthy()
    fireEvent.change(within(all).getByLabelText('Search all sessions'), { target: { value: '' } })
    fireEvent.change(within(all).getByLabelText('Method'), { target: { value: 'wildman_kettlebell' } })
    await waitFor(() => expect(within(all).queryByText('Fran')).toBeNull())
    const own = screen.getByRole('region', { name: 'Your sessions' })
    expect(within(own).getByRole('link', { name: `Edit ${first.name}` }).getAttribute('href'))
      .toBe(`/dev?tab=session&edit=${encodeURIComponent(first.id)}`)
    expect(within(all).queryByRole('link', { name: /^Edit/ })).toBeNull()
  })

  it('with no session of the athlete\'s own, a program is still built from the others', async () => {
    api.get.mockImplementation((url: string) => Promise.resolve(
      url === '/manual/sessions' ? { ...sessionsFixture.list, sessions: [] } : url === '/manual/tracks' ? { ...tracksFixture.list, tracks: [] }
        : url === '/archetypes' ? LIBRARY : url === '/philosophies' ? METHODS : {}))
    const store = useProgramBuilderStore.getState()
    store.edit((d) => ({ ...placeSession(d, d.phases[0].uid, { week: 0, day: 2 }, 'cf_fran'), name: 'Borrowed' }))
    mount(<ProgramBuilderPanel />)
    expect(await within(await openShelf()).findByText(/None of your own yet/)).toBeTruthy()
    const wednesday = cell('Wednesday')
    expect(await within(wednesday).findByText('Fran')).toBeTruthy()
    expect(within(wednesday).getByText(/20 min · CrossFit/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Save program' }))
    await waitFor(() => expect(api.post.mock.calls.some(([url]) => url === '/manual/tracks')).toBe(true))
    const [, body] = api.post.mock.calls.find(([url]) => url === '/manual/tracks')!
    expect(body.track.phases[0].template[0][2]).toEqual({ sessions: ['cf_fran'] })
  })

  it('draws the draft: a day of two sessions is one session of both, a light day says so', async () => {
    const store = useProgramBuilderStore.getState()
    const p = store.draft.phases[0].uid
    store.edit((d) => placeSession(placeSession(d, p, { week: 0, day: 0 }, first.id), p, { week: 0, day: 0 }, second.id))
    mount(<ProgramBuilderPanel />)
    await ready()
    const monday = cell('Monday')
    expect(within(monday).getByText(first.name)).toBeTruthy()
    expect(within(monday).getByText(/One session of both/)).toBeTruthy()
    expect(within(monday).queryByRole('combobox', { name: /Add a session to/ })).toBeNull()
    fireEvent.click(within(monday).getByRole('button', { name: 'Light day, week 1, Monday' }))
    expect(within(monday).getByText('Light')).toBeTruthy()
    expect(within(cell('Tuesday')).getByText('Rest')).toBeTruthy()
  })

  it('duplicates and adds weeks, and says how they repeat', async () => {
    const store = useProgramBuilderStore.getState()
    store.edit((d) => placeSession(d, d.phases[0].uid, { week: 0, day: 2 }, first.id))
    mount(<ProgramBuilderPanel />)
    await ready()
    expect(screen.getByText(/This week repeats for the 4 weeks of the phase/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Duplicate week 1' }))
    expect(within(cell('Wednesday', 2)).getByText(first.name)).toBeTruthy()
    expect(screen.getByText(/These 2 weeks repeat, in order, for the 4 weeks/)).toBeTruthy()
    fireEvent.change(screen.getByLabelText('A lighter week'), { target: { value: '4' } })
    expect(screen.getByText(/Week 4 of the phase is lighter/)).toBeTruthy()
  })

  it('adds a phase that starts from the one before, and switches to it', async () => {
    const store = useProgramBuilderStore.getState()
    store.edit((d) => placeSession(d, d.phases[0].uid, { week: 0, day: 0 }, first.id))
    mount(<ProgramBuilderPanel />)
    await ready()
    fireEvent.click(screen.getByRole('button', { name: /Add phase/ }))
    const phases = within(screen.getByRole('group', { name: 'Choose a phase' })).getAllByRole('button')
    expect(phases).toHaveLength(2)
    expect(phases[1].textContent).toContain('wk 5–8')
    fireEvent.click(phases[1])
    expect(screen.getByRole('region', { name: 'Phase: Phase 2' })).toBeTruthy()
    expect(within(cell('Monday')).getByText(first.name)).toBeTruthy()
  })

  it('shows the server\'s reading and a problem at the day it names', async () => {
    api.post.mockImplementation((url: string) => Promise.resolve(url === '/manual/tracks/preview'
      ? { ok: false, track: null, problems: [{ phase: 0, week: 0, day: 2, field: null, message: 'This session is no longer among your saved ones.' }] }
      : {}))
    const store = useProgramBuilderStore.getState()
    store.edit((d) => placeSession(d, d.phases[0].uid, { week: 0, day: 2 }, 'gone'))
    mount(<ProgramBuilderPanel />)
    await ready()
    expect(await within(cell('Wednesday')).findByText('This session is no longer among your saved ones.')).toBeTruthy()
  })

  it('saves the wire shape', async () => {
    const store = useProgramBuilderStore.getState()
    store.edit((d) => ({ ...placeSession(d, d.phases[0].uid, { week: 0, day: 0 }, first.id), name: 'Block' }))
    mount(<ProgramBuilderPanel />)
    await ready()
    await within(screen.getByRole('region', { name: 'Summary' })).findByText('Week by week')
    fireEvent.click(screen.getByRole('button', { name: 'Save program' }))
    await waitFor(() => expect(api.post.mock.calls.some(([url]) => url === '/manual/tracks')).toBe(true))
    const [, body] = api.post.mock.calls.find(([url]) => url === '/manual/tracks')!
    expect(body.track.name).toBe('Block')
    expect(body.track.phases[0].template[0][0]).toEqual({ sessions: [first.id] })
    expect(JSON.stringify(body)).not.toContain('uid')
    await screen.findByRole('button', { name: 'Save changes' })
  })

  it('opens a saved program in the preview with the server\'s constraints, and says where to come back to', async () => {
    mount(<ProgramBuilderPanel />)
    const list = await screen.findByRole('region', { name: 'Saved programs' })
    fireEvent.click(await within(list).findByRole('button', { name: 'Preview' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Preview program' }))
    await waitFor(() => expect(screen.getByTestId('where').textContent).toContain('/program/preview?back='))
    expect(decodeURIComponent(screen.getByTestId('where').textContent ?? '')).toContain(`/dev?tab=program&track=${saved.id}`)
    const [, body] = api.post.mock.calls.find(([url]) => url === '/programs/generate')!
    expect(body).toMatchObject({ philosophy_id: tracksFixture.list.packageId, track_id: saved.id, num_weeks: saved.totalWeeks })
    expect(body.constraints).toMatchObject(saved.startWith)
    expect(body.constraints.preferred_days).toBeUndefined()
    expect(usePreviewStore.getState().draft).toBeTruthy()
  })

  it('opens a saved program to edit', async () => {
    mount(<ProgramBuilderPanel />)
    const list = await screen.findByRole('region', { name: 'Saved programs' })
    fireEvent.click(await within(list).findByRole('button', { name: `Edit ${saved.name}` }))
    expect((screen.getByPlaceholderText('Strength block') as HTMLInputElement).value).toBe(saved.name)
    expect(within(screen.getByRole('group', { name: 'Choose a phase' })).getAllByRole('button')).toHaveLength(saved.phases.length)
  })
})
