import { MODE_NAMES, type Dispatch } from '../services/dispatchApi'
import { formatDate, formatDateTime } from './format'
import { StatusBadge } from './StatusBadge'

/* Dispatch details and the books in it, as shown in popups. */
export function DispatchFacts({ dispatch }: { dispatch: Dispatch }) {
  const facts = [
    ['Dispatch Date', formatDate(dispatch.dispatch_date)],
    ['Status', <StatusBadge key="status" status={dispatch.status} />],
    ['Dispatch Mode', MODE_NAMES[dispatch.mode]],
    ['Courier / Messenger', dispatch.courier_name ?? '—'],
    ['Tracking Number', dispatch.tracking_no ?? '—'],
    ['Slip Number', dispatch.slip_no],
  ] as const

  return (
    <>
      <div className="detail-list">
        {facts.map(([label, value]) => (
          <div className="detail-item" key={label}>
            <div className="detail-label">{label}</div>
            <div className="detail-value">{value}</div>
          </div>
        ))}
      </div>
      {dispatch.discrepancy_note && (
        <div className="notice warn" style={{ marginTop: 12 }}>
          Discrepancy reported by {dispatch.discrepancy_reported_by} on{' '}
          {formatDateTime(dispatch.discrepancy_reported_at!)}: {dispatch.discrepancy_note}
        </div>
      )}
      <h3 className="section-title" style={{ fontSize: 12, margin: '16px 0 8px' }}>Cheque Books</h3>
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr><th>Request</th><th>Customer</th><th>Account</th><th>Product</th><th>Serial Range</th></tr>
          </thead>
          <tbody>
            {dispatch.items.map((item) => (
              <tr key={item.serial_start + item.sequence_group}>
                <td>{item.request_no}</td>
                <td>{item.customer_name}</td>
                <td>{item.masked_account_no}</td>
                <td>{item.account_type}</td>
                <td>{item.serial_start}–{item.serial_end}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
