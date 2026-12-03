import { format } from 'date-fns'
import { canRemoveSession } from '@/lib/programEdits'
import { hasSessionMatch, sessionKeyVariants } from '@/lib/sessionMatching'
import { useBioStore } from '@/store/bioStore'
import { useProfileStore } from '@/store/profileStore'
import { useProgramStore } from '@/store/programStore'

/** Whether a session may be removed, read from the stores (`canRemoveSession`). */
export function useRemoveRule() {
  const program = useProgramStore((s) => s.currentProgram)
  const startDate = useProgramStore((s) => s.programStartDate)
  const versionId = useProgramStore((s) => s.programVersionId)
  const sessionLogs = useProfileStore((s) => s.sessionLogs)
  const matches = useBioStore((s) => s.workoutMatches)
  return (weekIndex: number, day: string, index: number) => {
    const weekNumber = program?.weeks[weekIndex]?.week_number ?? 1
    const done = (i: number) => sessionLogs[`${weekNumber}-${day}`]?.[i] === true
      || hasSessionMatch(matches, sessionKeyVariants(`${weekNumber}-${day}`, i), versionId)
    // Today is read at the time of asking: a tab left open overnight must not offer yesterday.
    return canRemoveSession(program, startDate, { weekIndex, day, index }, format(new Date(), 'yyyy-MM-dd'), done)
  }
}
