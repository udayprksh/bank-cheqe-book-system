/* The 13 checks with Pass and Cancel Print. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { cancelPrint, fetchChecklist, passPrint, type PrintJob } from '../services/printApi'
import { Modal } from './Modal'

function useRefresh() {
  const client = useQueryClient()
  return () => client.invalidateQueries({ queryKey: ['admin'] })
}

/** On the job page this is a card. With onClose it is a popup, and each confirmation takes its place. */
export function VerificationForm({ job, onClose }: { job: PrintJob; onClose?: () => void }) {
  const refresh = useRefresh()
  const checklist = useQuery({ queryKey: ['admin', 'checklist'], queryFn: fetchChecklist })
  const [ticked, setTicked] = useState<Record<string, boolean>>({})
  const [comments, setComments] = useState('')
  const [reason, setReason] = useState('')
  const [problem, setProblem] = useState('')
  const [chosen, setChosen] = useState<'pass' | 'cancel' | null>(null)
  const done = (failed: unknown) => {
    setChosen(null)
    if (!failed) onClose?.()
    return refresh()
  }
  const pass = useMutation({
    mutationFn: () => passPrint(job.request_id, { version: job.version, checklist: ticked, comments }),
    onSettled: (_data, failed) => done(failed),
  })
  const cancel = useMutation({
    mutationFn: () => cancelPrint(job.request_id, { version: job.version, reason }),
    onSettled: (_data, failed) => done(failed),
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

  const fields = (
    <>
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
    </>
  )
  const buttons = (
    <>
        <button type="button" className="btn btn-danger" onClick={() => open('cancel')}>Cancel Print</button>
        <button type="button" className="btn btn-success" disabled={items.length === 0 || notPrinted} onClick={() => open('pass')}>Pass</button>
    </>
  )
  const confirms = (
    <>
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
    </>
  )

  if (onClose) {
    if (chosen) return confirms
    return (
      <Modal title={`Verify ${job.job_number}`} onClose={onClose} footer={buttons}>
        <div className="section-desc">
          Request {job.request_no} · {job.customer_name} · {job.masked_account_no}
          <br />
          Cheque numbers {job.sequence_group} {job.books[0].serial_start}–{job.books[job.books.length - 1].serial_end}
        </div>
        {fields}
      </Modal>
    )
  }

  return (
    <section className="card card-pad" style={{ marginTop: 16 }}>
      <h2 className="section-title">Physical Verification</h2>
      <div className="section-desc">Check the printed books against each item.</div>
      {fields}
      <div className="form-actions">{buttons}</div>
      {confirms}
    </section>
  )
}
