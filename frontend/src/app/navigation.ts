import type { Role } from '../services/authApi'

export interface Screen {
  path: string
  icon: string
  label: string
  title: string
  subtitle: string
  /** Development phase that builds the screen. */
  phase: number
}

export const navigation: Record<Role, { label: string; items: Screen[] }[]> = {
  BRANCH: [
    {
      label: 'WORKSPACE',
      items: [
        { path: '/branch/dashboard', icon: '⌂', label: 'Dashboard', title: 'Branch Dashboard', subtitle: 'Overview of cheque book requests for your branch.', phase: 3 },
        { path: '/branch/new-request', icon: '＋', label: 'New Cheque Book Request', title: 'New Cheque Book Request', subtitle: 'Enter the customer and cheque book requirements. Submission creates a request immediately; there is no draft stage.', phase: 3 },
        { path: '/branch/history', icon: '☷', label: 'Request History', title: 'Request History', subtitle: 'Track requests submitted by your branch.', phase: 3 },
        { path: '/branch/dispatches', icon: '▣', label: 'My Dispatches', title: 'My Dispatches', subtitle: 'Track cheque book dispatches sent to your branch.', phase: 3 },
        { path: '/branch/receipt', icon: '✓', label: 'Confirm Receipt', title: 'Confirm Receipt', subtitle: 'Confirm physical receipt of cheque books dispatched to your branch.', phase: 3 },
      ],
    },
    {
      label: 'SUPPORT',
      items: [
        { path: '/branch/help', icon: 'ⓘ', label: 'Help & Guidelines', title: 'Help & Guidelines', subtitle: 'Quick guide to the workflow.', phase: 3 },
      ],
    },
  ],
  ADMIN: [
    {
      label: 'ADMINISTRATION',
      items: [
        { path: '/admin/dashboard', icon: '⌂', label: 'Admin Dashboard', title: 'Head Office Dashboard', subtitle: 'Overview of requests, printing and dispatch across all branches.', phase: 4 },
        { path: '/admin/review', icon: '☷', label: 'Request Review', title: 'Request Review', subtitle: 'Head Office review queue.', phase: 4 },
        { path: '/admin/requests', icon: '▤', label: 'All Branch Requests', title: 'All Branch Requests', subtitle: 'Search and track cheque book requests from every branch.', phase: 4 },
        { path: '/admin/sequence', icon: '№', label: 'Global Serial Control', title: 'Global Serial Number Control', subtitle: 'SB has its own sequence; CA, CC and OD share the CA_FAMILY sequence.', phase: 5 },
        { path: '/admin/print-queue', icon: '▤', label: 'Print Queue', title: 'Print Queue', subtitle: 'Approved requests awaiting central printing.', phase: 6 },
        { path: '/admin/verify', icon: '✓', label: 'Print Verification', title: 'Print Verification', subtitle: 'Record the physical print outcome and verify output quality.', phase: 7 },
        { path: '/admin/dispatch-management', icon: '▣', label: 'Dispatch Management', title: 'Dispatch Management', subtitle: 'Create a dispatch for verified cheque books.', phase: 8 },
        { path: '/admin/dispatch-slips', icon: '▧', label: 'Dispatch Slips', title: 'Dispatch Slip', subtitle: 'View and print dispatch documentation.', phase: 8 },
        { path: '/admin/audit', icon: '≡', label: 'Audit History', title: 'Audit History', subtitle: 'Append-only history of workflow actions.', phase: 9 },
      ],
    },
  ],
}
