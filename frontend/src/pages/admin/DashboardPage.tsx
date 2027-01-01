import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { AdminRequestModal } from '../../components/AdminRequestModal'
import { formatDate } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { RequestTable } from '../../components/RequestTable'
import { fetchAdminDashboard } from '../../services/adminApi'

const CARDS = [
  ['pending_review', 'Pending Review', '◷'],
  ['print_ready', 'Approved / Print Ready', '✓'],
  ['printing_pending', 'Printing Pending', '▤'],
  ['verification_pending', 'Verification Pending', '▣'],
  ['dispatched', 'Dispatched', '➜'],
  ['received', 'Received', '✓'],
] as const

export function AdminDashboardPage({ title, subtitle }: { title: string; subtitle: string }) {
  const { data, error } = useQuery({ queryKey: ['admin', 'dashboard'], queryFn: fetchAdminDashboard })
  const [viewing, setViewing] = useState<number | null>(null)
  const [done, setDone] = useState('')

  return (
    <>
      <PageHead
        title={title}
        subtitle={subtitle}
        actions={<span className="date-chip">▦ &nbsp; {formatDate(new Date().toISOString())}</span>}
      />
      {done && <div className="notice success" role="status">{done}</div>}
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
        <Link className="btn btn-primary" to="/admin/review">Review Submitted Requests</Link>
        <span className="small-note">Global view · all branches</span>
      </div>
      <section className="card">
        <div className="card-pad" style={{ paddingBottom: 10, display: 'flex', justifyContent: 'space-between' }}>
          <div>
            <h2 className="section-title">Recent Requests</h2>
            <div className="section-desc">Latest cheque book requests and current status</div>
          </div>
          <Link className="linklike" to="/admin/requests">View all →</Link>
        </div>
        {data && (
          <RequestTable
            requests={data.recent}
            dateHeading="Request Date"
            branchOf={(r) => r.branch_code}
            viewLabel="View"
            emptyText="No requests available."
            onView={setViewing}
          />
        )}
      </section>
      {viewing !== null && (
        <AdminRequestModal
          id={viewing}
          onClose={() => setViewing(null)}
          onDecided={(message) => {
            setViewing(null)
            setDone(message)
          }}
        />
      )}
    </>
  )
}
