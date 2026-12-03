import { useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { useDraggable } from '@dnd-kit/core'
import { GripVertical, Pencil, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { libraryMethods, searchLibrary, type ShelfSession } from '@/lib/programBuilder'
import { modalityHex, modalityLabel } from '@/lib/modalityColors'
import { BlockStrip } from '@/components/blocks/WorkoutBlocks'
import { ModalityMark } from '@/components/shared/ModalityMark'
import { SearchField } from '@/components/shared/SearchField'
import { LoadingState } from '@/components/shared/states'
import { Tip } from '@/components/shared/Tip'
import { cn } from '@/lib/utils'

/** How many of the library's sessions are drawn at once; a search narrows the rest. */
const SHOWN = 40

const heading = 'text-xs font-semibold uppercase tracking-wide text-muted-foreground'

function ShelfChip({ session, placed }: { session: ShelfSession; placed: boolean }) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({
    id: `s|${session.id}`, data: { type: 'session', sessionId: session.id, title: session.name },
  })
  const facts = [session.own ? modalityLabel(session.modality) : session.from?.name ?? modalityLabel(session.modality),
    session.minutes ? `${session.minutes} min` : null, placed ? 'placed' : null].filter(Boolean)
  return (
    <li className="flex items-stretch gap-0.5">
      <button type="button" ref={setNodeRef} {...attributes} {...listeners}
        aria-label={`Drag ${session.name} onto a day`}
        className={cn('flex min-w-0 flex-1 cursor-grab touch-none items-center gap-2 rounded-md border bg-card px-2 py-1.5 text-left hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring active:cursor-grabbing',
          isDragging && 'opacity-40')}>
        <GripVertical className="size-3.5 shrink-0 text-muted-foreground" />
        <ModalityMark modality={session.modality} size="sm" />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-medium">{session.name}</span>
          <span className="block truncate text-xs text-muted-foreground">{facts.join(' · ')}</span>
          <BlockStrip blocks={session.preview} accent={modalityHex(session.modality)} className="mt-1" />
        </span>
      </button>
      {session.own && (
        <Tip label="Edit session">
          <Link to={`/dev?tab=session&edit=${encodeURIComponent(session.id)}`} aria-label={`Edit ${session.name}`}
            className="flex w-7 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
            <Pencil className="size-3.5" />
          </Link>
        </Tip>
      )}
    </li>
  )
}

/**
 * The sessions to drag onto the days of a week, opened on demand: the
 * athlete's own, then every other session in view — any method's — found by
 * name, method or movement. Escape (or Close) puts it away.
 */
export function SessionShelf({ id, sessions, placed, libraryLoading, onClose }: {
  id?: string; sessions: ShelfSession[]; placed: Set<string>; libraryLoading?: boolean; onClose: () => void
}) {
  const root = useRef<HTMLDivElement>(null)
  const search = () => root.current?.querySelector<HTMLInputElement>('input[type="search"]')
  // Opened to look something up: the search is where the typing goes.
  useEffect(() => { search()?.focus() }, [])
  const [query, setQuery] = useState('')
  const [method, setMethod] = useState<string | null>(null)
  const asked = useDeferredValue(query)
  const own = useMemo(() => sessions.filter((s) => s.own), [sessions])
  const methods = useMemo(() => libraryMethods(sessions), [sessions])
  const found = useMemo(() => searchLibrary(sessions, asked, method), [sessions, asked, method])
  const total = sessions.length - own.length
  return (
    // Escape from any of its controls puts the shelf away.
    // eslint-disable-next-line jsx-a11y/no-static-element-interactions
    <div ref={root} id={id} className="flex min-h-0 flex-col gap-4"
      onKeyDown={(e) => {
        if (e.key !== 'Escape') return
        e.stopPropagation()
        // In the search, Escape first empties it.
        if (e.target === search() && query) setQuery('')
        else onClose()
      }}>
      <section aria-label="Your sessions" className="flex max-h-[40%] min-h-0 shrink-0 flex-col gap-2">
        <div className="flex items-center justify-between">
          <h3 className={heading}>Your sessions</h3>
          <Tip label="Close" keys="Esc">
            <button type="button" aria-label="Close the sessions" onClick={onClose}
              className="rounded p-1.5 text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              <X className="size-4" />
            </button>
          </Tip>
        </div>
        {own.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            None of your own yet.{' '}
            <Link to="/dev?tab=session" className="underline underline-offset-2">Build one</Link>, or use any session below.
          </p>
        ) : (
          <>
            <ul className="flex min-h-0 flex-col gap-1 overflow-y-auto pr-1">
              {own.map((s) => <ShelfChip key={s.id} session={s} placed={placed.has(s.id)} />)}
            </ul>
            <Link to="/dev?tab=session" className="text-xs text-muted-foreground underline underline-offset-2">Build another session</Link>
          </>
        )}
      </section>

      <section aria-label="All sessions" className="flex min-h-0 flex-1 flex-col gap-2">
        <h3 className={heading}>All sessions</h3>
        <SearchField value={query} onChange={setQuery} placeholder="Name, method or movement" label="Search all sessions" />
        <select aria-label="Method" value={method ?? ''} onChange={(e) => setMethod(e.target.value || null)}
          className="h-8 rounded-md border border-input bg-background px-2 text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <option value="">Every method</option>
          {methods.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
        </select>
        {libraryLoading && total === 0 && <LoadingState shape="list" count={3} label="Loading every session" />}
        {!libraryLoading && found.length === 0 && (
          <p className="text-sm text-muted-foreground">{total === 0 ? 'No other sessions to show.' : 'No session matches. Try fewer words.'}</p>
        )}
        <ul className="flex min-h-0 flex-col gap-1 overflow-y-auto pr-1">
          {found.slice(0, SHOWN).map((s) => <ShelfChip key={s.id} session={s} placed={placed.has(s.id)} />)}
        </ul>
        {found.length > SHOWN && (
          <p className="text-xs text-muted-foreground">Showing {SHOWN} of {found.length}. Search to narrow them.</p>
        )}
      </section>
    </div>
  )
}
