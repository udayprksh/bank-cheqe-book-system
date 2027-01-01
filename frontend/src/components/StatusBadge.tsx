import { statusText } from './format'

// Class names come from the prototype's badge colours.
const STYLES: Record<string, string> = {
  SUBMITTED: 'st-submitted',
  RESUBMITTED: 'st-submitted',
  UNDER_REVIEW: 'st-progress',
  APPROVED: 'st-progress',
  PRINT_READY: 'st-progress',
  PRINT_ATTEMPT_CONSUMED: 'st-prepared',
  PRINTED_PENDING_VERIFICATION: 'st-prepared',
  PRINT_VERIFIED_APPROVED: 'st-printed',
  RETURNED: 'st-failed',
  PRINT_EXCEPTION: 'st-rejected',
  REJECTED: 'st-rejected',
  DISPATCHED: 'st-dispatched',
  RECEIVED: 'st-received',
  COMPLETED: 'st-received',
}

export function StatusBadge({ status }: { status: string }) {
  return <span className={`status ${STYLES[status] ?? 'st-muted'}`}>{statusText(status)}</span>
}
