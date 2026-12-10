import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useMethods, type MethodsAnswer } from '@/api/methods'

/** The URL key of the session edit dialog: a hand-built session's id, or `new`. */
export const EDIT_SESSION_PARAM = 'editSession'
/** Beside it, for a session of one of the athlete's methods: the method's id. */
export const EDIT_IN_PARAM = 'editIn'

/**
 * The session edit dialog in the URL (`?editSession=<id>|new`, and `editIn=<method
 * id>` for a session of one of the athlete's methods, beside the page's own keys):
 * opening pushes, so Back closes it; closing a dialog this page opened steps
 * back, else (a link straight to it) removes the keys.
 */
export function useSessionEditParam() {
  const [params, setParams] = useSearchParams()
  const location = useLocation()
  const navigate = useNavigate()
  const editing = params.get(EDIT_SESSION_PARAM)
  const editIn = editing ? params.get(EDIT_IN_PARAM) : null
  const state = (location.state ?? {}) as Record<string, unknown>

  /** Open a hand-built session (or `new`), or one of a method's with its id. */
  function open(id: string, packageId?: string | null) {
    const next = new URLSearchParams(params)
    next.set(EDIT_SESSION_PARAM, id)
    if (packageId) next.set(EDIT_IN_PARAM, packageId)
    else next.delete(EDIT_IN_PARAM)
    setParams(next, { state: { ...state, editPushed: true } })
  }

  function close() {
    if (state.editPushed) {
      navigate(-1)
      return
    }
    const next = new URLSearchParams(params)
    next.delete(EDIT_SESSION_PARAM)
    next.delete(EDIT_IN_PARAM)
    setParams(next, { replace: true, state: location.state })
  }

  return { editing, editIn, open, close }
}

/** Whether the athlete may compose a session at all: `sessions` on /api/methods, not the builder's gate. */
export function useCanComposeSessions(): boolean {
  const { data } = useMethods()
  return !!data && composes(data)
}

// An older server says nothing of sessions: then only an account the builder is on for.
const composes = (data: MethodsAnswer) => data.sessions ?? data.reason !== 'not_enabled'

/**
 * How a package's sessions are edited whole, for this athlete: `composed`
 * (their hand-built "My sessions"), `method` (another method of theirs, the
 * builder's: src/method_sessions.py says per session what an edit keeps), or
 * null (a shipped method, someone else's, or their methods are off here).
 */
export function useSessionEditing(packageId: string | null | undefined): 'composed' | 'method' | null {
  const { data } = useMethods()
  if (!packageId || !data || !composes(data)) return null
  const own = data.methods.find((m) => m.id === packageId)
  if (!own || own.status === 'quarantined') return null
  return own.composed ? 'composed' : 'method'
}
