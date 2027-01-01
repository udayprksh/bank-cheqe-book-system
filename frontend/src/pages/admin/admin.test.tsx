import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
import type { AdminDetail } from '../../services/adminApi'

const admin = { username: 'admin', full_name: 'Head Office Admin', role: 'ADMIN', branch: null }

const request = (changes: Partial<AdminDetail> = {}): AdminDetail => ({
  id: 1,
  request_no: 'CBR-2027-000001',
  customer_name: 'Ramesh Kumar',
  masked_account_no: '••••••8901',
  account_type: 'SB',
  book_count: 1,
  leaves_per_book: 25,
  status: 'UNDER_REVIEW',
  submitted_at: '2027-01-01T09:00:00Z',
  branch_code: 'BR001',
  branch_name: 'Main Branch',
  remarks: null,
  authorization_reference: null,
  cbs_checked_at: '2027-01-01T09:00:00Z',
  version: 2,
  duplicates: [],
  history: [],
  ...changes,
})

function stubApi(one = request(), decisionStatus = 200) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace('/api/v1', '')
    if (path === '/auth/me') return Response.json(admin)
    if (path === '/admin/dashboard') {
      const counts = { pending_review: 4, print_ready: 3, printing_pending: 2, verification_pending: 1, dispatched: 0, received: 0 }
      return Response.json({ counts, recent: [] })
    }
    if (path === '/admin/branches') return Response.json([{ code: 'BR002', name: 'Market Branch' }])
    if (init?.method === 'POST' && !path.endsWith('/start-review') && decisionStatus !== 200) {
      return Response.json({ error: { message: 'This request has changed' } }, { status: decisionStatus })
    }
    if (path.startsWith('/admin/requests/')) return Response.json(one)
    return Response.json([one])
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderAt(path: string) {
  render(
    <QueryClientProvider client={createQueryClient({ queries: { retry: false } })}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

type Mock = ReturnType<typeof stubApi>
const decisions = (mock: Mock) =>
  mock.mock.calls.filter(([url, init]) => init?.method === 'POST' && !url.endsWith('/start-review'))

async function openReview() {
  renderAt('/admin/review')
  fireEvent.click(await screen.findByRole('button', { name: 'Review' }))
  const dialog = await screen.findByRole('dialog')
  await within(dialog).findByRole('button', { name: 'Approve' })
  return dialog
}

const click = (dialog: HTMLElement, name: string) => fireEvent.click(within(dialog).getByRole('button', { name }))

describe('admin dashboard', () => {
  it('shows the six counts', async () => {
    stubApi()
    renderAt('/admin/dashboard')

    await waitFor(() => expect(screen.getByRole('group', { name: 'Pending Review' })).toHaveTextContent('4'))
    expect(screen.getByRole('group', { name: 'Approved / Print Ready' })).toHaveTextContent('3')
    expect(screen.getByRole('group', { name: 'Verification Pending' })).toHaveTextContent('1')
  })
})

describe('request review', () => {
  it('needs the confirmation to approve, then confirms before sending', async () => {
    const fetchMock = stubApi()
    const dialog = await openReview()

    click(dialog, 'Approve')
    expect(within(dialog).getByText('Confirm that you have reviewed the request')).toBeInTheDocument()
    fireEvent.click(within(dialog).getByRole('checkbox'))
    click(dialog, 'Approve')
    expect(decisions(fetchMock)).toHaveLength(0)
    click(dialog, 'Confirm Approve')

    expect(await screen.findByRole('status')).toHaveTextContent('approved and ready for printing')
    const [url, init] = decisions(fetchMock)[0]
    expect(url).toBe('/api/v1/admin/requests/1/approve')
    expect(JSON.parse(init!.body as string)).toEqual({ version: 2, reason: '', review_confirmed: true })
  })

  it.each(['Return', 'Reject'])('needs a reason to %s', async (action) => {
    const fetchMock = stubApi()
    const dialog = await openReview()

    click(dialog, action)
    expect(within(dialog).getByText('Enter a reason')).toBeInTheDocument()
    fireEvent.change(within(dialog).getByLabelText('Reason'), { target: { value: 'Name mismatch' } })
    click(dialog, action)
    click(dialog, `Confirm ${action}`)

    await waitFor(() => expect(decisions(fetchMock)).toHaveLength(1))
    expect(decisions(fetchMock)[0][0]).toBe(`/api/v1/admin/requests/1/${action.toLowerCase()}`)
  })

  it('warns about a duplicate and asks for a reason to approve it', async () => {
    stubApi(request({ duplicates: [{ request_no: 'CBR-2027-000009', branch_code: 'BR002', status: 'SUBMITTED' }] }))
    const dialog = await openReview()

    expect(within(dialog).getByText(/CBR-2027-000009 \(BR002, SUBMITTED\)/)).toBeInTheDocument()
    fireEvent.click(within(dialog).getByRole('checkbox'))
    click(dialog, 'Approve')

    expect(within(dialog).getByText('Give a reason for approving a possible duplicate')).toBeInTheDocument()
  })

  it('shows a conflict from another Admin', async () => {
    stubApi(request(), 409)
    const dialog = await openReview()

    fireEvent.click(within(dialog).getByRole('checkbox'))
    click(dialog, 'Approve')
    click(dialog, 'Confirm Approve')

    expect(await within(dialog).findByText('This request has changed')).toBeInTheDocument()
  })
})

describe('all branch requests', () => {
  it('sends the filters and offers no decision on a finished request', async () => {
    const fetchMock = stubApi(request({ status: 'PRINT_READY' }))
    renderAt('/admin/requests')

    await screen.findByRole('option', { name: 'BR002 – Market Branch' })
    fireEvent.change(screen.getByLabelText('Branch'), { target: { value: 'BR002' } })
    fireEvent.change(screen.getByLabelText('Account type'), { target: { value: 'CA' } })
    await waitFor(() =>
      expect(fetchMock.mock.calls.map(([url]) => url)).toContain('/api/v1/admin/requests?branch=BR002&account_type=CA'),
    )
    fireEvent.click(await screen.findByRole('button', { name: 'View Details' }))

    const dialog = await screen.findByRole('dialog')
    await within(dialog).findByText('BR001 – Main Branch')
    expect(within(dialog).queryByRole('button', { name: /Approve|Review Request/ })).not.toBeInTheDocument()
  })
})
