import { apiGet } from './apiClient'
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
