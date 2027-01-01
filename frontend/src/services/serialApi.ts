import { apiGet, apiPost } from './apiClient'

export type SequenceGroup = 'SB' | 'CA_FAMILY'

export interface Sequence {
  group: SequenceGroup
  account_types: string[]
  last_allocated_serial: number
  next_serial: number
  active: boolean
  version: number
  updated_by: string | null
  updated_at: string
}

export interface Allocation {
  assignment_no: string
  request_no: string
  book_sequence: number
  branch_code: string
  masked_account_no: string
  account_type: string
  sequence_group: SequenceGroup
  serial_start: number
  serial_end: number
  leaves_count: number
  allocated_by: string
  allocated_at: string
  allocation_status: string
}

export const fetchSequences = () => apiGet<Sequence[]>('/admin/serial-sequences')
export const fetchAllocations = () => apiGet<Allocation[]>('/admin/serial-sequences/allocations')

export const setSequenceActive = (
  group: SequenceGroup,
  active: boolean,
  body: { version: number; reason: string },
) => apiPost<Sequence>(`/admin/serial-sequences/${group}/${active ? 'resume' : 'pause'}`, body)
