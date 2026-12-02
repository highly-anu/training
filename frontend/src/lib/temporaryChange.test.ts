import { describe, expect, it } from 'vitest'
import { bodyOf, changesOf, changeWords, draftFrom, refusalWords, summaryOf } from './temporaryChange'
import type { AthleteConstraints, EquipmentId, InjuryFlagId } from '@/api/types'

const base = {
  equipment: ['barbell', 'kettlebell'], injury_flags: [], days_per_week: 4, session_time_minutes: 60,
} as unknown as AthleteConstraints

describe('a temporary change as the web sends it', () => {
  it('opens on the program\'s own settings, for two weeks', () => {
    const d = draftFrom(base, new Date(2026, 11, 2))
    expect(d).toMatchObject({ length: '2w', until: '2026-12-15', days: 4, minutes: 60 })
    expect(changesOf(d, base)).toEqual({})
  })

  it('sends only what differs, sets compared without their order', () => {
    const d = draftFrom(base, new Date(2026, 11, 2))
    expect(changesOf({ ...d, equipment: ['kettlebell', 'barbell'] as EquipmentId[] }, base)).toEqual({})
    const asked = { ...d, equipment: ['kettlebell'] as EquipmentId[], injuries: ['wrist_injury'] as InjuryFlagId[], days: 3 }
    expect(bodyOf(asked, base, { '1-Monday-0': 'rest', '1-Friday-0': '' })).toEqual({
      weeks: 2,
      changes: { equipment: ['kettlebell'], injury_flags: ['wrist_injury'], days_per_week: 3 },
      stand_ins: { '1-Monday-0': 'rest' },
    })
    expect(bodyOf({ ...asked, length: 'date', until: '2026-12-20' }, base).until).toBe('2026-12-20')
    expect(bodyOf({ ...asked, length: 'open' }, base)).not.toHaveProperty('weeks')
    expect(bodyOf({ ...asked, length: 'open' }, base)).not.toHaveProperty('until')
  })

  it('says what a period does in one line', () => {
    expect(summaryOf({ total: 8, changed: 5, unfit: 2 })).toBe('5 of 8 sessions change · 2 cannot run as written')
    expect(summaryOf({ total: 8, changed: 0, unfit: 0 })).toBe('Nothing in this period changes.')
    expect(changeWords({ change: 'removed', after: null })).toBe('Rest day')
    expect(changeWords({ change: 'session', after: 'Helen' })).toBe('Helen')
  })

  it('words a refusal', () => {
    expect(refusalWords({ status: 429, message: 'busy' }, 'x')).toMatch(/earlier request/)
    expect(refusalWords({ status: 422, message: 'choices_needed' }, 'x')).toMatch(/stand-in or a rest day/)
    expect(refusalWords({ status: 409, message: 'Another temporary change covers part of this period. End it first.' }, 'x'))
      .toMatch(/Another temporary change/)
    expect(refusalWords(new Error('Network Error'), 'Could not preview.')).toBe('Could not preview.')
  })
})
