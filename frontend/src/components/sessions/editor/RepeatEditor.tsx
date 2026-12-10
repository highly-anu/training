import { useId, useState, type ReactNode } from 'react'
import { useDraggable, useDroppable } from '@dnd-kit/core'
import { GripVertical, MoreHorizontal, Plus, Repeat } from 'lucide-react'
import type { Exercise } from '@/api/types'
import {
  BLOCK_KINDS, FIELD_LABELS, INNER_KIND_ORDER, STAGES, blockReady,
  type BlockStage, type BuilderProblem, type DraftBlock,
} from '@/lib/sessionBuilder'
import { NumberField } from '@/components/ui/number-field'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Tip } from '@/components/shared/Tip'
import { cn } from '@/lib/utils'
import { Choice, iconButton, type BlockActions } from './BlockEditor'
import { ExerciseCombobox } from './ExerciseCombobox'
import { NoteField } from './NoteField'

/** Where a dragged exercise or block lands between two blocks inside the rounds. Only a drag shows it. */
function InnerGap({ repeat, at, label, dragging }: { repeat: string; at: number; label: string; dragging: boolean }) {
  const { setNodeRef, isOver } = useDroppable({ id: `gap|repeat|${repeat}|${at}`, data: { type: 'repeat-gap', repeat, at, title: label } })
  return (
    <div ref={setNodeRef} aria-hidden={!dragging}
      className={cn('rounded-md text-center text-xs text-muted-foreground', dragging ? 'bg-muted py-2' : 'h-1',
        isOver && 'bg-primary/15 text-foreground ring-2 ring-primary/40')}>
      {dragging ? `Drop ${label}` : null}
    </div>
  )
}

/**
 * Rounds of blocks: its rounds, the rest between them, raced or not, and the
 * blocks inside on a rail, each the builder's own block. Blocks are added
 * inside from its own menu or an exercise typed into it, and dragged in and
 * out (frontend-design §13.15).
 */
export function RepeatEditor({ block, index, exercises, actions, problems, canEarlier, canLater, dragging, onMenuClosed, children }: {
  block: DraftBlock
  /** Its place in the session, which is how the server names it in a problem. */
  index: number
  exercises: Exercise[]
  actions: BlockActions
  /** Its own problems (not its blocks'). */
  problems: BuilderProblem[]
  canEarlier: boolean
  canLater: boolean
  dragging: boolean
  onMenuClosed: (e: Event) => void
  /** Each block inside, drawn by the caller. */
  children: (child: DraftBlock, at: number) => ReactNode
}) {
  const spec = BLOCK_KINDS.repeat
  const title = `${spec.label} ${index + 1}`
  const inner = block.blocks ?? []
  const raceId = useId()
  const { attributes, listeners, setNodeRef: dragRef, setActivatorNodeRef, isDragging } = useDraggable({
    id: `blk|${block.uid}`, data: { type: 'block', uid: block.uid, title, container: true },
  })
  const { setNodeRef: dropRef, isOver, active } = useDroppable({
    id: `block|${block.uid}`, data: { type: 'block', uid: block.uid, title: `into ${title}` },
  })
  const over = isOver && active?.data.current?.type === 'exercise'
  const bad = (field: string) => problems.some((p) => p.field === field && p.movement === null)
  const [afterShown, setAfterShown] = useState(block.rest_after_sec !== undefined)
  const showAfter = afterShown || block.rest_after_sec !== undefined
  const where = (k: number) => (inner.length === 0 ? `inside ${title}` : k === 0 ? `first inside ${title}`
    : k === inner.length ? `last inside ${title}` : `at place ${k + 1} inside ${title}`)
  const label = (field: keyof typeof FIELD_LABELS) => spec.labels?.[field as keyof NonNullable<typeof spec.labels>] ?? FIELD_LABELS[field]

  return (
    <article ref={(node) => { dragRef(node); dropRef(node) }} aria-label={title} data-block={block.uid} data-repeat
      className={cn('flex flex-col gap-2 rounded-lg border bg-muted/30 p-3', over && 'border-primary ring-2 ring-primary/30',
        isDragging && 'opacity-40', problems.length > 0 && 'border-bad')}>
      <header className="flex flex-wrap items-end gap-2">
        <Tip label="Drag to move">
          <button type="button" ref={setActivatorNodeRef} {...attributes} {...listeners}
            aria-label={`Move ${title}`} className={cn(iconButton, 'mb-1.5 cursor-grab touch-none active:cursor-grabbing')}>
            <GripVertical className="size-4" />
          </button>
        </Tip>
        <p className="mb-2 flex items-center gap-1.5 text-sm font-medium">
          <Repeat className="size-4 text-muted-foreground" aria-hidden /> {spec.label}
        </p>
        <Choice label="Part" value={block.stage} onChange={(stage) => actions.toStage(stage as BlockStage)} className="w-32" focusKey="part">
          {STAGES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
        </Choice>
        <div className="flex-1" />
        <DropdownMenu>
          <Tip label="Move or delete">
            <DropdownMenuTrigger asChild>
              <button type="button" data-focus="menu" aria-label={`${title}: move or delete`} className={cn(iconButton, 'mb-1.5')}>
                <MoreHorizontal className="size-4" />
              </button>
            </DropdownMenuTrigger>
          </Tip>
          <DropdownMenuContent align="end" onCloseAutoFocus={onMenuClosed}>
            <DropdownMenuItem disabled={!canEarlier} onSelect={() => actions.nudge(-1)}>Move earlier</DropdownMenuItem>
            <DropdownMenuItem disabled={!canLater} onSelect={() => actions.nudge(1)}>Move later</DropdownMenuItem>
            <DropdownMenuItem disabled={showAfter} onSelect={() => { setAfterShown(true); actions.restAfter() }}>Rest after this block</DropdownMenuItem>
            <DropdownMenuItem disabled={inner.length === 0} onSelect={actions.unwrap}>Take the blocks out of the rounds</DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={actions.remove}>Delete the rounds and their blocks</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </header>

      <div className="flex flex-wrap items-end gap-2">
        <div data-focus="rounds" className="contents">
          <NumberField label={label('rounds')} value={block.rounds} min={1} max={50} invalid={bad('rounds')}
            onChange={(v) => actions.update({ rounds: v })} className="w-28" />
        </div>
        <NumberField label={label('rest_sec')} value={block.rest_sec} min={0} step={15} invalid={bad('rest_sec')}
          onChange={(v) => actions.update({ rest_sec: v })} className="w-44" />
        <label htmlFor={raceId} className="flex items-center gap-1.5 pb-2 text-xs text-muted-foreground">
          <input id={raceId} type="checkbox" checked={!!block.for_time} className="size-3.5 accent-primary"
            onChange={(e) => actions.update({ for_time: e.target.checked || undefined, ...(e.target.checked ? {} : { cap_min: undefined }) })} />
          For time: as fast as possible
        </label>
        {block.for_time && (
          <NumberField label={FIELD_LABELS.cap_min} value={block.cap_min} min={1} invalid={bad('cap_min')}
            onChange={(v) => actions.update({ cap_min: v })} className="w-32" />
        )}
        {showAfter && (
          <div data-focus="after" className="contents">
            <NumberField label={FIELD_LABELS.rest_after_sec} value={block.rest_after_sec} step={15} min={0}
              invalid={bad('rest_after_sec')} onChange={(v) => actions.update({ rest_after_sec: v })} className="w-28" />
          </div>
        )}
      </div>

      <ol aria-label={`Blocks inside ${title}`} className="flex flex-col border-l-2 border-border pl-3">
        <li><InnerGap repeat={block.uid} at={0} label={where(0)} dragging={dragging} /></li>
        {inner.map((child, k) => (
          <li key={child.uid}>
            {children(child, k)}
            <InnerGap repeat={block.uid} at={k + 1} label={where(k + 1)} dragging={dragging} />
          </li>
        ))}
      </ol>

      <div className="flex flex-wrap items-center gap-2">
        {(inner.length === 0 || inner.every(blockReady)) && (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" size="sm" data-focus="add-inside">
                <Plus className="size-4" /> Add block inside
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" onCloseAutoFocus={onMenuClosed}>
              {INNER_KIND_ORDER.map((kind) => (
                <DropdownMenuItem key={kind} onSelect={() => actions.addInside(kind)} className="flex flex-col items-start">
                  <span>{BLOCK_KINDS[kind].label}</span>
                  <span className="text-xs text-muted-foreground">{BLOCK_KINDS[kind].hint}</span>
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        )}
        <ExerciseCombobox exercises={exercises} onPick={actions.addExercise} label={`Add an exercise inside ${title}`}
          placeholder="Or type an exercise: a block of its own inside…" className="min-w-0 flex-1" />
      </div>
      <NoteField label="Note" addLabel="Add a note" value={block.note ?? ''} onChange={(note) => actions.update({ note })}
        placeholder="What the rounds are for, how to score them" />
      {problems.filter((p) => p.movement === null).map((p) => <p key={p.message} role="alert" className="text-xs text-bad">{p.message}</p>)}
    </article>
  )
}
