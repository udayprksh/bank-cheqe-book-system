import type { Role } from '../services/authApi'

export interface TourStep {
  /** CSS selector of the element to highlight. A step whose element is not on screen is left out. */
  target: string
  title: string
  text: string
}

const menu = (path: string) => `nav[aria-label="Main"] a[href="${path}"]`

// Text only. Never put account numbers or other customer data here (decision D21).
const replay: TourStep = { target: '[data-tour="replay"]', title: 'See this again', text: 'Use this button to replay the tour at any time.' }

export const tourSteps: Record<Role, TourStep[]> = {
  BRANCH: [
    { target: '.kpis', title: 'Your branch at a glance', text: 'These boxes count your branch’s cheque book requests by status.' },
    { target: menu('/branch/new-request'), title: 'New Cheque Book Request', text: 'Check the account in CBS first, then enter the request here and submit it to Head Office.' },
    { target: menu('/branch/history'), title: 'Request History', text: 'Follow each request here. If Head Office returns one, correct it and resubmit it.' },
    { target: menu('/branch/dispatches'), title: 'My Dispatches', text: 'See the cheque books Head Office has sent to your branch.' },
    { target: menu('/branch/receipt'), title: 'Confirm Receipt', text: 'When the cheque books arrive, confirm you received them or report a discrepancy.' },
    { target: menu('/branch/help'), title: 'Help & Guidelines', text: 'A short guide to the whole workflow.' },
    replay,
  ],
  ADMIN: [
    { target: '.kpis', title: 'All branches at a glance', text: 'These boxes count the requests from every branch by status.' },
    { target: menu('/admin/review'), title: 'Request Review', text: 'Open each submitted request, then approve, return or reject it.' },
    { target: menu('/admin/requests'), title: 'All Branch Requests', text: 'Search and track requests from every branch.' },
    { target: menu('/admin/sequence'), title: 'Global Serial Control', text: 'See the next cheque numbers. SB has its own sequence; CA, CC and OD share one.' },
    { target: menu('/admin/print-queue'), title: 'Print Queue', text: 'Approved requests wait here. Cheque numbers are assigned only when you confirm the first print.' },
    { target: menu('/admin/verify'), title: 'Print Verification', text: 'Print, check the cheques, then pass them. Cancel a wrong print: its numbers are blocked.' },
    { target: menu('/admin/dispatch-management'), title: 'Dispatch Management', text: 'Create a dispatch for passed cheque books and record the handover.' },
    { target: menu('/admin/dispatch-slips'), title: 'Dispatch Slips', text: 'View and print the slip that travels with the books.' },
    { target: menu('/admin/audit'), title: 'Audit History', text: 'Every workflow action is recorded here and cannot be edited.' },
    replay,
  ],
}
