import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'

import { DispatchFacts } from '../../components/DispatchFacts'
import { formatDate, formatDateTime } from '../../components/format'
import { Modal } from '../../components/Modal'
import { PageHead } from '../../components/PageHead'
import { StatusBadge } from '../../components/StatusBadge'
import {
  confirmReceipt,
  fetchBranchDispatches,
  MODE_NAMES,
  reportDiscrepancy,
  type Dispatch,
} from '../../services/dispatchApi'

const useDispatches = () => useQuery({ queryKey: ['branch', 'dispatches'], queryFn: fetchBranchDispatches })

function Table({ headings, empty, rows }: { headings: string[]; empty: string; rows: ReactNode[] | undefined }) {
  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>{headings.map((h) => <th key={h}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows}
          {rows?.length === 0 && (
            <tr><td colSpan={headings.length}><div className="empty">{empty}</div></td></tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

export function DispatchesPage({ title, subtitle }: { title: string; subtitle: string }) {
  const { data, error } = useDispatches()
  const [shown, setShown] = useState<Dispatch>()

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <section className="card card-pad">
        <Table
          headings={['Dispatch No.', 'Date', 'Mode', 'Courier', 'Tracking No.', 'Items', 'Status', 'Action']}
          empty="No dispatches yet."
          rows={data?.map((d) => (
            <tr key={d.id}>
              <td><b>{d.dispatch_no}</b></td>
              <td>{formatDate(d.dispatch_date)}</td>
              <td>{MODE_NAMES[d.mode]}</td>
              <td>{d.courier_name ?? '—'}</td>
              <td>{d.tracking_no ?? '—'}</td>
              <td>{d.total_books}</td>
              <td><StatusBadge status={d.status} /></td>
              <td>
                <button type="button" className="btn btn-secondary btn-small" onClick={() => setShown(d)}>View Slip</button>
              </td>
            </tr>
          ))}
        />
      </section>
      {shown && (
        <Modal
          title={`Dispatch Details – ${shown.dispatch_no}`}
          onClose={() => setShown(undefined)}
          footer={<button type="button" className="btn btn-secondary" onClick={() => setShown(undefined)}>Close</button>}
        >
          <DispatchFacts dispatch={shown} />
        </Modal>
      )}
    </>
  )
}

type Action = { dispatch: Dispatch; kind: 'receive' | 'report' }

function ReceiptModal({ action: { dispatch, kind }, onClose }: { action: Action; onClose: () => void }) {
  const client = useQueryClient()
  const [text, setText] = useState('')
  const [checked, setChecked] = useState(false)
  const receiving = kind === 'receive'
  // A reported discrepancy is closed only by saying how it was settled.
  const needsText = !receiving || Boolean(dispatch.discrepancy_note)
  const send = useMutation({
    mutationFn: () =>
      receiving
        ? confirmReceipt(dispatch.id, dispatch.version, text)
        : reportDiscrepancy(dispatch.id, dispatch.version, text),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ['branch'] })
      onClose()
    },
    onError: () => client.invalidateQueries({ queryKey: ['branch'] }),
  })

  return (
    <Modal
      title={`${receiving ? 'Confirm Physical Receipt' : 'Report Discrepancy'} – ${dispatch.dispatch_no}`}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button
            type="button"
            className={receiving ? 'btn btn-success' : 'btn btn-danger'}
            disabled={(receiving && !checked) || (needsText && !text.trim()) || send.isPending}
            onClick={() => send.mutate()}
          >
            {receiving ? 'Confirm Receipt' : 'Submit Discrepancy'}
          </button>
        </>
      }
    >
      {send.error && <div className="notice warn" role="alert">{send.error.message}</div>}
      <div className={receiving ? 'notice' : 'notice warn'}>
        {receiving
          ? 'Confirm only after branch staff have checked the cheque books and serial ranges against the dispatch slip.'
          : 'Use this when a book or serial range is wrong or missing. The dispatch stays unreceived until you confirm receipt.'}
      </div>
      <DispatchFacts dispatch={dispatch} />
      <div className="field" style={{ marginTop: 12 }}>
        <label htmlFor="receiptText">{receiving ? 'Receipt Remarks' : 'What is wrong?'}</label>
        <textarea id="receiptText" maxLength={500} value={text} onChange={(e) => setText(e.target.value)} />
      </div>
      {receiving && (
        <label className="small-note">
          <input type="checkbox" style={{ marginRight: 8 }} checked={checked} onChange={(e) => setChecked(e.target.checked)} />
          I confirm physical receipt and count verification.
        </label>
      )}
    </Modal>
  )
}

export function ReceiptPage({ title, subtitle }: { title: string; subtitle: string }) {
  const { data, error } = useDispatches()
  const [action, setAction] = useState<Action>()
  const received = data?.filter((d) => d.status === 'RECEIVED')

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <section className="card card-pad">
        <div className="notice">
          Before confirming, verify the dispatch slip and physically count the cheque books received.
          Confirmation is recorded with the logged-in branch user and timestamp.
        </div>
        <Table
          headings={['Dispatch No.', 'Dispatch Date', 'Courier', 'Tracking No.', 'Books', 'Action']}
          empty="No dispatches are awaiting receipt confirmation."
          rows={data?.filter((d) => d.status === 'DISPATCHED').map((d) => (
            <tr key={d.id}>
              <td>
                <b>{d.dispatch_no}</b>
                {d.discrepancy_note && <div className="small-note">Discrepancy reported</div>}
              </td>
              <td>{formatDate(d.dispatch_date)}</td>
              <td>{d.courier_name ?? '—'}</td>
              <td>{d.tracking_no ?? '—'}</td>
              <td>{d.total_books}</td>
              <td>
                <button type="button" className="btn btn-success btn-small" onClick={() => setAction({ dispatch: d, kind: 'receive' })}>
                  Confirm Receipt
                </button>{' '}
                {!d.discrepancy_note && (
                  <button type="button" className="btn btn-secondary btn-small" onClick={() => setAction({ dispatch: d, kind: 'report' })}>
                    Report Discrepancy
                  </button>
                )}
              </td>
            </tr>
          ))}
        />
        <div style={{ marginTop: 15 }}>
          <h2 className="section-title" style={{ fontSize: 13 }}>Previously Received</h2>
          <div style={{ marginTop: 8 }}>
            {received?.map((d) => (
              <div className="detail-item" style={{ marginBottom: 7 }} key={d.id}>
                <b>{d.dispatch_no}</b> &nbsp; <StatusBadge status={d.status} />
                <div className="small-note">Received by {d.received_by} on {formatDateTime(d.received_at!)}</div>
              </div>
            ))}
            {received?.length === 0 && <div className="small-note">No receipts recorded yet.</div>}
          </div>
        </div>
      </section>
      {action && <ReceiptModal action={action} onClose={() => setAction(undefined)} />}
    </>
  )
}
