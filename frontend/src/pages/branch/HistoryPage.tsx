import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useLocation } from 'react-router'

import { STATUSES, statusText } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { RequestDetailModal } from '../../components/RequestDetailModal'
import { RequestTable } from '../../components/RequestTable'
import { fetchRequests } from '../../services/branchApi'
import type { SubmittedState } from './RequestFormPage'

export function HistoryPage({ title, subtitle }: { title: string; subtitle: string }) {
  const submitted = useLocation().state as SubmittedState | null
  const { data, error } = useQuery({ queryKey: ['branch', 'requests'], queryFn: fetchRequests })
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [viewing, setViewing] = useState<number | null>(null)

  // Filtered here so that search text never appears in a URL or server log.
  const query = search.trim().toLowerCase()
  const rows = data?.filter(
    (r) =>
      (!status || r.status === status) &&
      (!query ||
        [r.request_no, r.customer_name, r.masked_account_no.slice(-4), r.account_type]
          .join(' ')
          .toLowerCase()
          .includes(query)),
  )

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {submitted && (
        <div className="notice success" role="status">
          Request {submitted.requestNo} submitted successfully.
        </div>
      )}
      {submitted?.duplicate && (
        <div className="notice warn">
          Another open request exists for this account and product. Head Office will check it.
        </div>
      )}
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <section className="card card-pad">
        <div className="toolbar" style={{ marginTop: 0 }}>
          <div className="filter-row">
            <input
              className="filter-input"
              aria-label="Search requests"
              placeholder="Search request / customer / last 4 digits…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All statuses</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>{statusText(s)}</option>
              ))}
            </select>
          </div>
          <Link className="btn btn-primary" to="/branch/new-request">＋ New Request</Link>
        </div>
        {rows && (
          <RequestTable
            requests={rows}
            dateHeading="Submitted On"
            viewLabel="View Details"
            emptyText="No matching requests found."
            onView={setViewing}
          />
        )}
      </section>
      {viewing !== null && <RequestDetailModal id={viewing} onClose={() => setViewing(null)} />}
    </>
  )
}
