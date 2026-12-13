import { describe, it, expect } from 'vitest'
import recorded from '@/mocks/fixtures/methods.json'
import asked from '@/mocks/fixtures/method-questions.json'
import type { MethodBuild, MethodsAnswer, QuestionRound } from '@/api/methods'
import {
  ANSWER_MAX, BUILD_STEPS, DESCRIPTION_LENGTH, buildHeadline, buildRequest, deleteRefusal, isAnswered, needsText, pickProblem,
  roundAnswers, startRefusal, stepIndex, textProblem, unavailableReason, withChoice,
} from './methodBuild'

const running = recorded.running.build as unknown as MethodBuild
const methods = recorded.methods as unknown as MethodsAnswer

describe('what a build is doing', () => {
  it('names each stage the server reports', () => {
    expect(buildHeadline(running)).toBe('Writing the method')
    expect(buildHeadline({ status: 'queued', progress: {} })).toBe('Waiting to start')
    expect(buildHeadline({ status: 'running', progress: { stage: 'researching' } })).toBe('Reading about the method')
    expect(buildHeadline({ status: 'running', progress: { stage: 'fixing' } })).toBe('Fixing what the checks found')
    expect(buildHeadline({ status: 'running', progress: {} })).toBe('Reading your description')
  })

  it('places it among the steps: research is reading, a fix is checking, done is past the last', () => {
    expect(stepIndex(running)).toBe(1)
    expect(stepIndex({ status: 'running', progress: { stage: 'researching' } })).toBe(0)
    expect(stepIndex({ status: 'running', progress: { stage: 'fixing' } })).toBe(2)
    expect(stepIndex(recorded.done.build as unknown as MethodBuild)).toBe(BUILD_STEPS.length)
  })
})

describe('whether a build can start', () => {
  it('says nothing when it can', () => {
    expect(unavailableReason(methods)).toBeNull()
    expect(unavailableReason(undefined)).toBeNull()
  })
  it('says why when it cannot', () => {
    expect(unavailableReason(recorded.unavailable as unknown as MethodsAnswer)).toBe('Methods cannot be built right now.')
    expect(unavailableReason({ ...methods, available: false, reason: 'not_enabled' })).toMatch(/not turned on/)
    expect(unavailableReason({ ...methods, limits: { ...methods.limits, remaining: 0 } })).toMatch(/Try again tomorrow/)
  })
})

describe('the describe form', () => {
  it('holds the text to the server\'s lengths', () => {
    expect(textProblem('too short', DESCRIPTION_LENGTH, 'a description')).toMatch(/at least 20/)
    expect(textProblem('x'.repeat(8001), DESCRIPTION_LENGTH, 'a description')).toMatch(/at most 8,000/)
    expect(textProblem('Three strength days and two runs.', DESCRIPTION_LENGTH, 'a description')).toBeNull()
  })

  const form = { description: '  Three strength days and two runs.  ', pastedText: '  ', webSearch: true,
    answers: { days: 4, minutes: 60, level: 'novice', equipment: ['barbell'] } }

  it('sends a new method as its description and the athlete\'s answers', () => {
    expect(buildRequest(form)).toEqual({ description: 'Three strength days and two runs.', webSearch: true,
      answers: { days: 4, minutes: 60, level: 'novice', equipment: ['barbell'] } })
    expect(buildRequest({ ...form, pastedText: ' A plan. ' })).toMatchObject({ pastedText: 'A plan.' })
  })

  it('sends a revision as the method and the note', () => {
    expect(buildRequest(form, 'u1_mine')).toEqual({ revise: { packageId: 'u1_mine', note: 'Three strength days and two runs.' },
      answers: form.answers, webSearch: true })
  })
})

describe('the question round', () => {
  const round = asked.model as unknown as QuestionRound
  const [loads, source, nearest] = round.questions
  const goal = (asked.list as unknown as QuestionRound).questions[0]

  it('is recorded as the server answers it, and as a build takes it', () => {
    expect(Object.keys(round).sort()).toEqual(['assumed', 'known', 'questions', 'source'])
    expect(loads.options[0].needsText).toBe(true)
    expect(nearest.freeOptions).toBe(true)
    expect(asked.request.clarifications[0]).toEqual({ id: 'progression', choices: ['earned'] })
  })

  it('takes one choice, or several where the question does', () => {
    const one = withChoice(loads, undefined, 'conservative')
    expect(one.choices).toEqual(['conservative'])
    expect(withChoice(loads, one, 'typed').choices).toEqual(['typed'])
    expect(withChoice(loads, one, 'conservative').choices).toEqual([])              // pressed again: unpicked
    const two = withChoice(goal, withChoice(goal, undefined, 'size'), 'strength')
    expect(two.choices).toEqual(['strength', 'size'])                               // in the question's order
    expect(withChoice(goal, two, 'size').choices).toEqual(['strength'])
  })

  it('holds an answer that needs a line, and one too long', () => {
    expect(pickProblem(loads, undefined)).toBeNull()
    expect(needsText(loads, { choices: ['typed'], text: '' })).toBe(true)
    expect(pickProblem(loads, { choices: ['typed'], text: ' ' })).toMatch(/Type a line/)
    expect(pickProblem(loads, { choices: ['typed'], text: 'squat 80' })).toBeNull()
    expect(pickProblem(loads, { choices: [], text: 'x'.repeat(ANSWER_MAX + 1) })).toMatch(/at most 600/)
    expect(isAnswered({ choices: [], text: '  ' })).toBe(false)
    expect(isAnswered({ choices: [], text: 'my own way' })).toBe(true)
  })

  it('sends what was answered and assumes the rest', () => {
    const picks = {
      [loads.id]: { choices: ['typed'], text: ' squat 80 ' },
      [nearest.id]: { choices: ['a'], text: '' },
    }
    expect(roundAnswers(round, picks)).toEqual({
      clarifications: [
        { id: loads.id, choices: ['typed'], text: 'squat 80' },
        { id: nearest.id, choices: [], said: `${nearest.options[0].label}. ${nearest.options[0].description}` },
      ],
      assumed: [...round.assumed.map((a) => a.id), source.id],
    })
    expect(roundAnswers(round, picks, true)).toEqual({
      clarifications: [], assumed: [...round.assumed.map((a) => a.id), ...round.questions.map((q) => q.id)] })
  })

  it('rides in the build request only when there is something to say', () => {
    const form = { description: 'Three strength days and two runs.', pastedText: '', webSearch: false, answers: { days: 3 } }
    expect(buildRequest(form, null, { clarifications: [], assumed: [] })).toEqual(buildRequest(form))
    expect(buildRequest(form, null, { clarifications: [{ id: 'goal', choices: ['size'] }], assumed: ['length'] }))
      .toMatchObject({ clarifications: [{ id: 'goal', choices: ['size'] }], assumed: ['length'] })
    expect(buildRequest(form, 'u1_mine', { assumed: ['length'] })).toMatchObject({ revise: { packageId: 'u1_mine' }, assumed: ['length'] })
  })
})

describe('refusals', () => {
  it('hands back the build already running', () => {
    const refusal = startRefusal({ status: 409, body: { error: 'build_running', detail: 'A method is already being built.', build: running } })
    expect(refusal.running?.id).toBe('build-1')
  })
  it('says the server\'s sentence, or a plain one', () => {
    expect(startRefusal({ status: 429, body: { error: 'daily_limit', detail: "You have used today's builds. Try again tomorrow." } }).message)
      .toBe("You have used today's builds. Try again tomorrow.")
    expect(startRefusal(new Error('Network Error')).message).toBe('The build could not be started. Try again.')
  })
  it('says why a method in use is not deleted', () => {
    expect(deleteRefusal({ status: 409, body: { error: 'in_use' } })).toMatch(/Start another program first/)
    expect(deleteRefusal(new Error('boom'))).toMatch(/could not be deleted/)
  })
})
