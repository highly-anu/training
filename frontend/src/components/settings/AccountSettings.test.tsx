// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { User } from '@supabase/supabase-js'

vi.mock('@/lib/supabase', () => ({ supabase: { auth: { getSession: async () => ({ data: { session: null } }) } } }))
vi.mock('@/components/share/SharedLinksCard', () => ({ SharedLinksCard: () => null }))
const del = vi.fn()
vi.mock('@/api/client', () => ({ apiClient: { delete: (...a: unknown[]) => del(...a) } }))

import { AccountSettings } from './AccountSettings'
import { useAuthStore } from '@/store/authStore'

const signOutCurrent = vi.fn(async () => {})

function show() {
  useAuthStore.setState({ user: { id: 'u1', email: 'a@example.com' } as User, savedAccounts: [], signOutCurrent })
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter><AccountSettings /></MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('AccountSettings', () => {
  beforeEach(() => { del.mockReset(); signOutCurrent.mockClear() })
  afterEach(cleanup)

  it('asks before signing out', async () => {
    show()
    fireEvent.click(screen.getByRole('button', { name: /sign out/i }))
    expect(signOutCurrent).not.toHaveBeenCalled()
    const dialog = await screen.findByRole('alertdialog')
    expect(dialog).toHaveTextContent('Sign out?')
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(signOutCurrent).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('button', { name: /sign out/i }))
    await screen.findByRole('alertdialog')
    fireEvent.click(screen.getByRole('button', { name: 'Sign out' }))
    expect(signOutCurrent).toHaveBeenCalledTimes(1)
  })

  it('asks before deleting the account, then deletes and signs out', async () => {
    del.mockResolvedValue({})
    show()
    fireEvent.click(screen.getByRole('button', { name: 'Delete account…' }))
    expect(del).not.toHaveBeenCalled()
    await screen.findByRole('alertdialog')
    fireEvent.click(screen.getByRole('button', { name: 'Delete account' }))
    await waitFor(() => expect(del).toHaveBeenCalledWith('/account'))
    await waitFor(() => expect(signOutCurrent).toHaveBeenCalledTimes(1))
  })

  it('stays signed in and says why when the delete fails', async () => {
    del.mockRejectedValue(new Error('Could not delete the account. Try again.'))
    show()
    fireEvent.click(screen.getByRole('button', { name: 'Delete account…' }))
    await screen.findByRole('alertdialog')
    fireEvent.click(screen.getByRole('button', { name: 'Delete account' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not delete the account')
    expect(signOutCurrent).not.toHaveBeenCalled()
  })
})
