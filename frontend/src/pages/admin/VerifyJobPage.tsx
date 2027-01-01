import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router'

import { formatDateTime } from '../../components/format'
import { Modal } from '../../components/Modal'
import { PageHead } from '../../components/PageHead'
import { PrintOutputPanel } from '../../components/PrintOutputPanel'
import { StatusBadge } from '../../components/StatusBadge'
import { cancelPrint, fetchChecklist, fetchJob, passPrint, type PrintJob } from '../../services/printApi'

function Item({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="detail-item">
      <div className="detail-label">{label}</div>
      <div className="detail-value">{children}</div>
    </div>
  )
}

function useRefresh() {
  const client = useQueryClient()
  return () => client.invalidateQueries({ queryKey: ['admin'] })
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

function VerificationForm({ job }: { job: PrintJob }) {
  const refresh = useRefresh()
  const checklist = useQuery({ queryKey: ['admin', 'checklist'], queryFn: fetchChecklist })
  const [ticked, setTicked] = useState<Record<string, boolean>>({})
  const [comments, setComments] = useState('')
  const [reason, setReason] = useState('')
  const [problem, setProblem] = useState('')
  const [chosen, setChosen] = useState<'pass' | 'cancel' | null>(null)
  const done = () => {
    setChosen(null)
    return refresh()
  }
  const pass = useMutation({
    mutationFn: () => passPrint(job.request_id, { version: job.version, checklist: ticked, comments }),
    onSettled: done,
  })
  const cancel = useMutation({
    mutationFn: () => cancelPrint(job.request_id, { version: job.version, reason }),
    onSettled: done,
  })
  const items = Object.entries(checklist.data ?? {})
  const error = pass.error ?? cancel.error
  const notPrinted = job.print_count === 0

  function open(action: 'pass' | 'cancel') {
    const missing =
      action === 'pass' && !items.every(([key]) => ticked[key]) ? 'Tick every item to pass' : ''
    setProblem(missing)
    if (!missing) {
      pass.reset()
      cancel.reset()
      setChosen(action)
    }
  }

  return (
    <section className="card card-pad" style={{ marginTop: 16 }}>
      <h2 className="section-title">Physical Verification</h2>
      <div className="section-desc">Check the printed books against each item.</div>
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <div style={{ margin: '12px 0' }}>
        {items.map(([key, label]) => (
          <label key={key} className="small-note" style={{ display: 'block' }}>
            <input
              type="checkbox"
              style={{ marginRight: 8 }}
              checked={Boolean(ticked[key])}
              onChange={(e) => setTicked((current) => ({ ...current, [key]: e.target.checked }))}
            />
            {label}
          </label>
        ))}
      </div>
      <div className="field">
        <label htmlFor="comments">Verifier Comments</label>
        <textarea id="comments" maxLength={500} value={comments} onChange={(e) => setComments(e.target.value)} />
      </div>
      {problem && <div className="field-error" role="alert">{problem}</div>}
      {notPrinted && <div className="small-note">Print the cheques before passing them.</div>}
      <div className="form-actions">
        <button type="button" className="btn btn-danger" onClick={() => open('cancel')}>Cancel Print</button>
        <button type="button" className="btn btn-success" disabled={items.length === 0 || notPrinted} onClick={() => open('pass')}>Pass</button>
      </div>
      {chosen === 'pass' && (
        <Modal
          title="Confirm Pass"
          onClose={() => setChosen(null)}
          footer={
            <>
              <button type="button" className="btn btn-secondary" onClick={() => setChosen(null)}>Back</button>
              <button type="button" className="btn btn-success" disabled={pass.isPending} onClick={() => pass.mutate()}>
                Confirm Pass
              </button>
            </>
          }
        >
          <div className="notice warn">
            The cheque numbers are locked and cannot be printed again. The books become available for dispatch.
          </div>
        </Modal>
      )}
      {chosen === 'cancel' && (
        <Modal
          title="Cancel Print"
          onClose={() => setChosen(null)}
          footer={
            <>
              <button type="button" className="btn btn-secondary" onClick={() => setChosen(null)}>Back</button>
              <button type="button" className="btn btn-danger" disabled={!reason.trim() || cancel.isPending} onClick={() => cancel.mutate()}>
                Confirm Cancel Print
              </button>
            </>
          }
        >
          <div className="notice warn">
            The request becomes PRINT EXCEPTION and its cheque numbers are blocked for good. The branch must
            raise a new request. Destroy any printed sheets.
          </div>
          <div className="field">
            <label htmlFor="cancel-reason">Reason</label>
            <textarea id="cancel-reason" maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
        </Modal>
      )}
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
