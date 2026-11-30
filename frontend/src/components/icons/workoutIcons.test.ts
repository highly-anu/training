import { describe, expect, it } from 'vitest'
import { registerWorkoutIcons, workoutIconPath, workoutIconVersion } from './workoutIcons'
import { WORKOUT_ICONS } from './workoutIcons.generated'

describe('served workout icons', () => {
  it('draws the build\'s own icons with nothing served', () => {
    expect(workoutIconPath('kettlebell')).toBe(WORKOUT_ICONS.kettlebell)
    expect(workoutIconPath('zz_not_drawn_yet')).toBeUndefined()
    expect(workoutIconPath(null)).toBeUndefined()
  })

  it('learns an icon the server added after this build, once', () => {
    const before = workoutIconVersion()
    const doc = { version: 3, box: 100, icons: [
      { id: 'kettlebell', label: 'Kettlebell', d: 'M0 0Z' },
      { id: 'zz_sled', label: 'Sled', d: 'M10 10L90 10L90 90Z' },
    ] }
    expect(registerWorkoutIcons(doc)).toBe(true)
    expect(workoutIconPath('zz_sled')).toEqual({ label: 'Sled', d: 'M10 10L90 10L90 90Z' })
    // The build's own drawing wins over the served one of the same id.
    expect(workoutIconPath('kettlebell')).toBe(WORKOUT_ICONS.kettlebell)
    expect(workoutIconVersion()).toBe(before + 1)
    expect(registerWorkoutIcons(doc)).toBe(false)
    expect(registerWorkoutIcons(undefined)).toBe(false)
  })

  it('leaves alone paths drawn on another box', () => {
    expect(registerWorkoutIcons({ box: 24, icons: [{ id: 'zz_small', d: 'M0 0Z' }] })).toBe(false)
    expect(workoutIconPath('zz_small')).toBeUndefined()
  })
})
