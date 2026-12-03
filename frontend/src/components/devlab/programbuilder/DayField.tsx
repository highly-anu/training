import { useId, useMemo, useState } from 'react'
import * as PopoverPrimitive from '@radix-ui/react-popover'
import { findSessions, type ManualDay, type ShelfSession } from '@/lib/programBuilder'
import { modalityLabel } from '@/lib/modalityColors'
import { ModalityMark } from '@/components/shared/ModalityMark'
import { PopoverContent } from '@/components/ui/popover'
import { cn } from '@/lib/utils'

type MoveKey = 'ArrowLeft' | 'ArrowRight' | 'ArrowUp' | 'ArrowDown'
const MOVES: readonly string[] = ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown']

/**
 * A day's one field: type and the sessions the day can take show under it,
 * narrowing with every key; the arrow keys move through them, Enter places
 * one, Escape closes. Empty, the arrow keys move to the days around it and
 * Backspace takes the day's last session off.
 */
export function DayField({ sessions, day, label, week, dayIndex, onPick, onMove, onRemoveLast }: {
  sessions: ShelfSession[]
  day: ManualDay
  label: string
  week: number
  dayIndex: number
  onPick: (session: ShelfSession) => void
  onMove: (key: MoveKey) => void
  onRemoveLast: () => void
}) {
  const listId = useId()
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const results = useMemo(() => findSessions(sessions, query, day), [sessions, query, day])
  const typed = query.trim().length > 0
  const shown = open && typed
  const listed = shown && results.length > 0
  const at = Math.min(active, results.length - 1)

  function pick(session: ShelfSession) {
    onPick(session)
    setQuery('')
    setOpen(false)
    setActive(0)
  }

  return (
    <PopoverPrimitive.Root open={shown}>
      <PopoverPrimitive.Anchor asChild>
        <input
          role="combobox"
          data-day-field
          data-week={week}
          data-day={dayIndex}
          aria-label={label}
          aria-expanded={listed}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={listed ? `${listId}-${at}` : undefined}
          value={query}
          placeholder="Add…"
          onChange={(e) => { setQuery(e.target.value); setOpen(true); setActive(0) }}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={(e) => {
            if (listed && e.key === 'ArrowDown') { e.preventDefault(); setActive(Math.min(at + 1, results.length - 1)) }
            else if (listed && e.key === 'ArrowUp') { e.preventDefault(); setActive(Math.max(at - 1, 0)) }
            else if (listed && e.key === 'Enter' && !e.metaKey && !e.ctrlKey) { e.preventDefault(); pick(results[at]) }
            else if (shown && e.key === 'Escape') { e.stopPropagation(); setOpen(false) }
            // A second Escape empties the field; a third is the page's.
            else if (query && e.key === 'Escape') { e.stopPropagation(); setQuery('') }
            else if (!query && MOVES.includes(e.key)) { e.preventDefault(); onMove(e.key as MoveKey) }
            else if (!query && e.key === 'Backspace' && day.sessions.length > 0) { e.preventDefault(); onRemoveLast() }
          }}
          className="h-7 w-full min-w-0 rounded border border-input bg-background px-1.5 text-xs placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        />
      </PopoverPrimitive.Anchor>
      {/* The focus stays in the field: the list is read through it. */}
      <PopoverContent id={listId} align="start" role={listed ? 'listbox' : 'status'} aria-label={`${label}: suggestions`}
        onOpenAutoFocus={(e) => e.preventDefault()} onCloseAutoFocus={(e) => e.preventDefault()}
        className="max-h-72 w-72 overflow-y-auto p-1">
        {!listed && <p className="px-2 py-1.5 text-sm text-muted-foreground">No session matches. Try fewer words.</p>}
        {results.map((session, i) => (
          <div key={session.id} id={`${listId}-${i}`} role="option" aria-selected={i === at} tabIndex={-1}
            // Before the field's blur, so the pick is not lost with the list.
            onMouseDown={(e) => { e.preventDefault(); pick(session) }}
            onMouseEnter={() => setActive(i)}
            className={cn('flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-sm', i === at && 'bg-accent text-accent-foreground')}>
            <ModalityMark modality={session.modality} size="sm" />
            <span className="min-w-0 flex-1">
              <span className="block truncate">{session.name}</span>
              <span className="block truncate text-xs text-muted-foreground">
                {[session.own ? 'Yours' : session.from?.name ?? modalityLabel(session.modality),
                  session.minutes ? `${session.minutes} min` : null].filter(Boolean).join(' · ')}
              </span>
            </span>
          </div>
        ))}
      </PopoverContent>
    </PopoverPrimitive.Root>
  )
}
