import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useParams } from 'react-router'

import { formatDateTime } from '../../components/format'
import { Modal } from '../../components/Modal'
import { PageHead } from '../../components/PageHead'
import { PrintOutputPanel } from '../../components/PrintOutputPanel'
import { StatusBadge } from '../../components/StatusBadge'
import {
  fetchChecklist,
  fetchJob,
  recordResult,
  verifyPrint,
  type PrintJob,
  type PrintResult,
} from '../../services/printApi'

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
          <span className="tag">PRINT LOCKED</span>
          <StatusBadge status={job.status} />
        </div>
      </div>
      <div className="detail-list">
        <Item label="Customer">{job.customer_name}</Item>
        <Item label="Account Number">{job.masked_account_no}</Item>
        <Item label="Product">{job.account_type}</Item>
        <Item label="Books / Leaves">{job.books.length} × {job.leaves_per_book} ({job.physical_sheet_count} sheets)</Item>
        <Item label="Authorized">{job.authorized_by} · {formatDateTime(job.authorized_at)}</Item>
        <Item label="Output Released">{job.output_released_at ? formatDateTime(job.output_released_at) : 'Not yet'}</Item>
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

const OUTCOMES = {
  PRINTED: 'Printed – all sheets produced',
  FAILED: 'Failed – spoiled, partial or lost',
  UNCERTAIN: 'Uncertain – cannot tell what was printed',
}

function OutcomeForm({ job }: { job: PrintJob }) {
  const refresh = useRefresh()
  const [form, setForm] = useState({
    outcome: '' as '' | PrintResult['outcome'],
    sheets: '',
    location: '',
    batch: '',
    remarks: '',
  })
  const [problem, setProblem] = useState('')
  const [confirming, setConfirming] = useState(false)
  const send = useMutation({
    mutationFn: () =>
      recordResult(job.request_id, {
        version: job.version,
        outcome: form.outcome as PrintResult['outcome'],
        sheets_printed: Number(form.sheets),
        print_location: form.location,
        stationery_batch_ref: form.batch,
        remarks: form.remarks,
      }),
    onSettled: () => {
      setConfirming(false)
      return refresh()
    },
  })
  const set = (name: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm((current) => ({ ...current, [name]: event.target.value }))
  const exception = form.outcome === 'FAILED' || form.outcome === 'UNCERTAIN'

  function submit(event: FormEvent) {
    event.preventDefault()
    let missing = ''
    if (!form.outcome || form.sheets === '' || !form.location.trim() || !form.batch.trim())
      missing = 'Fill in the outcome, sheet count, print location and stationery batch'
    else if (exception && !form.remarks.trim()) missing = 'Describe what happened'
    setProblem(missing)
    if (!missing) {
      send.reset()
      setConfirming(true)
    }
  }

  return (
    <section className="card card-pad" style={{ marginTop: 16 }}>
      <h2 className="section-title">Record Print Outcome</h2>
      {send.error && <div className="notice warn" role="alert">{send.error.message}</div>}
      <form onSubmit={submit} noValidate>
        <div className="form-grid" style={{ marginTop: 12 }}>
          <div className="field">
            <label htmlFor="outcome">Outcome</label>
            <select id="outcome" value={form.outcome} onChange={set('outcome')}>
              <option value="">Select…</option>
              {Object.entries(OUTCOMES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="sheets">Sheets Printed</label>
            <input id="sheets" type="number" min={0} value={form.sheets} onChange={set('sheets')} />
          </div>
          <div className="field">
            <label htmlFor="location">Print Location / Printer</label>
            <input id="location" maxLength={100} value={form.location} onChange={set('location')} />
          </div>
          <div className="field">
            <label htmlFor="batch">Stationery Batch Reference</label>
            <input id="batch" maxLength={100} value={form.batch} onChange={set('batch')} />
          </div>
          <div className="field full">
            <label htmlFor="remarks">Remarks / Discrepancies</label>
            <textarea id="remarks" maxLength={500} value={form.remarks} onChange={set('remarks')} />
          </div>
        </div>
        {problem && <div className="field-error" role="alert">{problem}</div>}
        <div className="form-actions">
          <button type="submit" className="btn btn-primary">Record Outcome</button>
        </div>
      </form>
      {confirming && (
        <Modal
          title="Confirm Print Outcome"
          onClose={() => setConfirming(false)}
          footer={
            <>
              <button type="button" className="btn btn-secondary" onClick={() => setConfirming(false)}>Back</button>
              <button type="button" className="btn btn-primary" disabled={send.isPending} onClick={() => send.mutate()}>
                Confirm Outcome
              </button>
            </>
          }
        >
          <div className="notice warn">
            {exception
              ? 'The request becomes PRINT EXCEPTION and its serial range is quarantined. It cannot be printed again.'
              : 'The outcome cannot be changed once recorded.'}
          </div>
        </Modal>
      )}
    </section>
  )
}

function VerificationForm({ job }: { job: PrintJob }) {
  const refresh = useRefresh()
  const checklist = useQuery({ queryKey: ['admin', 'checklist'], queryFn: fetchChecklist })
  const [ticked, setTicked] = useState<Record<string, boolean>>({})
  const [comments, setComments] = useState('')
  const [problem, setProblem] = useState('')
  const [chosen, setChosen] = useState<'PASS' | 'FAIL' | null>(null)
  const send = useMutation({
    mutationFn: (outcome: 'PASS' | 'FAIL') =>
      verifyPrint(job.request_id, { version: job.version, outcome, checklist: ticked, comments }),
    onSettled: () => {
      setChosen(null)
      return refresh()
    },
  })
  const items = Object.entries(checklist.data ?? {})

  function choose(outcome: 'PASS' | 'FAIL') {
    let missing = ''
    if (outcome === 'PASS' && !items.every(([key]) => ticked[key])) missing = 'Tick every item to pass'
    else if (outcome === 'FAIL' && !comments.trim()) missing = 'Give the reason for failing the print'
    setProblem(missing)
    if (!missing) {
      send.reset()
      setChosen(outcome)
    }
  }

  return (
    <section className="card card-pad" style={{ marginTop: 16 }}>
      <h2 className="section-title">Physical Verification</h2>
      <div className="section-desc">Check the printed books against each item.</div>
      {send.error && <div className="notice warn" role="alert">{send.error.message}</div>}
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
      <div className="form-actions">
        <button type="button" className="btn btn-danger" onClick={() => choose('FAIL')}>FAIL</button>
        <button type="button" className="btn btn-success" disabled={items.length === 0} onClick={() => choose('PASS')}>PASS</button>
      </div>
      {chosen && (
        <Modal
          title={`Confirm Verification ${chosen}`}
          onClose={() => setChosen(null)}
          footer={
            <>
              <button type="button" className="btn btn-secondary" onClick={() => setChosen(null)}>Back</button>
              <button type="button" className={`btn ${chosen === 'PASS' ? 'btn-success' : 'btn-danger'}`} disabled={send.isPending} onClick={() => send.mutate(chosen)}>
                Confirm {chosen}
              </button>
            </>
          }
        >
          <div className="notice warn">
            {chosen === 'PASS'
              ? 'The books become available for dispatch.'
              : 'The request becomes PRINT EXCEPTION and its serial range is quarantined. It cannot be printed again.'}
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
        <Item label="Print Outcome">{job.outcome} · {job.sheets_printed} sheets</Item>
        <Item label="Recorded By">{job.printed_by} · {formatDateTime(job.outcome_recorded_at!)}</Item>
        <Item label="Print Location">{job.print_location}</Item>
        <Item label="Stationery Batch">{job.stationery_batch_ref}</Item>
        <Item label="Remarks">{job.outcome_remarks ?? '—'}</Item>
        {v && <Item label="Verification">{v.outcome} · {v.verified_by} · {formatDateTime(v.verified_at)}</Item>}
        {v && <Item label="Verifier Comments">{v.comments ?? '—'}</Item>}
      </div>
    </section>
  )
}

export function VerifyJobPage() {
  const id = Number(useParams().id)
  const { data: job, error } = useQuery({ queryKey: ['admin', 'print-jobs', id], queryFn: () => fetchJob(id) })
  const awaitingOutcome = job?.status === 'PRINT_ATTEMPT_CONSUMED'

  return (
    <>
      <PageHead
        title="Print Verification"
        subtitle="Record the physical print outcome and verify output quality."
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
          {awaitingOutcome && <PrintOutputPanel job={job} />}
          {awaitingOutcome && <OutcomeForm job={job} />}
          {job.status === 'PRINTED_PENDING_VERIFICATION' && <VerificationForm job={job} />}
          <Record job={job} />
        </>
      )}
    </>
  )
}
