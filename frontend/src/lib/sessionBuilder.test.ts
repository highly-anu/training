import { describe, expect, it } from 'vitest'
import type { Exercise } from '@/api/types'
import {
  BLOCK_KINDS, INNER_KIND_ORDER, KIND_ORDER, addExercise, allBlocks, blockFor, blockReady, insertChild, isBlank, locate,
  moveIntoRepeat, moveOutOfRepeat, problemsAt, removeBlock, unwrapRepeat, updateBlock, wrapInRepeat, blocksOfStage, canNudge, countText, emptyBlock, emptyDraft, fromWire, insertBlock, kindFor, moveBlock,
  nudgeBlock, parseCount, programSlot, removeMovement, searchExercises, searchScore, setKind, similarExercises, suggestModality, toWire,
  updateMovement, withCount, type DraftSession,
} from './sessionBuilder'

const ex = (id: string, name: string, more: Partial<Exercise> = {}): Exercise => ({
  id, name, category: 'barbell', modality: ['max_strength'], equipment: ['barbell'], effort: 'high', bilateral: true,
  movement_patterns: ['squat'], requires: [], unlocks: [], contraindicated_with: [], progressions: {}, sources: [],
  ...more,
} as Exercise)

const squat = ex('back_squat', 'Back Squat', { typical_volume: { sets: 3, reps: 5 }, starting_load_kg: { intermediate: 60 } })
const front = ex('front_squat', 'Front Squat')
const pullUp = ex('pull_up', 'Pull-Up', { category: 'bodyweight', equipment: ['pull_up_bar'], movement_patterns: ['vertical_pull'], modality: ['relative_strength'] })
const row = ex('row_easy', 'Easy Row', { category: 'aerobic', equipment: ['rower'], modality: ['aerobic_base'], movement_patterns: ['cyclical'], typical_volume: { duration_sec: 1800 } })
const run = ex('run_400', '400 m Run', { category: 'aerobic', equipment: [], modality: ['anaerobic_intervals'], movement_patterns: ['locomotion'], typical_volume: { distance_m: 400 } })
const plank = ex('plank', 'Plank', { category: 'bodyweight', equipment: [], movement_patterns: ['isometric'], typical_volume: { duration_sec: 45 } })
const stretch = ex('couch_stretch', 'Couch Stretch', { category: 'mobility', equipment: [], modality: ['mobility'], movement_patterns: ['hip_flexor'] })
const ALL = [squat, front, pullUp, row, run, plank, stretch]
const CATALOG = Object.fromEntries(ALL.map((e) => [e.id, e]))

const withBlock = (exercise: Exercise, draft: DraftSession = emptyDraft()) => insertBlock(draft, blockFor(exercise, 'main'), 'main')

describe('what an exercise becomes', () => {
  it('reads the kind from the exercise', () => {
    expect(ALL.map(kindFor)).toEqual(['sets', 'sets', 'sets', 'timed', 'distance', 'hold', 'practice'])
  })
  it('starts from its usual volume and its catalog weight', () => {
    const block = blockFor(squat, 'main')
    expect(block.movements[0]).toMatchObject({ exercise_id: 'back_squat', sets: 3, reps: 5, start_kg: 60 })
    expect(blockFor(row, 'cooldown')).toMatchObject({ kind: 'timed', stage: 'cooldown', minutes: 30, intensity: 'zone2' })
    expect(blockFor(plank, 'main').movements[0]).toMatchObject({ sets: 3, hold_sec: 45 })
    expect(blockFor(run, 'main').movements[0]).toMatchObject({ distance_m: 400 })
  })
})

describe('edits', () => {
  it('keeps blocks in stage order whatever order they were added in', () => {
    let d = insertBlock(emptyDraft(), blockFor(row, 'cooldown'), 'cooldown')
    d = insertBlock(d, blockFor(squat, 'main'), 'main')
    d = insertBlock(d, blockFor(stretch, 'prep'), 'prep')
    expect(d.blocks.map((b) => b.stage)).toEqual(['prep', 'main', 'cooldown'])
  })
  it('inserts at a place of a stage and moves between stages', () => {
    let d = withBlock(squat)
    d = insertBlock(d, blockFor(pullUp, 'main'), 'main', 0)
    expect(blocksOfStage(d, 'main').map((b) => b.movements[0].exercise_id)).toEqual(['pull_up', 'back_squat'])
    d = moveBlock(d, d.blocks[0].uid, 'finisher')
    expect(d.blocks.map((b) => [b.stage, b.movements[0].exercise_id])).toEqual([['main', 'back_squat'], ['finisher', 'pull_up']])
  })
  it('nudges within a stage, then into the next one', () => {
    let d = withBlock(pullUp, withBlock(squat))
    const first = d.blocks[0].uid
    d = nudgeBlock(d, first, 1)
    expect(blocksOfStage(d, 'main').map((b) => b.uid)[1]).toBe(first)
    d = nudgeBlock(d, first, 1)
    expect(d.blocks.find((b) => b.uid === first)?.stage).toBe('finisher')
    expect(nudgeBlock(d, first, -1).blocks.find((b) => b.uid === first)?.stage).toBe('main')
  })
  it('says whether Earlier and Later have somewhere to go inside the block\'s own part', () => {
    let d = withBlock(pullUp, withBlock(squat))
    const [first, second] = d.blocks.map((b) => b.uid)
    expect([canNudge(d, first, -1), canNudge(d, first, 1), canNudge(d, second, 1)]).toEqual([false, true, false])
    d = moveBlock(d, second, 'finisher')
    expect([canNudge(d, first, 1), canNudge(d, second, -1), canNudge(d, 'nobody', 1)]).toEqual([false, false, false])
  })
  it('reads a block as ready once it has its exercise, a superset its two', () => {
    expect(blockReady(emptyBlock('sets', 'main'))).toBe(false)
    expect(blockReady(blockFor(squat, 'main'))).toBe(true)
    expect(blockReady({ ...blockFor(squat, 'main'), kind: 'superset' })).toBe(false)
    const d = withBlock(squat)
    expect(blockReady(addExercise(d, d.blocks[0].uid, pullUp).blocks[0])).toBe(true)
  })
  it('makes straight sets a superset when a second exercise is dropped on them', () => {
    const d = withBlock(squat)
    const out = addExercise(d, d.blocks[0].uid, pullUp)
    expect(out.blocks).toHaveLength(1)
    expect(out.blocks[0]).toMatchObject({ kind: 'superset', rounds: 3, rest_sec: 90 })
    expect(out.blocks[0].movements.map((m) => m.exercise_id)).toEqual(['back_squat', 'pull_up'])
    expect(out.blocks[0].movements[0]).not.toHaveProperty('sets')
  })
  it('adds to a piece, and puts a new block after one that takes a single exercise', () => {
    let d = insertBlock(emptyDraft(), emptyBlock('amrap', 'main'), 'main')
    d = addExercise(addExercise(d, d.blocks[0].uid, pullUp), d.blocks[0].uid, squat)
    expect(d.blocks[0].movements.map((m) => [m.exercise_id, m.reps])).toEqual([['pull_up', 10], ['back_squat', 5]])
    let t = withBlock(row)
    t = addExercise(t, t.blocks[0].uid, run)
    expect(t.blocks.map((b) => b.kind)).toEqual(['timed', 'distance'])
  })
  it('changes a block\'s kind and keeps its exercises', () => {
    let d = withBlock(squat)
    d = addExercise(d, d.blocks[0].uid, pullUp)
    const amrap = setKind(d, d.blocks[0].uid, 'amrap', CATALOG)
    expect(amrap.blocks[0]).toMatchObject({ kind: 'amrap', minutes: 12 })
    expect(amrap.blocks[0].movements.map((m) => m.exercise_id)).toEqual(['back_squat', 'pull_up'])
    expect(amrap.blocks[0].movements[0].start_kg).toBe(60)
    const split = setKind(d, d.blocks[0].uid, 'sets', CATALOG)
    expect(split.blocks.map((b) => [b.kind, b.movements.map((m) => m.exercise_id)])).toEqual([['sets', ['back_squat']], ['sets', ['pull_up']]])
  })
  it('drops a cleared field and an emptied progress rule', () => {
    let d = withBlock(squat)
    const [b] = d.blocks
    d = updateMovement(d, b.uid, b.movements[0].uid, { progress: { add_kg: 2.5 } })
    expect(d.blocks[0].movements[0].progress).toEqual({ add_kg: 2.5 })
    d = updateMovement(d, b.uid, b.movements[0].uid, { start_kg: undefined, progress: { add_kg: undefined } })
    expect(d.blocks[0].movements[0]).not.toHaveProperty('start_kg')
    expect(d.blocks[0].movements[0]).not.toHaveProperty('progress')
    d = updateMovement(withBlock(squat), b.uid, b.movements[0].uid, {})
    const [e] = d.blocks
    d = updateMovement(d, e.uid, e.movements[0].uid, { progress: { add_kg: 2.5, earned: true } })
    expect(d.blocks[0].movements[0].progress).toEqual({ add_kg: 2.5, earned: true })
    d = updateMovement(d, e.uid, e.movements[0].uid, { progress: { earned: true } })      // earned with no step is no rule
    expect(d.blocks[0].movements[0]).not.toHaveProperty('progress')
    expect(removeMovement(d, e.uid, e.movements[0].uid).blocks[0].movements).toEqual([])
  })
})

describe('a count as typed', () => {
  it('reads reps, a scheme, metres and seconds', () => {
    expect(parseCount('10')).toEqual({ reps: 10 })
    expect(parseCount('21-15-9')).toEqual({ rep_scheme: [21, 15, 9] })
    expect(parseCount('400 m')).toEqual({ distance_m: 400 })
    expect(parseCount('1.5km')).toEqual({ distance_m: 1500 })
    expect(parseCount('30 s')).toEqual({ seconds: 30 })
    expect(parseCount('max')).toEqual({ reps: 'max' })
    expect(parseCount(' ')).toEqual({})
  })
  it('shows what it read and replaces the count whole', () => {
    const m = withCount({ exercise_id: 'x', reps: 10, start_kg: 20 }, '21-15-9')
    expect(m).toEqual({ exercise_id: 'x', start_kg: 20, rep_scheme: [21, 15, 9] })
    expect(countText(m)).toBe('21-15-9')
    expect(countText(withCount(m, '400m'))).toBe('400 m')
  })
})

describe('the wire', () => {
  it('sends no client keys and reads back the same session', () => {
    let d = withBlock(squat)
    d = { ...d, name: '  Squat day ', modality: 'max_strength', notes: ' ' }
    const wire = toWire(d)
    expect(JSON.stringify(wire)).not.toContain('uid')
    expect(wire).toMatchObject({ name: 'Squat day', modality: 'max_strength' })
    expect(wire).not.toHaveProperty('notes')
    expect(toWire(fromWire({ ...wire, id: 'u1_ms_squat_day' }))).toEqual({ ...wire, id: 'u1_ms_squat_day' })
  })
})

describe('search', () => {
  it('narrows with every word and ranks the name first', () => {
    expect(searchExercises(ALL, { query: 'sq', categories: [] }).map((e) => e.id)).toEqual(['back_squat', 'front_squat'])
    expect(searchExercises(ALL, { query: 'back sq', categories: [] }).map((e) => e.id)).toEqual(['back_squat'])
    expect(searchExercises(ALL, { query: 'row', categories: [] })[0].id).toBe('row_easy')
    expect(searchExercises(ALL, { query: 'zzz', categories: [] })).toEqual([])
  })
  it('finds an exercise by its movement, category or equipment, after the names', () => {
    const byPattern = searchExercises(ALL, { query: 'pull', categories: [] })
    expect(byPattern[0].id).toBe('pull_up')
    expect(searchExercises(ALL, { query: 'rower', categories: [] }).map((e) => e.id)).toEqual(['row_easy'])
    expect(searchScore(row, 'rower')).toBeLessThan(searchScore(row, 'row'))
  })
  it('filters by category and by the equipment owned', () => {
    expect(searchExercises(ALL, { query: '', categories: ['aerobic'] }).map((e) => e.id).sort()).toEqual(['row_easy', 'run_400'])
    expect(searchExercises(ALL, { query: '', categories: [], equipment: ['pull_up_bar'] }).map((e) => e.id).sort())
      .toEqual(['couch_stretch', 'plank', 'pull_up', 'run_400'])
  })
})

describe('what may stand in for an exercise', () => {
  const goblet = ex('goblet_squat', 'Goblet Squat', { category: 'kettlebell', equipment: ['kettlebell'] })
  const split = ex('split_squat', 'Split Squat', { category: 'bodyweight', equipment: [], movement_patterns: ['squat', 'lunge'] })
  const pool = [...ALL, goblet, split]
  it('ranks shared movement first, then the category, and never offers itself', () => {
    const ids = similarExercises(squat, pool).map((e) => e.id)
    expect(ids.slice(0, 3)).toEqual(['front_squat', 'goblet_squat', 'split_squat'])
    expect(ids).not.toContain('back_squat')
    // Nothing alike is not offered until something is typed.
    expect(ids).not.toContain('pull_up')
  })
  it('puts what the athlete has before what they lack, among the equally alike', () => {
    expect(similarExercises(squat, pool, ['kettlebell']).map((e) => e.id).slice(0, 2)).toEqual(['front_squat', 'goblet_squat'])
    expect(similarExercises(front, [squat, goblet], ['kettlebell']).map((e) => e.id)).toEqual(['back_squat', 'goblet_squat'])
    expect(similarExercises(goblet, [squat, split], []).map((e) => e.id)).toEqual(['split_squat', 'back_squat'])
  })
  it('narrows by what is typed, alike first', () => {
    expect(similarExercises(squat, pool, null, 'squat').map((e) => e.id)).toEqual(['front_squat', 'goblet_squat', 'split_squat'])
    expect(similarExercises(squat, pool, null, 'pull').map((e) => e.id)).toEqual(['pull_up'])
    expect(similarExercises(squat, pool, null, 'zzz')).toEqual([])
  })
})

describe('reading the session', () => {
  it('suggests the modality its main exercises list first', () => {
    let d = insertBlock(emptyDraft(), blockFor(stretch, 'prep'), 'prep')
    d = withBlock(front, withBlock(squat, d))
    expect(suggestModality(d, CATALOG)).toBe('max_strength')
    expect(suggestModality(emptyDraft(), CATALOG)).toBeNull()
  })
  it('places a date in the program, or says why it cannot', () => {
    expect(programSlot('2026-11-23', 4, '2026-11-25', '2026-11-24')).toEqual({ weekIndex: 0, day: 'Wednesday' })
    expect(programSlot('2026-11-23', 4, '2026-12-07', '2026-11-24')).toEqual({ weekIndex: 2, day: 'Monday' })
    expect(programSlot(null, 0, '2026-11-25', '2026-11-24')).toHaveProperty('reason')
    expect(programSlot('2026-11-23', 4, '2026-11-23', '2026-11-24')).toHaveProperty('reason')
    expect(programSlot('2026-11-23', 1, '2026-12-07', '2026-11-24')).toHaveProperty('reason')
    expect(programSlot('2026-12-01', 4, '2026-11-25', '2026-11-24')).toHaveProperty('reason')
  })
})

describe('EMOM / intervals', () => {
  const draft = (b: Record<string, unknown>) => fromWire({ name: 'x', modality: 'm', blocks: [{ stage: 'main', movements: [{ exercise_id: 'pull_up' }], ...b } as never] })
  it('offers one kind for both, and an EMOM opens as a minute of work and no rest', () => {
    expect(KIND_ORDER).not.toContain('emom')
    expect(BLOCK_KINDS.interval.movement).toContain('count')
    const [b] = draft({ kind: 'emom', minutes: 10 }).blocks
    expect([b.kind, b.rounds, b.work_sec, b.rest_sec, b.minutes]).toEqual(['interval', 10, 60, 0, undefined])
  })
  it('goes back to the server as an EMOM only when it is one', () => {
    const wire = (b: Record<string, unknown>) => toWire(draft(b)).blocks[0]
    expect(wire({ kind: 'emom', minutes: 10 })).toMatchObject({ kind: 'emom', minutes: 10 })
    expect(wire({ kind: 'emom', minutes: 10 })).not.toHaveProperty('rounds')
    expect(wire({ kind: 'interval', rounds: 5, work_sec: 120, rest_sec: 0 })).toMatchObject({ kind: 'interval', rounds: 5, work_sec: 120 })
    expect(wire({ kind: 'interval', rounds: 8, work_sec: 60, rest_sec: 30 }).kind).toBe('interval')
    expect(wire({ kind: 'interval', rounds: 8, work_sec: 60, rest_sec: 0, rest_until_hr_pct: 70 }).kind).toBe('interval')
  })
  it('offers max reps as a kind of its own: one exercise, its minutes, no count', () => {
    expect(KIND_ORDER).toContain('max_reps')
    expect(BLOCK_KINDS.max_reps.movement).not.toContain('count')
    expect(BLOCK_KINDS.amrap.movement).toContain('count')
    const block = insertBlock(emptyDraft(), blockFor(pullUp, 'main', 'max_reps'), 'main').blocks[0]
    expect([block.kind, block.minutes, block.movements[0].reps]).toEqual(['max_reps', 1, undefined])
  })
  it('names each rest for what it is', () => {
    expect(BLOCK_KINDS.alternate.labels?.rest_sec).toBe('Rest between sets (s)')
    expect(BLOCK_KINDS.superset.labels?.rest_sec).toBe('Rest after each round (s)')
    expect(BLOCK_KINDS.distance.movement).toContain('start_kg')
    expect(BLOCK_KINDS.hold.movement).toContain('start_kg')
  })
})

describe('rounds of blocks', () => {
  const two = () => {
    let d = withBlock(squat)
    d = insertBlock(d, blockFor(pullUp, 'main', 'amrap'), 'main')
    d = insertBlock(d, blockFor(plank, 'finisher'), 'finisher')
    return d
  }
  it('wraps a block in new rounds, in its place, and never rounds in rounds', () => {
    const d = two()
    const [first] = d.blocks
    const wrapped = wrapInRepeat(d, first.uid)
    const rounds = wrapped.blocks[0]
    expect([rounds.kind, rounds.rounds, rounds.rest_sec, rounds.blocks?.map((b) => b.uid)]).toEqual(['repeat', 3, 60, [first.uid]])
    expect(locate(wrapped, first.uid)?.parent?.uid).toBe(rounds.uid)
    expect(wrapInRepeat(wrapped, first.uid)).toBe(wrapped)
    expect(setKind(wrapped, first.uid, 'repeat', CATALOG)).toBe(wrapped)
    expect(KIND_ORDER).toContain('repeat')
    expect(INNER_KIND_ORDER).not.toContain('repeat')
  })
  it('takes blocks in and out, and keeps them in the rounds\' part', () => {
    let d = two()
    const [squatBlock, amrap] = d.blocks
    d = wrapInRepeat(d, squatBlock.uid)
    const rounds = d.blocks[0]
    d = moveIntoRepeat(d, amrap.uid, rounds.uid)
    expect(d.blocks[0].blocks?.map((b) => b.uid)).toEqual([squatBlock.uid, amrap.uid])
    d = moveIntoRepeat(d, amrap.uid, rounds.uid, 0)
    expect(d.blocks[0].blocks?.map((b) => b.uid)).toEqual([amrap.uid, squatBlock.uid])
    expect(nudgeBlock(d, amrap.uid, 1).blocks[0].blocks?.map((b) => b.uid)).toEqual([squatBlock.uid, amrap.uid])
    const plankBlock = d.blocks.find((b) => b.stage === 'finisher')!
    d = moveIntoRepeat(d, plankBlock.uid, rounds.uid)
    expect(d.blocks[0].blocks?.map((b) => b.stage)).toEqual(['main', 'main', 'main'])
    expect(moveIntoRepeat(d, rounds.uid, rounds.uid)).toBe(d)
    const out = moveOutOfRepeat(d, amrap.uid)
    expect(out.blocks.map((b) => b.uid)).toEqual([rounds.uid, amrap.uid])
    const undone = unwrapRepeat(d, rounds.uid)
    expect(undone.blocks.map((b) => b.uid)).toEqual([amrap.uid, squatBlock.uid, plankBlock.uid])
    expect(undone.blocks.every((b) => !b.blocks)).toBe(true)
  })
  it('edits a block inside wherever it is', () => {
    const base = two()
    let d = wrapInRepeat(base, base.blocks[0].uid)
    const rounds = d.blocks[0]
    const inside = rounds.blocks![0]
    d = updateBlock(d, inside.uid, { note: 'Heavy' })
    expect(d.blocks[0].blocks![0].note).toBe('Heavy')
    d = addExercise(d, rounds.uid, plank)
    expect(d.blocks[0].blocks!.map((b) => b.kind)).toEqual(['sets', 'hold'])
    d = removeBlock(d, inside.uid)
    expect(d.blocks[0].blocks!.map((b) => b.kind)).toEqual(['hold'])
    expect(allBlocks(d).length).toBe(d.blocks.length + 1)
  })
  it('is ready once it has a block and each is ready; blank when every block inside is', () => {
    const empty = insertBlock(emptyDraft(), emptyBlock('repeat', 'main'), 'main')
    expect(blockReady(empty.blocks[0])).toBe(false)
    expect(isBlank(empty)).toBe(true)
    const one = insertChild(empty, empty.blocks[0].uid, blockFor(pullUp, 'main', 'amrap'))
    expect(blockReady(one.blocks[0])).toBe(true)
    expect(isBlank(one)).toBe(false)
  })
  it('goes to the server with its blocks inside and their part left out, and comes back the same', () => {
    let d = two()
    d = wrapInRepeat(d, d.blocks[0].uid)
    d = { ...d, name: 'Rounds', modality: 'max_strength' }
    const wire = toWire(d)
    expect(wire.blocks[0]).toMatchObject({ kind: 'repeat', rounds: 3, movements: [] })
    expect(wire.blocks[0].blocks?.[0]).not.toHaveProperty('stage')
    expect(wire.blocks[0].blocks?.[0]).not.toHaveProperty('uid')
    const back = fromWire(wire)
    expect(back.blocks[0].blocks?.[0].stage).toBe('main')
    expect(toWire(back)).toEqual(wire)
  })
  it('reads a problem inside by its place there', () => {
    const problems = [{ block: 0, inner: 1, movement: null, field: 'minutes', message: 'How many?' },
      { block: 0, inner: null, movement: null, field: 'rounds', message: 'How many rounds?' }]
    expect(problemsAt(problems, 0).map((p) => p.field)).toEqual(['rounds'])
    expect(problemsAt(problems, 0, 1).map((p) => p.field)).toEqual(['minutes'])
  })
})
