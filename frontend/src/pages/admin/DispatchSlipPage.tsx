/* Every serial on the slip comes from the assignment ledger. Each print is logged first, and the
   slip prints only with the copy number that log gave it. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { flushSync } from 'react-dom'
import { useSearchParams } from 'react-router'

import { formatDate, formatDateTime, statusText } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { fetchDispatches, MODE_NAMES, recordSlipPrint, type Dispatch, type SlipCopy } from '../../services/dispatchApi'

function Slip({ dispatch: d, copy }: { dispatch: Dispatch; copy: SlipCopy | undefined }) {
  const facts = [
    ['Slip Number', <b key="slip">{d.slip_no}</b>],
    ['Dispatch Number', d.dispatch_no],
    ['Dispatch Date', formatDate(d.dispatch_date)],
    ['Destination Branch', `${d.branch_code} – ${d.branch_name}`],
    ['Delivery Address', d.delivery_address.join(', ')],
    ['Dispatch Mode', MODE_NAMES[d.mode]],
    ['Courier / Messenger', d.courier_name ?? '—'],
    ['Tracking Number', d.tracking_no ?? '—'],
    ['Dispatch Status', statusText(d.status)],
    ['Total Books', d.total_books],
    ['Total Cheque Leaves', d.total_leaves],
  ] as const

  return (
    <div className={copy ? 'print-paper' : 'print-paper no-print'}>
      {copy?.duplicate && <div className="slip-copy">DUPLICATE COPY {copy.copy_number}</div>}
      <h3>BANK – CHEQUE BOOK DISPATCH SLIP</h3>
      <div className="sub">Centralized Cheque Book Management System</div>
      <table>
        <tbody>
          {facts.map(([label, value]) => (
            <tr key={label}><td>{label}</td><td>{value}</td></tr>
          ))}
        </tbody>
      </table>
      <h4 style={{ margin: '20px 0 8px', fontSize: 12 }}>Cheque Books Included</h4>
      <table className="slip-items">
        <thead>
          <tr>
            <th>Request</th><th>Customer / Account</th><th>Product / Sequence</th><th>Book</th><th>Leaves</th>
            <th>Serial From</th><th>Serial To</th>
          </tr>
        </thead>
        <tbody>
          {d.items.map((item) => (
            <tr key={item.serial_start + item.sequence_group}>
              <td>{item.request_no}<br />{formatDate(item.requested_at)}</td>
              <td>{item.customer_name}<br />{item.masked_account_no}</td>
              <td>{item.account_type}<br />{item.sequence_group}</td>
              <td>{item.book_sequence}</td>
              <td>{item.leaves_count}</td>
              <td>{item.serial_start}</td>
              <td>{item.serial_end}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="footline">
        <span>Prepared by: {d.prepared_by}</span>
        <span>Handed over by: {d.dispatched_by ?? '__________________'}</span>
      </div>
      <div className="footline">
        <span>Handed over to: __________________</span>
        <span>Authorized Signature: __________________</span>
      </div>
      <div className="footline">
        <span>Received by (branch): __________________</span>
        <span>Date: __________________</span>
      </div>
      {copy && (
        <div className="footline">
          <span>Copy {copy.copy_number}, printed by {copy.printed_by} on {formatDateTime(copy.printed_at)}</span>
        </div>
      )}
    </div>
  )
}

export function DispatchSlipPage({ title, subtitle }: { title: string; subtitle: string }) {
  const client = useQueryClient()
  const [params, setParams] = useSearchParams()
  const { data, error } = useQuery({ queryKey: ['admin', 'dispatches'], queryFn: fetchDispatches })
  const dispatch = data?.find((d) => d.id === Number(params.get('id'))) ?? data?.[0]
  const [copy, setCopy] = useState<SlipCopy & { id: number }>()

  useEffect(() => {
    const done = () => setCopy(undefined)
    window.addEventListener('afterprint', done)
    return () => window.removeEventListener('afterprint', done)
  }, [])

  const print = useMutation({
    mutationFn: async (id: number) => ({ id, ...(await recordSlipPrint(id)) }),
    onSuccess: async (recorded) => {
      // The copy mark must be on the page before the print dialog reads it.
      flushSync(() => setCopy(recorded))
      window.print()
      await client.invalidateQueries({ queryKey: ['admin'] })
    },
  })

  return (
    <>
      <PageHead
        title={title}
        subtitle={subtitle}
        actions={
          dispatch && (
            <button type="button" className="btn btn-secondary" disabled={print.isPending} onClick={() => print.mutate(dispatch.id)}>
              ⎙ Print Slip
            </button>
          )
        }
      />
      {(error ?? print.error) && <div className="notice warn" role="alert">{(error ?? print.error)!.message}</div>}
      {data && !dispatch && (
        <section className="card"><div className="empty">No dispatch slips have been created yet.</div></section>
      )}
      {dispatch && (
        <section className="card card-pad">
          <div className="filter-row no-print" style={{ marginBottom: 15 }}>
            <label className="small-note" htmlFor="slipSelect">Select dispatch</label>
            <select
              id="slipSelect"
              className="filter-input"
              value={dispatch.id}
              onChange={(e) => {
                setCopy(undefined)
                setParams({ id: e.target.value })
              }}
            >
              {data!.map((d) => <option key={d.id} value={d.id}>{d.dispatch_no} – {d.status}</option>)}
            </select>
            <span className="small-note">
              {dispatch.slip_copies === 0 ? 'Not printed yet' : `Printed ${dispatch.slip_copies} time(s); the next is a duplicate`}
            </span>
          </div>
          {dispatch.discrepancy_note && (
            <div className="notice warn no-print">Discrepancy reported by the branch: {dispatch.discrepancy_note}</div>
          )}
          {dispatch.status === 'RECEIVED' && (
            <div className="notice success no-print">
              Received by {dispatch.received_by} on {formatDateTime(dispatch.received_at!)}.
              {dispatch.receipt_remarks && ` Remarks: ${dispatch.receipt_remarks}`}
            </div>
          )}
          <Slip dispatch={dispatch} copy={copy?.id === dispatch.id ? copy : undefined} />
        </section>
      )}
    </>
  )
}
