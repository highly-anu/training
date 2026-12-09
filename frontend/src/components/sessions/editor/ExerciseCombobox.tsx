import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { Search } from 'lucide-react'
import type { Exercise } from '@/api/types'
import { searchExercises } from '@/lib/sessionBuilder'
import { EQUIPMENT_LABELS } from '@/lib/gen/clientVocab'
import { cn } from '@/lib/utils'

const what = (exercise: Exercise) => [
  exercise.category.replace(/_/g, ' '),
  ...((exercise.equipment ?? []) as string[]).filter((e) => e !== 'none' && e !== 'open_space')
    .map((e) => EQUIPMENT_LABELS[e as keyof typeof EQUIPMENT_LABELS] ?? e.replace(/_/g, ' ')),
].join(' · ')

/**
 * Type to find an exercise: the suggestions narrow with every key, the arrow
 * keys move through them, Enter takes one, Escape closes.
 *
 * `results` replaces the search (Replace ranks what is alike first) and is
 * asked with an empty query too, so the list is there before anything is
 * typed. `onCancel` is told when the field is left without a pick: Escape on
 * an empty field, or the focus moving on.
 */
export function ExerciseCombobox({
  exercises, onPick, label, placeholder = 'Add an exercise…', className, results: rank, focusOnMount, onCancel, limit = 8,
}: {
  exercises: Exercise[]
  onPick: (exercise: Exercise) => void
  label: string
  placeholder?: string
  className?: string
  results?: (query: string) => Exercise[]
  /** Take the focus when drawn: the athlete just asked for it (Replace). */
  focusOnMount?: boolean
  onCancel?: () => void
  limit?: number
}) {
  const listId = useId()
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => { if (focusOnMount) input.current?.focus() }, [focusOnMount])
  const results = useMemo(
    () => (rank ? rank(query) : query.trim() ? searchExercises(exercises, { query, categories: [] }, limit) : []),
    [exercises, query, rank, limit],
  )
  const shown = open && results.length > 0
  const at = Math.min(active, results.length - 1)

  function pick(exercise: Exercise) {
    onPick(exercise)
    setQuery('')
    setOpen(false)
    setActive(0)
  }

  return (
    <div className={cn('relative', className)}>
      <Search className="pointer-events-none absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" />
      <input
        role="combobox"
        aria-label={label}
        aria-expanded={shown}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={shown ? `${listId}-${at}` : undefined}
        ref={input}
        value={query}
        placeholder={placeholder}
        onChange={(e) => { setQuery(e.target.value); setOpen(true); setActive(0) }}
        onFocus={() => setOpen(true)}
        onBlur={() => { setOpen(false); onCancel?.() }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') { e.preventDefault(); setOpen(true); setActive(Math.min(at + 1, results.length - 1)) }
          else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(Math.max(at - 1, 0)) }
          else if (e.key === 'Enter' && shown) { e.preventDefault(); pick(results[at]) }
          else if (e.key === 'Escape' && shown && !onCancel) { e.stopPropagation(); setOpen(false) }
          // A second Escape empties the field; a third is the page's.
          else if (e.key === 'Escape' && query) { e.stopPropagation(); setQuery('') }
          else if (e.key === 'Escape' && onCancel) { e.stopPropagation(); onCancel() }
        }}
        className="h-9 w-full rounded-md border border-input bg-background pl-8 pr-3 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      />
      {shown && (
        <ul id={listId} role="listbox" aria-label={`${label}: suggestions`}
          className="absolute z-20 mt-1 max-h-64 w-full overflow-y-auto rounded-md border bg-popover p-1 shadow-md">
          {results.map((exercise, i) => (
            <li key={exercise.id} id={`${listId}-${i}`} role="option" aria-selected={i === at}
              // Before the input's blur, so the pick is not lost with the list.
              onMouseDown={(e) => { e.preventDefault(); pick(exercise) }}
              onMouseEnter={() => setActive(i)}
              className={cn('flex cursor-pointer items-baseline justify-between gap-3 rounded px-2 py-1.5 text-sm',
                i === at && 'bg-accent text-accent-foreground')}>
              <span className="truncate">{exercise.name}</span>
              <span className="shrink-0 truncate text-xs text-muted-foreground">{what(exercise)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
