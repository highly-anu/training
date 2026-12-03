import { describe, expect, it } from 'vitest'
import fixture from '@/mocks/fixtures/add-session.json'
import type { AddOptions } from '@/api/sessions'
import {
  NO_FILTER, addRefusal, applyFix, composeUnavailable, descriptionProblem, exampleDescriptions, filterLibrary, settingsSummary,
} from './addSession'

const options = fixture.options as unknown as AddOptions
const sessions = options.sessions

describe('the library filter', () => {
  it('shows only what fits until asked, in the server\'s order', () => {
    const fits = filterLibrary(sessions, NO_FILTER)
    expect(fits.length).toBeGreaterThan(0)
    expect(fits.every((s) => s.fits)).toBe(true)
    expect(fits.map((s) => s.archetype_id)).toEqual(sessions.filter((s) => s.fits).map((s) => s.archetype_id))
    expect(filterLibrary(sessions, { ...NO_FILTER, onlyFits: false })).toHaveLength(sessions.length)
  })

  it('narrows by kind, by method and by words over name and method', () => {
    const all = { ...NO_FILTER, onlyFits: false }
    const kind = sessions[0].modality
    expect(filterLibrary(sessions, { ...all, kind }).every((s) => s.modality === kind)).toBe(true)
    const pkg = sessions[0].package!
    expect(filterLibrary(sessions, { ...all, pkg }).every((s) => s.package === pkg)).toBe(true)
    expect(filterLibrary(sessions, { ...all, pkg: 'program' }).every((s) => s.inProgram)).toBe(true)
    expect(filterLibrary(sessions, { ...all, pkg: 'yours' }).every((s) => s.yours)).toBe(true)
    const word = sessions[0].name.split(' ')[0].toLowerCase()
    expect(filterLibrary(sessions, { ...all, query: word }).map((s) => s.archetype_id)).toContain(sessions[0].archetype_id)
    expect(filterLibrary(sessions, { ...all, query: 'zzzz' })).toHaveLength(0)
  })
})

describe('a fix', () => {
  it('adds the equipment to this session\'s settings, once, over what was already changed', () => {
    const row = sessions.find((s) => s.reason?.fix)!
    const patch = row.reason!.fix!.patch
    const once = applyFix(options.constraints, {}, patch)
    expect(once.equipment).toEqual([...options.constraints.equipment, ...patch.equipment_add!])
    expect(applyFix(options.constraints, once, patch).equipment).toEqual(once.equipment)
    expect(applyFix(options.constraints, { session_time_minutes: 20 }, patch).session_time_minutes).toBe(20)
  })
})

describe('words', () => {
  it('says the settings in one line', () => {
    const line = settingsSummary({ ...options.constraints, equipment: ['kettlebell', 'open_space'], injury_flags: ['knee'] },
                                 (id) => id.toUpperCase(), (id) => `${id}!`)
    expect(line).toBe(`${options.constraints.session_time_minutes} min · Intermediate · KETTLEBELL · knee!`)
    expect(settingsSummary({ ...options.constraints, equipment: [], injury_flags: [] }, String, String)).toContain('No equipment')
  })

  it('says why a session cannot be described, and nothing when it is not offered', () => {
    expect(composeUnavailable({ available: true, reason: null, daily: 12, remaining: 3 })).toBeNull()
    expect(composeUnavailable({ available: false, reason: 'daily_limit', daily: 12, remaining: 0 })).toMatch(/today/)
    expect(composeUnavailable({ available: false, reason: 'no_model_key', daily: 12, remaining: 0 })).toMatch(/library/)
    expect(composeUnavailable({ available: false, reason: 'not_enabled', daily: 12, remaining: 0 })).toBeNull()
  })

  it('reads a description and a refusal', () => {
    expect(descriptionProblem('legs')).toBeTruthy()
    expect(descriptionProblem('easy hips and shoulders')).toBeNull()
    expect(addRefusal({ status: 422, body: { detail: 'Say what you want to train.' } })).toBe('Say what you want to train.')
    expect(addRefusal({ status: 429, body: { busy: true } })).toMatch(/still being written/)
    expect(addRefusal({})).toMatch(/could not be reached/)
    expect(addRefusal({ status: 500 }, 'No.')).toBe('No.')
  })

  it('writes its examples from what the days around load', () => {
    expect(exampleDescriptions(['lower'], 45)[1]).toMatch(/nothing heavy for the legs/)
    expect(exampleDescriptions(['upper_push'], 45)[1]).toMatch(/shoulders left alone/)
    expect(exampleDescriptions([], 45)[1]).toMatch(/45-minute/)
  })
})
