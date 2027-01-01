import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { decide, fetchAdminRequest, startReview, type Decision } from '../services/adminApi'
import { statusText } from './format'
import { Modal } from './Modal'
import { RequestFacts } from './RequestFacts'

const PENDING = ['SUBMITTED', 'RESUBMITTED', 'UNDER_REVIEW']

const ACTIONS: Record<Decision, { label: string; style: string; done: string }> = {
  reject: { label: 'Reject', style: 'btn-danger', done: 'rejected' },
  return: { label: 'Return', style: 'btn-warning', done: 'returned to the branch' },
  approve: { label: 'Approve', style: 'btn-success', done: 'approved and ready for printing' },
}

interface Props {
  id: number
  /** True when the review has already been started for this request. */
  startInReview?: boolean
  onClose: () => void
  onDecided: (message: string) => void
}

export function AdminRequestModal({ id, startInReview = false, onClose, onDecided }: Props) {
  const client = useQueryClient()
  const key = ['admin', 'request', id]
  const { data: r, error } = useQuery({ queryKey: key, queryFn: () => fetchAdminRequest(id) })
  const [reviewing, setReviewing] = useState(startInReview)
  const [reason, setReason] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [chosen, setChosen] = useState<Decision | null>(null)
  const [problem, setProblem] = useState('')

  const begin = useMutation({
    mutationFn: () => startReview(id),
    onSuccess: async (updated) => {
      client.setQueryData(key, updated)
      setReviewing(true)
      await client.invalidateQueries({ queryKey: ['admin'] })
    },
  })
  const send = useMutation({
    mutationFn: (decision: Decision) =>
      decide(id, decision, {
        version: r!.version,
        reason,
        ...(decision === 'approve' ? { review_confirmed: true } : {}),
      }),
    onSuccess: async (updated, decision) => {
      await client.invalidateQueries({ queryKey: ['admin'] })
      onDecided(`Request ${updated.request_no} ${ACTIONS[decision].done}.`)
    },
    // Someone else may have changed it: show what is stored now.
    onError: async () => {
      setChosen(null)
      await client.invalidateQueries({ queryKey: key })
    },
  })

  const duplicate = Boolean(r?.duplicates.length)
  const deciding = reviewing && r?.status === 'UNDER_REVIEW'

  function choose(decision: Decision) {
    let missing = ''
    if (decision === 'approve' && !confirmed) missing = 'Confirm that you have reviewed the request'
    else if (!reason.trim() && decision !== 'approve') missing = 'Enter a reason'
    else if (!reason.trim() && duplicate) missing = 'Give a reason for approving a possible duplicate'
    setProblem(missing)
    if (!missing) {
      send.reset()
      setChosen(decision)
    }
  }

  const failure = error ?? begin.error ?? send.error

  return (
    <Modal
      title={r ? `${deciding ? 'Review Request' : 'Request Details'} – ${r.request_no}` : 'Request Details'}
      onClose={onClose}
      footer={
        <>
          {chosen ? (
            <>
              <span className="small-note" style={{ marginRight: 'auto', alignSelf: 'center' }}>
                {ACTIONS[chosen].label} this request?
              </span>
              <button type="button" className="btn btn-secondary" onClick={() => setChosen(null)}>Back</button>
              <button
                type="button"
                className={`btn ${ACTIONS[chosen].style}`}
                disabled={send.isPending}
                onClick={() => send.mutate(chosen)}
              >
                Confirm {ACTIONS[chosen].label}
              </button>
            </>
          ) : (
            <>
              <button type="button" className="btn btn-secondary" onClick={onClose}>Close</button>
              {deciding &&
                (Object.keys(ACTIONS) as Decision[]).map((decision) => (
                  <button
                    key={decision}
                    type="button"
                    className={`btn ${ACTIONS[decision].style}`}
                    onClick={() => choose(decision)}
                  >
                    {ACTIONS[decision].label}
                  </button>
                ))}
              {r && !deciding && PENDING.includes(r.status) && (
                <button type="button" className="btn btn-primary" disabled={begin.isPending} onClick={() => begin.mutate()}>
                  Review Request
                </button>
              )}
            </>
          )}
        </>
      }
    >
      {failure && <div className="notice warn" role="alert">{failure.message}</div>}
      {!r && !error && <p role="status">Loading…</p>}
      {r && (
        <>
          {duplicate && (
            <div className="notice warn">
              Possible duplicate. Open requests for this account and product:{' '}
              {r.duplicates.map((d) => `${d.request_no} (${d.branch_code}, ${statusText(d.status)})`).join(', ')}
            </div>
          )}
          <RequestFacts request={r} branch={`${r.branch_code} – ${r.branch_name}`} />
          {deciding && (
            <div style={{ marginTop: 14 }}>
              <div className="field">
                <label htmlFor="decision-reason">Reason</label>
                <textarea
                  id="decision-reason"
                  maxLength={500}
                  value={reason}
                  onChange={(e) => {
                    setReason(e.target.value)
                    setChosen(null)
                  }}
                />
                <span className="help">
                  Required to return or reject{duplicate ? ', and to approve this possible duplicate' : ''}. The branch
                  sees return and reject reasons.
                </span>
              </div>
              <label className="small-note" style={{ display: 'block', marginTop: 10 }}>
                <input
                  type="checkbox"
                  style={{ marginRight: 8 }}
                  checked={confirmed}
                  onChange={(e) => {
                    setConfirmed(e.target.checked)
                    setChosen(null)
                  }}
                />
                I have reviewed the request details and the CBS verification attestation.
              </label>
              {problem && <div className="field-error" role="alert">{problem}</div>}
            </div>
          )}
        </>
      )}
    </Modal>
  )
}
