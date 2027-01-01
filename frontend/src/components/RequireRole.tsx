import { Navigate } from 'react-router'

import { homePath, useCurrentUser } from '../hooks/useAuth'
import type { Role } from '../services/authApi'
import { AppLayout } from './AppLayout'

export function RequireRole({ role }: { role: Role }) {
  const { data: user, isPending, error } = useCurrentUser()

  if (isPending) return <p role="status">Loading…</p>
  if (user === undefined) return <p role="alert">{error?.message}</p>
  if (user === null) return <Navigate to="/login" replace />
  if (user.role !== role) return <Navigate to={homePath(user.role)} replace />
  return <AppLayout user={user} />
}
