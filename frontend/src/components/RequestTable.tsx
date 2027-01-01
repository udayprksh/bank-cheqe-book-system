import type { RequestSummary } from '../services/branchApi'
import { formatDate } from './format'
import { StatusBadge } from './StatusBadge'

interface Props<Row extends RequestSummary> {
  requests: Row[]
  dateHeading: string
  viewLabel: string
  emptyText: string
  onView: (id: number) => void
  /** Head Office lists show which branch each request came from. */
  branchOf?: (request: Row) => string
}

export function RequestTable<Row extends RequestSummary>(props: Props<Row>) {
  const { requests, dateHeading, viewLabel, emptyText, onView, branchOf } = props
  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>
            <th>Request No.</th>
            <th>{dateHeading}</th>
            {branchOf && <th>Branch</th>}
            <th>Customer Name</th>
            <th>Account No.</th>
            <th>Product</th>
            <th>Books × Leaves</th>
            <th>Status</th>
            <th>Action</th>
          </tr>
        </thead>
        <tbody>
          {requests.map((r) => (
            <tr key={r.id}>
              <td>
                <button type="button" className="linklike" onClick={() => onView(r.id)}>{r.request_no}</button>
              </td>
              <td>{formatDate(r.submitted_at)}</td>
              {branchOf && <td>{branchOf(r)}</td>}
              <td>{r.customer_name}</td>
              <td>{r.masked_account_no}</td>
              <td>{r.account_type}</td>
              <td>{r.book_count} × {r.leaves_per_book}</td>
              <td><StatusBadge status={r.status} /></td>
              <td>
                <button type="button" className="btn btn-secondary btn-small" onClick={() => onView(r.id)}>
                  {viewLabel}
                </button>
              </td>
            </tr>
          ))}
          {requests.length === 0 && (
            <tr>
              <td colSpan={branchOf ? 9 : 8}><div className="empty">{emptyText}</div></td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}
