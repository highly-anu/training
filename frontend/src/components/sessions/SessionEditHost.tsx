import { useSearchParams } from 'react-router-dom'
import { EditSessionDialog } from './EditSessionDialog'
import { useSessionEditParam } from './sessionEdit'

/**
 * The session edit dialog for a page that offers it (Explore): open while the
 * URL says `?editSession=` (with `editIn=` for a method's session). A session
 * saved for the first time is then shown where it now lives, in My sessions'
 * Sessions.
 */
export function SessionEditHost() {
  const { editing, editIn, close } = useSessionEditParam()
  const [, setParams] = useSearchParams()
  if (!editing) return null
  return (
    <EditSessionDialog
      key={`${editIn ?? ''}/${editing}`}
      sessionId={editing}
      packageId={editIn}
      onClose={close}
      onSaved={(session, created, packageId) => {
        if (created && packageId) {
          setParams({ topic: 'philosophies', id: packageId, view: 'sessions', session: session.id }, { replace: true })
        } else {
          close()
        }
      }}
    />
  )
}
