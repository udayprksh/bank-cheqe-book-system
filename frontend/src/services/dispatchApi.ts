import { apiGet, apiPost, apiPut } from './apiClient'

export type DispatchMode = 'COURIER' | 'BANK_MESSENGER' | 'OTHER'

export const MODE_NAMES: Record<DispatchMode, string> = {
  COURIER: 'Courier',
  BANK_MESSENGER: 'Bank Messenger',
  OTHER: 'Other',
}

export interface AvailableBook {
  request_id: number
  request_no: string
  branch_code: string
  branch_name: string
  customer_name: string
  account_type: string
  book_sequence: number
  serial_start: number
  serial_end: number
}

export interface DispatchItem {
  request_no: string
  requested_at: string
  customer_name: string
  masked_account_no: string
  account_type: string
  sequence_group: string
  book_sequence: number
  leaves_count: number
  serial_start: number
  serial_end: number
}

export interface Dispatch {
  id: number
  version: number
  dispatch_no: string
  slip_no: string
  status: 'PREPARED' | 'DISPATCHED' | 'RECEIVED'
  branch_code: string
  branch_name: string
  delivery_address: string[]
  mode: DispatchMode
  courier_name: string | null
  tracking_no: string | null
  dispatch_date: string
  remarks: string | null
  prepared_by: string
  prepared_at: string
  dispatched_by: string | null
  dispatched_at: string | null
  discrepancy_note: string | null
  discrepancy_reported_by: string | null
  discrepancy_reported_at: string | null
  received_by: string | null
  received_at: string | null
  receipt_remarks: string | null
  slip_copies: number
  items: DispatchItem[]
  total_books: number
  total_leaves: number
}

export interface DispatchDetails {
  version: number
  mode: DispatchMode
  courier_name: string
  tracking_no: string
  dispatch_date: string
  remarks: string
}

export interface SlipCopy {
  copy_number: number
  duplicate: boolean
  printed_at: string
  printed_by: string
}

export const fetchAvailableBooks = () => apiGet<AvailableBook[]>('/admin/dispatches/available')
export const fetchDispatches = () => apiGet<Dispatch[]>('/admin/dispatches')
export const createDispatch = (requestIds: number[]) =>
  apiPost<Dispatch>('/admin/dispatches', { request_ids: requestIds })
export const updateDispatch = (id: number, body: DispatchDetails) =>
  apiPut<Dispatch>(`/admin/dispatches/${id}`, body)
export const markDispatched = (id: number, version: number) =>
  apiPost<Dispatch>(`/admin/dispatches/${id}/mark-dispatched`, { version, confirmed: true })
export const recordSlipPrint = (id: number) =>
  apiPost<SlipCopy>(`/admin/dispatches/${id}/dispatch-slip/print-record`)

export const fetchBranchDispatches = () => apiGet<Dispatch[]>('/branch/dispatches')
export const confirmReceipt = (id: number, version: number, remarks: string) =>
  apiPost<Dispatch>(`/branch/dispatches/${id}/confirm-receipt`, { version, confirmed: true, remarks })
export const reportDiscrepancy = (id: number, version: number, note: string) =>
  apiPost<Dispatch>(`/branch/dispatches/${id}/report-discrepancy`, { version, note })
