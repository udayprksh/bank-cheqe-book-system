import { apiGet } from './apiClient'

export interface AuditEntry {
  id: number
  occurred_at: string
  user: string
  action: string
  module: string
  record_id: string | null
  remarks: string | null
  details: string | null
}

export interface AuditPage {
  entries: AuditEntry[]
  total: number
  has_more: boolean
}

export function fetchAudit(search: string, beforeId?: number) {
  const params = new URLSearchParams()
  if (search) params.set('search', search)
  if (beforeId) params.set('before_id', String(beforeId))
  return apiGet<AuditPage>(`/admin/audit${params.size ? `?${params}` : ''}`)
}
