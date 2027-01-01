import { apiGet, apiPost } from './apiClient'
import type { RequestDetail, RequestSummary } from './branchApi'

export interface AdminSummary extends RequestSummary {
  branch_code: string
  branch_name: string
}

export interface AdminDetail extends AdminSummary, Omit<RequestDetail, keyof RequestSummary | 'possible_duplicate'> {
  duplicates: { request_no: string; branch_code: string; status: string }[]
}

export interface AdminDashboard {
  counts: {
    pending_review: number
    print_ready: number
    printing_pending: number
    verification_pending: number
    dispatched: number
    received: number
  }
  recent: AdminSummary[]
}

export interface RequestFilters {
  search?: string
  branch?: string
  account_type?: string
  status?: string
  submitted_from?: string
  submitted_to?: string
  pending_review?: boolean
}

export type Decision = 'approve' | 'return' | 'reject'

export const fetchAdminDashboard = () => apiGet<AdminDashboard>('/admin/dashboard')
export const fetchBranches = () => apiGet<{ code: string; name: string }[]>('/admin/branches')

// Filters are request numbers, codes and dates only: nothing personal goes into the URL.
export function fetchAllRequests(filters: RequestFilters) {
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(filters)) {
    if (value) query.set(name, String(value))
  }
  return apiGet<AdminSummary[]>(`/admin/requests${query.size ? `?${query}` : ''}`)
}

export const fetchAdminRequest = (id: number) => apiGet<AdminDetail>(`/admin/requests/${id}`)
export const startReview = (id: number) => apiPost<AdminDetail>(`/admin/requests/${id}/start-review`)
export const decide = (
  id: number,
  decision: Decision,
  body: { version: number; reason: string; review_confirmed?: boolean },
) => apiPost<AdminDetail>(`/admin/requests/${id}/${decision}`, body)
