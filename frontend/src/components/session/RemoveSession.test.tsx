// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { RemoveSessionDialog, type RemoveTarget } from './RemoveSession'
import { useProgramStore } from '@/store/programStore'
import type { Session } from '@/api/types'

afterEach(cleanup)

const target = (added: boolean): RemoveTarget => ({
  weekIndex: 0, day: 'Monday', index: 1,
  session: { modality: 'mobility', archetype: { id: 'm', name: 'Hip Opener' }, exercises: [], added } as unknown as Session,
})

function open(added: boolean) {
  const removeSession = vi.fn()
  useProgramStore.setState({ removeSession })
  const onClose = vi.fn()
  render(<RemoveSessionDialog target={target(added)} onClose={onClose} />)
  return { removeSession, onClose }
}

// Removing a session asks first: an added one plainly, the program's own with a warning.
describe('RemoveSessionDialog', () => {
  it('removes an added session only once confirmed', () => {
    const { removeSession, onClose } = open(true)
    expect(screen.getByText('Remove this session?')).toBeTruthy()
    expect(removeSession).not.toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }))
    expect(removeSession).toHaveBeenCalledWith(0, 'Monday', 1)
    expect(onClose).toHaveBeenCalled()
  })

  it("warns before the program's own session goes", () => {
    const { removeSession } = open(false)
    expect(screen.getByText('Remove this session from your program?')).toBeTruthy()
    expect(screen.getByText(/one session fewer than the program is written with/)).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Remove from program' }))
    expect(removeSession).toHaveBeenCalledWith(0, 'Monday', 1)
  })

  it('keeps the session when cancelled', () => {
    const { removeSession, onClose } = open(false)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(removeSession).not.toHaveBeenCalled()
    expect(onClose).toHaveBeenCalled()
  })

  it('draws nothing without a target', () => {
    render(<RemoveSessionDialog target={null} onClose={() => {}} />)
    expect(screen.queryByRole('alertdialog')).toBeNull()
  })
})
