import { apiGet, apiPost } from './apiClient'
import type { SequenceGroup } from './serialApi'

export interface QueueItem {
  id: number
  request_no: string
  branch_code: string
  branch_name: string
  account_type: string
  sequence_group: SequenceGroup
  next_serial: number
  sequence_active: boolean
  book_count: number
  leaves_per_book: number
  sheet_count: number
}

export interface JobDetails extends QueueItem {
  customer_name: string
  masked_account_no: string
  sheets_per_book: number
  branch_address: string[]
  micr_code: string | null
  account_code: string | null
  transaction_code: string | null
  template: { code: string; version: number; calibration_status: string }
  production_output_enabled: boolean
  production_blockers: string[]
  version: number
  print_once_blocker: string | null
}

export interface Leaf {
  position: 'TOP' | 'MIDDLE' | 'BOTTOM'
  branch_address: string[]
  account_number: string
  customer_name: string
  cheque_number: string
  micr_code: string | null
  account_code: string | null
  transaction_code: string | null
}

export interface Preview {
  sample: boolean
  book_sequence: number
  book_count: number
  sheets: { sheet_number: number; leaves: (Leaf | null)[] }[]
}

export const fetchPrintQueue = () => apiGet<QueueItem[]>('/admin/print-queue')
export const fetchPrintJob = (id: number) => apiGet<JobDetails>(`/admin/print-queue/${id}`)
export const fetchPreview = (id: number, book: number) =>
  apiGet<Preview>(`/admin/print-queue/${id}/preview?book=${book}`)

export interface PrintedBook {
  book_sequence: number
  assignment_no: string
  serial_start: number
  serial_end: number
  status: string
}

export interface PrintJob {
  request_id: number
  request_no: string
  version: number
  status: string
  job_number: string
  branch_code: string
  branch_name: string
  customer_name: string
  masked_account_no: string
  account_type: string
  sequence_group: SequenceGroup
  leaves_per_book: number
  physical_sheet_count: number
  books: PrintedBook[]
  print_locked: boolean
  authorized_by: string
  authorized_at: string
  output_released_at: string | null
  outcome: 'PRINTED' | 'FAILED' | 'UNCERTAIN' | null
  sheets_printed: number | null
  print_location: string | null
  stationery_batch_ref: string | null
  outcome_remarks: string | null
  printed_by: string | null
  outcome_recorded_at: string | null
  verification: { outcome: 'PASS' | 'FAIL'; verified_by: string; verified_at: string; comments: string | null } | null
}

export interface PrintOutput {
  job_number: string
  test_only: boolean
  books: Preview['sheets'][]
}

export interface PrintResult {
  version: number
  outcome: 'PRINTED' | 'FAILED' | 'UNCERTAIN'
  sheets_printed: number
  print_location: string
  stationery_batch_ref: string
  remarks: string
}

export const fetchPrintJobs = () => apiGet<PrintJob[]>('/admin/print-jobs')
export const fetchJob = (id: number) => apiGet<PrintJob>(`/admin/print-jobs/${id}`)
export const fetchChecklist = () => apiGet<Record<string, string>>('/admin/print-jobs/checklist')
export const printOnce = (id: number, version: number) =>
  apiPost<PrintJob>(`/admin/requests/${id}/consume-print-authorization`, { version, confirmed: true })
export const releaseOutput = (id: number, version: number) =>
  apiPost<PrintOutput>(`/admin/requests/${id}/print-output`, { version })
export const recordResult = (id: number, body: PrintResult) =>
  apiPost<PrintJob>(`/admin/requests/${id}/record-print-result`, body)
export const verifyPrint = (
  id: number,
  body: { version: number; outcome: 'PASS' | 'FAIL'; checklist: Record<string, boolean>; comments: string },
) => apiPost<PrintJob>(`/admin/requests/${id}/verify-print`, body)
