import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'

import { ApiError } from '../services/apiClient'
import { fetchCurrentUser, login, logout, type Role } from '../services/authApi'

export const CURRENT_USER = ['current-user'] as const

// Which screens to show. The API enforces access; this is for usability only.
export const homePath = (role: Role) => (role === 'ADMIN' ? '/admin/dashboard' : '/branch/dashboard')

/** Nothing from this user's session may be shown to the next one. */
export function clearSession(client: QueryClient) {
  client.setQueryData(CURRENT_USER, null)
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== CURRENT_USER[0] })
}

// No polling: it would keep an idle session alive.
export const useCurrentUser = () => useQuery({ queryKey: CURRENT_USER, queryFn: fetchCurrentUser })

export function useLogin() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: login,
    onSuccess: (user) => client.setQueryData(CURRENT_USER, user),
  })
}

export function useLogout() {
  const client = useQueryClient()
  const clear = () => clearSession(client)
  return useMutation({
    mutationFn: logout,
    onSuccess: clear,
    onError: (error) => {
      if (error instanceof ApiError && error.status === 401) clear()
    },
  })
}
