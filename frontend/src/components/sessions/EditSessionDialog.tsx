import { useEffect, useMemo, useState, type ReactNode } from 'react'
import type { Exercise } from '@/api/types'
import { useExercises } from '@/api/exercises'
import { format, parseISO } from 'date-fns'
import {
  applyRefusal, manualRefusal, methodSessionPreviewPath, useApplyManualSession, useApplyMethodSession, useManualSessions, useMethodSession,
  useSaveManualSession, useSaveMethodSession, type DescribedSession, type ProgramAhead, type SavedSession,
} from '@/api/manual'
import { useDraftPreview } from '@/hooks/useDraftPreview'
import { emptyDraft, fromWire, toWire, type BuilderProblem, type DraftSession } from '@/lib/sessionBuilder'
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/shared/ConfirmDialog'
import { FailedState, LoadingState } from '@/components/shared/states'
import { Tip } from '@/components/shared/Tip'
import { SessionEditor } from '@/components/sessions/editor/SessionEditor'
import { SessionPreview } from '@/components/sessions/editor/SessionPreview'
import { announce } from '@/lib/announce'

/** What a draft is, for "has it changed": its wire form, without the editor's uids. */
const shape = (draft: DraftSession) => JSON.stringify(toWire(draft))

/** A draft kept for this tab, so a reload does not lose an edit; only against the session it was made from. */
function kept(key: string, base: string): DraftSession | null {
  try {
    const raw = sessionStorage.getItem(key)
    const stored = raw ? JSON.parse(raw) as { base?: string; draft?: DraftSession } : null
    return stored?.base === base && stored.draft ? stored.draft : null
  } catch {
    return null
  }
}

function keep(key: string, base: string, draft: DraftSession | null) {
  try {
    if (draft) sessionStorage.setItem(key, JSON.stringify({ base, draft }))
    else sessionStorage.removeItem(key)
  } catch { /* a private window: the draft lives as long as the dialog */ }
}

/**
 * A session of the athlete's own, edited where it is read (Explore): the
 * session builder's editor in a dialog of its own — a mode, with Save and
 * Cancel — the server's preview beside it. `sessionId` is one of their
 * hand-built sessions, `new` for one composed from nothing, or, with
 * `packageId`, a session of one of their methods: what saving it would change
 * beyond the edit is said first (src/method_sessions.py), and the save is the
 * method's next revision. Closing a changed draft asks first.
 */
export function EditSessionDialog({ sessionId, packageId = null, onClose, onSaved }: {
  sessionId: string
  /** The method the session is in, when it is not one of "My sessions". */
  packageId?: string | null
  onClose: () => void
  /** After a save: the session as the server describes it, whether it is new, and the package it is in. */
  onSaved: (session: DescribedSession, created: boolean, packageId: string | null) => void
}) {
  const exercisesQuery = useExercises()
  const inMethod = packageId !== null
  const saved = useManualSessions(!inMethod)
  const method = useMethodSession(packageId, sessionId)
  const creating = !inMethod && sessionId === 'new'
  const source = inMethod ? method.data?.session ?? null
    : creating ? null : saved.data?.sessions.find((s) => s.id === sessionId) ?? null
  const read = inMethod ? method : saved
  // A method's session whose save would change more than the edit: read and accepted first.
  const [accepted, setAccepted] = useState(false)
  const [asking, setAsking] = useState(false)
  // The editor says whether it has unsaved work; the dialog asks before letting it go.
  const [dirty, setDirty] = useState(false)
  // Saved, and the program has it on days ahead: the one question left.
  const [ahead, setAhead] = useState<{ session: DescribedSession; program: ProgramAhead; packageId: string | null } | null>(null)
  const finish = (session: DescribedSession, packageId: string | null) => onSaved(session, creating, packageId)

  let body: ReactNode
  let title = creating ? 'New session' : source ? `Editing ${source.name}` : 'Edit session'
  if (ahead) {
    title = `Saved ${ahead.session.name}`
    body = <AheadStep session={ahead.session} program={ahead.program} methodId={packageId}
      onDone={() => finish(ahead.session, ahead.packageId)} />
  } else if (exercisesQuery.isLoading || (!creating && read.isLoading)
    // A method's session is edited at the revision read now, never a cached one.
    || (inMethod && !method.isError && !method.isFetchedAfterMount)) {
    body = <LoadingState shape="list" label="Loading the session" className="p-6" />
  } else if (exercisesQuery.isError || read.isError) {
    const failed = exercisesQuery.isError ? exercisesQuery : read
    body = <div className="p-6"><FailedState title="Could not load the session" error={failed.error} onRetry={() => failed.refetch()} /></div>
  } else if (!creating && !source) {
    title = 'Edit session'
    body = (
      <Notice onClose={onClose}>
        {inMethod ? 'This session is not one of this method\'s own, so it cannot be edited here.' : 'This is not one of the sessions you composed, so it cannot be edited here.'}
      </Notice>
    )
  } else if (inMethod && method.data?.refusal) {
    body = <Notice onClose={onClose}>{method.data.refusal}</Notice>
  } else if (inMethod && method.data && method.data.losses.length > 0 && !accepted) {
    title = `Before you edit ${source?.name ?? 'this session'}`
    body = <LossesStep losses={method.data.losses} onCancel={onClose} onAccept={() => setAccepted(true)} />
  } else {
    body = (
      <DraftEditor key={sessionId} sessionId={sessionId} source={source} exercises={exercisesQuery.data ?? []}
        packageId={inMethod ? packageId : saved.data?.packageId ?? null}
        method={inMethod && method.data ? { packageId: packageId!, revision: method.data.revision } : null}
        onDirty={setDirty} onCancel={() => (dirty ? setAsking(true) : onClose())}
        onSaved={(session, packageId, program) => (program && program.uses > 0
          ? setAhead({ session, program, packageId }) : finish(session, packageId))} />
    )
  }

  return (
    <>
      <Dialog open onOpenChange={(open) => {
        if (open) return
        // After the save, closing is keeping the program as planned.
        if (ahead) finish(ahead.session, ahead.packageId)
        else if (dirty) setAsking(true)
        else onClose()
      }}>
        <DialogContent
          // A mode, not a question: the whole screen on a phone, most of it above.
          className="flex h-dvh w-full max-w-none flex-col gap-0 overflow-hidden rounded-none p-0 sm:h-[90vh] sm:max-w-5xl sm:rounded-lg"
          onEscapeKeyDown={(e) => { if (ownsEscape(e.target)) e.preventDefault() }}
          // The work starts at finding an exercise (§7.8): the search, else an empty session's first field.
          onOpenAutoFocus={(e) => {
            const field = (e.currentTarget as HTMLElement | null)?.querySelector<HTMLElement>('input[role="combobox"]')
            if (field) { e.preventDefault(); field.focus() }
          }}
        >
          <header className="flex shrink-0 items-center gap-3 border-b py-3.5 pl-6 pr-12">
            <DialogTitle className="truncate text-base font-semibold">{title}</DialogTitle>
            <DialogDescription className="sr-only">
              Change the session's exercises, their numbers and their order. Nothing is kept until you save.
            </DialogDescription>
          </header>
          {body}
        </DialogContent>
      </Dialog>
      <ConfirmDialog
        open={asking}
        onOpenChange={(o) => { if (!o) setAsking(false) }}
        title="Leave without saving?"
        description="What you changed in this session is lost."
        confirmLabel="Discard changes"
        destructive
        onConfirm={() => { setAsking(false); keep(`session-edit:${sessionId}`, '', null); onClose() }}
      />
    </>
  )
}

function Notice({ children, onClose }: { children: ReactNode; onClose: () => void }) {
  return (
    <div className="flex flex-col items-start gap-3 p-6 text-sm">
      <p className="max-w-lg">{children}</p>
      <Button variant="outline" onClick={onClose}>Close</Button>
    </div>
  )
}

/**
 * A method's session the editor writes back with more than the edit changed
 * (the server's words: an exercise choice it keeps one of, a movement picked
 * by its pattern…): said before the editing starts, and the athlete decides.
 */
function LossesStep({ losses, onCancel, onAccept }: { losses: string[]; onCancel: () => void; onAccept: () => void }) {
  return (
    <>
      <div className="min-h-0 flex-1 overflow-y-auto p-6">
        <div className="max-w-lg space-y-3 text-sm">
          <p className="text-base">Saving this session here also changes how your method writes it:</p>
          <ul className="list-disc space-y-1 pl-5">
            {losses.map((l) => <li key={l}>{l}</li>)}
          </ul>
          <p className="text-muted-foreground">Everything else your method wrote about it stays as it is. To keep these, change the session with Revise instead.</p>
        </div>
      </div>
      <footer className="flex shrink-0 flex-wrap items-center justify-end gap-2 border-t px-6 py-3">
        <Button variant="outline" onClick={onCancel}>Cancel</Button>
        <Button onClick={onAccept}>Edit anyway</Button>
      </footer>
    </>
  )
}

/**
 * Escape belongs to what the focus is in before it is the dialog's: a list of
 * suggestions to close, a search to empty, a Replace to give up, the library.
 */
function ownsEscape(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  if (target.closest('[data-own-escape]')) return true
  if (target.getAttribute('role') !== 'combobox') return false
  return target.getAttribute('aria-expanded') === 'true' || (target as HTMLInputElement).value !== ''
    || target.closest('[data-movement]') !== null
}

function DraftEditor({ sessionId, source, exercises, packageId, method, onDirty, onCancel, onSaved }: {
  sessionId: string
  source: DescribedSession | null
  exercises: Exercise[]
  packageId: string | null
  /** A method's session: saved into the method, under the revision it was read at. */
  method: { packageId: string; revision: number } | null
  onDirty: (dirty: boolean) => void
  onCancel: () => void
  onSaved: (session: DescribedSession, packageId: string | null, program?: ProgramAhead) => void
}) {
  const saveManual = useSaveManualSession()
  const saveMethod = useSaveMethodSession(method?.packageId ?? '', sessionId)
  const [revision] = useState(method?.revision ?? 0)
  const save = method ? saveMethod : saveManual
  const storageKey = `session-edit:${sessionId}`
  const [base] = useState(() => shape(source ? fromWire(source) : emptyDraft()))
  const [draft, setDraft] = useState<DraftSession>(() => kept(storageKey, base) ?? (source ? fromWire(source) : emptyDraft()))
  const [refused, setRefused] = useState<{ problems: BuilderProblem[]; message: string } | null>(null)
  const catalog = useMemo(() => Object.fromEntries(exercises.map((e) => [e.id, e])) as Record<string, Exercise>, [exercises])
  const reading = useDraftPreview(draft, catalog, refused?.problems,
    method ? methodSessionPreviewPath(method.packageId, sessionId) : undefined)
  const { wire, blank, problems } = reading
  const dirty = shape(draft) !== base

  useEffect(() => {
    onDirty(dirty)
    keep(storageKey, base, dirty ? draft : null)
  }, [dirty, draft, base, storageKey, onDirty])

  function saveNow() {
    setRefused(null)
    const handlers = {
      onSuccess: ({ session, program }: SavedSession) => {
        keep(storageKey, base, null)
        onDirty(false)
        announce(`${session.name} saved.`)
        onSaved(session, packageId, program)
      },
      onError: (e: unknown) => setRefused(manualRefusal(e)),
    }
    if (method) saveMethod.mutate({ session: wire, revision }, handlers)
    else saveManual.mutate(wire, handlers)
  }
  const canSave = !blank && !save.isPending && (dirty || !source)

  return (
    <>
      <div className="min-h-0 flex-1 overflow-y-auto">
        <SessionEditor
          layout="dialog"
          searchBar
          className="p-6"
          draft={draft}
          onChange={(next) => { setRefused(null); setDraft(next) }}
          exercises={exercises}
          catalog={catalog}
          problems={problems}
          refusal={refused && refused.problems.length === 0 ? refused.message : null}
          onSubmit={canSave ? saveNow : undefined}
          aside={<SessionPreview reading={reading} />}
        />
      </div>
      <footer className="flex shrink-0 flex-wrap items-center justify-end gap-2 border-t px-6 py-3">
        {!source && <p className="mr-auto text-xs text-muted-foreground">Saved to My sessions, where you can put it on a day.</p>}
        {method && <p className="mr-auto text-xs text-muted-foreground">Saved into your method, as its next version.</p>}
        <Button variant="outline" onClick={onCancel}>Cancel</Button>
        <Tip label={source ? 'Save changes' : 'Save session'} keys="⌘ ↵">
          <Button onClick={saveNow} loading={save.isPending} disabled={!canSave}>{source ? 'Save changes' : 'Save session'}</Button>
        </Tip>
      </footer>
    </>
  )
}

const SKIPPED: Record<keyof ProgramAhead['skipped'], (n: number) => string> = {
  done: (n) => `${n} already done or begun ${n === 1 ? 'stays' : 'stay'} as ${n === 1 ? 'it was' : 'they were'}`,
  temporary: (n) => `${n} in a temporary change ${n === 1 ? 'keeps its' : 'keep their'} own`,
  stand_in: (n) => `${n} standing in for another session ${n === 1 ? 'stays' : 'stay'}`,
  laid_out: (n) => `${n} on a program you laid out ${n === 1 ? 'follows' : 'follow'} that program`,
}

/**
 * After a save, when the program has the session on days ahead: use the new
 * version there, or keep the program as planned. Days done, a temporary
 * change's and stand-ins are left alone, and the line says so.
 */
function AheadStep({ session, program, methodId, onDone }: {
  session: DescribedSession; program: ProgramAhead; methodId: string | null; onDone: () => void
}) {
  const applyManual = useApplyManualSession()
  const applyMethod = useApplyMethodSession(methodId ?? '')
  const apply = methodId ? applyMethod : applyManual
  const days = `${program.uses} day${program.uses === 1 ? '' : 's'}`
  const from = program.firstDate ? ` from ${format(parseISO(program.firstDate), 'EEE d MMM')}` : ''
  const left = (Object.entries(program.skipped) as [keyof ProgramAhead['skipped'], number][])
    .filter(([, n]) => n > 0).map(([reason, n]) => SKIPPED[reason](n))
  return (
    <>
      <div className="min-h-0 flex-1 overflow-y-auto p-6">
        <div className="max-w-lg space-y-3 text-sm">
          <p className="text-base">
            Your program has <span className="font-semibold">{session.name}</span> on {days}{from}. Use this version there?
          </p>
          <p className="text-muted-foreground">
            Each of those days is written again from the session as you saved it, for its week; the rest of the program stays as it is.
            {left.length > 0 && ` ${left.join(', ')}.`}
          </p>
          {apply.isError && <p role="alert" className="text-bad">{applyRefusal(apply.error)}</p>}
        </div>
      </div>
      <footer className="flex shrink-0 flex-wrap items-center justify-end gap-2 border-t px-6 py-3">
        <Button variant="outline" onClick={onDone} disabled={apply.isPending}>Keep as planned</Button>
        <Button loading={apply.isPending} onClick={() => apply.mutate(session.id, {
          onSuccess: () => { announce(`${session.name} is on your program from now on.`); onDone() },
        })}>
          Use it there
        </Button>
      </footer>
    </>
  )
}
