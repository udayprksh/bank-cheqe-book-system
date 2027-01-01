import { ApiError, apiGet, apiPost } from './apiClient'

export type Role = 'BRANCH' | 'ADMIN'

export interface CurrentUser {
  username: string
  full_name: string
  role: Role
  branch: { code: string; name: string } | null
}

/** null means not signed in. */
export async function fetchCurrentUser(): Promise<CurrentUser | null> {
  try {
    return await apiGet<CurrentUser>('/auth/me')
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null
    throw error
  }
}

export const login = (credentials: { username: string; password: string }) =>
  apiPost<CurrentUser>('/auth/login', credentials)

export const logout = () => apiPost<void>('/auth/logout')
