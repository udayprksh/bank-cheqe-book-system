import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
import type { Allocation, Sequence } from '../../services/serialApi'

const admin = { username: 'admin', full_name: 'Head Office Admin', role: 'ADMIN', branch: null }

const sequence = (changes: Partial<Sequence>): Sequence => ({
  group: 'SB',
  account_types: ['SB'],
  last_allocated_serial: 100,
  next_serial: 101,
  active: true,
  version: 1,
  updated_by: null,
  updated_at: '2027-01-01T09:00:00Z',
  ...changes,
})

const allocation: Allocation = {
  assignment_no: 'SA-2027-000001',
  request_no: 'CBR-2027-000001',
  book_sequence: 1,
  branch_code: 'BR001',
  masked_account_no: '••••••8901',
  account_type: 'CC',
  sequence_group: 'CA_FAMILY',
  serial_start: 101,
  serial_end: 120,
  leaves_count: 20,
  allocated_by: 'Head Office Admin',
  allocated_at: '2027-01-01T09:00:00Z',
  allocation_status: 'ALLOCATED',
}

function open({ rows = [] as Allocation[], status = 200 } = {}) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace('/api/v1', '')
    if (path === '/auth/me') return Response.json(admin)
    if (path === '/admin/serial-sequences/allocations') return Response.json(rows)
    if (init?.method === 'POST') {
      if (status !== 200) return Response.json({ error: { message: 'This sequence has changed' } }, { status })
      return Response.json(sequence({ active: false, version: 2 }))
    }
    return Response.json([
      sequence({}),
      sequence({ group: 'CA_FAMILY', account_types: ['CA', 'CC', 'OD'], active: false, version: 4 }),
    ])
  })
  vi.stubGlobal('fetch', fetchMock)
  render(
    <QueryClientProvider client={createQueryClient({ queries: { retry: false } })}>
      <MemoryRouter initialEntries={['/admin/sequence']}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return fetchMock
}

const posts = (mock: ReturnType<typeof open>) => mock.mock.calls.filter(([, init]) => init?.method === 'POST')

async function pauseSb(reason: string) {
  const card = await screen.findByRole('region', { name: 'SB sequence' })
  fireEvent.click(within(card).getByRole('button', { name: 'Pause Sequence' }))
  const dialog = screen.getByRole('dialog')
  fireEvent.change(within(dialog).getByLabelText('Reason'), { target: { value: reason } })
  fireEvent.click(within(dialog).getByRole('button', { name: 'Pause Sequence' }))
  return dialog
}

describe('global serial control', () => {
  it('shows exactly two sequences and an empty history', async () => {
    open()

    const shared = await screen.findByRole('region', { name: 'CA_FAMILY sequence' })
    expect(within(shared).getByRole('button', { name: 'Resume Sequence' })).toBeInTheDocument()
    expect(shared).toHaveTextContent('PAUSED')
    expect(screen.getAllByRole('region', { name: / sequence$/ })).toHaveLength(2)
    expect(await screen.findByText('No serials have been allocated yet.')).toBeInTheDocument()
  })

  it('lists allocated ranges', async () => {
    open({ rows: [allocation] })

    const row = (await screen.findByText('CBR-2027-000001')).closest('tr')!
    for (const text of ['BR001', '••••••8901', 'CC', 'CA_FAMILY', '101', '120', 'ALLOCATED']) {
      expect(within(row).getByText(text)).toBeInTheDocument()
    }
  })

  it('needs a reason, then pauses with the current version', async () => {
    const mock = open()
    const dialog = await pauseSb('  ')
    expect(within(dialog).getByRole('alert')).toHaveTextContent('Enter a reason')
    expect(posts(mock)).toHaveLength(0)

    fireEvent.change(within(dialog).getByLabelText('Reason'), { target: { value: 'Stationery check' } })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Pause Sequence' }))

    expect(await screen.findByRole('status')).toHaveTextContent('SB sequence paused.')
    const [url, init] = posts(mock)[0]
    expect(url).toBe('/api/v1/admin/serial-sequences/SB/pause')
    expect(JSON.parse(init!.body as string)).toEqual({ version: 1, reason: 'Stationery check' })
  })

  it('shows a refusal from the server', async () => {
    open({ status: 409 })
    const dialog = await pauseSb('Stationery check')

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('This sequence has changed')
  })
})
