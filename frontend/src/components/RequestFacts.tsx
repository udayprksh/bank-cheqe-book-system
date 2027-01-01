/* The read-only request details and timeline, used by both roles. */
import type { ReactNode } from 'react'

import type { RequestDetail } from '../services/branchApi'
import { formatDateTime, PRODUCT_NAMES, statusText } from './format'
import { StatusBadge } from './StatusBadge'

function Item({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return (
    <div className="detail-item" style={wide ? { gridColumn: '1 / -1' } : undefined}>
      <div className="detail-label">{label}</div>
      <div className="detail-value">{children}</div>
    </div>
  )
}

type Facts = Omit<RequestDetail, 'possible_duplicate'>

export function RequestFacts({ request: r, branch }: { request: Facts; branch?: string }) {
  return (
    <>
      <div className="detail-list">
        <Item label="Request Number">{r.request_no}</Item>
        <Item label="Current Status"><StatusBadge status={r.status} /></Item>
        <Item label="Customer Name">{r.customer_name}</Item>
        <Item label="Account Number">{r.masked_account_no}</Item>
        {branch && <Item label="Branch" wide>{branch}</Item>}
        <Item label="Product">{r.account_type} – {PRODUCT_NAMES[r.account_type]}</Item>
        <Item label="Leaves / Books">{r.leaves_per_book} leaves × {r.book_count} book(s)</Item>
        <Item label="Submitted At">{formatDateTime(r.submitted_at)}</Item>
        <Item label="CBS Verification Attested">{formatDateTime(r.cbs_checked_at)}</Item>
        <Item label="Authorization Reference">{r.authorization_reference ?? '—'}</Item>
        <Item label="Remarks" wide>{r.remarks ?? '—'}</Item>
      </div>
      <h3 className="section-title" style={{ fontSize: 12, margin: '16px 0 8px' }}>Status Timeline</h3>
      <ol style={{ listStyle: 'none', margin: 0, padding: 0 }}>
        {r.history.map((entry, index) => (
          <li key={index} className="detail-item" style={{ marginBottom: 8 }}>
            <b>{statusText(entry.to_status)}</b>
            <div className="small-note">{entry.actor} · {formatDateTime(entry.occurred_at)}</div>
            {entry.reason && <div className="small-note">Reason: {entry.reason}</div>}
          </li>
        ))}
      </ol>
    </>
  )
}
