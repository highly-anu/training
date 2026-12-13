// @vitest-environment jsdom
/**
 * The method builder's screens against the answers the server recorded
 * (mocks/fixtures/methods.json, written by test_package_builder.py): the
 * group in the program builder's first step, the describe form, a build
 * running, built and failed.
 */
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest'
import { render, screen, cleanup, fireEvent, waitFor, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import recorded from '@/mocks/fixtures/methods.json'
import asked from '@/mocks/fixtures/method-questions.json'
import type { Philosophy } from '@/api/types'

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), delete: vi.fn(), put: vi.fn(), patch: vi.fn() }))
vi.mock('@/api/client', () => ({ apiClient: api }))

import { YourMethods } from './YourMethods'
import { DescribeMethod } from './DescribeMethod'
import { MethodBuildProgress } from './MethodBuildProgress'
import { useMethodDraft } from '@/store/methodDraftStore'
import { useBuilderStore } from '@/store/builderStore'

const METHOD = recorded.methods.methods[0]
// The card's button, by the method's name (which may hold a bracket).
const named = (name: string) => (text: string) => text.startsWith(name)

// jsdom has none, and the switch measures itself.
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver
const phil = { id: METHOD.id, name: METHOD.name, bias: [], core_principles: [], tracks: [] } as unknown as Philosophy

function answer(routes: Record<string, unknown>) {
  api.get.mockImplementation((path: string) => {
    const hit = Object.keys(routes).find((k) => path === k || path.startsWith(`${k}/`) || path.startsWith(`${k}?`))
    return hit ? Promise.resolve(routes[hit]) : Promise.resolve([])
  })
}

const NOTHING_TO_ASK = { questions: [], known: [], assumed: [], source: 'list' }

/** POST answers by path: the question round first, then the build. A rejection is an Error. */
function posts(routes: Record<string, unknown>) {
  api.post.mockImplementation((path: string) => {
    const value = routes[path]
    return value instanceof Error ? Promise.reject(value) : Promise.resolve(value)
  })
}
const sentTo = (path: string) => api.post.mock.calls.filter((c) => c[0] === path).map((c) => c[1])

function Where() {
  const location = useLocation()
  return <p data-testid="where">{location.pathname + location.search}</p>
}

function mount(ui: React.ReactNode, at = '/program/new') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } })
  const spy = vi.spyOn(client, 'invalidateQueries')
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[at]}>
        <Routes><Route path="*" element={<>{ui}<Where /></>} /></Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return { client, invalidated: () => spy.mock.calls.map((c) => JSON.stringify(c[0]?.queryKey)) }
}

beforeEach(() => { vi.clearAllMocks(); useMethodDraft.getState().clear() })
afterEach(cleanup)

describe('Your methods, in the program builder', () => {
  it('lists the athlete\'s methods and the way to describe another', async () => {
    answer({ '/methods': recorded.methods })
    const onSelect = vi.fn()
    mount(<YourMethods philosophies={[phil]} selectedId={null} onSelect={onSelect} onDeleted={() => {}} />)
    fireEvent.click(await screen.findByRole('button', { name: named(METHOD.name) }))
    expect(onSelect).toHaveBeenCalledWith(phil)
    expect(screen.queryByText('Yours')).toBeNull()
    expect(screen.getByRole('link', { name: /Describe your own method/ })).toHaveAttribute('href', '/program/new/method')
    expect(screen.getByRole('link', { name: `Revise ${METHOD.name}` }))
      .toHaveAttribute('href', `/program/new/method?revise=${METHOD.id}`)
  })

  it('shows the build that is running in place of the card', async () => {
    answer({ '/methods': recorded.methodsWhileRunning })
    mount(<YourMethods philosophies={[]} selectedId={null} onSelect={() => {}} onDeleted={() => {}} />)
    expect(await screen.findByRole('link', { name: /Writing the method/ })).toHaveAttribute('href', '/program/new/method/build-1')
    expect(screen.queryByRole('link', { name: /Describe your own method/ })).not.toBeInTheDocument()
  })

  it('is absent for an account the builder is not on for', async () => {
    answer({ '/methods': { ...recorded.methods, available: false, reason: 'not_enabled', methods: [], builds: [] } })
    mount(<YourMethods philosophies={[]} selectedId={null} onSelect={() => {}} onDeleted={() => {}} />)
    await waitFor(() => expect(api.get).toHaveBeenCalled())
    expect(screen.queryByText('Your methods')).not.toBeInTheDocument()
  })

  it('keeps the methods and says why another cannot be built', async () => {
    answer({ '/methods': recorded.unavailable })
    mount(<YourMethods philosophies={[phil]} selectedId={null} onSelect={() => {}} onDeleted={() => {}} />)
    expect(await screen.findByText('Methods cannot be built right now.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: named(METHOD.name) })).toBeInTheDocument()
  })

  it('deletes after asking, and tells the step', async () => {
    answer({ '/methods': recorded.methods })
    api.delete.mockResolvedValue({ removed: true })
    const onDeleted = vi.fn()
    const { invalidated } = mount(<YourMethods philosophies={[phil]} selectedId={METHOD.id} onSelect={() => {}} onDeleted={onDeleted} />)
    fireEvent.click(await screen.findByRole('button', { name: `Delete ${METHOD.name}` }))
    expect(api.delete).not.toHaveBeenCalled()
    fireEvent.click(await screen.findByRole('button', { name: 'Delete' }))
    await waitFor(() => expect(onDeleted).toHaveBeenCalledWith(METHOD.id))
    expect(api.delete).toHaveBeenCalledWith(`/methods/${METHOD.id}`)
    expect(invalidated()).toContain('["philosophies"]')
  })

  it('renames a method at once, with no build, and reads the lists again', async () => {
    answer({ '/methods': recorded.methods })
    api.patch.mockResolvedValue({ id: METHOD.id, name: 'Stone days', revision: 2, changed: ['philosophy.yaml'], programRenamed: false })
    const { invalidated } = mount(<YourMethods philosophies={[phil]} selectedId={null} onSelect={() => {}} onDeleted={() => {}} />)
    fireEvent.click(await screen.findByRole('button', { name: `Rename ${METHOD.name}` }))
    const field = await screen.findByRole('textbox', { name: 'Method name' })
    expect(field).toHaveValue(METHOD.name)
    // The same name, or none, is nothing to save.
    expect(screen.getByRole('button', { name: 'Rename' })).toBeDisabled()
    fireEvent.change(field, { target: { value: '   ' } })
    expect(screen.getByRole('button', { name: 'Rename' })).toBeDisabled()
    fireEvent.change(field, { target: { value: '  Stone   days ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Rename' }))
    await waitFor(() => expect(api.patch).toHaveBeenCalledWith(`/methods/${METHOD.id}`, { name: 'Stone days' }))
    await waitFor(() => expect(screen.queryByRole('textbox', { name: 'Method name' })).not.toBeInTheDocument())
    expect(api.post).not.toHaveBeenCalled()
    expect(invalidated()).toEqual(expect.arrayContaining(['["philosophies"]', '["explore"]']))
  })

  it('says why a rename was refused and keeps the dialog', async () => {
    answer({ '/methods': recorded.methods })
    api.patch.mockRejectedValue(Object.assign(new Error('x'), {
      status: 422, body: { error: 'invalid_edit', problems: [{ message: 'the method: a name is 1 to 80 characters' }] } }))
    mount(<YourMethods philosophies={[phil]} selectedId={null} onSelect={() => {}} onDeleted={() => {}} />)
    fireEvent.click(await screen.findByRole('button', { name: `Rename ${METHOD.name}` }))
    fireEvent.change(await screen.findByRole('textbox', { name: 'Method name' }), { target: { value: 'Another' } })
    fireEvent.click(screen.getByRole('button', { name: 'Rename' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('the method: a name is 1 to 80 characters')
    expect(screen.getByRole('textbox', { name: 'Method name' })).toBeInTheDocument()
  })

  it('does not offer to delete the method the program runs on', async () => {
    answer({ '/methods': { ...recorded.methods, methods: [{ ...METHOD, inUse: true }] } })
    mount(<YourMethods philosophies={[phil]} selectedId={null} onSelect={() => {}} onDeleted={() => {}} />)
    fireEvent.click(await screen.findByRole('button', { name: `Delete ${METHOD.name}` }))
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.getByText(/your program runs on it/)).toBeInTheDocument()
  })
})

describe('Describe your own method', () => {
  const words = 'Three strength days a week and two easy runs, twelve weeks.'

  it('sends the description with the athlete\'s answers and goes to the build', async () => {
    answer({ '/methods': recorded.methods })
    posts({ '/methods/questions': NOTHING_TO_ASK, '/methods/builds': recorded.running })
    useBuilderStore.setState({ constraints: { ...useBuilderStore.getState().constraints, days_per_week: 5, session_time_minutes: 45 } })
    mount(<DescribeMethod revises={null} />, '/program/new/method')
    fireEvent.change(await screen.findByLabelText('Describe how you want to train'), { target: { value: words } })
    fireEvent.click(screen.getByRole('switch', { name: 'Look it up on the web' }))
    fireEvent.click(screen.getByRole('button', { name: /Build the method/ }))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/program/new/method/build-1'))
    expect(api.post.mock.calls.map((c) => c[0])).toEqual(['/methods/questions', '/methods/builds'])
    const [body] = sentTo('/methods/builds')
    expect(sentTo('/methods/questions')[0]).toMatchObject({ description: words, answers: { days: 5 } })
    expect(body).not.toHaveProperty('clarifications')
    expect(body).toMatchObject({ description: words, webSearch: true, answers: { days: 5, minutes: 45, level: 'intermediate' } })
    expect(body.answers.equipment).toEqual([])
    expect(useMethodDraft.getState().description).toBe(words)
  })

  it('does not send a description too short to mean anything', async () => {
    answer({ '/methods': recorded.methods })
    mount(<DescribeMethod revises={null} />)
    fireEvent.change(await screen.findByLabelText('Describe how you want to train'), { target: { value: 'Get fit.' } })
    fireEvent.click(screen.getByRole('button', { name: /Build the method/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/at least 20 characters/)
    expect(api.post).not.toHaveBeenCalled()
  })

  it('goes to the build already running when that is why it was refused', async () => {
    answer({ '/methods': recorded.methods })
    posts({ '/methods/questions': NOTHING_TO_ASK, '/methods/builds': Object.assign(new Error('A method is already being built.'), {
      status: 409, body: { error: 'build_running', build: recorded.running.build } }) })
    mount(<DescribeMethod revises={null} />)
    fireEvent.change(await screen.findByLabelText('Describe how you want to train'), { target: { value: words } })
    fireEvent.click(screen.getByRole('button', { name: /Build the method/ }))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/program/new/method/build-1'))
  })

  it('says so when today\'s builds are used, and sends nothing', async () => {
    answer({ '/methods': { ...recorded.methods, limits: { ...recorded.methods.limits, remaining: 0 } } })
    mount(<DescribeMethod revises={null} />)
    expect(await screen.findByRole('alert')).toHaveTextContent("You have used today's builds. Try again tomorrow.")
    expect(screen.getByRole('button', { name: /Build the method/ })).toBeDisabled()
  })

  it('revises one of the athlete\'s methods with a note', async () => {
    answer({ '/methods': recorded.methods })
    posts({ '/methods/questions': NOTHING_TO_ASK, '/methods/builds': recorded.running })
    mount(<DescribeMethod revises={METHOD.id} />)
    fireEvent.change(await screen.findByLabelText(`What should change in ${METHOD.name}?`), { target: { value: 'Three walks instead of two.' } })
    fireEvent.click(screen.getByRole('button', { name: /Build the revision/ }))
    await waitFor(() => expect(sentTo('/methods/builds')).toHaveLength(1))
    expect(sentTo('/methods/builds')[0]).toMatchObject({ revise: { packageId: METHOD.id, note: 'Three walks instead of two.' } })
    expect(sentTo('/methods/builds')[0]).not.toHaveProperty('description')
  })

  it('asks what the description leaves open, and builds with the answers', async () => {
    answer({ '/methods': recorded.methods })
    posts({ '/methods/questions': asked.model, '/methods/builds': recorded.running })
    mount(<DescribeMethod revises={null} />, '/program/new/method')
    fireEvent.change(await screen.findByLabelText('Describe how you want to train'), { target: { value: words } })
    fireEvent.click(screen.getByRole('button', { name: /Build the method/ }))
    expect(await screen.findByText('A few questions first')).toBeInTheDocument()
    expect(sentTo('/methods/builds')).toHaveLength(0)
    // What the athlete already said, and each question with what is assumed if it is left.
    expect(screen.getByText('Already clear from what you wrote')).toBeInTheDocument()
    expect(screen.getByText(asked.model.known[1].text)).toBeInTheDocument()
    const [loads, source, nearest] = asked.model.questions
    const group = within(screen.getByRole('group', { name: loads.question }))
    expect(screen.getByText(`If you leave this: ${loads.assumed}`)).toBeInTheDocument()
    const build = screen.getByRole('button', { name: /Build with these/ })
    expect(build).toBeDisabled()                                 // nothing answered yet: only Skip
    // A choice that needs a line is held until it has one.
    fireEvent.click(group.getByRole('radio', { name: new RegExp(loads.options[0].label) }))
    expect(screen.queryByText(`If you leave this: ${loads.assumed}`)).not.toBeInTheDocument()
    fireEvent.click(build)
    expect(await screen.findByRole('alert')).toHaveTextContent('Type a line for that choice')
    expect(sentTo('/methods/builds')).toHaveLength(0)
    fireEvent.change(screen.getByLabelText(`${loads.header}: Type it here`), { target: { value: 'squat 80, bench 60' } })
    fireEvent.click(within(screen.getByRole('group', { name: nearest.question })).getByRole('radio', { name: new RegExp(nearest.options[1].label) }))
    fireEvent.click(build)
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/program/new/method/build-1'))
    const [body] = sentTo('/methods/builds')
    expect(body).toMatchObject({ description: words })
    expect(body.clarifications).toEqual([
      { id: loads.id, choices: [loads.options[0].id], text: 'squat 80, bench 60' },
      { id: nearest.id, choices: [], said: `${nearest.options[1].label}. ${nearest.options[1].description}` },
    ])
    // Assumed: what the server assumed, and the question left alone.
    expect(body.assumed).toEqual([...asked.model.assumed.map((a) => a.id), source.id])
  })

  it('skips the questions: everything asked is assumed', async () => {
    answer({ '/methods': recorded.methods })
    posts({ '/methods/questions': asked.list, '/methods/builds': recorded.running })
    mount(<DescribeMethod revises={null} />, '/program/new/method')
    fireEvent.change(await screen.findByLabelText('Describe how you want to train'), { target: { value: words } })
    fireEvent.click(screen.getByRole('button', { name: /Build the method/ }))
    const goal = asked.list.questions[0]
    const group = within(await screen.findByRole('group', { name: goal.question }))
    expect(group.getAllByRole('checkbox')).toHaveLength(goal.options.length)      // several may be chosen
    fireEvent.click(screen.getByRole('button', { name: 'Skip, use the defaults' }))
    await waitFor(() => expect(sentTo('/methods/builds')).toHaveLength(1))
    const [body] = sentTo('/methods/builds')
    expect(body).not.toHaveProperty('clarifications')
    expect(body.assumed).toEqual([...asked.list.assumed.map((a) => a.id), ...asked.list.questions.map((q) => q.id)])
  })

  it('goes back to the description with its words kept', async () => {
    answer({ '/methods': recorded.methods })
    posts({ '/methods/questions': asked.list, '/methods/builds': recorded.running })
    mount(<DescribeMethod revises={null} />, '/program/new/method')
    fireEvent.change(await screen.findByLabelText('Describe how you want to train'), { target: { value: words } })
    fireEvent.click(screen.getByRole('button', { name: /Build the method/ }))
    fireEvent.click(await screen.findByRole('button', { name: 'Back to the description' }))
    expect(await screen.findByLabelText('Describe how you want to train')).toHaveValue(words)
  })

  it('builds without a round when the questions cannot be asked', async () => {
    answer({ '/methods': recorded.methods })
    posts({ '/methods/questions': new Error('offline'), '/methods/builds': recorded.running })
    mount(<DescribeMethod revises={null} />, '/program/new/method')
    fireEvent.change(await screen.findByLabelText('Describe how you want to train'), { target: { value: words } })
    fireEvent.click(screen.getByRole('button', { name: /Build the method/ }))
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/program/new/method/build-1'))
    expect(sentTo('/methods/builds')[0]).not.toHaveProperty('assumed')
  })

  it('says a method to revise is gone', async () => {
    answer({ '/methods': recorded.methods })
    mount(<DescribeMethod revises="u0_gone" />)
    expect(await screen.findByText('That method is no longer among yours')).toBeInTheDocument()
  })
})

describe('A build', () => {
  it('says what it is doing while it runs', async () => {
    answer({ '/methods/builds': recorded.running })
    mount(<MethodBuildProgress buildId="build-1" />)
    expect(await screen.findByText('4 files written')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Writing the method')
    expect(screen.getByText('4 files written')).toBeInTheDocument()
    expect(screen.getByText(/You can leave this page/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Stop building' })).toBeInTheDocument()
  })

  it('stops only after asking', async () => {
    answer({ '/methods/builds': recorded.running })
    const stopped = { build: { ...recorded.running.build, status: 'cancelled', error: { code: 'cancelled', message: 'Cancelled.' } } }
    api.post.mockImplementation(() => { answer({ '/methods/builds': stopped }); return Promise.resolve(stopped) })
    mount(<MethodBuildProgress buildId="build-1" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Stop building' }))
    expect(api.post).not.toHaveBeenCalled()
    const dialog = await screen.findByRole('alertdialog')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Stop building' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/methods/builds/build-1/cancel'))
    expect(await screen.findByText('The build was stopped')).toBeInTheDocument()
  })

  it('shows the method once built, reads the lists again and builds a program from it', async () => {
    answer({ '/methods/builds': recorded.done, '/philosophies': [phil], '/frameworks': [] })
    useMethodDraft.getState().keep({ description: 'kept', pastedText: '', webSearch: false })
    const { invalidated } = mount(<MethodBuildProgress buildId="build-1" />, '/program/new/method/build-1')
    expect(await screen.findByRole('heading', { name: METHOD.name })).toBeInTheDocument()
    expect(screen.getByText(recorded.done.build.result!.summary)).toBeInTheDocument()
    await waitFor(() => expect(invalidated()).toEqual(expect.arrayContaining(['["philosophies"]', '["explore"]', '["modalities"]', '["equipment"]', '["methods"]'])))
    expect(useMethodDraft.getState().description).toBe('')
    expect(screen.getByRole('link', { name: 'Read the method' })).toHaveAttribute('href', `/explore?topic=philosophies&id=${METHOD.id}`)
    const build = screen.getByRole('button', { name: 'Build a program' })
    await waitFor(() => expect(build).not.toBeDisabled())
    fireEvent.click(build)
    await waitFor(() => expect(screen.getByTestId('where')).toHaveTextContent('/program/new'))
    expect(useBuilderStore.getState().selectedPhilosophyIds).toEqual([METHOD.id])
  })

  it('says why a method was not built, with what the checks still found', async () => {
    answer({ '/methods/builds': recorded.failed })
    mount(<MethodBuildProgress buildId="build-failed" />)
    expect(await screen.findByRole('alert')).toHaveTextContent(recorded.failed.build.error!.message)
    fireEvent.click(screen.getByRole('button', { name: 'What the checks still found' }))
    expect(await screen.findByText(recorded.failed.build.error!.problems![0].message)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Try again' })).toHaveAttribute('href', '/program/new/method')
  })

  it('says a build that is not the athlete\'s could not be loaded', async () => {
    api.get.mockRejectedValue(Object.assign(new Error('Request failed with status code 404'), { status: 404 }))
    mount(<MethodBuildProgress buildId="nope" />)
    expect(await screen.findByText('Could not load this build')).toBeInTheDocument()
  })
})
