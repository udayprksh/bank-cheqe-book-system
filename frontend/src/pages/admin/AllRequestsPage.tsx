import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { AdminRequestModal } from '../../components/AdminRequestModal'
import { STATUSES, statusText } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { RequestTable } from '../../components/RequestTable'
import { fetchAllRequests, fetchBranches, type RequestFilters } from '../../services/adminApi'

export function AllRequestsPage({ title, subtitle }: { title: string; subtitle: string }) {
  const [filters, setFilters] = useState<RequestFilters>({})
  const [viewing, setViewing] = useState<number | null>(null)
  const [done, setDone] = useState('')
  const branches = useQuery({ queryKey: ['admin', 'branches'], queryFn: fetchBranches })
  const { data, error } = useQuery({
    queryKey: ['admin', 'requests', filters],
    queryFn: () => fetchAllRequests(filters),
    placeholderData: keepPreviousData,
  })
  const set = (name: keyof RequestFilters) => (event: { target: { value: string } }) =>
    setFilters((current) => ({ ...current, [name]: event.target.value }))

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {done && <div className="notice success" role="status">{done}</div>}
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <section className="card card-pad">
        <div className="toolbar" style={{ marginTop: 0 }}>
          <div className="filter-row">
            <input className="filter-input" aria-label="Search by request number" placeholder="Search request number…" maxLength={20} onChange={set('search')} />
            <select aria-label="Branch" onChange={set('branch')}>
              <option value="">All branches</option>
              {branches.data?.map((b) => (
                <option key={b.code} value={b.code}>{b.code} – {b.name}</option>
              ))}
            </select>
            <select aria-label="Account type" onChange={set('account_type')}>
              <option value="">All account types</option>
              {['SB', 'CA', 'CC', 'OD'].map((code) => <option key={code}>{code}</option>)}
            </select>
            <select aria-label="Status" onChange={set('status')}>
              <option value="">All statuses</option>
              {STATUSES.map((s) => <option key={s} value={s}>{statusText(s)}</option>)}
            </select>
            <label className="small-note">From <input type="date" className="filter-input" style={{ width: 'auto' }} onChange={set('submitted_from')} /></label>
            <label className="small-note">To <input type="date" className="filter-input" style={{ width: 'auto' }} onChange={set('submitted_to')} /></label>
          </div>
        </div>
        {data && (
          <RequestTable
            requests={data}
            dateHeading="Submitted On"
            branchOf={(r) => r.branch_code}
            viewLabel="View Details"
            emptyText="No matching requests found."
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
