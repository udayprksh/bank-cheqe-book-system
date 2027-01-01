import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { App } from '../app/App'
import { createQueryClient } from '../app/queryClient'
import type { AvailableBook, Dispatch } from '../services/dispatchApi'

const admin = { username: 'admin', full_name: 'Head Office Admin', role: 'ADMIN', branch: null }
const branch = {
  username: 'branch1',
  full_name: 'Branch User',
  role: 'BRANCH',
  branch: { branch_code: 'BR001', branch_name: 'Main Branch' },
}

const book = (request_id: number, book_sequence: number, branch_code = 'BR001'): AvailableBook => ({
  request_id,
  request_no: `CBR-2027-00000${request_id}`,
  branch_code,
  branch_name: branch_code,
  customer_name: 'Ramesh Kumar',
  account_type: 'SB',
  book_sequence,
  serial_start: request_id * 100 + book_sequence,
  serial_end: request_id * 100 + book_sequence + 24,
})

const dispatch = (changes: Partial<Dispatch> = {}): Dispatch => ({
  id: 3,
  version: 2,
  dispatch_no: 'DSP-2027-000003',
  slip_no: 'DS-2027-000003',
  status: 'DISPATCHED',
  branch_code: 'BR001',
  branch_name: 'Main Branch',
  delivery_address: ['1 Sample Road'],
  mode: 'COURIER',
  courier_name: 'Sample Courier',
  tracking_no: 'T-1',
  dispatch_date: '2027-01-01',
  remarks: null,
  prepared_by: 'Head Office Admin',
  prepared_at: '2027-01-01T09:00:00Z',
  dispatched_by: 'Head Office Admin',
  dispatched_at: '2027-01-01T10:00:00Z',
  discrepancy_note: null,
  discrepancy_reported_by: null,
  discrepancy_reported_at: null,
  received_by: null,
  received_at: null,
  receipt_remarks: null,
  slip_copies: 1,
  items: [{
    request_no: 'CBR-2027-000001', requested_at: '2027-01-01T08:00:00Z', customer_name: 'Ramesh Kumar',
    masked_account_no: '••••••8901', account_type: 'SB', sequence_group: 'SB', book_sequence: 1,
    leaves_count: 25, serial_start: 101, serial_end: 125,
  }],
  total_books: 1,
  total_leaves: 25,
  ...changes,
})

function open(path: string, user: object, data: Record<string, unknown>) {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    const key = url.replace('/api/v1', '')
    if (key === '/auth/me') return Response.json(user)
    return Response.json(data[key] ?? dispatch())
  })
  vi.stubGlobal('fetch', fetchMock)
  render(
    <QueryClientProvider client={createQueryClient({ queries: { retry: false } })}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return fetchMock
}

const posts = (mock: ReturnType<typeof open>) => mock.mock.calls.filter(([, init]) => init?.method === 'POST')
const button = (name: string | RegExp) => screen.getByRole('button', { name })
const tick = (name: string) => fireEvent.click(screen.getByRole('checkbox', { name }))

describe('dispatch management', () => {
  const data = {
    '/admin/dispatches': [],
    '/admin/dispatches/available': [book(1, 1), book(1, 2), book(2, 1, 'BR002')],
  }

  it('takes all books of a request and sends request ids only', async () => {
    const fetchMock = open('/admin/dispatch-management', admin, data)
    await screen.findByRole('checkbox', { name: 'Select CBR-2027-000001 book 1' })

    tick('Select CBR-2027-000001 book 1')
    expect(screen.getByRole('checkbox', { name: 'Select CBR-2027-000001 book 2' })).toBeChecked()
    fireEvent.click(button(/Create Dispatch/))

    await screen.findByRole('dialog')
    expect(posts(fetchMock)[0][1]?.body).toBe(JSON.stringify({ request_ids: [1] }))
  })

  it('will not mix branches in one dispatch', async () => {
    open('/admin/dispatch-management', admin, data)
    await screen.findByRole('checkbox', { name: 'Select CBR-2027-000001 book 1' })

    tick('Select CBR-2027-000001 book 1')
    tick('Select CBR-2027-000002 book 1')

    expect(button(/Create Dispatch/)).toBeDisabled()
    expect(screen.getByText(/must be for the same branch/)).toBeInTheDocument()
  })
})

describe('dispatch slip', () => {
  it('prints only after the copy is logged, and marks duplicates', async () => {
    const print = vi.fn(() => {
      expect(screen.getByText('DUPLICATE COPY 2')).toBeInTheDocument()
    })
    vi.stubGlobal('print', print)
    open('/admin/dispatch-slips?id=3', admin, {
      '/admin/dispatches': [dispatch()],
      '/admin/dispatches/3/dispatch-slip/print-record': {
        copy_number: 2, duplicate: true, printed_at: '2027-01-01T11:00:00Z', printed_by: 'Head Office Admin',
      },
    })
    const heading = await screen.findByText('BANK – CHEQUE BOOK DISPATCH SLIP')
    // Unlogged, the browser's own print menu leaves the slip out.
    expect(heading.closest('.print-paper')).toHaveClass('no-print')

    fireEvent.click(button(/Print Slip/))

    await vi.waitFor(() => expect(print).toHaveBeenCalledOnce())
    expect(heading.closest('.print-paper')).not.toHaveClass('no-print')
    expect(screen.getByText('••••••8901', { exact: false })).toBeInTheDocument()
  })
})

describe('branch receipt', () => {
  it('needs the confirmation tick', async () => {
    const fetchMock = open('/branch/receipt', branch, { '/branch/dispatches': [dispatch()] })
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm Receipt' }))
    const dialog = within(screen.getByRole('dialog'))
    expect(dialog.getByRole('button', { name: 'Confirm Receipt' })).toBeDisabled()

    fireEvent.click(dialog.getByRole('checkbox'))
    fireEvent.click(dialog.getByRole('button', { name: 'Confirm Receipt' }))

    await vi.waitFor(() => expect(posts(fetchMock)).toHaveLength(1))
    expect(posts(fetchMock)[0][0]).toBe('/api/v1/branch/dispatches/3/confirm-receipt')
  })

  it('needs remarks to receive a disputed dispatch', async () => {
    const disputed = dispatch({
      discrepancy_note: 'One book is missing',
      discrepancy_reported_by: 'Branch User',
      discrepancy_reported_at: '2027-01-01T11:00:00Z',
    })
    open('/branch/receipt', branch, { '/branch/dispatches': [disputed] })
    fireEvent.click(await screen.findByRole('button', { name: 'Confirm Receipt' }))
    const dialog = within(screen.getByRole('dialog'))
    fireEvent.click(dialog.getByRole('checkbox'))
    expect(dialog.getByRole('button', { name: 'Confirm Receipt' })).toBeDisabled()

    fireEvent.change(dialog.getByLabelText('Receipt Remarks'), { target: { value: 'Found' } })

    expect(dialog.getByRole('button', { name: 'Confirm Receipt' })).toBeEnabled()
    expect(screen.queryByRole('button', { name: 'Report Discrepancy' })).not.toBeInTheDocument()
  })
})
