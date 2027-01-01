import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import { App } from '../../app/App'
import { createQueryClient } from '../../app/queryClient'
import type { RequestDetail, RequestSummary } from '../../services/branchApi'

const user = { username: 'branch1', full_name: 'Branch User', role: 'BRANCH', branch: { code: 'BR001', name: 'Main Branch' } }
const products = [
  { code: 'SB', name: 'Savings Bank', leaves: [20, 25] },
  { code: 'CA', name: 'Current Account', leaves: [50] },
]

const summary = (id: number, changes: Partial<RequestSummary> = {}): RequestSummary => ({
  id,
  request_no: `CBR-2027-00000${id}`,
  customer_name: 'Ramesh Kumar',
  masked_account_no: '••••••8901',
  account_type: 'SB',
  book_count: 1,
  leaves_per_book: 25,
  status: 'SUBMITTED',
  submitted_at: '2027-01-01T09:00:00Z',
  ...changes,
})

const detail = (changes: Partial<RequestDetail> = {}): RequestDetail => ({
  ...summary(1),
  remarks: null,
  authorization_reference: null,
  cbs_checked_at: '2027-01-01T09:00:00Z',
  version: 1,
  possible_duplicate: false,
  history: [{ from_status: null, to_status: 'SUBMITTED', actor: 'Branch User', reason: null, occurred_at: '2027-01-01T09:00:00Z' }],
  ...changes,
})

const returned = detail({
  status: 'RETURNED',
  history: [{ from_status: 'UNDER_REVIEW', to_status: 'RETURNED', actor: 'Head Office Admin', reason: 'Name mismatch', occurred_at: '2027-01-01T10:00:00Z' }],
})

interface Options {
  list?: RequestSummary[]
  one?: RequestDetail
  expired?: boolean
}

function stubApi({ list = [], one = detail(), expired = false }: Options = {}) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace('/api/v1', '')
    if (path === '/auth/me') return Response.json(user)
    if (expired) return Response.json({ error: { message: 'Please sign in' } }, { status: 401 })
    if (init?.method === 'POST') return Response.json(detail({ possible_duplicate: true }), { status: 201 })
    if (path === '/branch/products') return Response.json(products)
    if (path === '/branch/requests') return Response.json(list)
    if (path === '/branch/dashboard') {
      return Response.json({ counts: { total: 5, submitted: 2, printed: 1, dispatched: 1, received: 1 }, recent: list })
    }
    return Response.json(one)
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

const type = (label: RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const posted = (fetchMock: ReturnType<typeof stubApi>) => fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')

describe('dashboard', () => {
  it('shows the counts and recent requests', async () => {
    stubApi({ list: [summary(1)] })
    renderAt('/branch/dashboard')

    expect(await screen.findByText('CBR-2027-000001')).toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Total Requests' })).toHaveTextContent('5')
    expect(screen.getByRole('group', { name: 'Submitted / Pending' })).toHaveTextContent('2')
  })
})

describe('new request', () => {
  it('offers leaves only after a product is chosen', async () => {
    stubApi()
    renderAt('/branch/new-request')

    const leaves = await screen.findByLabelText(/Number of Leaves/)
    expect(leaves).toBeDisabled()
    type(/Account Product Code/, 'CA')
    expect(leaves).toBeEnabled()
    expect(within(leaves).getAllByRole('option').map((o) => o.textContent)).toEqual(['Select leaves', '50 leaves'])
  })

  it('requires the fields and the CBS attestation', async () => {
    const fetchMock = stubApi()
    renderAt('/branch/new-request')

    fireEvent.click(await screen.findByRole('button', { name: /Submit Request/ }))

    expect(await screen.findByText('Confirm the CBS verification before submitting')).toBeInTheDocument()
    expect(screen.getByText('Enter the customer name')).toBeInTheDocument()
    expect(screen.getByText('Enter 6 to 20 digits')).toBeInTheDocument()
    expect(posted(fetchMock)).toHaveLength(0)
  })

  it('submits without any branch field and reports a possible duplicate', async () => {
    const fetchMock = stubApi()
    renderAt('/branch/new-request')

    await screen.findByLabelText(/Customer Name/)
    type(/Customer Name/, 'Ramesh Kumar')
    type(/Account Number/, '1112345678901')
    type(/Account Product Code/, 'SB')
    type(/Number of Leaves/, '25')
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: /Submit Request/ }))

    expect(await screen.findByText(/submitted successfully/)).toBeInTheDocument()
    expect(screen.getByText(/Another open request exists/)).toBeInTheDocument()
    expect(JSON.parse(posted(fetchMock)[0][1]!.body as string)).toEqual({
      customer_name: 'Ramesh Kumar',
      account_number: '1112345678901',
      account_type: 'SB',
      leaves_per_book: 25,
      book_count: 1,
      remarks: '',
      authorization_reference: '',
      cbs_verified: true,
    })
  })
})

describe('history and details', () => {
  it('filters by text and status', async () => {
    stubApi({ list: [summary(1), summary(2, { customer_name: 'Neha Sharma', status: 'RETURNED' })] })
    renderAt('/branch/history')

    await screen.findByText('Neha Sharma')
    type(/Search requests/, 'neha')
    expect(screen.queryByText('Ramesh Kumar')).not.toBeInTheDocument()
    type(/Search requests/, '')
    type(/Status/, 'SUBMITTED')
    expect(screen.queryByText('Neha Sharma')).not.toBeInTheDocument()
    expect(screen.getByText('Ramesh Kumar')).toBeInTheDocument()
  })

  it('opens the details with the timeline', async () => {
    stubApi({ list: [summary(1, { status: 'RETURNED' })], one: returned })
    renderAt('/branch/history')

    fireEvent.click(await screen.findByRole('button', { name: 'View Details' }))

    const dialog = await screen.findByRole('dialog')
    expect(await within(dialog).findByText('Reason: Name mismatch')).toBeInTheDocument()
    expect(within(dialog).getByRole('link', { name: 'Correct and resubmit' })).toHaveAttribute('href', '/branch/requests/1/edit')
  })
})

describe('returned request', () => {
  it('keeps the account number unless a new one is typed, and asks for attestation again', async () => {
    const fetchMock = stubApi({ one: returned })
    renderAt('/branch/requests/1/edit')

    expect(await screen.findByText(/Returned by Head Office: Name mismatch/)).toBeInTheDocument()
    await screen.findByLabelText(/Customer Name/)
    expect(screen.getByLabelText(/Number of Leaves/)).toHaveValue('25')
    expect(screen.getByRole('checkbox')).not.toBeChecked()
    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: /Resubmit Request/ }))

    await waitFor(() => expect(posted(fetchMock)).toHaveLength(1))
    expect(posted(fetchMock)[0][0]).toBe('/api/v1/branch/requests/1/resubmit')
    expect(JSON.parse(posted(fetchMock)[0][1]!.body as string)).toMatchObject({ account_number: null, version: 1 })
  })
})

describe('session', () => {
  it('returns to login when a data call says the session ended', async () => {
    stubApi({ expired: true })
    renderAt('/branch/history')

    expect(await screen.findByRole('heading', { name: 'Cheque Book Management' })).toBeInTheDocument()
  })
})
