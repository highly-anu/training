import { useMemo, useState } from 'react'
import { AlertTriangle, Check, Clock, Plus, Shuffle, Sparkles } from 'lucide-react'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Textarea } from '@/components/ui/textarea'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Spinner } from '@/components/ui/spinner'
import { SearchField } from '@/components/shared/SearchField'
import { ModalityMark } from '@/components/shared/ModalityMark'
import { EmptyState } from '@/components/shared/EmptyState'
import { QueryState } from '@/components/shared/states'
import { SessionPreviewPanel } from '@/components/session/SessionPreviewPanel'
import { SessionSettings } from './SessionSettings'
import { useGenerateSession } from '@/api/programs'
import { useAddOptions, useComposeSession, type AddCandidate, type AddOverrides, type AddTarget } from '@/api/sessions'
import { manualRefusal, useSaveManualSession } from '@/api/manual'
import { useMethods } from '@/api/methods'
import { useProgramStore } from '@/store/programStore'
import {
  addRefusal, applyFix, composeUnavailable, descriptionProblem, exampleDescriptions, filterLibrary,
  DESCRIPTION_MAX, INTENSITIES, INTENSITY_LABELS, NO_FILTER, type Intensity, type LibraryFilter,
} from '@/lib/addSession'
import { modalityLabel } from '@/lib/modalityColors'
import { announce } from '@/lib/announce'
import { cn } from '@/lib/utils'
import type { ManualSession } from '@/lib/sessionBuilder'
import type { CustomInjuryFlag, ModalityId, Session, TrainingPhase, WeekData } from '@/api/types'

interface AddSessionSheetProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  weekIndex: number
  weekData: WeekData
  day: string
  /** A draft program (the preview): the session goes here instead of the active program. */
  onAdd?: (session: Session) => void
}

/** What is shown in full before anything is saved. */
interface Pending {
  session: Session
  from: 'library' | 'words'
  draft?: ManualSession
}

/**
 * Add a session to a day (frontend-design §7.6.1): describe it and have it
 * written, or pick one from every method's library — both on the profile's
 * equipment, injuries and level, changeable for this one session. The server
 * says what fits and why not; the session opens in full before it is added.
 */
export function AddSessionSheet({ open, onOpenChange, weekIndex, weekData, day, onAdd }: AddSessionSheetProps) {
  const storeAdd = useProgramStore((s) => s.addSession)
  const [overrides, setOverrides] = useState<AddOverrides>({})
  const [customInjuries, setCustomInjuries] = useState<CustomInjuryFlag[] | null>(null)
  const [chosenTab, setChosenTab] = useState<'describe' | 'library' | null>(null)
  const [filter, setFilter] = useState<LibraryFilter>(NO_FILTER)
  const [words, setWords] = useState('')
  const [intensity, setIntensity] = useState<Intensity | 'any'>('any')
  const [tried, setTried] = useState(false)
  const [pending, setPending] = useState<Pending | null>(null)
  const [pickedId, setPickedId] = useState<string | null>(null)
  const [changing, setChanging] = useState(false)
  const [feedback, setFeedback] = useState('')
  const [kept, setKept] = useState(false)

  const target: AddTarget = {
    weekIndex, day, phase: weekData.phase, weekInPhase: weekData.week_in_phase,
    overrides, ...(customInjuries ? { customInjuryFlags: customInjuries } : {}),
  }
  const options = useAddOptions(target, open)
  const generate = useGenerateSession()
  const compose = useComposeSession()
  const save = useSaveManualSession()
  const methods = useMethods()
  const data = options.data
  const composeState = compose.data?.compose ?? data?.compose
  const describeOffered = !!composeState && composeState.reason !== 'not_enabled'
  const tab = chosenTab ?? (describeOffered ? 'describe' : 'library')
  const unavailable = composeUnavailable(composeState)
  const mayKeep = !!methods.data && methods.data.reason !== 'not_enabled'
  const busy = generate.isPending || compose.isPending

  const shown = useMemo(() => filterLibrary(data?.sessions ?? [], filter), [data, filter])
  const examples = useMemo(
    () => exampleDescriptions(data?.day.regions ?? [], data?.constraints.session_time_minutes ?? 30), [data])

  function change(patch: AddOverrides) {
    setOverrides((o) => ({ ...o, ...patch }))
  }

  function pick(row: AddCandidate) {
    if (!data || busy) return
    setPickedId(row.archetype_id)
    generate.mutate({
      modality: row.modality as ModalityId, phase: weekData.phase as TrainingPhase,
      weekInPhase: weekData.week_in_phase ?? 1, isDeload: false,
      constraints: data.constraints, customInjuryFlags: data.customInjuryFlags,
      archetypeId: row.archetype_id, add: true,
    }, { onSuccess: (session) => { setPending({ session, from: 'library' }); announce(`${row.name}, ready to add`) } })
  }

  /** One of the sessions shown, at random: another than the one in front. */
  function surprise() {
    const pool = shown.filter((s) => s.fits && s.archetype_id !== pending?.session.archetype?.id)
    const within = pool.filter((s) => !s.long)
    const from = within.length ? within : pool
    if (from.length) pick(from[Math.floor(Math.random() * from.length)])
  }

  function write(previous?: { draft: ManualSession; feedback?: string }) {
    setTried(true)
    if (descriptionProblem(words) || unavailable) return
    setKept(false)
    compose.mutate({ ...target, description: words.trim(), ...(intensity !== 'any' ? { intensity } : {}),
                     ...(previous ? { previous } : {}) }, {
      onSuccess: (answer) => {
        setPending({ session: answer.session, from: 'words', draft: answer.draft })
        setChanging(false); setFeedback('')
        announce(`${answer.session.archetype?.name ?? 'Session'}, ready to add`)
      },
    })
  }

  function confirm() {
    if (!pending) return
    if (onAdd) onAdd(pending.session)
    else storeAdd(weekIndex, day, pending.session)
    onOpenChange(false)
  }

  function back() {
    setPending(null); setPickedId(null); setChanging(false); setKept(false)
    generate.reset(); compose.reset(); save.reset()
  }

  const failure = generate.isError ? addRefusal(generate.error, 'That session could not be filled. Pick another.')
    : compose.isError ? addRefusal(compose.error, 'That session could not be written. Try other words.') : null

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="flex flex-col p-0 sm:max-w-md">
        <SheetHeader className="shrink-0 border-b px-5 py-4">
          <SheetTitle className="flex items-center gap-2"><Plus className="size-4" /> Add a session</SheetTitle>
          <SheetDescription className="text-xs">
            {day} · an extra: it counts once you do it, and you can remove it.
            {data?.day.text ? ` ${data.day.text}` : ''}
          </SheetDescription>
        </SheetHeader>

        {pending ? (
          <SessionPreviewPanel
            session={pending.session}
            confirmLabel="Add session"
            onConfirm={confirm}
            onBack={back}
            onSearchAgain={pending.from === 'words' ? () => write({ draft: pending.draft! }) : surprise}
            searchAgainLabel="Another"
            searching={busy}
            error={failure}
            extra={pending.from === 'words' && (
              <div className="space-y-2">
                {changing ? (
                  <div className="space-y-2">
                    <Label htmlFor="add-change" className="text-xs">What should change?</Label>
                    <Textarea id="add-change" rows={2} maxLength={300} value={feedback}
                      placeholder="Fewer movements, no jumping, more for the shoulders"
                      onChange={(e) => setFeedback(e.target.value)} />
                    <div className="flex gap-2">
                      <Button variant="outline" className="flex-1" onClick={() => setChanging(false)}>Cancel</Button>
                      <Button className="flex-1" loading={compose.isPending} disabled={!feedback.trim()}
                        onClick={() => write({ draft: pending.draft!, feedback: feedback.trim() })}>
                        Write it again
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="flex gap-2">
                    <Button variant="outline" className="flex-1" disabled={busy} onClick={() => setChanging(true)}>Change it</Button>
                    {mayKeep && pending.draft && (
                      <Button variant="outline" className="flex-1" loading={save.isPending} disabled={kept || busy}
                        onClick={() => save.mutate(pending.draft!, {
                          onSuccess: () => { setKept(true); announce('Kept in My sessions') } })}>
                        {kept ? <><Check className="size-4" /> Kept in My sessions</> : 'Keep in My sessions'}
                      </Button>
                    )}
                  </div>
                )}
                {save.isError && <p role="alert" className="text-xs text-warn">{manualRefusal(save.error).message}</p>}
              </div>
            )}
          />
        ) : (
          <QueryState query={options} loading="list" loadingCount={6} failedTitle="Could not load what you can add"
            className="p-5">
            {(d) => (
              <div className="flex flex-1 flex-col overflow-hidden">
                <div className="shrink-0 px-5 pt-4">
                  <SessionSettings
                    constraints={d.constraints} changed={d.differs} assumed={d.assumed}
                    customInjuries={customInjuries ?? d.customInjuryFlags}
                    onChange={change} onCustomInjuries={setCustomInjuries}
                    onReset={() => { setOverrides({}); setCustomInjuries(null) }} />
                </div>

                <Tabs value={tab} onValueChange={(v) => setChosenTab(v as 'describe' | 'library')}
                  className="flex flex-1 flex-col overflow-hidden">
                  {describeOffered && (
                    <TabsList className="mx-5 mt-4 shrink-0">
                      <TabsTrigger value="describe" className="flex-1">Describe</TabsTrigger>
                      <TabsTrigger value="library" className="flex-1">Library</TabsTrigger>
                    </TabsList>
                  )}

                  {describeOffered && (
                    <TabsContent value="describe" className="mt-0 flex flex-1 flex-col overflow-hidden">
                      <div className="flex-1 space-y-4 overflow-y-auto px-5 pt-4">
                        <div className="space-y-1.5">
                          <Label htmlFor="add-words" className="text-xs">What do you want to do?</Label>
                          <Textarea id="add-words" rows={4} maxLength={DESCRIPTION_MAX} value={words}
                            aria-invalid={tried && !!descriptionProblem(words)}
                            placeholder="What to work on, how hard, anything to avoid"
                            onChange={(e) => setWords(e.target.value)} />
                          {tried && descriptionProblem(words) && (
                            <p role="alert" className="text-xs text-warn">{descriptionProblem(words)}</p>
                          )}
                        </div>
                        <div className="flex flex-wrap gap-1.5" aria-label="Examples">
                          {examples.map((e) => (
                            <button key={e} type="button" onClick={() => setWords(e)}
                              className="rounded-full border border-border px-2.5 py-1 text-left text-[11px] text-muted-foreground hover:border-primary/40 hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
                              {e}
                            </button>
                          ))}
                        </div>
                        <div className="space-y-1.5">
                          <Label htmlFor="add-intensity" className="text-xs">How hard</Label>
                          <Select value={intensity} onValueChange={(v) => setIntensity(v as Intensity | 'any')}>
                            <SelectTrigger id="add-intensity" className="h-9 text-xs"><SelectValue /></SelectTrigger>
                            <SelectContent>
                              <SelectItem value="any">As the words say</SelectItem>
                              {INTENSITIES.map((i) => <SelectItem key={i} value={i}>{INTENSITY_LABELS[i]}</SelectItem>)}
                            </SelectContent>
                          </Select>
                        </div>
                        <p className="text-[11px] text-muted-foreground">
                          Written from the exercises your equipment, injuries and level allow, then checked and loaded
                          by the app. You see it in full before it is added.
                        </p>
                      </div>
                      <div className="shrink-0 space-y-2 border-t px-5 py-4">
                        {(unavailable || failure) && (
                          <p role="alert" className="flex items-start gap-2 text-xs text-warn">
                            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden /> {unavailable ?? failure}
                          </p>
                        )}
                        <Button className="w-full" loading={compose.isPending} disabled={!!unavailable} onClick={() => write()}>
                          <Sparkles className="size-4" /> Write the session
                        </Button>
                        {composeState && !unavailable && (
                          <p className="text-center text-[11px] text-muted-foreground">
                            {composeState.remaining} of {composeState.daily} left today
                          </p>
                        )}
                      </div>
                    </TabsContent>
                  )}

                  <TabsContent value="library" className="mt-0 flex flex-1 flex-col overflow-hidden px-5 pt-4">
                    <div className="shrink-0 space-y-3">
                      <SearchField value={filter.query} placeholder="Search sessions and methods"
                        onChange={(query) => setFilter((f) => ({ ...f, query }))} />
                      <div className="grid grid-cols-2 gap-2">
                        <Select value={filter.kind ?? 'all'}
                          onValueChange={(kind) => setFilter((f) => ({ ...f, kind: kind === 'all' ? null : kind }))}>
                          <SelectTrigger className="h-8 text-xs" aria-label="Kind of session"><SelectValue /></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="all">Every kind</SelectItem>
                            {d.kinds.filter((k) => k.count > 0 || !filter.onlyFits).map((k) => (
                              <SelectItem key={k.modality} value={k.modality}>
                                <span className="flex items-center gap-2">
                                  <ModalityMark modality={k.modality} size="sm" /> {modalityLabel(k.modality)} · {k.count}
                                </span>
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <Select value={filter.pkg} onValueChange={(pkg) => setFilter((f) => ({ ...f, pkg }))}>
                          <SelectTrigger className="h-8 text-xs" aria-label="Method"><SelectValue /></SelectTrigger>
                          <SelectContent>
                            <SelectItem value="all">Every method</SelectItem>
                            {d.packages.some((p) => p.inProgram) && <SelectItem value="program">This program</SelectItem>}
                            {d.packages.some((p) => p.yours) && <SelectItem value="yours">Your methods</SelectItem>}
                            {d.packages.map((p) => (
                              <SelectItem key={p.id} value={p.id}>{p.name ?? p.id} · {p.count}</SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </div>
                      <div className="flex items-center justify-between gap-3">
                        <p className="text-[11px] text-muted-foreground tabular-nums" aria-live="polite">
                          {shown.length} {shown.length === 1 ? 'session' : 'sessions'}
                        </p>
                        <Label htmlFor="add-fits" className="flex shrink-0 items-center gap-2 text-xs font-normal">
                          <Switch id="add-fits" checked={filter.onlyFits}
                            onCheckedChange={(onlyFits) => setFilter((f) => ({ ...f, onlyFits }))} />
                          Only what fits
                        </Label>
                      </div>
                    </div>

                    <div className="-mx-1 mt-3 flex-1 overflow-y-auto px-1 pb-2">
                      {shown.length === 0 ? (
                        <EmptyState title="Nothing matches"
                          description={filter.onlyFits
                            ? 'Turn off "Only what fits" to see what your settings rule out, and why.'
                            : 'Try another kind or method.'} />
                      ) : (
                        <ul className="space-y-1.5">
                          {shown.map((s) => (
                            <LibraryRow key={s.archetype_id} row={s} busy={busy} loading={pickedId === s.archetype_id && generate.isPending}
                              onPick={() => pick(s)}
                              onFix={s.reason?.fix ? () => setOverrides((o) => applyFix(d.constraints, o, s.reason!.fix!.patch)) : undefined} />
                          ))}
                        </ul>
                      )}
                    </div>

                    <div className="-mx-5 shrink-0 space-y-2 border-t px-5 py-4">
                      {failure && <p role="alert" className="text-xs text-warn">{failure}</p>}
                      <Button variant="outline" className="w-full" disabled={busy || !shown.some((s) => s.fits)} onClick={surprise}>
                        <Shuffle className="size-4" /> Surprise me
                      </Button>
                    </div>
                  </TabsContent>
                </Tabs>
              </div>
            )}
          </QueryState>
        )}
      </SheetContent>
    </Sheet>
  )
}

function LibraryRow({ row, busy, loading, onPick, onFix }: {
  row: AddCandidate; busy: boolean; loading: boolean; onPick: () => void; onFix?: () => void
}) {
  return (
    <li className={cn('rounded-lg border border-border', !row.fits && 'bg-muted/20')}>
      <button type="button" onClick={onPick} disabled={busy || !row.fits}
        className="flex w-full items-start gap-3 rounded-lg px-3 py-2.5 text-left hover:bg-muted/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:hover:bg-transparent">
        <ModalityMark modality={row.modality} icon={row.icon ?? undefined} size="md" tile />
        <span className="min-w-0 flex-1">
          <span className={cn('block truncate text-xs font-semibold', !row.fits && 'text-muted-foreground')}>{row.name}</span>
          <span className="block truncate text-[11px] text-muted-foreground">
            {[modalityLabel(row.modality), row.packageName].filter(Boolean).join(' · ')}
          </span>
          {row.reason && <span className="mt-0.5 block text-[11px] text-warn">{row.reason.text}</span>}
          {row.why && <span className="mt-0.5 block text-[11px] text-muted-foreground">{row.why}</span>}
        </span>
        <span className="mt-0.5 flex shrink-0 items-center gap-1 text-[11px] tabular-nums text-muted-foreground">
          {loading ? <Spinner className="size-3.5 text-primary" /> : row.minutes ? <><Clock className="size-3" aria-hidden /> {row.minutes} min</> : null}
        </span>
      </button>
      {onFix && (
        <div className="border-t border-border/60 px-3 py-1.5">
          <Button type="button" variant="ghost" size="sm" className="h-7 px-2 text-xs" onClick={onFix}>
            <Plus className="size-3.5" /> {row.reason!.fix!.text}
          </Button>
        </div>
      )}
    </li>
  )
}
