import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { FilePlus2 } from 'lucide-react'
import type { Exercise } from '@/api/types'
import { useExercises } from '@/api/exercises'
import { manualRefusal, useManualSessions, useSaveManualSession } from '@/api/manual'
import { useDraftPreview } from '@/hooks/useDraftPreview'
import { duplicateOf, fromWire, isBlank, type BuilderProblem } from '@/lib/sessionBuilder'
import { useSessionBuilderStore } from '@/store/sessionBuilderStore'
import { Button } from '@/components/ui/button'
import { FailedState, LoadingState } from '@/components/shared/states'
import { ConfirmDialog } from '@/components/shared/ConfirmDialog'
import { Tip } from '@/components/shared/Tip'
import { SessionEditor } from '@/components/sessions/editor/SessionEditor'
import { SessionPreview } from '@/components/sessions/editor/SessionPreview'
import { announce } from '@/lib/announce'
import { SavedSessions } from './SavedSessions'

/**
 * Dev Lab ▸ Session builder (docs/roadmap.md item 24): compose a session from
 * existing exercises — search or drag them in, arrange them in blocks, set
 * their numbers and how they move — see it as the app will draw it, save it,
 * and put it on a day. The server reads the draft; nothing here words a
 * prescription.
 *
 * The editor is `SessionEditor` (shared with Explore's edit dialog); this
 * panel keeps the draft in the persisted builder store, opens a saved session
 * from `?edit=`, and lists the saved ones. ⌘/Ctrl+Enter saves from anywhere.
 */
export function SessionBuilderPanel() {
  const exercisesQuery = useExercises()
  const saved = useManualSessions()
  const save = useSaveManualSession()
  const { draft, dirty, edit, open, saved: markSaved, reset } = useSessionBuilderStore()
  const [refused, setRefused] = useState<{ problems: BuilderProblem[]; message: string } | null>(null)
  const [replacing, setReplacing] = useState<(() => void) | null>(null)

  const exercises = useMemo(() => exercisesQuery.data ?? [], [exercisesQuery.data])

  // `/dev?tab=session&edit=<id>` opens a saved session, once, when nothing unsaved is in the way.
  const [params, setParams] = useSearchParams()
  const linked = params.get('edit')
  useEffect(() => {
    if (!linked || !saved.data) return
    const session = saved.data.sessions.find((s) => s.id === linked)
    const now = useSessionBuilderStore.getState()
    if (session && now.draft.id !== linked && !(now.dirty && !isBlank(now.draft))) now.open(fromWire(session))
    params.delete('edit')
    setParams(params, { replace: true })
  }, [linked, saved.data, params, setParams])
  const catalog = useMemo(() => Object.fromEntries(exercises.map((e) => [e.id, e])) as Record<string, Exercise>, [exercises])
  const reading = useDraftPreview(draft, catalog, refused?.problems)
  const { wire, blank, problems } = reading

  /** Open another session in the builder, asking first when this one has unsaved work. */
  const replaceDraft = (next: () => void) => (dirty && !blank ? setReplacing(() => next) : next())

  function saveNow() {
    setRefused(null)
    save.mutate(wire, {
      onSuccess: ({ session }) => { markSaved(fromWire(session)); announce(`${session.name} saved.`) },
      onError: (e) => setRefused(manualRefusal(e)),
    })
  }

  if (exercisesQuery.isLoading) return <div className="p-6"><LoadingState shape="list" label="Loading exercises" /></div>
  if (exercisesQuery.isError) {
    return <div className="p-6"><FailedState title="Could not load the exercises" error={exercisesQuery.error} onRetry={() => exercisesQuery.refetch()} /></div>
  }

  return (
    <>
      <SessionEditor
        className="p-6"
        draft={draft}
        onChange={(next) => { setRefused(null); edit(() => next) }}
        exercises={exercises}
        catalog={catalog}
        problems={problems}
        refusal={refused && refused.problems.length === 0 ? refused.message : null}
        onSubmit={blank || save.isPending ? undefined : saveNow}
        footer={(
          <>
            <Button variant="outline" onClick={() => replaceDraft(reset)}><FilePlus2 className="size-4" /> New</Button>
            <Tip label={draft.id ? 'Save changes' : 'Save session'} keys="⌘ ↵">
              <Button onClick={saveNow} loading={save.isPending} disabled={blank}>{draft.id ? 'Save changes' : 'Save session'}</Button>
            </Tip>
          </>
        )}
        aside={(
          <>
            <SessionPreview reading={reading} />
            <section aria-label="Saved sessions" className="flex flex-col gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Saved sessions</h3>
              {saved.isLoading && <LoadingState shape="list" count={2} label="Loading your sessions" />}
              {saved.isError && <FailedState size="compact" title="Could not load your sessions" error={saved.error} onRetry={() => saved.refetch()} />}
              {saved.data && (
                <SavedSessions sessions={saved.data.sessions} currentId={draft.id}
                  onEdit={(s) => replaceDraft(() => open(fromWire(s)))}
                  onDuplicate={(s) => replaceDraft(() => open(duplicateOf(s)))}
                  onDeleted={(id) => { if (draft.id === id) reset() }} />
              )}
            </section>
          </>
        )}
      />
      <ConfirmDialog
        open={replacing !== null}
        onOpenChange={(o) => { if (!o) setReplacing(null) }}
        title="Leave this session unsaved?"
        description="What you changed since the last save is lost."
        confirmLabel="Leave it"
        destructive
        onConfirm={() => { replacing?.(); setReplacing(null) }}
      />
    </>
  )
}
