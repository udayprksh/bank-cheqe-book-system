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
  print_count: 0,
  outcome: null,
  cancel_reason: null,
  closed_by: null,
  closed_at: null,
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

function open(one = job(), at = '/admin/verify/7') {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace('/api/v1', '')
    if (path === '/auth/me') return Response.json(admin)
    if (path === '/admin/print-jobs/checklist') return Response.json({ quality: 'Quality is good', completeness: 'No missing leaves' })
    if (path.endsWith('/print-output')) return Response.json(output)
    if (init?.method === 'POST') return Response.json(one)
    if (path === '/admin/print-jobs') return Response.json([one])
    return Response.json(one)
  })
  vi.stubGlobal('fetch', fetchMock)
  render(
    <QueryClientProvider client={createQueryClient({ queries: { retry: false } })}>
      <MemoryRouter initialEntries={[at]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return fetchMock
}

const posts = (mock: ReturnType<typeof open>) => mock.mock.calls.filter(([, init]) => init?.method === 'POST')
const click = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })

const PRINTED = { print_count: 1, output_released_at: '2027-01-01T09:05:00Z' }

describe('print job', () => {
  it('fetches the output only on request, opens the print dialog and can print again', async () => {
    const print = vi.fn()
    vi.stubGlobal('print', print)
    const mock = open()

    expect(await screen.findByText('SERIALS RESERVED')).toBeInTheDocument()
    expect(screen.queryByText(/1112345678901/)).not.toBeInTheDocument()
    click('Print')

    expect(await screen.findByText('1112345678901')).toBeInTheDocument()
    await vi.waitFor(() => expect(print).toHaveBeenCalledOnce())
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Print' })).toBeEnabled())
    click('Print')
    await vi.waitFor(() => expect(print).toHaveBeenCalledTimes(2))
    expect(posts(mock)).toHaveLength(2)
  })

  it('offers printing again after the page was left', async () => {
    open(job(PRINTED))

    expect(await screen.findByRole('button', { name: 'Print Again' })).toBeEnabled()
    expect(screen.getByText(/Printed 1 time\(s\)/)).toBeInTheDocument()
  })

  it('cannot pass before printing, and needs a reason to cancel', async () => {
    const mock = open()
    await screen.findByLabelText('Quality is good')
    expect(screen.getByRole('button', { name: 'Pass' })).toBeDisabled()

    click('Cancel Print')
    const confirm = screen.getByRole('button', { name: 'Confirm Cancel Print' })
    expect(confirm).toBeDisabled()
    expect(screen.getByRole('dialog')).toHaveTextContent('blocked for good')
    type('Reason', 'Wrong customer name')
    fireEvent.click(confirm)

    await vi.waitFor(() => expect(posts(mock)).toHaveLength(1))
    expect(posts(mock)[0][0]).toBe('/api/v1/admin/requests/7/cancel-print')
    expect(JSON.parse(posts(mock)[0][1]!.body as string)).toEqual({ version: 4, reason: 'Wrong customer name' })
  })

  it('needs every item ticked to pass', async () => {
    const mock = open(job(PRINTED))
    const quality = await screen.findByLabelText('Quality is good')
    fireEvent.click(quality)
    click('Pass')
    expect(screen.getByRole('alert')).toHaveTextContent('Tick every item to pass')

    fireEvent.click(screen.getByLabelText('No missing leaves'))
    click('Pass')
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Confirm Pass' }))

    await vi.waitFor(() => expect(posts(mock)).toHaveLength(1))
    expect(posts(mock)[0][0]).toBe('/api/v1/admin/requests/7/verify-print')
  })

  it('offers nothing once the job is closed', async () => {
    open(job({ ...PRINTED, status: 'PRINT_VERIFIED_APPROVED', outcome: 'PRINTED', closed_by: 'Head Office Admin', closed_at: '2027-01-01T09:10:00Z' }))

    expect(await screen.findByText('PRINT LOCKED')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Print|Pass|Cancel/ })).not.toBeInTheDocument()
  })
})

describe('print job list', () => {
  it('prints from the row only after confirming', async () => {
    const print = vi.fn()
    vi.stubGlobal('print', print)
    const mock = open(job(), '/admin/verify')

    fireEvent.click(await screen.findByRole('button', { name: 'Print PJ-2027-000001' }))
    expect(screen.queryByRole('button', { name: 'Verify PJ-2027-000001' })).not.toBeInTheDocument()
    expect(posts(mock)).toHaveLength(0)
    fireEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Print' }))

    expect(await screen.findByText('1112345678901')).toBeInTheDocument()
    await vi.waitFor(() => expect(print).toHaveBeenCalledOnce())
    click('Close Output')
    await vi.waitFor(() => expect(screen.queryByText('1112345678901')).not.toBeInTheDocument())
  })

  it('passes from the Verify popup', async () => {
    const mock = open(job(PRINTED), '/admin/verify')

    fireEvent.click(await screen.findByRole('button', { name: 'Verify PJ-2027-000001' }))
    fireEvent.click(await screen.findByLabelText('Quality is good'))
    fireEvent.click(screen.getByLabelText('No missing leaves'))
    click('Pass')
    click('Confirm Pass')

    await vi.waitFor(() => expect(posts(mock)).toHaveLength(1))
    expect(posts(mock)[0][0]).toBe('/api/v1/admin/requests/7/verify-print')
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('offers only Open Job once the job is closed', async () => {
    open(job({ ...PRINTED, status: 'PRINT_VERIFIED_APPROVED', outcome: 'PRINTED' }), '/admin/verify')

    expect(await screen.findByRole('link', { name: 'Open PJ-2027-000001' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^(Print|Verify) PJ/ })).not.toBeInTheDocument()
  })
})
