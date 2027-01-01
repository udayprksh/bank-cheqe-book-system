import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
import type { PrintJob, PrintOutput } from '../../services/printApi'

const admin = { username: 'admin', full_name: 'Head Office Admin', role: 'ADMIN', branch: null }

const job = (changes: Partial<PrintJob> = {}): PrintJob => ({
  request_id: 7,
  request_no: 'CBR-2027-000007',
  version: 4,
  status: 'PRINT_ATTEMPT_CONSUMED',
  job_number: 'PJ-2027-000001',
  branch_code: 'BR001',
  branch_name: 'Main Branch',
  customer_name: 'Ramesh Kumar',
  masked_account_no: '••••••8901',
  account_type: 'SB',
  sequence_group: 'SB',
  leaves_per_book: 25,
  physical_sheet_count: 9,
  books: [{ book_sequence: 1, assignment_no: 'SA-2027-000001', serial_start: 101, serial_end: 125, status: 'AUTHORIZED' }],
  print_locked: true,
  authorized_by: 'Head Office Admin',
  authorized_at: '2027-01-01T09:00:00Z',
  output_released_at: null,
  outcome: null,
  sheets_printed: null,
  print_location: null,
  stationery_batch_ref: null,
  outcome_remarks: null,
  printed_by: null,
  outcome_recorded_at: null,
  verification: null,
  ...changes,
})

const output: PrintOutput = {
  job_number: 'PJ-2027-000001',
  test_only: true,
  books: [[{
    sheet_number: 1,
    leaves: [
      { position: 'TOP', branch_address: ['1 Sample Road'], account_number: '1112345678901', customer_name: 'Ramesh Kumar', cheque_number: '101', micr_code: 'M', account_code: null, transaction_code: null },
      null,
      null,
    ],
  }]],
}

function open(one = job()) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace('/api/v1', '')
    if (path === '/auth/me') return Response.json(admin)
    if (path === '/admin/print-jobs/checklist') return Response.json({ quality: 'Quality is good', completeness: 'No missing leaves' })
    if (path.endsWith('/print-output')) return Response.json(output)
    if (init?.method === 'POST') return Response.json(one)
    return Response.json(one)
  })
  vi.stubGlobal('fetch', fetchMock)
  render(
    <QueryClientProvider client={createQueryClient({ queries: { retry: false } })}>
      <MemoryRouter initialEntries={['/admin/verify/7']}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return fetchMock
}

const posts = (mock: ReturnType<typeof open>) => mock.mock.calls.filter(([, init]) => init?.method === 'POST')
const click = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })

describe('print job', () => {
  it('shows the output only on request and lets it print once', async () => {
    const print = vi.fn()
    vi.stubGlobal('print', print)
    open()

    expect(await screen.findByText('PRINT LOCKED')).toBeInTheDocument()
    expect(screen.queryByText(/1112345678901/)).not.toBeInTheDocument()
    click('Show Print Output')

    expect(await screen.findByText('A/c: 1112345678901')).toBeInTheDocument()
    click('Print Now')
    expect(screen.getByRole('button', { name: 'Print Now' })).toBeDisabled()
    expect(print).toHaveBeenCalledOnce()
    expect(screen.queryByRole('button', { name: /reprint|retry/i })).not.toBeInTheDocument()
  })

  it('does not offer output that was already released', async () => {
    open(job({ output_released_at: '2027-01-01T09:05:00Z' }))

    expect(await screen.findByText(/cannot be shown again/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Show Print Output' })).not.toBeInTheDocument()
  })

  it('warns before recording a failed print', async () => {
    const mock = open()
    await screen.findByText('Record Print Outcome')
    type('Outcome', 'FAILED')
    type('Sheets Printed', '0')
    type('Print Location / Printer', 'Room 1')
    type('Stationery Batch Reference', 'B1')
    click('Record Outcome')
    expect(screen.getByRole('alert')).toHaveTextContent('Describe what happened')

    type('Remarks / Discrepancies', 'Jammed')
    click('Record Outcome')
    expect(screen.getByRole('dialog')).toHaveTextContent('quarantined')
    expect(posts(mock)).toHaveLength(0)
    click('Confirm Outcome')

    await vi.waitFor(() => expect(posts(mock)).toHaveLength(1))
    expect(JSON.parse(posts(mock)[0][1]!.body as string)).toMatchObject({ version: 4, outcome: 'FAILED', sheets_printed: 0 })
  })

  it('needs every item ticked to pass', async () => {
    const mock = open(job({ status: 'PRINTED_PENDING_VERIFICATION', outcome: 'PRINTED', outcome_recorded_at: '2027-01-01T09:10:00Z', sheets_printed: 9 }))
    const quality = await screen.findByLabelText('Quality is good')
    fireEvent.click(quality)
    click('PASS')
    expect(screen.getByRole('alert')).toHaveTextContent('Tick every item to pass')

    fireEvent.click(screen.getByLabelText('No missing leaves'))
    click('PASS')
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirm PASS' }))

    await vi.waitFor(() => expect(posts(mock)).toHaveLength(1))
    expect(posts(mock)[0][0]).toBe('/api/v1/admin/requests/7/verify-print')
  })
})
