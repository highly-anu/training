// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import recorded from '@/mocks/fixtures/manual-sessions.json'
import exercisesFixture from '@/mocks/fixtures/exercises.json'
import { TipProvider } from '@/components/shared/Tip'
import { EditSessionDialog } from './EditSessionDialog'

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn() }))
vi.mock('@/api/client', () => ({ apiClient: api }))

const EXERCISES = exercisesFixture as unknown as { id: string; name: string }[]
const name = (id: string) => EXERCISES.find((e) => e.id === id)!.name
const SESSION = recorded.list.sessions[0]

const METHOD = 'u1_kb'
const methodAnswer = (more: Record<string, unknown> = {}) => ({ packageId: METHOD, revision: 4, session: SESSION, losses: [], refusal: null, ...more })

function mount(sessionId = SESSION.id, packageId: string | null = null) {
  const onClose = vi.fn()
  const onSaved = vi.fn()
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}><MemoryRouter><TipProvider>
      <EditSessionDialog sessionId={sessionId} packageId={packageId} onClose={onClose} onSaved={onSaved} />
    </TipProvider></MemoryRouter></QueryClientProvider>,
  )
  return { onClose, onSaved }
}

const dialog = () => screen.getByRole('dialog')
/** The block holding the session's back squat. */
const squatBlock = () => screen.getAllByRole('article').find((a) => within(a).queryByText(name('back_squat')))!

beforeEach(() => {
  sessionStorage.clear()
  api.get.mockImplementation((url: string) => Promise.resolve(
    url === '/exercises' ? EXERCISES : url === '/manual/sessions' ? recorded.list : url === '/modalities' ? []
      : url.startsWith(`/methods/${METHOD}/sessions/`) ? methodAnswer() : {}))
  api.post.mockImplementation((url: string) => Promise.resolve(
    url === '/manual/preview' || url.endsWith('/preview') ? recorded.preview : { session: SESSION }))
  api.put.mockResolvedValue({ session: SESSION })
})
afterEach(() => { cleanup(); vi.clearAllMocks() })

describe('the session edit dialog', () => {
  it('opens on the athlete\'s session, its blocks as saved, Save waiting for a change', async () => {
    mount()
    expect(await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })).toBeTruthy()
    expect((within(dialog()).getByPlaceholderText('Squat day') as HTMLInputElement).value).toBe(SESSION.name)
    expect(within(dialog()).getAllByRole('article').length).toBe(SESSION.blocks.length)
    expect((screen.getByRole('button', { name: 'Save changes' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('replaces an exercise with one alike, keeping its numbers, and the focus goes to them', async () => {
    mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    fireEvent.click(within(squatBlock()).getByRole('button', { name: `Replace ${name('back_squat')}` }))
    const combo = within(dialog()).getByRole('combobox', { name: `Replace ${name('back_squat')}` })
    await waitFor(() => expect(document.activeElement).toBe(combo))
    // Alike before anything is typed: squats.
    const offered = within(screen.getByRole('listbox')).getAllByRole('option').map((o) => o.textContent ?? '')
    expect(offered.length).toBeGreaterThan(0)
    expect(offered.every((o) => !o.startsWith(name('back_squat')))).toBe(true)
    fireEvent.change(combo, { target: { value: 'goblet' } })
    fireEvent.keyDown(combo, { key: 'Enter' })
    const block = screen.getAllByRole('article').find((a) => within(a).queryByText(name('goblet_squat')))!
    expect(block).toBeTruthy()
    const sets = within(block).getByLabelText('Sets') as HTMLInputElement
    expect(sets.value).toBe('3')
    expect((within(block).getByLabelText('Start (kg)') as HTMLInputElement).value).toBe('80')
    await waitFor(() => expect(document.activeElement).toBe(sets))
    expect((screen.getByRole('button', { name: 'Save changes' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('gives up a Replace with Escape without closing the dialog', async () => {
    const { onClose } = mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    fireEvent.click(within(squatBlock()).getByRole('button', { name: `Replace ${name('back_squat')}` }))
    const combo = within(dialog()).getByRole('combobox', { name: `Replace ${name('back_squat')}` })
    fireEvent.keyDown(combo, { key: 'Escape' })
    await waitFor(() => expect(within(dialog()).queryByRole('combobox', { name: `Replace ${name('back_squat')}` })).toBeNull())
    expect(onClose).not.toHaveBeenCalled()
    expect(screen.getByRole('dialog')).toBeTruthy()
  })

  it('adds an exercise from the search bar as a new block, the focus on its first number', async () => {
    mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    const search = within(dialog()).getByRole('combobox', { name: 'Add an exercise to the session' })
    fireEvent.change(search, { target: { value: 'deadlift' } })
    fireEvent.keyDown(search, { key: 'Enter' })
    expect(within(dialog()).getAllByRole('article').length).toBe(SESSION.blocks.length + 1)
    const added = screen.getAllByRole('article').find((a) => within(a).queryByText(name('deadlift')))!
    await waitFor(() => expect(document.activeElement).toBe(within(added).getByLabelText('Sets')))
  })

  it('asks before closing a changed draft, and closes at once when nothing changed', async () => {
    const { onClose } = mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(onClose).toHaveBeenCalledTimes(1)
    fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Squat day, lighter' } })
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    const ask = await screen.findByRole('alertdialog', { name: 'Leave without saving?' })
    expect(onClose).toHaveBeenCalledTimes(1)
    fireEvent.click(within(ask).getByRole('button', { name: 'Discard changes' }))
    expect(onClose).toHaveBeenCalledTimes(2)
  })

  it('keeps an unsaved edit across a reload of the dialog', async () => {
    mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Squat day, lighter' } })
    cleanup()
    mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    expect((within(dialog()).getByPlaceholderText('Squat day') as HTMLInputElement).value).toBe('Squat day, lighter')
  })

  it('saves the session in its place and says so', async () => {
    const { onSaved } = mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Squat day, lighter' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(SESSION, false, recorded.list.packageId))
    const [url, body] = api.put.mock.calls[0]
    expect(url).toBe(`/manual/sessions/${SESSION.id}`)
    expect(body.session.name).toBe('Squat day, lighter')
    expect(JSON.stringify(body)).not.toContain('uid')
    expect(sessionStorage.length).toBe(0)
  })

  it('offers the new version to the program\'s days ahead, after the save', async () => {
    api.put.mockResolvedValue({ session: SESSION, program: { uses: 2, firstDate: '2026-12-09', skipped: { done: 1 } } })
    const { onSaved } = mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Squat day, lighter' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await screen.findByText(/on 2 days from Wed 9 Dec\. Use this version there\?/)).toBeTruthy()
    expect(screen.getByText(/1 already done or begun stays as it was/)).toBeTruthy()
    expect(onSaved).not.toHaveBeenCalled()
    api.post.mockResolvedValueOnce({ saved: true, applied: [{}, {}] })
    fireEvent.click(screen.getByRole('button', { name: 'Use it there' }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(SESSION, false, recorded.list.packageId))
    const call = api.post.mock.calls.find(([url]) => url === `/manual/sessions/${encodeURIComponent(SESSION.id)}/apply`)
    expect(call?.[1]).toHaveProperty('baseRevision')
  })

  it('keeps the program as planned when asked, and says a refused change', async () => {
    api.put.mockResolvedValue({ session: SESSION, program: { uses: 1, firstDate: '2026-12-09', skipped: {} } })
    const { onSaved } = mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Squat day, lighter' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    await screen.findByRole('button', { name: 'Use it there' })
    api.post.mockRejectedValueOnce(Object.assign(new Error('x'), { status: 409, body: { detail: 'stale_revision' } }))
    fireEvent.click(screen.getByRole('button', { name: 'Use it there' }))
    expect(await screen.findByText(/Your program changed since it was loaded/)).toBeTruthy()
    expect(onSaved).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Keep as planned' }))
    expect(onSaved).toHaveBeenCalledWith(SESSION, false, recorded.list.packageId)
  })

  it('says a refused save at the block it names', async () => {
    api.put.mockRejectedValue(Object.assign(new Error('x'), { status: 422, body: { error: 'invalid',
      problems: [{ block: 1, movement: 0, field: 'sets', message: 'How many sets?' }] } }))
    const { onSaved } = mount()
    await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
    fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Squat day, lighter' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await within(squatBlock()).findByText('How many sets?')).toBeTruthy()
    expect(onSaved).not.toHaveBeenCalled()
  })

  it('composes a new session from nothing', async () => {
    const { onSaved } = mount('new')
    expect(await screen.findByRole('heading', { name: 'New session' })).toBeTruthy()
    const first = await within(dialog()).findByRole('combobox', { name: 'The first exercise' })
    fireEvent.change(first, { target: { value: 'back squat' } })
    fireEvent.keyDown(first, { key: 'Enter' })
    fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Legs' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save session' }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith(SESSION, true, recorded.list.packageId))
    expect(api.post.mock.calls.some(([url]) => url === '/manual/sessions')).toBe(true)
  })

  it('edits nothing that is not the athlete\'s own', async () => {
    mount('cf_fran')
    expect(await screen.findByText(/not one of the sessions you composed/)).toBeTruthy()
    expect(screen.queryByRole('article')).toBeNull()
  })

  describe('a session of one of the athlete\'s methods', () => {
    it('saves into the method under the revision it was read at', async () => {
      const { onSaved } = mount(SESSION.id, METHOD)
      expect(await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })).toBeTruthy()
      expect(screen.getByText('Saved into your method, as its next version.')).toBeTruthy()
      expect(api.get.mock.calls.some(([url]) => url === '/manual/sessions')).toBe(false)
      // Its preview is the method's: the draft as a save would write it into the method.
      await waitFor(() => expect(api.post.mock.calls.some(([url]) =>
        url === `/methods/${METHOD}/sessions/${encodeURIComponent(SESSION.id)}/preview`)).toBe(true))
      fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Squat day, lighter' } })
      fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
      await waitFor(() => expect(onSaved).toHaveBeenCalledWith(SESSION, false, METHOD))
      const [url, body] = api.put.mock.calls[0]
      expect(url).toBe(`/methods/${METHOD}/sessions/${encodeURIComponent(SESSION.id)}`)
      expect(body.revision).toBe(4)
      expect(body.session.name).toBe('Squat day, lighter')
    })

    it('says first what a save would change beyond the edit, and edits only when asked', async () => {
      api.get.mockImplementation((url: string) => Promise.resolve(
        url === '/exercises' ? EXERCISES : url === '/modalities' ? []
          : url.startsWith('/methods/') ? methodAnswer({ losses: ['Run offers Run or Jump rope; the editor keeps one.'] }) : {}))
      const { onClose } = mount(SESSION.id, METHOD)
      expect(await screen.findByRole('heading', { name: `Before you edit ${SESSION.name}` })).toBeTruthy()
      expect(screen.getByText('Run offers Run or Jump rope; the editor keeps one.')).toBeTruthy()
      expect(screen.queryByRole('article')).toBeNull()
      fireEvent.click(screen.getByRole('button', { name: 'Edit anyway' }))
      expect(await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })).toBeTruthy()
      expect(within(dialog()).getAllByRole('article').length).toBe(SESSION.blocks.length)
      expect(onClose).not.toHaveBeenCalled()
    })

    it('says why a session cannot be edited here', async () => {
      api.get.mockImplementation((url: string) => Promise.resolve(
        url === '/exercises' ? EXERCISES : url.startsWith('/methods/')
          ? methodAnswer({ refusal: 'This method works its numbers out week by week, which the editor does not write. Change its sessions with Revise.' }) : []))
      mount(SESSION.id, METHOD)
      expect(await screen.findByText(/works its numbers out week by week/)).toBeTruthy()
      expect(screen.queryByRole('article')).toBeNull()
    })

    it('uses the new version on the days ahead through the method', async () => {
      api.put.mockResolvedValue({ session: SESSION, revision: 5, program: { uses: 3, firstDate: '2026-12-10', skipped: {} } })
      const { onSaved } = mount(SESSION.id, METHOD)
      await screen.findByRole('heading', { name: `Editing ${SESSION.name}` })
      fireEvent.change(within(dialog()).getByPlaceholderText('Squat day'), { target: { value: 'Squat day, lighter' } })
      fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))
      expect(await screen.findByText(/on 3 days from Thu 10 Dec/)).toBeTruthy()
      api.post.mockResolvedValueOnce({ saved: true, applied: [{}, {}, {}] })
      fireEvent.click(screen.getByRole('button', { name: 'Use it there' }))
      await waitFor(() => expect(onSaved).toHaveBeenCalledWith(SESSION, false, METHOD))
      expect(api.post.mock.calls.some(([url]) => url === `/methods/${METHOD}/sessions/${encodeURIComponent(SESSION.id)}/apply`)).toBe(true)
    })
  })
})
