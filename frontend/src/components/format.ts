export const formatDate = (value: string) =>
  new Date(value).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })

export const formatDateTime = (value: string) => new Date(value).toLocaleString('en-IN')

export const statusText = (status: string) => status.replaceAll('_', ' ')

export const PRODUCT_NAMES: Record<string, string> = {
  SB: 'Savings Bank',
  CA: 'Current Account',
  CC: 'Cash Credit',
  OD: 'Overdraft',
}

export const STATUSES = [
  'SUBMITTED', 'UNDER_REVIEW', 'RETURNED', 'RESUBMITTED', 'REJECTED', 'APPROVED', 'PRINT_READY',
  'PRINT_ATTEMPT_CONSUMED', 'PRINTED_PENDING_VERIFICATION', 'PRINT_VERIFIED_APPROVED',
  'PRINT_EXCEPTION', 'DISPATCHED', 'RECEIVED', 'COMPLETED',
]
