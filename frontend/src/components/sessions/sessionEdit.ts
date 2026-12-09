import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { useMethods, type MethodsAnswer } from '@/api/methods'

/** The URL key of the session edit dialog: a hand-built session's id, or `new`. */
export const EDIT_SESSION_PARAM = 'editSession'

/**
 * The session edit dialog in the URL (`?editSession=<id>|new`, beside the
 * page's own keys): opening pushes, so Back closes it; closing a dialog this
 * page opened steps back, else (a link straight to it) removes the key.
 */
export function useSessionEditParam() {
  const [params, setParams] = useSearchParams()
  const location = useLocation()
  const navigate = useNavigate()
  const editing = params.get(EDIT_SESSION_PARAM)
  const state = (location.state ?? {}) as Record<string, unknown>

  function open(id: string) {
    const next = new URLSearchParams(params)
    next.set(EDIT_SESSION_PARAM, id)
    setParams(next, { state: { ...state, editPushed: true } })
  }

  function close() {
    if (state.editPushed) {
      navigate(-1)
      return
    }
    const next = new URLSearchParams(params)
    next.delete(EDIT_SESSION_PARAM)
    setParams(next, { replace: true, state: location.state })
  }

  return { editing, open, close }
}

/**
 * The athlete's hand-built package ("My sessions", `composed` on
 * `/api/methods`) — whose sessions are edited whole — or null: none yet, or
 * the athlete's own methods are off here.
 */
export function useComposedPackageId(): string | null {
  const { data } = useMethods()
  if (!data || !composes(data)) return null
  return data.methods.find((m) => m.composed)?.id ?? null
}

/** Whether the athlete may compose a session at all: `sessions` on /api/methods, not the builder's gate. */
export function useCanComposeSessions(): boolean {
  const { data } = useMethods()
  return !!data && composes(data)
}

// An older server says nothing of sessions: then only an account the builder is on for.
const composes = (data: MethodsAnswer) => data.sessions ?? data.reason !== 'not_enabled'
