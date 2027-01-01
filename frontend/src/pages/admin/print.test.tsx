import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
import type { JobDetails, Leaf, Preview } from '../../services/printApi'

const admin = { username: 'admin', full_name: 'Head Office Admin', role: 'ADMIN', branch: null }

const job: JobDetails = {
  id: 7,
  request_no: 'CBR-2027-000007',
  branch_code: 'BR001',
  branch_name: 'Main Branch',
  account_type: 'SB',
  sequence_group: 'SB',
  next_serial: 101,
  sequence_active: true,
  book_count: 2,
  leaves_per_book: 25,
  sheet_count: 18,
  customer_name: 'Ramesh Kumar',
  masked_account_no: '••••••8901',
  sheets_per_book: 9,
  branch_address: ['1 Sample Road', 'Sample City'],
  micr_code: 'TEST-MICR-001',
  account_code: null,
  transaction_code: null,
  template: { code: 'CHQ-3UP', version: 1, calibration_status: 'UNCALIBRATED' },
  production_output_enabled: false,
  production_blockers: ['The print template is not calibrated against the physical stationery'],
  version: 3,
  print_once_blocker: null,
}

const leaf = (position: Leaf['position'], number: string): Leaf => ({
  position,
  branch_address: job.branch_address,
  account_number: job.masked_account_no,
  customer_name: job.customer_name,
  cheque_number: number,
  micr_code: job.micr_code,
  account_code: null,
  transaction_code: null,
})

const preview = (book: number): Preview => ({
  sample: true,
  book_sequence: book,
  book_count: 2,
  sheets: [
    { sheet_number: 1, leaves: [leaf('TOP', `SAMPLE-${book}A`), leaf('MIDDLE', `SAMPLE-${book}B`), leaf('BOTTOM', `SAMPLE-${book}C`)] },
    { sheet_number: 2, leaves: [leaf('TOP', `SAMPLE-${book}D`), null, null] },
  ],
})

function open(path: string, queue = [job]) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const route = url.replace('/api/v1', '')
    if (route === '/auth/me') return Response.json(admin)
    if (route === '/admin/print-queue') return Response.json(queue)
    if (route.includes('/preview')) return Response.json(preview(Number(route.split('book=')[1])))
    return Response.json(job)
  }))
  render(
    <QueryClientProvider client={createQueryClient({ queries: { retry: false } })}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('print queue', () => {
  it('lists waiting requests and opens their details', async () => {
    open('/admin/print-queue')

    const row = (await screen.findByText('CBR-2027-000007')).closest('tr')!
    for (const text of ['BR001', '101', '2 × 25', '18']) expect(within(row).getByText(text)).toBeInTheDocument()
    fireEvent.click(within(row).getByRole('link', { name: 'View Details' }))

    expect(await screen.findByRole('heading', { name: 'Print Details' })).toBeInTheDocument()
  })

  it('says when nothing is waiting', async () => {
    open('/admin/print-queue', [])

    expect(await screen.findByText('No approved requests are waiting to be printed.')).toBeInTheDocument()
  })

  it('shows blockers, unset codes and Print Once behind a confirmation', async () => {
    open('/admin/print-queue/7')

    expect(await screen.findByText('Production printing is disabled.')).toBeInTheDocument()
    expect(screen.getByText(job.production_blockers[0])).toBeInTheDocument()
    expect(screen.getAllByText('Not configured')).toHaveLength(2)
    fireEvent.click(screen.getByRole('button', { name: 'Print Once' }))
    const confirm = screen.getByRole('button', { name: 'Confirm Print Once' })
    expect(confirm).toBeDisabled()
    fireEvent.click(screen.getByRole('checkbox'))
    expect(confirm).toBeEnabled()
  })

  it('pages through sheets and books, leaving unused positions blank', async () => {
    open('/admin/print-queue/7')

    const top = await screen.findByRole('group', { name: 'TOP leaf' })
    expect(top).toHaveTextContent('SAMPLE-1A')
    fireEvent.click(screen.getByRole('button', { name: 'Next Sheet' }))
    expect(screen.getByRole('group', { name: 'TOP leaf' })).toHaveTextContent('SAMPLE-1D')
    expect(screen.getByRole('group', { name: 'BOTTOM leaf' })).toHaveTextContent('Blank position')

    fireEvent.change(screen.getByLabelText('Book'), { target: { value: '2' } })

    expect(await screen.findByText('SAMPLE-2A')).toBeInTheDocument()
    expect(screen.getByText('Sheet 1 of 2')).toBeInTheDocument()
  })
})
