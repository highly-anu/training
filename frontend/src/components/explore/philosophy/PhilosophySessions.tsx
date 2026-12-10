import { ArrowRight, Pencil, Plus } from 'lucide-react'
import type { PhilosophyDescription } from '@/api/types'
import { useExploreNavigate } from '@/components/explore/topics'
import { EditableText, useMethodEditing } from '@/components/methods/MethodEdit'
import { SessionBrowser } from '@/components/sessions/SessionBrowser'
import { useSessionEditing, useSessionEditParam } from '@/components/sessions/sessionEdit'
import { Button } from '@/components/ui/button'

/**
 * Every session the package writes, in the session browser: grouped as the
 * method groups them — a template's day categories in the source's order, a
 * contract's modules, the rest by modality, tests last — with each slot's
 * exercises as the generator can give them (the server applies the selector's
 * rule). The page owns which is open (`?session=`); an own method's words are
 * edited in the open session, and a session of the athlete's own — composed by
 * hand, or of a method of theirs — opens in the session edit dialog
 * (`?editSession=`, `&editIn=` for a method's).
 */
export function PhilosophySessions({ doc, sessionId, onSession }: {
  doc: PhilosophyDescription; sessionId: string | null; onSession: (id: string | null) => void
}) {
  const go = useExploreNavigate()
  const editing = useMethodEditing()
  const edit = useSessionEditParam()
  // The athlete's own sessions are edited whole: their blocks, exercises and numbers.
  // "My sessions" also takes new ones; a method's sessions are its own to add.
  const editable = useSessionEditing(doc.id)
  // A method's own sessions carry its owner's id prefix (src/package_store.owner_prefix);
  // one it borrows from another package is that package's to change.
  const owner = /^u[0-9a-f]{8}_/.exec(doc.id)?.[0]
  const editableSession = (id: string) => editable === 'composed' || (editable === 'method' && !!owner && id.startsWith(owner))
  return (
    <SessionBrowser
      groups={doc.groups}
      sessions={doc.sessions}
      selectedId={sessionId && doc.sessions[sessionId] ? sessionId : null}
      onSelect={onSession}
      onExercise={(id) => go('exercises', id)}
      covered={edit.editing !== null}
      actions={editable === 'composed' ? (
        <Button size="sm" variant="outline" onClick={() => edit.open('new')}><Plus className="size-4" /> New session</Button>
      ) : undefined}
      detailFooter={(s) => (
        <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
          {editableSession(s.id) && (
            <Button size="sm" onClick={() => edit.open(s.id, editable === 'method' ? doc.id : null)}>
              <Pencil className="size-3.5" /> Edit session
            </Button>
          )}
          <button type="button" onClick={() => go('archetypes', s.id)} className="inline-flex items-center gap-1 hover:text-foreground">
            Open as an archetype <ArrowRight className="size-3" />
          </button>
        </span>
      )}
      editing={editing ? {
        name: (s) => (
          <EditableText value={s.name} label="Session name" edits={(name) => ({ sessions: { [s.id]: { name } } })} />
        ),
        note: (s) => (
          <EditableText value={s.note} label="Session notes" multiline placeholder="Add a note for this session"
            edits={(notes) => ({ sessions: { [s.id]: { notes } } })} />
        ),
        slotNote: (s, role, note) => (
          <EditableText value={note} label="Note" multiline
            edits={(notes) => ({ sessions: { [s.id]: { slots: { [role]: { notes } } } } })} />
        ),
      } : undefined}
    />
  )
}
