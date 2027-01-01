import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { formatDateTime } from '../../components/format'
import { Modal } from '../../components/Modal'
import { PageHead } from '../../components/PageHead'
import { StatusBadge } from '../../components/StatusBadge'
import {
  fetchAllocations,
  fetchSequences,
  setSequenceActive,
  type Allocation,
  type Sequence,
} from '../../services/serialApi'

const FAMILIES = {
  SB: 'Savings Bank product family',
  CA_FAMILY: 'Current Account, Cash Credit and Overdraft',
}

const RULES = [
  ['Initial last allocated serial', '100'],
  ['Initial next serial', '101'],
  ['When serials are assigned', 'Only at the first print. Submission and approval assign nothing'],
  ['Failed or uncertain print', 'The range is quarantined and never reused'],
]

const HEADINGS = ['Request', 'Book', 'Branch', 'Account', 'Type', 'Sequence', 'From', 'To', 'Leaves', 'Date', 'Status']

export function SerialControlPage({ title, subtitle }: { title: string; subtitle: string }) {
  const client = useQueryClient()
  const sequences = useQuery({ queryKey: ['admin', 'sequences'], queryFn: fetchSequences })
  const history = useQuery({ queryKey: ['admin', 'allocations'], queryFn: fetchAllocations })
  const [changing, setChanging] = useState<Sequence | null>(null)
  const [done, setDone] = useState('')
  const failure = sequences.error ?? history.error

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {done && <div className="notice success" role="status">{done}</div>}
      {failure && <div className="notice warn" role="alert">{failure.message}</div>}
      <div className="notice">
        Both sequences are shared by every branch. Numbers cannot be edited, reset or moved back.
      </div>
      <div className="grid-2 equal">
        {sequences.data?.map((s) => (
          <section className="card card-pad" key={s.group} aria-label={`${s.group} sequence`}>
            <h2 className="section-title">{s.group} Sequence</h2>
            <div className="section-desc">{FAMILIES[s.group]}</div>
            <div className="serial-box" style={{ margin: '15px 0' }}>
              <div className="serial-card">
                <span>Last Allocated Serial</span>
                <strong>{s.last_allocated_serial}</strong>
              </div>
              <div className="serial-card">
                <span>Next Serial</span>
                <strong>{s.next_serial}</strong>
              </div>
            </div>
            <div className="detail-item" style={{ marginBottom: 12 }}>
              <div className="detail-label">Control Status</div>
              <div className="detail-value">
                <StatusBadge status={s.active ? 'ACTIVE' : 'PAUSED'} />
              </div>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-small"
              onClick={() => {
                setDone('')
                setChanging(s)
              }}
            >
              {s.active ? 'Pause Sequence' : 'Resume Sequence'}
            </button>
          </section>
        ))}
      </div>
      <section className="card card-pad" style={{ marginTop: 16 }}>
        <h2 className="section-title">Sequence Rules</h2>
        <div className="detail-list" style={{ marginTop: 12 }}>
          {RULES.map(([label, value]) => (
            <div className="detail-item" key={label}>
              <div className="detail-label">{label}</div>
              <div className="detail-value">{value}</div>
            </div>
          ))}
        </div>
      </section>
      <section className="card card-pad" style={{ marginTop: 16 }}>
        <h2 className="section-title">Allocation History</h2>
        <div className="section-desc">One row for every cheque book given a serial range.</div>
        {history.data && <History rows={history.data} />}
      </section>
      {changing && (
        <ChangeModal
          sequence={changing}
          onClose={() => setChanging(null)}
          onDone={async (message) => {
            await client.invalidateQueries({ queryKey: ['admin', 'sequences'] })
            setChanging(null)
            setDone(message)
          }}
        />
      )}
    </>
  )
}

function History({ rows }: { rows: Allocation[] }) {
  return (
    <div className="table-wrap" style={{ marginTop: 12 }}>
      <table className="data-table">
        <thead>
          <tr>{HEADINGS.map((heading) => <th key={heading}>{heading}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((a) => (
            <tr key={a.assignment_no}>
              <td><b>{a.request_no}</b></td>
              <td>{a.book_sequence}</td>
              <td>{a.branch_code}</td>
              <td>{a.masked_account_no}</td>
              <td>{a.account_type}</td>
              <td>{a.sequence_group}</td>
              <td>{a.serial_start}</td>
              <td>{a.serial_end}</td>
              <td>{a.leaves_count}</td>
              <td>{formatDateTime(a.allocated_at)}</td>
              <td><StatusBadge status={a.allocation_status} /></td>
            </tr>
          ))}
          {rows.length === 0 && (
            <tr>
              <td colSpan={HEADINGS.length}>
                <div className="empty">No serials have been allocated yet.</div>
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

interface ChangeProps {
  sequence: Sequence
  onClose: () => void
  onDone: (message: string) => void
}

function ChangeModal({ sequence, onClose, onDone }: ChangeProps) {
  const client = useQueryClient()
  const [reason, setReason] = useState('')
  const [problem, setProblem] = useState('')
  const resume = !sequence.active
  const verb = resume ? 'Resume' : 'Pause'
  const send = useMutation({
    mutationFn: () => setSequenceActive(sequence.group, resume, { version: sequence.version, reason }),
    onSuccess: () => onDone(`${sequence.group} sequence ${resume ? 'resumed' : 'paused'}.`),
    // Someone else may have changed it: show what is stored now.
    onError: () => client.invalidateQueries({ queryKey: ['admin', 'sequences'] }),
  })

  return (
    <Modal
      title={`${verb} ${sequence.group} Sequence`}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={send.isPending}
            onClick={() => {
              if (!reason.trim()) return setProblem('Enter a reason')
              setProblem('')
              send.mutate()
            }}
          >
            {verb} Sequence
          </button>
        </>
      }
    >
      {send.error && <div className="notice warn" role="alert">{send.error.message}</div>}
      <div className="notice">
        {resume
          ? 'New serials can be allocated from this sequence again.'
          : 'While paused, no new print authorization can take serials from this sequence.'}
      </div>
      <div className="field">
        <label htmlFor="sequence-reason">Reason</label>
        <textarea id="sequence-reason" maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
      </div>
      {problem && <div className="field-error" role="alert">{problem}</div>}
    </Modal>
  )
}
