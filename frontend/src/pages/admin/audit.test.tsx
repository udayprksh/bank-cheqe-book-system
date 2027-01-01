import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
import type { AuditEntry } from '../../services/auditApi'

const admin = { username: 'admin', full_name: 'Head Office Admin', role: 'ADMIN', branch: null }

const entry = (id: number, changes: Partial<AuditEntry> = {}): AuditEntry => ({
  id,
  occurred_at: '2027-01-01T09:00:00Z',
  user: 'admin',
  action: 'PRINT_VERIFIED',
  module: 'PRINT',
  record_id: 'PJ-2027-000001',
  remarks: null,
  details: 'Verification: PASS',
  ...changes,
})

function open() {
  const fetchMock = vi.fn(async (url: string) => {
    if (url.endsWith('/auth/me')) return Response.json(admin)
    if (url.includes('before_id=2')) {
      return Response.json({ entries: [entry(1, { action: 'LOGIN', details: null })], total: 2, has_more: false })
    }
    if (url.includes('search=')) return Response.json({ entries: [], total: 0, has_more: false })
    return Response.json({ entries: [entry(2)], total: 2, has_more: true })
  })
  vi.stubGlobal('fetch', fetchMock)
  render(
    <QueryClientProvider client={createQueryClient({ queries: { retry: false } })}>
      <MemoryRouter initialEntries={['/admin/audit']}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return fetchMock
}

describe('audit history', () => {
  it('lists events and continues with older ones', async () => {
    open()
    expect(await screen.findByText('PRINT VERIFIED')).toBeInTheDocument()
    expect(screen.getByText('Verification: PASS')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Show older events' }))

    expect(await screen.findByText('LOGIN')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Show older events' })).not.toBeInTheDocument()
  })

  it('searches on the server', async () => {
    const fetchMock = open()
    await screen.findByText('PRINT VERIFIED')

    fireEvent.change(screen.getByLabelText('Search audit history'), { target: { value: 'dispatch' } })

    expect(await screen.findByText('No matching events.')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/admin/audit?search=dispatch', expect.anything())
  })

})
