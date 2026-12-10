import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import {
  DndContext, DragOverlay, KeyboardSensor, MeasuringStrategy, PointerSensor, useSensor, useSensors, type DragEndEvent,
} from '@dnd-kit/core'
import { Library, PackageCheck } from 'lucide-react'
import type { Exercise } from '@/api/types'
import { useModalities } from '@/api/modalities'
import { pointerFirst } from '@/lib/dndCollision'
import { dropTargetCoordinates } from '@/lib/dndKeyboard'
import { MODALITY_IDS } from '@/lib/gen/clientVocab'
import { modalityLabel } from '@/lib/modalityColors'
import { ModalityMark } from '@/components/shared/ModalityMark'
import {
  addExercise, allBlocks, blockFor, emptyBlock, insertBlock, insertChild, isBlank, locate, moveBlock, moveIntoRepeat,
  moveOutOfRepeat, nudgeBlock, nudgeMovement, removeBlock, removeMovement, searchExercises, sessionProblems, setKind,
  suggestModality, unwrapRepeat, updateBlock, updateMovement, wrapInRepeat,
  STAGES, type BlockStage, type BuilderProblem, type DraftBlock, type DraftSession,
} from '@/lib/sessionBuilder'
import { Button } from '@/components/ui/button'
import { useProfileStore } from '@/store/profileStore'
import { announce } from '@/lib/announce'
import { cn } from '@/lib/utils'
import { BuilderCanvas } from './BuilderCanvas'
import type { BlockActions } from './BlockEditor'
import { ExerciseCombobox } from './ExerciseCombobox'
import { ExerciseLibrary } from './ExerciseLibrary'
import { NoteField } from './NoteField'

const field = 'h-9 rounded-md border border-input bg-background px-2 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring'

/** Where the focus goes after an edit, so the keyboard never loses its place. */
type Focus =
  | { movement: string }
  | { block: string; at: 'add' | 'part' | 'menu' | 'after' | 'rounds' }
  | { at: 'first' }

function focusTarget(root: HTMLElement, want: Focus): HTMLElement | null {
  const first = () => root.querySelector<HTMLElement>('[data-canvas] input, [data-canvas] select')
  if ('movement' in want) {
    const row = root.querySelector<HTMLElement>(`[data-movement="${want.movement}"]`)
    const block = row?.closest<HTMLElement>('[data-block]')
    // A movement with no numbers of its own (a timed piece, a practice): the block's.
    return row?.querySelector<HTMLElement>('input') ?? block?.querySelector<HTMLElement>('input:not([role="combobox"])')
      ?? block?.querySelector<HTMLElement>('input') ?? first()
  }
  if ('block' in want) {
    const block = root.querySelector<HTMLElement>(`[data-block="${want.block}"]`)
    if (!block) return first()
    const menu = block.querySelector<HTMLElement>('[data-focus="menu"]')
    if (want.at === 'add') return block.querySelector<HTMLElement>('input[role="combobox"]') ?? menu
    if (want.at === 'after') return block.querySelector<HTMLElement>('[data-focus="after"] input') ?? menu
    if (want.at === 'rounds') return block.querySelector<HTMLElement>('[data-focus="rounds"] input') ?? menu
    return block.querySelector<HTMLElement>(`[data-focus="${want.at}"]`) ?? menu
  }
  return first()
}

const partLabel = (stage: BlockStage) => STAGES.find((s) => s.id === stage)?.label ?? stage

export interface SessionEditorProps {
  draft: DraftSession
  /** Every edit, as the whole next draft. */
  onChange: (next: DraftSession) => void
  exercises: Exercise[]
  catalog: Record<string, Exercise>
  /** The server's problems with the draft (and a refused save's). */
  problems: BuilderProblem[]
  /** A refusal that names no block: said under the notes. */
  refusal?: string | null
  /** ⌘/Ctrl+Enter from any field; leave it out while the draft cannot be saved. */
  onSubmit?: () => void
  /** The buttons under the blocks. */
  footer?: ReactNode
  /** The column beside the editor (the preview, saved sessions). */
  aside?: ReactNode
  /** `page` (Dev Lab, the viewport's width) or `dialog` (Explore's edit dialog, narrower: the aside goes under the library). */
  layout?: 'page' | 'dialog'
  /** One search above the blocks that adds what it finds as a new block of Main work. */
  searchBar?: boolean
  className?: string
}

const GRID = {
  page: { library: 'lg:grid-cols-[18rem_minmax(0,1fr)] xl:grid-cols-[18rem_minmax(0,1fr)_22rem]', plain: 'xl:grid-cols-[minmax(0,1fr)_22rem]',
    aside: 'lg:col-span-2 xl:col-span-1' },
  dialog: { library: 'md:grid-cols-[16rem_minmax(0,1fr)]', plain: 'lg:grid-cols-[minmax(0,1fr)_18rem]', aside: 'md:col-span-2' },
}

/**
 * A session composed from existing exercises, edited: its name and kind, its
 * blocks and their numbers, the library to search or drag exercises from. The
 * draft is the caller's (Dev Lab's store, a dialog's state); every edit goes
 * out through `onChange`. Tab runs in the order of the work and after every
 * edit the focus is put on what comes next (`Focus`).
 */
export function SessionEditor({
  draft, onChange, exercises, catalog, problems, refusal, onSubmit, footer, aside, layout = 'page', searchBar = false, className,
}: SessionEditorProps) {
  const grid = GRID[layout]
  const owned = useProfileStore((s) => s.equipment)
  const [mineOnly, setMineOnly] = useState(false)
  const found = useCallback((query: string) => (query.trim()
    ? searchExercises(exercises, { query, categories: [], equipment: mineOnly ? owned : null }, 8) : []), [exercises, mineOnly, owned])
  const { data: modalities } = useModalities()
  const [dragging, setDragging] = useState<{ title: string } | null>(null)
  const [libraryOpen, setLibraryOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const browse = useRef<HTMLButtonElement>(null)
  const wanted = useRef<Focus | null>(null)
  const focused = useRef<{ el: HTMLElement; at: number } | null>(null)
  const [focusTick, setFocusTick] = useState(0)
  // The draft as of the last edit: several edits in one handler, and the focus after them, read it at once.
  const latest = useRef(draft)
  useLayoutEffect(() => { latest.current = draft }, [draft])

  // After the edit is drawn, the focus goes where the work continues.
  useEffect(() => {
    const want = wanted.current
    wanted.current = null
    const el = want && root.current ? focusTarget(root.current, want) : null
    if (!el) return
    el.focus()
    if (el instanceof HTMLInputElement && el.getAttribute('role') !== 'combobox') el.select()
    focused.current = { el, at: Date.now() }
  }, [focusTick])
  const focusOn = (want: Focus) => { wanted.current = want; setFocusTick((t) => t + 1) }
  /** A menu gives the focus back to its button as it closes; an action that just moved it keeps it. */
  const onMenuClosed = (e: Event) => {
    const last = focused.current
    if (!last || Date.now() - last.at > 1000 || !last.el.isConnected) return
    e.preventDefault()
    last.el.focus()
  }

  const suggested = suggestModality(draft, catalog)
  const modality = draft.modality || suggested || ''
  const blank = isBlank(draft)

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: dropTargetCoordinates }),
  )

  const change = (fn: (d: DraftSession) => DraftSession) => {
    const next = fn(latest.current)
    latest.current = next
    onChange(next)
  }
  const now = (): DraftSession => latest.current
  const addToMain = (exercise: Exercise) => {
    const block = blockFor(exercise, 'main')
    change((d) => insertBlock(d, block, 'main'))
    announce(`${exercise.name} added.`)
    return block
  }
  const addBlock = (kind: Parameters<typeof emptyBlock>[0]) => {
    const block = emptyBlock(kind, 'main')
    change((d) => insertBlock(d, block, 'main'))
    announce('Block added. Type its exercise.')
    focusOn({ block: block.uid, at: 'add' })
  }
  const closeLibrary = () => { setLibraryOpen(false); browse.current?.focus() }

  function actionsFor(block: DraftBlock): BlockActions {
    const id = block.uid
    return {
      update: (patch) => change((d) => updateBlock(d, id, patch)),
      setKind: (kind) => change((d) => setKind(d, id, kind, catalog)),
      remove: () => {
        const found = locate(now(), id)
        change((d) => removeBlock(d, id))
        announce('Block deleted.')
        if (found?.parent) {
          // Inside rounds of blocks: the block before it there, else the rounds themselves.
          const near = locate(now(), found.parent.uid)?.block.blocks?.[Math.max(0, found.at - 1)]
          focusOn(near ? { block: near.uid, at: 'add' } : { block: found.parent.uid, at: 'menu' })
          return
        }
        const near = now().blocks[Math.max(0, (found?.at ?? 0) - 1)]
        focusOn(near ? { block: near.uid, at: 'add' } : { at: 'first' })
      },
      nudge: (by) => {
        change((d) => nudgeBlock(d, id, by))
        announce(by < 0 ? 'Moved earlier.' : 'Moved later.')
        focusOn({ block: id, at: 'menu' })
      },
      toStage: (stage: BlockStage) => {
        change((d) => moveBlock(d, id, stage))
        announce(`Now in ${partLabel(stage)}.`)
        focusOn({ block: id, at: 'part' })
      },
      addExercise: (exercise) => {
        const before = new Set(allBlocks(now()).flatMap((b) => b.movements.map((m) => m.uid)))
        change((d) => addExercise(d, id, exercise))
        const added = allBlocks(now()).flatMap((b) => b.movements).find((m) => !before.has(m.uid))
        if (added) focusOn({ movement: added.uid })
      },
      updateMovement: (uid, patch) => change((d) => updateMovement(d, id, uid, patch)),
      replaceMovement: (uid, movement) => change((d) => updateBlock(d, id, {
        movements: (locate(d, id)?.block.movements ?? []).map((m) => (m.uid === uid ? movement : m)),
      })),
      replaceExercise: (uid, exercise) => {
        change((d) => updateMovement(d, id, uid, { exercise_id: exercise.id }))
        announce(`Now ${exercise.name}.`)
        focusOn({ movement: uid })
      },
      removeMovement: (uid) => {
        change((d) => removeMovement(d, id, uid))
        focusOn({ block: id, at: 'add' })
      },
      nudgeMovement: (uid, by) => change((d) => nudgeMovement(d, id, uid, by)),
      restAfter: () => {
        change((d) => updateBlock(d, id, { rest_after_sec: 60 }))
        focusOn({ block: id, at: 'after' })
      },
      wrap: () => {
        change((d) => wrapInRepeat(d, id))
        const rounds = locate(now(), id)?.parent
        announce('Now inside rounds of blocks. Say how many rounds.')
        if (rounds) focusOn({ block: rounds.uid, at: 'rounds' })
      },
      moveOut: () => {
        change((d) => moveOutOfRepeat(d, id))
        announce('Moved out of the rounds.')
        focusOn({ block: id, at: 'menu' })
      },
      unwrap: () => {
        const first = locate(now(), id)?.block.blocks?.[0]
        change((d) => unwrapRepeat(d, id))
        announce('The blocks are out of the rounds.')
        focusOn(first ? { block: first.uid, at: 'menu' } : { at: 'first' })
      },
      addInside: (kind) => {
        const parent = locate(now(), id)?.block
        const child = emptyBlock(kind, parent?.stage ?? 'main')
        change((d) => insertChild(d, id, child))
        announce('Block added inside the rounds. Type its exercise.')
        focusOn({ block: child.uid, at: 'add' })
      },
    }
  }

  function onDragEnd(e: DragEndEvent) {
    setDragging(null)
    const from = e.active.data.current as { type: 'exercise'; exercise: Exercise } | { type: 'block'; uid: string } | undefined
    const to = e.over?.data.current as { type: 'gap'; stage: BlockStage; at: number } | { type: 'block'; uid: string }
      | { type: 'repeat-gap'; repeat: string; at: number } | undefined
    if (!from || !to) return
    if (to.type === 'repeat-gap') {
      if (from.type === 'exercise') {
        change((d) => insertChild(d, to.repeat, blockFor(from.exercise, locate(d, to.repeat)?.block.stage ?? 'main'), to.at))
      } else {
        // Rounds of blocks never go inside rounds; the gap counts the blocks there as drawn, the dragged one included.
        change((d) => {
          const found = locate(d, from.uid)
          if (!found || found.block.blocks) return d
          const own = found.parent?.uid === to.repeat ? found.at : -1
          return moveIntoRepeat(d, from.uid, to.repeat, own >= 0 && own < to.at ? to.at - 1 : to.at)
        })
      }
      return
    }
    if (from.type === 'exercise' && to.type === 'gap') change((d) => insertBlock(d, blockFor(from.exercise, to.stage), to.stage, to.at))
    else if (from.type === 'exercise' && to.type === 'block') change((d) => addExercise(d, to.uid, from.exercise))
    else if (from.type === 'block' && to.type === 'gap') {
      change((d) => {
        // The gap counts the stage as drawn, the dragged block included.
        const inStage = d.blocks.filter((b) => b.stage === to.stage)
        const own = inStage.findIndex((b) => b.uid === from.uid)
        return moveBlock(d, from.uid, to.stage, own >= 0 && own < to.at ? to.at - 1 : to.at)
      })
    }
  }

  const modalityIds = [...new Set([...(modalities ?? []).map((m) => m.id as string), ...MODALITY_IDS])]
  const titleOf = (data: unknown) => (data as { title?: string; exercise?: Exercise } | undefined)?.exercise?.name
    ?? (data as { title?: string } | undefined)?.title ?? 'item'

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={pointerFirst}
      // Drop targets are measured all through a drag: the page moves under it (gaps open, a problem line appears).
      measuring={{ droppable: { strategy: MeasuringStrategy.Always } }}
      onDragStart={(e) => setDragging({ title: titleOf(e.active.data.current) })}
      onDragEnd={onDragEnd}
      onDragCancel={() => setDragging(null)}
      accessibility={{
        screenReaderInstructions: {
          draggable: 'To place this, press Space or Enter, choose where with the arrow keys, and press Space to drop it. Escape puts it back.',
        },
        announcements: {
          onDragStart: ({ active }) => `Picked up ${titleOf(active.data.current)}.`,
          onDragOver: ({ active, over }) => (over ? `${titleOf(active.data.current)}: ${titleOf(over.data.current)}.` : undefined),
          onDragEnd: ({ active, over }) => (over ? `${titleOf(active.data.current)} dropped ${titleOf(over.data.current)}.`
            : `${titleOf(active.data.current)} was not moved.`),
          onDragCancel: ({ active }) => `Cancelled. ${titleOf(active.data.current)} was not moved.`,
        },
      }}
    >
      {/* ⌘/Ctrl+Enter saves from any field of the editor: the keys of its controls, heard here. */}
      {/* eslint-disable-next-line jsx-a11y/no-static-element-interactions */}
      <div ref={root}
        // While a block is carried by the keyboard, Escape puts it back — never the dialog's.
        data-own-escape={dragging ? '' : undefined}
        onKeyDown={(e) => {
          if (e.key !== 'Enter' || !(e.metaKey || e.ctrlKey) || !onSubmit) return
          e.preventDefault()
          onSubmit()
        }}
        className={cn('grid gap-6', libraryOpen ? grid.library : grid.plain, className)}>
        {libraryOpen && (
          // Escape is the library's own (it empties its search, then closes it), never the dialog's.
          <aside data-own-escape className={cn('flex flex-col gap-4', layout === 'page'
            ? 'max-h-[calc(100vh-10rem)] lg:sticky lg:top-0' : 'max-h-[70vh] md:sticky md:top-0')}>
            <ExerciseLibrary id="session-builder-library" exercises={exercises} onAdd={addToMain} onClose={closeLibrary} />
          </aside>
        )}

        <div className="flex min-w-0 flex-col gap-4">
          <div className="flex flex-wrap items-end gap-2">
            <label className="flex min-w-48 flex-1 flex-col gap-1">
              <span className="text-xs text-muted-foreground">Session name</span>
              <input value={draft.name} onChange={(e) => change((d) => ({ ...d, name: e.target.value }))}
                // Enter is "next": on to the exercises.
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.metaKey && !e.ctrlKey) { e.preventDefault(); focusOn({ at: 'first' }) } }}
                placeholder="Squat day" aria-invalid={problems.some((p) => p.field === 'name') || undefined} className={field} />
            </label>
            <label className="flex w-52 flex-col gap-1">
              <span className="text-xs text-muted-foreground">Kind of training</span>
              <span className="flex items-center gap-2">
                {modality ? <ModalityMark modality={modality} size="sm" /> : <span className="size-3.5 shrink-0" aria-hidden />}
                <select value={modality} onChange={(e) => change((d) => ({ ...d, modality: e.target.value }))} className={`${field} min-w-0 flex-1`}>
                  <option value="">Choose…</option>
                  {modalityIds.map((id) => <option key={id} value={id}>{modalityLabel(id)}</option>)}
                </select>
              </span>
            </label>
            <Button ref={browse} variant="outline" aria-expanded={libraryOpen} aria-controls="session-builder-library"
              onClick={() => (libraryOpen ? closeLibrary() : setLibraryOpen(true))}>
              <Library className="size-4" /> Browse exercises
            </Button>
          </div>
          {searchBar && !blank && (
            <div className="flex flex-wrap items-center gap-2">
              <ExerciseCombobox exercises={exercises} results={found} className="min-w-56 flex-1"
                label="Add an exercise to the session" placeholder="Add an exercise: name, movement or equipment…"
                onPick={(exercise) => focusOn({ movement: addToMain(exercise).movements[0].uid })} />
              <Button variant="outline" size="sm" aria-pressed={mineOnly} onClick={() => setMineOnly((m) => !m)}
                className={cn(mineOnly && 'border-primary/50 bg-primary/10')}>
                <PackageCheck className="size-4" /> My equipment
              </Button>
            </div>
          )}
          {!draft.modality && suggested && (
            <p className="text-xs text-muted-foreground">Read as {modalityLabel(suggested)} from its exercises. Choose another if it is not.</p>
          )}
          <NoteField label="Notes for the whole session" addLabel="Add a session note" value={draft.notes ?? ''}
            onChange={(notes) => change((d) => ({ ...d, notes }))} />
          {refusal && <p role="alert" className="text-sm text-bad">{refusal}</p>}
          {!blank && sessionProblems(problems).map((p) => <p key={p.message} role="alert" className="text-sm text-bad">{p.message}</p>)}

          <BuilderCanvas draft={draft} exercises={exercises} catalog={catalog} problems={blank ? [] : problems} dragging={dragging !== null}
            actionsFor={actionsFor} onAddBlock={addBlock} onMenuClosed={onMenuClosed}
            onFirstExercise={(exercise) => focusOn({ movement: addToMain(exercise).movements[0].uid })} />

          {footer && <div className="flex flex-wrap justify-end gap-2 border-t pt-4">{footer}</div>}
        </div>

        {aside && <aside className={cn('flex flex-col gap-6', libraryOpen && grid.aside)}>{aside}</aside>}
      </div>
      {/* On the body: inside a dialog (which is transformed) a fixed overlay would be placed from the dialog's corner. */}
      {createPortal(
        <DragOverlay dropAnimation={null}>
          {dragging && <div className="rounded-md border bg-card px-3 py-2 text-sm shadow-xl ring-2 ring-primary/40">{dragging.title}</div>}
        </DragOverlay>,
        document.body,
      )}
    </DndContext>
  )
}
