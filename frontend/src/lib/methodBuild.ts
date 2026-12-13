import type {
  BuildAnswers, BuildQuestion, BuildRequest, Clarification, MethodBuild, MethodsAnswer, QuestionRound, RoundAnswers,
} from '@/api/methods'

/**
 * The words of the method builder (docs/roadmap.md 21.4): what a build is
 * doing, why one cannot start, and the request the describe form makes. Pure,
 * so the screens only lay them out.
 */

export const DESCRIPTION_LENGTH = [20, 8000] as const
export const NOTE_LENGTH = [5, 2000] as const
export const PASTED_MAX = 60000
export const MINUTES = [20, 30, 45, 60, 75, 90, 120] as const

/** The steps a build goes through, in order, as the athlete reads them. */
export const BUILD_STEPS: { stage: string; label: string }[] = [
  { stage: 'reading', label: 'Reading your description' },
  { stage: 'writing', label: 'Writing the method' },
  { stage: 'checking', label: 'Checking that it generates a program' },
  { stage: 'installing', label: 'Adding it to your methods' },
]

/** Where a build stands among BUILD_STEPS (research counts as reading, a fix as checking). */
export function stepIndex(build: Pick<MethodBuild, 'status' | 'progress'>): number {
  if (build.status === 'done') return BUILD_STEPS.length
  const stage = build.progress.stage
  const at = stage === 'researching' ? 'reading' : stage === 'fixing' ? 'checking' : stage
  const i = BUILD_STEPS.findIndex((s) => s.stage === at)
  return i < 0 ? 0 : i
}

/** One line for what the build is doing now. */
export function buildHeadline(build: Pick<MethodBuild, 'status' | 'progress'>): string {
  if (build.status === 'queued') return 'Waiting to start'
  switch (build.progress.stage) {
    case 'researching': return 'Reading about the method'
    case 'writing': return 'Writing the method'
    case 'checking': return 'Checking that it generates a program'
    case 'fixing': return 'Fixing what the checks found'
    case 'installing': return 'Adding it to your methods'
    default: return 'Reading your description'
  }
}

/** Why the describe form's text cannot be sent, or null. */
export function textProblem(text: string, [min, max]: readonly [number, number], what: string): string | null {
  const length = text.trim().length
  if (length < min) return `Say a little more: ${what} needs at least ${min} characters.`
  if (length > max) return `Shorten it: ${what} takes at most ${max.toLocaleString('en')} characters.`
  return null
}

/** Why a build cannot be started at all right now, or null. */
export function unavailableReason(methods: MethodsAnswer | undefined): string | null {
  if (!methods) return null
  if (!methods.available) {
    return methods.reason === 'no_model_key'
      ? 'Methods cannot be built right now.'
      : 'Building your own method is not turned on for this account.'
  }
  if (methods.limits.remaining <= 0) return "You have used today's builds. Try again tomorrow."
  return null
}

export interface DescribeForm {
  description: string
  pastedText: string
  webSearch: boolean
  answers: BuildAnswers
}

/** The request for a new method, or for a revision of `revises`, with the question round's answers when there was one. */
export function buildRequest(form: DescribeForm, revises?: string | null, round?: RoundAnswers | null): BuildRequest {
  const asked: RoundAnswers = {
    ...(round?.clarifications?.length ? { clarifications: round.clarifications } : {}),
    ...(round?.assumed?.length ? { assumed: round.assumed } : {}),
  }
  if (revises) {
    return {
      revise: { packageId: revises, note: form.description.trim() }, answers: form.answers, webSearch: form.webSearch, ...asked,
    }
  }
  const pasted = form.pastedText.trim()
  return {
    description: form.description.trim(),
    answers: form.answers,
    ...(pasted ? { pastedText: pasted } : {}),
    webSearch: form.webSearch,
    ...asked,
  }
}

// ── The question round (roadmap 21.13) ───────────────────────────────────────
// The phone's copy is MethodBuildWords (MethodModels.swift): change both.

export const ANSWER_MAX = 600

/** What the athlete has picked and typed for one question. */
export interface QuestionPick { choices: string[]; text: string }
export type Picks = Record<string, QuestionPick>

export const ROUND_WORDS = {
  title: 'A few questions first',
  lead: 'Your answers decide how the method is written. Skip any of them and the method says what it assumed.',
  known: 'Already clear from what you wrote',
  assumedLead: 'If you leave this: ',
  own: 'Or in your own words',
  ownNeeded: 'Type it here',
  build: 'Build with these',
  skip: 'Skip, use the defaults',
  back: 'Back to the description',
  reading: 'Reading your description',
} as const

/** A question's pick with one option pressed: one choice, or several where the question takes them. */
export function withChoice(question: BuildQuestion, pick: QuestionPick | undefined, optionId: string): QuestionPick {
  const current = pick ?? { choices: [], text: '' }
  if (!question.multi) return { ...current, choices: current.choices[0] === optionId ? [] : [optionId] }
  return {
    ...current,
    choices: current.choices.includes(optionId)
      ? current.choices.filter((c) => c !== optionId)
      : question.options.filter((o) => o.id === optionId || current.choices.includes(o.id)).map((o) => o.id),
  }
}

/** Whether a question has an answer at all. */
export function isAnswered(pick: QuestionPick | undefined): boolean {
  return !!pick && (pick.choices.length > 0 || pick.text.trim().length > 0)
}

/** Whether the picked options ask for a typed line. */
export function needsText(question: BuildQuestion, pick: QuestionPick | undefined): boolean {
  return question.options.some((o) => o.needsText && pick?.choices.includes(o.id))
}

/** Why a question's answer cannot be sent as it stands, or null. An unanswered question is not a problem. */
export function pickProblem(question: BuildQuestion, pick: QuestionPick | undefined): string | null {
  if (!pick) return null
  if (pick.text.length > ANSWER_MAX) return `Shorten it: an answer takes at most ${ANSWER_MAX} characters.`
  if (needsText(question, pick) && !pick.text.trim()) return 'Type a line for that choice, or pick another.'
  return null
}

/**
 * The round as a build carries it: an answer for each question answered, and
 * as assumed everything the server assumed plus every question left alone.
 * `skip` leaves them all alone.
 */
export function roundAnswers(round: QuestionRound, picks: Picks, skip = false): RoundAnswers {
  const clarifications: Clarification[] = []
  const left: string[] = []
  for (const q of round.questions) {
    const pick = picks[q.id]
    if (skip || !isAnswered(pick)) { left.push(q.id); continue }
    const text = pick.text.trim()
    const chosen = q.options.filter((o) => pick.choices.includes(o.id))
    clarifications.push({
      id: q.id,
      choices: q.freeOptions ? [] : chosen.map((o) => o.id),
      ...(text ? { text } : {}),
      ...(q.freeOptions && chosen[0] ? { said: `${chosen[0].label}. ${chosen[0].description}` } : {}),
    })
  }
  return { clarifications, assumed: [...round.assumed.map((a) => a.id), ...left] }
}

interface Refusal { status?: number; body?: { error?: string; detail?: string; build?: MethodBuild }; message?: string }

/**
 * A refused start, in the athlete's words — and the build already running,
 * when that is why (the screen goes to it instead of saying so).
 */
export function startRefusal(error: unknown): { message: string; running?: MethodBuild } {
  const e = (error ?? {}) as Refusal
  const code = e.body?.error
  if (code === 'build_running' && e.body?.build) return { message: 'A method is already being built.', running: e.body.build }
  if (code === 'not_enabled') return { message: 'Building your own method is not turned on for this account.' }
  if (code === 'not_found') return { message: 'That method is no longer among yours.' }
  if (e.body?.detail) return { message: e.body.detail }
  return { message: 'The build could not be started. Try again.' }
}

/** Why a method could not be deleted, in the athlete's words. */
export function deleteRefusal(error: unknown): string {
  const e = (error ?? {}) as Refusal
  if (e.body?.error === 'in_use') return 'Your program is built from this method. Start another program first.'
  return 'The method could not be deleted. Try again.'
}

/** A name is 1 to 80 characters, other text at most 2000 (src/method_edits.py). */
export const NAME_MAX = 80
export const TEXT_MAX = 2000

/** A method's name as it will be saved — its spaces tidied — or null when it cannot be one. */
export function cleanName(text: string): string | null {
  const name = text.split(/\s+/).filter(Boolean).join(' ')
  return name.length >= 1 && name.length <= NAME_MAX ? name : null
}

/** Why a rename or an edit of a method's words was refused, in the athlete's words. */
export function editRefusal(error: unknown): string {
  const e = (error ?? {}) as { status?: number; body?: { error?: string; problems?: Array<{ message?: string }> } }
  const said = e.body?.problems?.[0]?.message
  if (e.status === 422 && said) return said
  if (e.status === 404) return 'This method is no longer among yours.'
  return 'The change could not be saved. Try again.'
}
