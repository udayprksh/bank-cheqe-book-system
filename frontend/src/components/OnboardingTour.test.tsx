import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { App } from '../app/App'
import { tourSteps } from '../app/tourSteps'
import type { CurrentUser } from '../services/authApi'

const branchUser: CurrentUser = {
  username: 'branch1',
  full_name: 'Branch User',
  role: 'BRANCH',
  branch: { code: 'BR001', name: 'Main Branch' },
}
const admin: CurrentUser = { username: 'admin', full_name: 'Head Office Admin', role: 'ADMIN', branch: null }

function renderAt(path: string, user: CurrentUser) {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url.endsWith('/auth/me')) return Response.json(user)
    if (url.endsWith('/dashboard')) return Response.json({ counts: {}, recent: [] })
    return Response.json([])
  })
  vi.stubGlobal('fetch', fetchMock)
  const view = render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return { ...view, fetchMock }
}

const offer = () => screen.queryByRole('region', { name: 'Guided tour' })
const tour = () => screen.queryByRole('dialog')
const click = (name: string) => fireEvent.click(screen.getByRole('button', { name }))

describe('onboarding tour', () => {
  beforeEach(() => localStorage.clear())

  it('walks a branch user through every step without doing anything', async () => {
    const { container, fetchMock } = renderAt('/branch/dashboard', branchUser)
    await screen.findByRole('heading', { name: 'Branch Dashboard' })

    click('Start tour')
    expect(container.querySelector('.app')).toHaveAttribute('inert')
    const steps = tourSteps.BRANCH
    for (const [i, step] of steps.entries()) {
      const dialog = within(tour()!)
      expect(dialog.getByText(`Step ${i + 1} of ${steps.length}`)).toBeInTheDocument()
      expect(dialog.getByRole('heading', { name: step.title })).toBeInTheDocument()
      const action = dialog.getByRole('button', { name: i === steps.length - 1 ? 'Finish' : 'Next' })
      expect(action).toHaveFocus()
      fireEvent.click(action)
    }

    expect(tour()).not.toBeInTheDocument()
    expect(container.querySelector('.app')).not.toHaveAttribute('inert')
    expect(screen.getByRole('heading', { name: 'Branch Dashboard' })).toBeInTheDocument()
    expect(fetchMock.mock.calls.every(([, init]) => (init?.method ?? 'GET') === 'GET')).toBe(true)
    expect(localStorage.getItem('tour-seen:branch1')).not.toBeNull()
  })

  it('works from the keyboard, then is not offered again but can be replayed', async () => {
    const first = renderAt('/branch/dashboard', branchUser)
    await screen.findByRole('heading', { name: 'Branch Dashboard' })
    click('Start tour')

    fireEvent.keyDown(window, { key: 'ArrowRight' })
    expect(screen.getByText(/^Step 2 of/)).toBeInTheDocument()
    fireEvent.keyDown(window, { key: 'ArrowLeft' })
    expect(screen.getByText(/^Step 1 of/)).toBeInTheDocument()
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(tour()).not.toBeInTheDocument()
    first.unmount()

    renderAt('/branch/dashboard', branchUser)
    await screen.findByRole('heading', { name: 'Branch Dashboard' })
    expect(offer()).not.toBeInTheDocument()
    click('Take the tour')
    expect(tour()).toBeInTheDocument()
    click('Skip tour')
    expect(screen.getByRole('button', { name: 'Take the tour' })).toHaveFocus()
  })

  it('remembers "Not now" for that user only', async () => {
    const first = renderAt('/branch/dashboard', branchUser)
    await screen.findByRole('heading', { name: 'Branch Dashboard' })
    click('Not now')
    expect(offer()).not.toBeInTheDocument()
    first.unmount()

    renderAt('/branch/dashboard', { ...branchUser, username: 'branch2' })
    await screen.findByRole('heading', { name: 'Branch Dashboard' })
    expect(offer()).toBeInTheDocument()
  })

  it('leaves out the dashboard counts when replayed elsewhere, and offers nothing there', async () => {
    renderAt('/branch/help', branchUser)
    await screen.findByRole('heading', { name: 'Help & Guidelines' })
    expect(offer()).not.toBeInTheDocument()

    click('Take the tour')
    expect(screen.getByText(`Step 1 of ${tourSteps.BRANCH.length - 1}`)).toBeInTheDocument()
  })

  it('walks Head Office through its own steps without doing anything', async () => {
    const { fetchMock } = renderAt('/admin/dashboard', admin)
    await screen.findByRole('heading', { name: 'Head Office Dashboard' })

    click('Start tour')
    const steps = tourSteps.ADMIN
    for (const [i, step] of steps.entries()) {
      const dialog = within(tour()!)
      expect(dialog.getByText(`Step ${i + 1} of ${steps.length}`)).toBeInTheDocument()
      expect(dialog.getByRole('heading', { name: step.title })).toBeInTheDocument()
      fireEvent.click(dialog.getByRole('button', { name: i === steps.length - 1 ? 'Finish' : 'Next' }))
    }

    expect(tour()).not.toBeInTheDocument()
    expect(fetchMock.mock.calls.every(([, init]) => (init?.method ?? 'GET') === 'GET')).toBe(true)
    expect(localStorage.getItem('tour-seen:admin')).not.toBeNull()
  })
})
