import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { formatDateTime } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { StatusBadge } from '../../components/StatusBadge'
import { fetchPrintJobs } from '../../services/printApi'

const HEADINGS = ['Print Job', 'Request No.', 'Branch', 'Serials', 'Authorized', 'Status', 'Action']

export function VerificationPage({ title, subtitle }: { title: string; subtitle: string }) {
  const { data, error } = useQuery({ queryKey: ['admin', 'print-jobs'], queryFn: fetchPrintJobs })

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <section className="card card-pad">
        <h2 className="section-title">Print Jobs</h2>
        <div className="section-desc">Every request that has serials assigned for printing, newest first</div>
        {data && (
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table className="data-table">
              <thead>
                <tr>{HEADINGS.map((heading) => <th key={heading}>{heading}</th>)}</tr>
              </thead>
              <tbody>
                {data.map((job) => (
                  <tr key={job.job_number}>
                    <td><b>{job.job_number}</b></td>
                    <td>{job.request_no}</td>
                    <td>{job.branch_code}</td>
                    <td>
                      {job.sequence_group} {job.books[0].serial_start}–{job.books[job.books.length - 1].serial_end}
                    </td>
                    <td>{formatDateTime(job.authorized_at)}</td>
                    <td><StatusBadge status={job.status} /></td>
                    <td>
                      <Link className="btn btn-secondary btn-small" to={`/admin/verify/${job.request_id}`}>
                        Open Job
                      </Link>
                    </td>
                  </tr>
                ))}
                {data.length === 0 && (
                  <tr>
                    <td colSpan={HEADINGS.length}><div className="empty">No print jobs yet.</div></td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
