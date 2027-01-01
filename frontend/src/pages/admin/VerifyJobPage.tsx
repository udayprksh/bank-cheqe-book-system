import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'

import { formatDateTime } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { PrintOutputPanel } from '../../components/PrintOutputPanel'
import { StatusBadge } from '../../components/StatusBadge'
import { VerificationForm } from '../../components/VerificationForm'
import { fetchJob, type PrintJob } from '../../services/printApi'

function Item({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="detail-item">
      <div className="detail-label">{label}</div>
      <div className="detail-value">{children}</div>
    </div>
  )
}

function JobFacts({ job }: { job: PrintJob }) {
  return (
    <section className="card card-pad">
      <div className="toolbar" style={{ marginTop: 0 }}>
        <div>
          <h2 className="section-title">{job.job_number}</h2>
          <div className="section-desc">Request {job.request_no} · {job.branch_code} – {job.branch_name}</div>
        </div>
        <div className="inline-actions">
          <span className="tag">{job.outcome ? 'PRINT LOCKED' : 'SERIALS RESERVED'}</span>
          <StatusBadge status={job.status} />
        </div>
      </div>
      <div className="detail-list">
        <Item label="Customer">{job.customer_name}</Item>
        <Item label="Account Number">{job.masked_account_no}</Item>
        <Item label="Product">{job.account_type}</Item>
        <Item label="Books / Leaves">{job.books.length} × {job.leaves_per_book} ({job.physical_sheet_count} sheets)</Item>
        <Item label="Authorized">{job.authorized_by} · {formatDateTime(job.authorized_at)}</Item>
        <Item label="First Printed">{job.output_released_at ? formatDateTime(job.output_released_at) : 'Not yet'}</Item>
      </div>
      <div className="table-wrap" style={{ marginTop: 12 }}>
        <table className="data-table">
          <thead>
            <tr><th>Book</th><th>Sequence</th><th>Serial Start</th><th>Serial End</th><th>Status</th></tr>
          </thead>
          <tbody>
            {job.books.map((book) => (
              <tr key={book.assignment_no}>
                <td>{book.book_sequence}</td>
                <td>{job.sequence_group}</td>
                <td><b>{book.serial_start}</b></td>
                <td><b>{book.serial_end}</b></td>
                <td><StatusBadge status={book.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

function Record({ job }: { job: PrintJob }) {
  if (!job.outcome) return null
  const v = job.verification
  return (
    <section className="card card-pad" style={{ marginTop: 16 }}>
      <h2 className="section-title">Recorded Result</h2>
      <div className="detail-list" style={{ marginTop: 12 }}>
        <Item label="Times Printed">{job.print_count}</Item>
        <Item label="Closed By">{job.closed_by} · {formatDateTime(job.closed_at!)}</Item>
        {job.cancel_reason && <Item label="Cancel Reason">{job.cancel_reason}</Item>}
        {v && <Item label="Verification">{v.outcome} · {v.verified_by} · {formatDateTime(v.verified_at)}</Item>}
        {v && <Item label="Verifier Comments">{v.comments ?? '—'}</Item>}
      </div>
    </section>
  )
}

export function VerifyJobPage() {
  const id = Number(useParams().id)
  const { data: job, error } = useQuery({ queryKey: ['admin', 'print-jobs', id], queryFn: () => fetchJob(id) })
  const printable = job?.status === 'PRINT_ATTEMPT_CONSUMED' && !job.outcome
  // A job recorded as printed before reprinting existed can still be passed or cancelled.
  const open = printable || job?.status === 'PRINTED_PENDING_VERIFICATION'

  return (
    <>
      <PageHead
        title="Print Verification"
        subtitle="Print the cheques, then pass or cancel them."
        actions={<Link className="btn btn-secondary" to="/admin/verify">Back to Print Jobs</Link>}
      />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      {job && (
        <>
          {job.status === 'PRINT_EXCEPTION' && (
            <div className="notice warn">
              Print exception: the serial range is quarantined. Follow the bank procedure for the failed
              sheets. This request cannot be printed again.
            </div>
          )}
          {job.status === 'PRINT_VERIFIED_APPROVED' && (
            <div className="notice success" role="status">Verified. The books are ready for dispatch.</div>
          )}
          <JobFacts job={job} />
          {printable && <PrintOutputPanel job={job} />}
          {open && <VerificationForm job={job} />}
          <Record job={job} />
        </>
      )}
    </>
  )
}
