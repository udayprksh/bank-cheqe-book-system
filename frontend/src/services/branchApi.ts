import { apiGet, apiPost } from './apiClient'

export interface Product {
  code: string
  name: string
  leaves: number[]
}

export interface RequestSummary {
  id: number
  request_no: string
  customer_name: string
  masked_account_no: string
  account_type: string
  book_count: number
  leaves_per_book: number
  status: string
  submitted_at: string
}

export interface RequestDetail extends RequestSummary {
  remarks: string | null
  authorization_reference: string | null
  cbs_checked_at: string
  version: number
  possible_duplicate: boolean
  history: {
    from_status: string | null
    to_status: string
    actor: string
    reason: string | null
    occurred_at: string
  }[]
}

export interface Dashboard {
  counts: { total: number; submitted: number; printed: number; dispatched: number; received: number }
  recent: RequestSummary[]
}

export interface RequestInput {
  customer_name: string
  account_number: string | null
  account_type: string
  book_count: number
  leaves_per_book: number
  remarks: string
  authorization_reference: string
  cbs_verified: boolean
}

export const fetchProducts = () => apiGet<Product[]>('/branch/products')
export const fetchDashboard = () => apiGet<Dashboard>('/branch/dashboard')
export const fetchRequests = () => apiGet<RequestSummary[]>('/branch/requests')
export const fetchRequest = (id: number) => apiGet<RequestDetail>(`/branch/requests/${id}`)
export const submitRequest = (input: RequestInput) => apiPost<RequestDetail>('/branch/requests', input)
export const resubmitRequest = (id: number, version: number, input: RequestInput) =>
  apiPost<RequestDetail>(`/branch/requests/${id}/resubmit`, { ...input, version })
