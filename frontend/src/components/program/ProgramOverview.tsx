import { ChartFrame } from '@/components/shared/ChartFrame'
import { FALLBACK_HEX, SERIES, VOLUME_HEX } from '@/lib/dataColors'
import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ModalityDonut } from '@/components/dashboard/ModalityDonut'
import { cn } from '@/lib/utils'
import { Badge } from '@/components/ui/badge'
import { PHASE_COLORS } from '@/lib/phaseColors'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ReferenceArea,
} from 'recharts'
import type { GeneratedProgram, ModalityId, WeekVolumeSummary } from '@/api/types'
import type { PhaseSegment } from '@/hooks/usePhaseCalendar'
import { usePhilosophies } from '@/api/philosophies'
import { MODALITY_COLORS } from '@/lib/modalityColors'
import { PhaseChangeList, PhaseMatrix } from './PhaseChanges'
import { findPhaseSummary } from '@/lib/phaseSummary'
import { CompositionTracks } from './CompositionTracks'
import { useChartEntry } from '@/lib/chartMotion'
import { Plus } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useBuilderStore } from '@/store/builderStore'
import { useProgramStore } from '@/store/programStore'

// ── Category config (for backend volume summary bars — 4 fixed buckets) ───────

const VOL_CATEGORIES = [
  { id: 'Strength',     color: VOLUME_HEX.Strength },
  { id: 'Conditioning', color: VOLUME_HEX.Conditioning },
  { id: 'Durability',   color: VOLUME_HEX.Durability },
  { id: 'Mobility',     color: VOLUME_HEX.Mobility },
] as const

// Strength minutes for the bars: a set counts four minutes, and a session with
// no sets (a Nerd Math swing, a pentathlon event) counts its timed minutes,
// which it used to drop — Wildman's power days vanished from the bar.
function strengthMinutes(s: WeekVolumeSummary): number {
  return s.strength_sets * 4 + (s.strength_minutes ?? 0)
}

// Phase words come only from the program's own goal (src/phases.py): each
// philosophy names and describes its own phases. There used to be one map of
// text per phase kind here, written from Uphill Athlete, Gym Jones, CrossFit
// and Filly, so a Wildman program's base phase read as Uphill's.

// ── Helpers ────────────────────────────────────────────────────────────────────

function fmtDur(minMin: number, maxMin: number): string {
  const fmt = (m: number) => {
    if (m <= 0) return ''
    const h = Math.floor(m / 60)
    const rem = Math.round(m % 60)
    if (h === 0) return `${rem}m`
    return rem > 0 ? `${h}h ${rem}m` : `${h}h`
  }
  if (minMin <= 0 && maxMin <= 0) return ''
  if (minMin === maxMin || minMin <= 0) return fmt(maxMin)
  return `${fmt(minMin)}–${fmt(maxMin)}`
}

interface ArchetypeRow {
  name: string
  color: string
  count: number
  minDur: number
  maxDur: number
  modality: string
}

function buildArchetypeRows(
  program: GeneratedProgram,
  startWeek: number,
  endWeek: number
): ArchetypeRow[] {
  const map = new Map<string, ArchetypeRow>()

  for (const week of program.weeks ?? []) {
    if (week.week_number < startWeek || week.week_number > endWeek) continue
    for (const sessions of Object.values(week.schedule)) {
      for (const session of sessions) {
        if (!session.archetype) continue
        const dur = session.duration_min ?? session.archetype.duration_estimate_minutes ?? 0
        const mod = session.modality as ModalityId
        const color = MODALITY_COLORS[mod]?.hex ?? FALLBACK_HEX
        const name = session.archetype.name

        const existing = map.get(name)
        if (existing) {
          existing.count++
          existing.minDur = Math.min(existing.minDur, dur)
          existing.maxDur = Math.max(existing.maxDur, dur)
        } else {
          map.set(name, { name, color, count: 1, minDur: dur, maxDur: dur, modality: mod })
        }
      }
    }
  }

  return Array.from(map.values()).sort((a, b) => b.count - a.count)
}

interface WeekVolRow {
  week: number
  strength: number
  conditioning: number
  durability: number
  mobility: number
  sessions: number
}

function buildWeekVolRows(
  program: GeneratedProgram,
  startWeek: number,
  endWeek: number
): WeekVolRow[] {
  const rows: WeekVolRow[] = []
  const volSummary = program.volume_summary ?? []

  for (let w = startWeek; w <= endWeek; w++) {
    const vs = volSummary.find((s) => s.week_number === w)
    const weekData = program.weeks?.find((wk) => wk.week_number === w)
    const sessionCount = weekData
      ? Object.values(weekData.schedule).flat().length
      : 0

    rows.push({
      week: w,
      strength: vs ? strengthMinutes(vs) : 0,
      conditioning: vs?.cond_minutes ?? 0,
      durability: vs?.dur_minutes ?? 0,
      mobility: vs?.mob_minutes ?? 0,
      sessions: sessionCount,
    })
  }
  return rows
}

// ── Component ─────────────────────────────────────────────────────────────────

interface ProgramOverviewProps {
  program: GeneratedProgram
  segments: PhaseSegment[]
}

export function ProgramOverview({ program, segments }: ProgramOverviewProps) {
  const drawIn = useChartEntry()
  const [expandedPhases, setExpandedPhases] = useState<Set<string>>(new Set())

  const { data: philosophies } = usePhilosophies()

  const { goal, volume_summary, phase_summary } = program as GeneratedProgram & {
    minimum_prerequisites?: Record<string, number>
  }

  // The blurb above is written from the requested philosophy alone, so it cannot
  // show that a program actually drew on other packages. Count what was emitted.
  const sourceMix = useMemo(() => {
    const counts = new Map<string, { label: string; borrowed: boolean; count: number }>()
    let total = 0
    for (const week of program.weeks ?? []) {
      for (const sessions of Object.values(week.schedule ?? {})) {
        for (const session of sessions) {
          const p = session.provenance
          if (!p?.package) continue
          total++
          const entry = counts.get(p.package)
          if (entry) entry.count++
          else counts.set(p.package, {
            label: p.label ?? p.package.replace(/_/g, ' '),
            borrowed: p.borrowed,
            count: 1,
          })
        }
      }
    }
    return {
      total,
      packages: [...counts.entries()]
        .map(([id, v]) => ({ id, ...v }))
        .sort((a, b) => b.count - a.count),
    }
  }, [program])

  const coverage = program.coverage_report

  // Programs saved from iOS after a replace/move only contain `weeks` — goal and
  // volume_summary are absent. Show a graceful empty state rather than crashing.
  if (!goal) {
    return (
      <div className="max-w-5xl mx-auto px-6 py-12 flex flex-col items-center gap-3 text-center">
        <p className="text-sm font-medium text-foreground">Phase overview unavailable</p>
        <p className="text-xs text-muted-foreground max-w-sm leading-relaxed">
          This program was last saved from the iOS app, which doesn&apos;t persist phase metadata.
          Regenerate from the builder to restore phase analysis and volume charts — your workout
          changes are still saved.
        </p>
      </div>
    )
  }

  const prerequisites = (goal?.minimum_prerequisites ?? {}) as Record<string, number>

  const chartData = (volume_summary ?? []).map((s) => ({
    week: `W${s.week_number}`,
    Strength:     strengthMinutes(s),
    Conditioning: s.cond_minutes,
    Durability:   s.dur_minutes,
    Mobility:     s.mob_minutes,
  }))

  function togglePhase(key: string) {
    setExpandedPhases((prev) => {
      const next = new Set(prev)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })
  }

  return (
    <div className="max-w-5xl mx-auto px-6 py-6 space-y-8">

      {/* 1. Program rationale — from the stored program, not the builder draft */}
      {(() => {
        const sources = goal.primary_sources ?? []
        const phils = sources
          .map((id) => philosophies?.find((p) => p.id === id))
          .filter((p): p is NonNullable<typeof p> => !!p)
        if (!sources.length && !goal.notes) return null
        const track = goal.track
        const trackOwner = philosophies?.find((p) => p.id === track?.philosophy_id)
        return (
          <div>
            <h2 className="text-sm font-semibold mb-2">About this Program</h2>
            {(goal.tracks?.length ?? 0) > 1 ? (
              <p className="text-sm text-muted-foreground leading-relaxed">
                Composed from {goal.tracks!.length} tracks — {goal.tracks!.map((t) => t.name).join(', ')} —
                each in its own phases, sharing your week by weight.
              </p>
            ) : phils.length === 1 ? (
              <p className="text-sm text-muted-foreground leading-relaxed">
                Built from the <span className="font-medium text-foreground">{phils[0].name}</span> methodology
                {track ? <>, on its <span className="font-medium text-foreground">{track.name}</span> track.</> : '.'}
              </p>
            ) : phils.length > 1 ? (
              <p className="text-sm text-muted-foreground leading-relaxed">
                Blended from {phils.map((p) => p.name).join(', ')}
                {track && trackOwner ? <> — phases from {trackOwner.name}&apos;s <span className="font-medium text-foreground">{track.name}</span> track.</> : '.'}
              </p>
            ) : (
              <p className="text-sm text-muted-foreground leading-relaxed">{goal.notes}</p>
            )}
            {track?.description && !goal.tracks?.length && (
              <p className="text-xs text-muted-foreground leading-relaxed mt-2">{track.description}</p>
            )}
            <div className="mt-3">
              <CompositionTracks program={program} />
            </div>
            {phils.length > 0 && (
              <div className="flex flex-wrap items-center gap-3 mt-3">
                {phils.map((p) => (
                  <Badge key={p.id} variant="secondary" className="text-xs">{p.id}</Badge>
                ))}
                {phils.length === 1 && (
                  <Link
                    to={`/explore?topic=philosophies&id=${phils[0].id}`}
                    className="text-xs text-primary hover:underline"
                  >
                    About this methodology →
                  </Link>
                )}
              </div>
            )}
          </div>
        )
      })()}

      {/* 1b. Where the sessions actually came from */}
      {(sourceMix.packages.some((p) => p.borrowed) ||
        (coverage?.unfilled_sessions.length ?? 0) > 0 ||
        (coverage?.unfilled_slots.length ?? 0) > 0) && (
        <div className="rounded-xl border bg-card p-4 space-y-3">
          <h3 className="text-xs font-semibold">Sources used</h3>
          <div className="flex flex-wrap gap-1.5">
            {sourceMix.packages.map((p) => (
              <Badge
                key={p.id}
                variant={p.borrowed ? 'outline' : 'secondary'}
                className="text-xs"
              >
                {p.borrowed ? `via ${p.label}` : p.label} · {p.count}
                {sourceMix.total ? ` (${Math.round((100 * p.count) / sourceMix.total)}%)` : ''}
              </Badge>
            ))}
          </div>
          {(coverage?.unfilled_sessions.length ?? 0) > 0 && (
            <p className="text-xs text-muted-foreground leading-relaxed">
              {coverage!.unfilled_sessions.length} session
              {coverage!.unfilled_sessions.length === 1 ? '' : 's'} left unfilled —{' '}
              {[...new Set(coverage!.unfilled_sessions.map((u) => u.modality.replace(/_/g, ' ')))].join(', ')}{' '}
              has no archetype in this philosophy&apos;s package.
            </p>
          )}
          {(coverage?.unfilled_slots.length ?? 0) > 0 && (
            <p className="text-xs text-muted-foreground leading-relaxed">
              {coverage!.unfilled_slots.length} slot
              {coverage!.unfilled_slots.length === 1 ? '' : 's'} left unfilled rather than
              filled from another philosophy.
            </p>
          )}
        </div>
      )}

      {/* 2. Phase cards — two separate cards per phase */}
      {segments.length > 0 && (
        <div>
          <h2 className="text-sm font-semibold mb-3">Training Phases</h2>
          <div className="space-y-4">
            {segments.map((seg, segIndex) => {
              const colors = PHASE_COLORS[seg.phase]
              const phaseLabel = seg.name ?? colors.label
              const phaseKey = `${seg.phaseId ?? seg.phase}-${seg.startWeek}`
              const isExpanded = expandedPhases.has(phaseKey)
              // This phase's own words, from the philosophy that owns it.
              const entry = seg.entry
              const hasText = !!(entry?.description || entry?.adaptations?.length || entry?.intensity)

              // Volume data
              const phaseVolWeeks = (volume_summary ?? []).filter(
                (s) => s.week_number >= seg.startWeek && s.week_number <= seg.endWeek
              )
              const volData = [
                { ...VOL_CATEGORIES[0], minutes: phaseVolWeeks.reduce((sum, s) => sum + strengthMinutes(s), 0) },
                { ...VOL_CATEGORIES[1], minutes: phaseVolWeeks.reduce((sum, s) => sum + s.cond_minutes, 0) },
                { ...VOL_CATEGORIES[2], minutes: phaseVolWeeks.reduce((sum, s) => sum + s.dur_minutes, 0) },
                { ...VOL_CATEGORIES[3], minutes: phaseVolWeeks.reduce((sum, s) => sum + s.mob_minutes, 0) },
              ].filter(({ minutes }) => minutes > 0)
              const totalMinutes = volData.reduce((sum, { minutes }) => sum + minutes, 0)

              const archetypeRows = buildArchetypeRows(program, seg.startWeek, seg.endWeek)
              const summary = findPhaseSummary(phase_summary, segIndex, segments.length)
              const weekVolRows = buildWeekVolRows(program, seg.startWeek, seg.endWeek)

              // Phase totals
              const totalSessions = weekVolRows.reduce((s, r) => s + r.sessions, 0)
              const totalStrengthSets = phaseVolWeeks.reduce((s, r) => s + r.strength_sets, 0)
              const totalStrengthMinutes = phaseVolWeeks.reduce((s, r) => s + (r.strength_minutes ?? 0), 0)
              const totalConditioning = weekVolRows.reduce((s, r) => s + r.conditioning, 0)
              const totalDurability = weekVolRows.reduce((s, r) => s + r.durability, 0)
              const totalMobility = weekVolRows.reduce((s, r) => s + r.mobility, 0)

              return (
                <div key={phaseKey} className="space-y-0">
                  {/* Two-card row */}
                  <div className="grid grid-cols-2 gap-3">

                    {/* ── Left card: Theory ─────────────────────────── */}
                    <div className="rounded-xl border bg-card overflow-hidden flex flex-col">
                      <div className="h-0.5 w-full" style={{ backgroundColor: colors.hex }} />
                      <div className="p-5 flex flex-col gap-3 flex-1">

                        {/* Header */}
                        <div className="flex items-center justify-between gap-2">
                          <span className={cn(
                            'text-xs font-semibold px-2 py-0.5 rounded-full shrink-0',
                            colors.bg, colors.text
                          )}>
                            {phaseLabel}
                          </span>
                          <span className="text-[10px] font-medium text-muted-foreground/60 uppercase tracking-wider">
                            Theory
                          </span>
                        </div>

                        {/* Week range + focus */}
                        <div>
                          <div className="text-[10px] text-muted-foreground mb-1">
                            {seg.startWeek === seg.endWeek
                              ? `Week ${seg.startWeek}`
                              : `Weeks ${seg.startWeek}–${seg.endWeek}`}
                            {' · '}{seg.weeks} {seg.weeks === 1 ? 'week' : 'weeks'}
                          </div>
                          <p className="text-xs text-muted-foreground leading-relaxed">
                            {seg.focus}
                          </p>
                        </div>

                        {/* Volume bar */}
                        {volData.length > 0 && (
                          <div className="space-y-1.5 mt-auto">
                            <div className="flex h-1 w-full overflow-hidden rounded-full bg-muted">
                              {volData.map(({ id, color, minutes }) => (
                                <div
                                  key={id}
                                  style={{ width: `${(minutes / totalMinutes) * 100}%`, backgroundColor: color }}
                                />
                              ))}
                            </div>
                            <div className="flex flex-wrap gap-x-3 gap-y-0.5">
                              {volData.map(({ id, color }) => (
                                <span key={id} className="text-[10px] text-muted-foreground flex items-center gap-1">
                                  <span className="inline-block size-1.5 rounded-full shrink-0" style={{ backgroundColor: color }} />
                                  {id}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Expanded: the phase's own description */}
                        {isExpanded && (
                          <div className="border-t pt-4 mt-1 space-y-4">
                            {!hasText && (
                              <p className="text-xs text-muted-foreground leading-relaxed">
                                No description is stored with this program&apos;s phase. Programs generated
                                before phases carried their own text show only the focus — regenerate to see it.
                              </p>
                            )}
                            {entry?.description && (
                              <p className="text-xs text-muted-foreground leading-relaxed">
                                {entry.description}
                              </p>
                            )}
                            {(entry?.adaptations?.length ?? 0) > 0 && (
                              <div className="space-y-1">
                                <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/60">
                                  Key Adaptations
                                </div>
                                <div className="flex flex-wrap gap-1">
                                  {entry!.adaptations!.map((a) => (
                                    <span key={a} className={cn(
                                      'text-[10px] px-1.5 py-0.5 rounded-md border font-medium',
                                      colors.bg, colors.text
                                    )}>
                                      {a}
                                    </span>
                                  ))}
                                </div>
                              </div>
                            )}
                            {entry?.intensity && (
                              <div>
                                <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/60 mb-0.5">
                                  Intensity Profile
                                </div>
                                <p className="text-xs text-muted-foreground">{entry.intensity}</p>
                              </div>
                            )}
                          </div>
                        )}

                      </div>
                    </div>

                    {/* ── Right card: Your program ──────────────────── */}
                    <div className="rounded-xl border bg-card overflow-hidden flex flex-col">
                      <div className="h-0.5 w-full" style={{ backgroundColor: colors.hex }} />
                      <div className="p-5 flex flex-col gap-3 flex-1">

                        {/* Header */}
                        <div className="flex items-center justify-between gap-2">
                          <span className={cn(
                            'text-xs font-semibold px-2 py-0.5 rounded-full shrink-0',
                            colors.bg, colors.text
                          )}>
                            {phaseLabel}
                          </span>
                          <span className="text-[10px] font-medium text-muted-foreground/60 uppercase tracking-wider">
                            Your Program
                          </span>
                        </div>

                        {/* Archetype list */}
                        {archetypeRows.length === 0 ? (
                          <p className="text-xs text-muted-foreground italic">No sessions generated.</p>
                        ) : (
                          <div className="space-y-2 flex-1">
                            {archetypeRows.map((row) => (
                              <div key={row.name} className="flex items-start gap-2">
                                <span
                                  className="inline-block size-1.5 rounded-full shrink-0 mt-1.5"
                                  style={{ backgroundColor: row.color }}
                                />
                                <span
                                  className="text-xs font-semibold tabular-nums shrink-0 w-5 text-right mt-0.5"
                                  style={{ color: row.color }}
                                >
                                  {row.count}×
                                </span>
                                <div className="flex-1 min-w-0">
                                  <div className="text-xs text-foreground leading-snug">{row.name}</div>
                                  <div className="text-[10px] font-medium" style={{ color: row.color }}>
                                    {MODALITY_COLORS[row.modality as ModalityId]?.label ?? row.modality}
                                  </div>
                                </div>
                                {row.maxDur > 0 && (
                                  <span className="text-[10px] text-muted-foreground tabular-nums shrink-0 mt-0.5">
                                    {fmtDur(row.minDur, row.maxDur)}
                                  </span>
                                )}
                              </div>
                            ))}
                          </div>
                        )}

                        {/* The server's phase summary: shape, changes, lifts */}
                        {summary && (
                          <div className="border-t pt-3">
                            <PhaseChangeList summary={summary} />
                          </div>
                        )}

                        {/* Phase summary stats */}
                        <div className="flex gap-3 mt-auto pt-2 border-t">
                          <div className="text-center">
                            <div className="text-sm font-semibold tabular-nums">{totalSessions}</div>
                            <div className="text-[9px] text-muted-foreground">sessions</div>
                          </div>
                          {totalStrengthSets > 0 && (
                            <div className="text-center">
                              <div className="text-sm font-semibold tabular-nums">{totalStrengthSets}</div>
                              <div className="text-[9px] text-muted-foreground">str sets</div>
                            </div>
                          )}
                          {totalStrengthMinutes > 0 && (
                            <div className="text-center">
                              <div className="text-sm font-semibold tabular-nums">{totalStrengthMinutes}m</div>
                              <div className="text-[9px] text-muted-foreground">strength</div>
                            </div>
                          )}
                          {totalConditioning > 0 && (
                            <div className="text-center">
                              <div className="text-sm font-semibold tabular-nums">{totalConditioning}m</div>
                              <div className="text-[9px] text-muted-foreground">conditioning</div>
                            </div>
                          )}
                          {totalDurability > 0 && (
                            <div className="text-center">
                              <div className="text-sm font-semibold tabular-nums">{totalDurability}m</div>
                              <div className="text-[9px] text-muted-foreground">durability</div>
                            </div>
                          )}
                          {totalMobility > 0 && (
                            <div className="text-center">
                              <div className="text-sm font-semibold tabular-nums">{totalMobility}m</div>
                              <div className="text-[9px] text-muted-foreground">mobility</div>
                            </div>
                          )}
                        </div>

                        {/* Expanded: week-by-week breakdown */}
                        {isExpanded && weekVolRows.length > 1 && (
                          <div className="border-t pt-4 mt-1">
                            <div className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground/60 mb-2">
                              Week-by-week
                            </div>
                            <div className="space-y-1.5">
                              {weekVolRows.map((row) => {
                                const rowTotal = row.strength + row.conditioning + row.durability + row.mobility
                                return (
                                  <div key={row.week} className="flex items-center gap-2">
                                    <span className="text-[10px] text-muted-foreground w-7 shrink-0">
                                      W{row.week}
                                    </span>
                                    <span className="text-[10px] text-muted-foreground w-12 shrink-0">
                                      {row.sessions} sess.
                                    </span>
                                    {/* Mini volume bar */}
                                    <div className="flex h-1 flex-1 overflow-hidden rounded-full bg-muted min-w-0">
                                      {row.strength > 0 && (
                                        <div style={{ width: `${(row.strength / rowTotal) * 100}%`, backgroundColor: VOLUME_HEX.Strength }} />
                                      )}
                                      {row.conditioning > 0 && (
                                        <div style={{ width: `${(row.conditioning / rowTotal) * 100}%`, backgroundColor: VOLUME_HEX.Conditioning }} />
                                      )}
                                      {row.durability > 0 && (
                                        <div style={{ width: `${(row.durability / rowTotal) * 100}%`, backgroundColor: VOLUME_HEX.Durability }} />
                                      )}
                                      {row.mobility > 0 && (
                                        <div style={{ width: `${(row.mobility / rowTotal) * 100}%`, backgroundColor: VOLUME_HEX.Mobility }} />
                                      )}
                                    </div>
                                    <span className="text-[10px] text-muted-foreground tabular-nums w-12 text-right shrink-0">
                                      {rowTotal}m
                                    </span>
                                  </div>
                                )
                              })}
                            </div>
                          </div>
                        )}

                      </div>
                    </div>

                  </div>

                  {/* Details toggle — centered below both cards */}
                  <div className="flex justify-center pt-1">
                    <button
                      onClick={() => togglePhase(phaseKey)}
                      className="text-[11px] text-muted-foreground hover:text-foreground transition-colors flex items-center gap-1 px-2 py-1 rounded-md hover:bg-muted/50"
                    >
                      {isExpanded ? (
                        <>Hide details <span className="opacity-60">↑</span></>
                      ) : (
                        <>Details <span className="opacity-60">↓</span></>
                      )}
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* 2b. Sessions and exercises across the phases */}
      {(phase_summary?.length ?? 0) > 1 && <PhaseMatrix summaries={phase_summary!} />}

      {/* 3. Volume progression chart */}
      {chartData.length > 0 && (
        <div>
          <h2 className="text-sm font-semibold mb-3">Volume Progression</h2>
          <ChartFrame label="Volume by week: strength, conditioning, durability and mobility" height={200}
            summary={`${chartData.length} weeks`}>
            <BarChart data={chartData} barSize={6} barGap={1} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
              <XAxis
                dataKey="week"
                tick={{ fontSize: 9, fill: 'var(--muted-foreground)' }}
                axisLine={false}
                tickLine={false}
                interval={chartData.length > 12 ? Math.floor(chartData.length / 12) : 0}
              />
              <YAxis
                tick={{ fontSize: 9, fill: 'var(--muted-foreground)' }}
                axisLine={false}
                tickLine={false}
                width={24}
              />
              <Tooltip
                cursor={{ fill: SERIES.cursor, fillOpacity: 0.08 }}
                contentStyle={{
                  backgroundColor: 'var(--card)',
                  border: '1px solid var(--border)',
                  borderRadius: '8px',
                  fontSize: '11px',
                }}
                formatter={(v) => [`${String(v)} min`]}
              />
              <Legend iconType="circle" iconSize={6} wrapperStyle={{ fontSize: 10 }} />

              {segments.map((seg) => (
                <ReferenceArea
                  key={seg.phase + seg.startWeek}
                  x1={`W${seg.startWeek}`}
                  x2={`W${seg.endWeek}`}
                  fill={PHASE_COLORS[seg.phase]?.hex}
                  fillOpacity={0.06}
                  stroke={PHASE_COLORS[seg.phase]?.hex}
                  strokeOpacity={0.25}
                  label={{ value: seg.name ?? PHASE_COLORS[seg.phase]?.label, position: 'insideTopLeft', fontSize: 8, fill: PHASE_COLORS[seg.phase]?.hex, opacity: 0.7 }}
                />
              ))}

              <Bar {...drawIn} dataKey="Conditioning" fill={VOLUME_HEX.Conditioning} radius={[2, 2, 0, 0]} />
              <Bar {...drawIn} dataKey="Durability"   fill={VOLUME_HEX.Durability} radius={[2, 2, 0, 0]} />
              <Bar {...drawIn} dataKey="Strength"     fill={VOLUME_HEX.Strength} radius={[2, 2, 0, 0]} />
              <Bar {...drawIn} dataKey="Mobility"     fill={VOLUME_HEX.Mobility} radius={[2, 2, 0, 0]} />
            </BarChart>
          </ChartFrame>
        </div>
      )}

      {/* 3b. Priority mix — the modality weights the schedule was built from.
          Lived on the Dashboard's Analytics tab; it describes the program, so
          it belongs with the program. */}
      {goal.priorities && Object.keys(goal.priorities).length > 0 && (
        <div>
          <h2 className="text-sm font-semibold mb-1">Priority Mix</h2>
          <p className="text-xs text-muted-foreground mb-3">
            The modality weights the schedule was allocated from.
          </p>
          <div className="rounded-xl border bg-card p-4 max-w-md">
            <ModalityDonut priorities={goal.priorities} />
          </div>
        </div>
      )}

      {/* 4. Entry standards */}
      {Object.keys(prerequisites).length > 0 && (
        <div>
          <h2 className="text-sm font-semibold mb-1">Entry standards</h2>
          <p className="text-xs text-muted-foreground mb-3">
            Minimum standards recommended before starting this program.{' '}
            <Link to="/explore?topic=standards" className="text-primary hover:underline">
              Compare against the standards →
            </Link>
          </p>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
            {Object.entries(prerequisites).map(([key, val]) => (
              <div key={key} className="rounded-lg border bg-muted/30 px-3 py-2">
                <div className="text-[10px] text-muted-foreground capitalize">
                  {key.replace(/_/g, ' ')}
                </div>
                <div className="text-sm font-semibold">{val}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <NewProgramButton program={program} />
    </div>
  )
}

/** The way to another program, where this one's overview ends: the builder,
 *  opened on this program's methodology, settings and length (blank when it
 *  names none). It replaces nothing itself — the builder previews, and the
 *  preview asks before this program goes to History. */
function NewProgramButton({ program }: { program: GeneratedProgram }) {
  const navigate = useNavigate()
  function start() {
    const { sourceGoalIds, sourceGoalWeights, eventDate } = useProgramStore.getState()
    const ids = sourceGoalIds.filter((id) => id !== '_blended')
    const builder = useBuilderStore.getState()
    if (ids.length > 0) {
      builder.loadFromProgram({
        goalIds: ids,
        goalWeights: sourceGoalWeights,
        constraints: program.constraints ?? {},
        numWeeks: program.weeks.length,
        eventDate,
      })
    } else {
      builder.reset()
    }
    navigate('/program/new')
  }
  return (
    <div className="border-t pt-6">
      <Button variant="outline" className="w-full gap-2 sm:w-auto" onClick={start}>
        <Plus className="size-3.5" aria-hidden="true" />
        Start a new program
      </Button>
      <p className="mt-2 text-xs text-muted-foreground">
        Opens the builder on this program&apos;s settings. This one stays yours until you start the new one, and
        is kept in History after.
      </p>
    </div>
  )
}
