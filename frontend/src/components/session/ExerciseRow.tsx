import { Tip } from '@/components/shared/Tip'
import { Skeleton } from '@/components/ui/skeleton'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { riseIn } from '@/lib/motion'
import { Play, ExternalLink, ArrowLeftRight } from 'lucide-react'
import { PerformanceLogger } from './PerformanceLogger'
import { OutcomeLogger } from './OutcomeLogger'
import { MetaSlot } from './MetaSlot'
import { formatLoad } from '@/lib/formatLoad'
import { scaledFromText, scaledLoadText } from '@/lib/levelScaling'
import { formatClock, isHoldSlot, outcomeFieldsFor } from '@/lib/outcomeFields'
import { useBioStore } from '@/store/bioStore'
import { cn } from '@/lib/utils'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { ExerciseAnimationPanel } from '@/components/exercises/ExerciseAnimationPanel'
import { StandardChip } from '@/components/standards/StandardChip'
import { SessionSuggestion } from '@/components/standards/SuggestionRow'
import { useExerciseMedia } from '@/api/exercises'
import type { ExerciseAssignment, ExercisePerformance, SetPerformance } from '@/api/types'

interface ExerciseRowProps {
  assignment: ExerciseAssignment
  index: number
  sessionKey: string
  sessionIdx?: number
  /** Opens the swap sheet for this exercise; absent where swapping is not possible. */
  onSwap?: () => void
}

function ExercisePreviewPopover({ exerciseId, exerciseName, category }: { exerciseId: string; exerciseName: string; category?: string }) {
  const [open, setOpen] = useState(false)
  const { data: media } = useExerciseMedia(open ? exerciseId : null)

  const hasAnimation = media?.animation && media.animation.type !== 'none'
  if (!hasAnimation && open === false) {
    // Don't show trigger if we don't know yet — show once we've checked
  }

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <Tip label="Preview exercise"><PopoverTrigger asChild>
        <button
          className="shrink-0 flex size-6 items-center justify-center rounded-full bg-muted hover:bg-muted/80 transition-colors mt-0.5"
          aria-label={`Preview ${exerciseName}`}
        >
          <Play className="size-3 text-muted-foreground" />
        </button>
      </PopoverTrigger></Tip>
      <PopoverContent className="w-72 p-2" align="start" side="top">
        <p className="text-xs font-semibold mb-1.5 text-foreground">{exerciseName}</p>
        {media ? (
          hasAnimation ? (
            <ExerciseAnimationPanel
              animation={media.animation}
              exerciseName={exerciseName}
              category={category}
              variant="row"
            />
          ) : (
            <p className="text-[11px] text-muted-foreground italic">No animation available yet.</p>
          )
        ) : (
          <Skeleton className="aspect-video w-full rounded" />
        )}
        {media?.description && (
          <p className="mt-2 text-[11px] text-muted-foreground leading-relaxed line-clamp-3">{media.description}</p>
        )}
        <Link
          to={`/explore?topic=exercises&id=${encodeURIComponent(exerciseId)}`}
          className="mt-2 inline-flex items-center gap-1 text-[11px] text-primary hover:underline"
        >
          Open in Explore <ExternalLink className="size-3" aria-hidden="true" />
        </Link>
      </PopoverContent>
    </Popover>
  )
}

export function ExerciseRow({ assignment, index, sessionKey, sessionIdx, onSwap }: ExerciseRowProps) {
  const getPerformanceLog = useBioStore((s) => s.getPerformanceLog)

  if (assignment.meta) {
    return <MetaSlot assignment={assignment} />
  }

  // Injury-managed or unresolvable slot — render a soft note instead of crashing
  if (!assignment.exercise) {
    return (
      <div className="flex items-center gap-3 rounded-md bg-muted/30 px-4 py-2.5 text-xs text-muted-foreground/60 italic">
        {assignment.injury_skip
          ? `(${assignment.slot_role?.replace(/_/g, ' ')} — skipped: injury management)`
          : assignment.equipment_gap
            ? `(${assignment.slot_role?.replace(/_/g, ' ')} — no exercise fits your equipment)`
            : `(${assignment.slot_role?.replace(/_/g, ' ')} — no exercise available)`}
      </div>
    )
  }

  const loadStr = formatLoad(assignment.load)
  const hasSets = typeof assignment.load.sets === 'number' && assignment.load.sets > 0
  // Sets × reps get the set logger. Everything else with a currency — rounds,
  // minutes, kilometres, reps in a window — gets the outcome logger, keyed on
  // slot_type via lib/outcomeFields. A slot with neither logs nothing. Until
  // this dispatch existed the row showed a logger only when load.sets > 0, so
  // every rounds/duration/distance analytics primitive had zero coverage.
  const fields = hasSets ? [] : outcomeFieldsFor(assignment.slot_type, assignment.exercise, assignment.standard,
    assignment.load as Record<string, unknown>)
  const hasOutcome = fields.length > 0
  const watchKey = sessionIdx != null ? `${sessionKey}-${sessionIdx}` : `${sessionKey}-0`
  const perfLog = getPerformanceLog(watchKey) ?? getPerformanceLog(sessionKey)
  const logged = perfLog?.exercises[assignment.exercise.id]
  const outcomeLine = logged ? formatOutcomeLine(logged, hasOutcome, fields.includes('time')) : null

  return (
    <motion.div
      {...riseIn(index)}
      className="flex items-start gap-4 rounded-lg border border-border bg-card p-4 hover:border-primary/30 transition-colors"
    >
      {/* Index + preview */}
      <div className="shrink-0 flex flex-col items-center gap-1">
        <span className="flex size-6 items-center justify-center rounded-full bg-muted text-[10px] font-semibold text-muted-foreground">
          {index + 1}
        </span>
        <ExercisePreviewPopover
          exerciseId={assignment.exercise.id}
          exerciseName={assignment.exercise.name}
          category={assignment.exercise.category}
        />
      </div>

      {/* Main content */}
      <div className="flex-1 min-w-0">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <div className="flex items-center gap-1.5">
              <h4 className="text-sm font-semibold text-foreground">{assignment.exercise.name}</h4>
              {onSwap && !assignment.load.module_id && (
                <Tip label="Swap for an alternative"><button
                  type="button"
                  onClick={onSwap}
                  className="rounded p-0.5 text-muted-foreground/60 hover:text-primary transition-colors"
                  aria-label={`Swap ${assignment.exercise.name}`}
                >
                  <ArrowLeftRight className="size-3" />
                </button></Tip>
              )}
            </div>
            {loadStr && (
              <p className="mt-0.5 text-xs font-mono text-primary">{loadStr}</p>
            )}
            {scaledFromText(assignment) && (
              <p className="mt-0.5 text-[11px] text-muted-foreground">{scaledFromText(assignment)}</p>
            )}
            {scaledLoadText(assignment) && (
              <p className="mt-0.5 text-[11px] text-muted-foreground">{scaledLoadText(assignment)}</p>
            )}
            {assignment.load_note && (
              <p className="mt-0.5 text-[11px] text-muted-foreground">{assignment.load_note}</p>
            )}
            {assignment.standard && <StandardChip standardId={assignment.standard.id} />}
            {assignment.standard && <SessionSuggestion standardId={assignment.standard.id} sessionKey={sessionKey} />}
          </div>
          {hasSets && (
            <PerformanceLogger
              // In rounds of blocks the sets are done once a round.
              sets={assignment.load.sets! * Math.max(1, assignment.load.repeat?.rounds ?? 1)}
              exerciseId={assignment.exercise.id}
              sessionKey={sessionKey}
              prescribedRpe={assignment.load.target_rpe}
              prescribedWeightKg={assignment.load.weight_kg}
              hold={isHoldSlot(assignment.slot_type, assignment.load, assignment.exercise)}
              prescribedSeconds={assignment.load.hold_seconds}
            />
          )}
          {(assignment.slot_type === 'skill_practice' || assignment.load.module_id) && (
            <CleanToggle sessionKey={sessionKey} exerciseId={assignment.exercise.id} clean={logged?.clean === true} />
          )}
          {hasOutcome && (
            <OutcomeLogger
              slotType={assignment.slot_type!}
              exercise={assignment.exercise}
              exerciseId={assignment.exercise.id}
              sessionKey={sessionKey}
              load={assignment.load}
              standard={assignment.standard}
            />
          )}
        </div>
        {assignment.load.conditional && (
          <p className="mt-1.5 text-xs text-muted-foreground">Forecast: advance only after clean completion at the prescribed effort.</p>
        )}
        {assignment.notes && (
          <p className="mt-1.5 text-[11px] text-muted-foreground leading-relaxed">{assignment.notes}</p>
        )}
        {assignment.exercise.notes && !assignment.notes && (
          <p className="mt-1.5 text-[11px] text-muted-foreground/70 leading-relaxed italic">
            {assignment.exercise.notes}
          </p>
        )}
        {logged && (logged.sets.length > 0 || outcomeLine) && (
          <div className="mt-2 border-t border-border/40 pt-2">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground mb-1">Logged</p>
            <div className="flex flex-col gap-0.5">
              {outcomeLine && (
                <p className="text-[11px] text-muted-foreground font-mono">{outcomeLine}</p>
              )}
              {logged.sets.map((s: SetPerformance, i: number) => (
                <p key={i} className="text-[11px] text-muted-foreground font-mono">
                  {formatSetLine(s, i)}
                </p>
              ))}
            </div>
          </div>
        )}
      </div>
    </motion.div>
  )
}

/** "12 rounds · 20 min · 5.2 km" from the outcome fields; null when none is logged. */
/** "Clean": the skill was practised with every rep owned — how movements are
 *  earned where the package asks for quality, not attendance. */
function CleanToggle({ sessionKey, exerciseId, clean }: { sessionKey: string; exerciseId: string; clean: boolean }) {
  const setExerciseClean = useBioStore((s) => s.setExerciseClean)
  return (
    <Tip label="Every rep owned"><button
      type="button"
      onClick={() => setExerciseClean(sessionKey, exerciseId, !clean)}
      aria-pressed={clean}
      aria-label={`Clean: ${exerciseId}`}
      className={cn(
        'rounded border px-2 py-0.5 text-[10px] font-medium transition-colors',
        clean ? 'border-done/50 bg-done/10 text-done'
              : 'border-border text-muted-foreground hover:bg-muted',
      )}
    >
      {clean ? 'Clean ✓' : 'Clean?'}
    </button></Tip>
  )
}

function formatOutcomeLine(p: ExercisePerformance, outcomeRow: boolean, clock = false): string | null {
  const parts: string[] = []
  if (p.rounds != null) parts.push(`${p.rounds} rounds`)
  if (p.durationSec != null) parts.push(clock ? formatClock(p.durationSec) : `${Math.round(p.durationSec / 60)} min`)
  if (p.distanceKm != null) parts.push(`${p.distanceKm} km`)
  // Reps and a hold on the first set are an outcome row's; a lift's sets say
  // theirs on the per-set lines (and the watch writes every set's seconds).
  const first = outcomeRow ? p.sets?.[0] : undefined
  if (first?.repsActual != null) parts.push(`${first.repsActual} reps`)
  if (first?.durationSeconds != null) parts.push(`${first.durationSeconds}s hold`)
  return parts.length > 0 ? parts.join(' · ') : null
}

function formatSetLine(s: SetPerformance, i: number): string {
  const parts: string[] = [`Set ${i + 1}:`]
  if (s.repsActual != null) parts.push(`${s.repsActual} reps`)
  if (s.weightKg != null) parts.push(`@ ${s.weightKg} kg`)
  if (s.durationSeconds != null) parts.push(`${s.durationSeconds}s`)
  if (s.rpe != null) parts.push(`RPE ${s.rpe}`)
  return parts.join(' ')
}
