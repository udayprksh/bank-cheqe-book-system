import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { CurrentUser } from '../services/authApi'
import { App } from './App'

const branchUser: CurrentUser = {
  username: 'branch1',
  full_name: 'Branch User',
  role: 'BRANCH',
  branch: { code: 'BR001', name: 'Main Branch' },
}
const admin: CurrentUser = { username: 'admin', full_name: 'Head Office Admin', role: 'ADMIN', branch: null }

const unauthorized = () => Response.json({ error: { message: 'Please sign in' } }, { status: 401 })

/** A stand-in API holding one session. */
function stubApi(signedIn: CurrentUser | null, loginAs: CurrentUser | null = null) {
  let current = signedIn
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url.endsWith('/admin/dashboard')) {
      const counts = { pending_review: 0, print_ready: 0, printing_pending: 0, verification_pending: 0, dispatched: 0, received: 0 }
      return Response.json({ counts, recent: [] })
    }
    if (url.endsWith('/branch/dashboard')) {
      const counts = { total: 0, submitted: 0, printed: 0, dispatched: 0, received: 0 }
      return Response.json({ counts, recent: [] })
    }
    if (url.endsWith('/auth/me')) return current ? Response.json(current) : unauthorized()
    if (url.endsWith('/auth/logout')) {
      current = null
      return new Response(null, { status: 204 })
    }
    if (!loginAs) {
      return Response.json({ error: { message: 'Invalid username or password' } }, { status: 401 })
    }
    current = loginAs
    return Response.json(loginAs)
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

async function submitLogin() {
  fireEvent.change(await screen.findByLabelText(/Username/), { target: { value: 'someone' } })
  fireEvent.change(screen.getByLabelText(/Password/), { target: { value: 'test-only-value' } })
  fireEvent.click(screen.getByRole('button', { name: /Sign in/ }))
}

const heading = (name: string) => screen.findByRole('heading', { name })

describe('login', () => {
  it.each([
    [branchUser, 'Branch Dashboard'],
    [admin, 'Head Office Dashboard'],
  ])('takes $role to its own dashboard', async (user, title) => {
    stubApi(null, user)
    renderAt('/login')

    await submitLogin()

    expect(await heading(title)).toBeInTheDocument()
  })

  it('shows the server message when sign-in is refused', async () => {
    stubApi(null)
    renderAt('/login')

    await submitLogin()

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid username or password')
  })

  it('validates required fields without calling the API', async () => {
    const fetchMock = stubApi(null)
    renderAt('/login')

    fireEvent.click(await screen.findByRole('button', { name: /Sign in/ }))

    expect(await screen.findByText('Enter your username')).toBeInTheDocument()
    expect(fetchMock.mock.calls.every(([url]) => url.endsWith('/auth/me'))).toBe(true)
  })
})

describe('access', () => {
  it('sends an anonymous visitor to the login screen', async () => {
    stubApi(null)
    renderAt('/admin/audit')

    expect(await heading('Cheque Book Management')).toBeInTheDocument()
  })

  it('returns a branch user from an admin screen to their dashboard', async () => {
    stubApi(branchUser)
    renderAt('/admin/review')

    expect(await heading('Branch Dashboard')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Request Review/ })).not.toBeInTheDocument()
    expect(screen.getByText(/Branch: BR001 – Main Branch/)).toBeInTheDocument()
  })

  it('shows the admin menu', async () => {
    stubApi(admin)
    renderAt('/')

    expect(await heading('Head Office Dashboard')).toBeInTheDocument()
    expect(within(screen.getByRole('navigation')).getAllByRole('link')).toHaveLength(9)
  })

  it('logs out to the login screen', async () => {
    const fetchMock = stubApi(branchUser)
    renderAt('/')

    fireEvent.click(await screen.findByRole('button', { name: /Logout/ }))

    expect(await heading('Cheque Book Management')).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/auth/logout',
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({ 'X-Requested-With': 'cheque-app' }),
      }),
    )
  })

  it('shows not found for an unknown path', () => {
    stubApi(null)
    renderAt('/missing')

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })
})
