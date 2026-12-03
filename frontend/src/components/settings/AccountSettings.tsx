import { ScrollPanel } from '@/components/layout/ScrollPanel'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectSeparator, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ConfirmDialog } from '@/components/shared/ConfirmDialog'
import { apiClient } from '@/api/client'
import { supabase } from '@/lib/supabase'
import { useAuthStore } from '@/store/authStore'
import { SharedLinksCard } from '@/components/share/SharedLinksCard'

/**
 * Settings → Account: who is signed in, the saved accounts to switch
 * between, sign-out and deleting the account — both asked first
 * (frontend-design §11.6). Lived on Profile ▸ Athlete until Settings existed;
 * an account is configuration, not something about the athlete's training.
 */
export function AccountSettings() {
  const navigate = useNavigate()
  const { user, savedAccounts, signOutCurrent, switchToAccount } = useAuthStore()
  const [switching, setSwitching] = useState(false)
  const [confirmSignOut, setConfirmSignOut] = useState(false)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  // The rows go first, then the session: a failure leaves the athlete signed in to try again.
  const deleteAccount = async () => {
    setDeleting(true)
    setDeleteError(null)
    try {
      await apiClient.delete('/account')
      await signOutCurrent()
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : 'Could not delete the account. Try again.')
    } finally {
      setDeleting(false)
    }
  }

  return (
    <ScrollPanel>
      <div className="max-w-2xl mx-auto px-8 py-12 space-y-10">
        <div className="space-y-3">
          <p className="text-[10px] uppercase tracking-widest text-muted-foreground/50 font-medium">
            Settings
          </p>
          <h2 className="text-2xl font-semibold tracking-tight">Account.</h2>
          <p className="text-sm text-muted-foreground max-w-prose">
            {user
              ? 'The account this browser is signed in to. Everything you log, generate and connect belongs to it.'
              : 'This build runs against a local server with no sign-in, as the local development user.'}
          </p>
        </div>

        <div className="space-y-3">
          <h3 className="text-xs uppercase tracking-wider text-muted-foreground/50 font-medium">Signed in as</h3>
          <div className="rounded-lg border border-border/30 bg-card/40 p-4 flex items-center justify-between gap-3">
            {user && savedAccounts.length > 1 ? (
              <Select
                value={user.email ?? ''}
                onValueChange={async (val) => {
                  if (val === '__add__') { navigate('/login'); return }
                  if (val === user.email) return
                  setSwitching(true)
                  try { await switchToAccount(val) } finally { setSwitching(false) }
                }}
                disabled={switching}
              >
                <SelectTrigger className="w-64 h-8 text-xs font-mono"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {savedAccounts.map((a) => (
                    <SelectItem key={a.email} value={a.email} className="text-xs font-mono">{a.email}</SelectItem>
                  ))}
                  <SelectSeparator />
                  <SelectItem value="__add__" className="text-xs text-muted-foreground">Add account →</SelectItem>
                </SelectContent>
              </Select>
            ) : user ? (
              <span className="text-xs font-mono text-muted-foreground">{user.email}</span>
            ) : (
              <span className="text-xs text-muted-foreground">Local development — no account.</span>
            )}
            {user && (
              <Button variant="ghost" size="sm" onClick={() => setConfirmSignOut(true)} className="h-8 text-xs text-muted-foreground hover:text-destructive">
                <LogOut className="size-3.5 mr-1.5" /> Sign out
              </Button>
            )}
          </div>
          {user && savedAccounts.length <= 1 && (
            <p className="text-[11px] text-muted-foreground">
              Sign in with another account from the login page to switch between them here.
            </p>
          )}
        </div>

        <div className="space-y-3">
          <h3 className="text-xs uppercase tracking-wider text-muted-foreground/50 font-medium">Sharing</h3>
          <SharedLinksCard />
        </div>

        {user && supabase && (
          <div className="space-y-3">
            <h3 className="text-xs uppercase tracking-wider text-muted-foreground/50 font-medium">Delete account</h3>
            <div className="rounded-lg border border-border/30 bg-card/40 p-4 space-y-3">
              <p className="text-xs text-muted-foreground max-w-prose">
                Deletes this account and everything stored with it: programs, logs, workouts, health data and
                connections. It can't be undone.
              </p>
              <Button variant="destructive" size="sm" loading={deleting} onClick={() => setConfirmDelete(true)}>
                Delete account…
              </Button>
              {deleteError && <p role="alert" className="text-xs text-bad">{deleteError}</p>}
            </div>
          </div>
        )}

        <ConfirmDialog
          open={confirmSignOut}
          onOpenChange={setConfirmSignOut}
          title="Sign out?"
          description={
            savedAccounts.length > 1
              ? 'This browser forgets this account and switches to another you saved. Nothing stored with the account is removed.'
              : 'This browser forgets this account. Nothing stored with it is removed; sign in again to carry on.'
          }
          confirmLabel="Sign out"
          onConfirm={() => void signOutCurrent()}
        />
        <ConfirmDialog
          open={confirmDelete}
          onOpenChange={setConfirmDelete}
          title="Delete your account?"
          description="Your programs, logs, workouts, health data and connections are deleted for good. Apple Health and your watches keep their own copies."
          confirmLabel="Delete account"
          destructive
          onConfirm={() => void deleteAccount()}
        />
      </div>
    </ScrollPanel>
  )
}
