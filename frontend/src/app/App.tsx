import type { ComponentType } from 'react'
import { Navigate, Route, Routes } from 'react-router'

import { RequireRole } from '../components/RequireRole'
import { homePath, useCurrentUser } from '../hooks/useAuth'
import { LoginPage } from '../pages/LoginPage'
import { NotFoundPage } from '../pages/NotFoundPage'
import { AdminDashboardPage } from '../pages/admin/DashboardPage'
import { AllRequestsPage } from '../pages/admin/AllRequestsPage'
import { DispatchManagementPage } from '../pages/admin/DispatchManagementPage'
import { DispatchSlipPage } from '../pages/admin/DispatchSlipPage'
import { PrintJobPage } from '../pages/admin/PrintJobPage'
import { PrintQueuePage } from '../pages/admin/PrintQueuePage'
import { ReviewPage } from '../pages/admin/ReviewPage'
import { SerialControlPage } from '../pages/admin/SerialControlPage'
import { VerificationPage } from '../pages/admin/VerificationPage'
import { VerifyJobPage } from '../pages/admin/VerifyJobPage'
import { DashboardPage } from '../pages/branch/DashboardPage'
import { DispatchesPage, ReceiptPage } from '../pages/branch/DispatchPages'
import { HelpPage } from '../pages/branch/HelpPage'
import { HistoryPage } from '../pages/branch/HistoryPage'
import { EditRequestPage, NewRequestPage } from '../pages/branch/RequestFormPage'
import { PlaceholderPage } from '../pages/PlaceholderPage'
import type { Role } from '../services/authApi'
import { navigation, type Screen } from './navigation'

// Screens not listed here show a placeholder until their phase.
const PAGES: Record<string, ComponentType<{ title: string; subtitle: string }>> = {
  '/branch/dashboard': DashboardPage,
  '/branch/new-request': NewRequestPage,
  '/branch/history': HistoryPage,
  '/branch/dispatches': DispatchesPage,
  '/branch/receipt': ReceiptPage,
  '/branch/help': HelpPage,
  '/admin/dashboard': AdminDashboardPage,
  '/admin/review': ReviewPage,
  '/admin/requests': AllRequestsPage,
  '/admin/sequence': SerialControlPage,
  '/admin/print-queue': PrintQueuePage,
  '/admin/verify': VerificationPage,
  '/admin/dispatch-management': DispatchManagementPage,
  '/admin/dispatch-slips': DispatchSlipPage,
}

function page(screen: Screen) {
  const Page = PAGES[screen.path]
  if (!Page) return <PlaceholderPage screen={screen} />
  return <Page key={screen.path} title={screen.title} subtitle={screen.subtitle} />
}

function Start() {
  const { data: user, isPending, error } = useCurrentUser()
  if (isPending) return <p role="status">Loading…</p>
  if (user === undefined) return <p role="alert">{error?.message}</p>
  return <Navigate to={user ? homePath(user.role) : '/login'} replace />
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<Start />} />
      <Route path="/login" element={<LoginPage />} />
      {(Object.keys(navigation) as Role[]).map((role) => (
        <Route key={role} element={<RequireRole role={role} />}>
          {navigation[role].flatMap((group) =>
            group.items.map((screen) => (
              <Route key={screen.path} path={screen.path} element={page(screen)} />
            )),
          )}
          {role === 'BRANCH' && <Route path="/branch/requests/:id/edit" element={<EditRequestPage />} />}
          {role === 'ADMIN' && <Route path="/admin/print-queue/:id" element={<PrintJobPage />} />}
          {role === 'ADMIN' && <Route path="/admin/verify/:id" element={<VerifyJobPage />} />}
        </Route>
      ))}
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  )
}
