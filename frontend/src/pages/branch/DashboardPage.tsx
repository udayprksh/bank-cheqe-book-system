import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { formatDate } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { RequestDetailModal } from '../../components/RequestDetailModal'
import { RequestTable } from '../../components/RequestTable'
import { useCurrentUser } from '../../hooks/useAuth'
import { fetchDashboard } from '../../services/branchApi'

const CARDS = [
  ['total', 'Total Requests', '▤'],
  ['submitted', 'Submitted / Pending', '◷'],
  ['printed', 'Printed', '▣'],
  ['dispatched', 'Dispatched', '➜'],
  ['received', 'Received', '✓'],
] as const

export function DashboardPage() {
  const { data: user } = useCurrentUser()
  const { data, error } = useQuery({ queryKey: ['branch', 'dashboard'], queryFn: fetchDashboard })
  const [viewing, setViewing] = useState<number | null>(null)

  return (
    <>
      <PageHead
        title="Branch Dashboard"
        subtitle="Overview of cheque book requests for your branch."
        actions={<span className="date-chip">▦ &nbsp; {formatDate(new Date().toISOString())}</span>}
      />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <div className="kpis">
        {CARDS.map(([key, label, icon]) => (
          <div className="kpi" key={key} role="group" aria-label={label}>
            <div className="kpi-icon" aria-hidden="true">{icon}</div>
            <div>
              <div className="kpi-label">{label}</div>
              <div className="kpi-value">{data?.counts[key] ?? '–'}</div>
            </div>
          </div>
        ))}
      </div>
      <div className="toolbar">
        <Link className="btn btn-primary" to="/branch/new-request">＋ New Cheque Book Request</Link>
        <span className="small-note">Branch scope · {user?.branch?.code}</span>
      </div>
      <section className="card">
        <div className="card-pad" style={{ paddingBottom: 10, display: 'flex', justifyContent: 'space-between' }}>
          <div>
            <h2 className="section-title">Recent Requests</h2>
            <div className="section-desc">Latest cheque book requests and current status</div>
          </div>
          <Link className="linklike" to="/branch/history">View all →</Link>
        </div>
        {data && (
          <RequestTable
            requests={data.recent}
            dateHeading="Request Date"
            viewLabel="View"
            emptyText="No requests available."
            onView={setViewing}
          />
        )}
      </section>
      <div className="notice" style={{ marginTop: 15 }}>ℹ Account numbers are masked in list views.</div>
      {viewing !== null && <RequestDetailModal id={viewing} onClose={() => setViewing(null)} />}
    </>
  )
}
