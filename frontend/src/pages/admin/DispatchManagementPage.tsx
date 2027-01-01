import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { Modal } from '../../components/Modal'
import { PageHead } from '../../components/PageHead'
import { StatusBadge } from '../../components/StatusBadge'
import {
  createDispatch,
  fetchAvailableBooks,
  fetchDispatches,
  markDispatched,
  MODE_NAMES,
  updateDispatch,
  type Dispatch,
  type DispatchMode,
} from '../../services/dispatchApi'

const slipPath = (dispatch: Dispatch) => `/admin/dispatch-slips?id=${dispatch.id}`

function DetailsEditor({ dispatch, onClose }: { dispatch: Dispatch; onClose: () => void }) {
  const client = useQueryClient()
  const [form, setForm] = useState({
    mode: dispatch.mode,
    courier_name: dispatch.courier_name ?? '',
    tracking_no: dispatch.tracking_no ?? '',
    dispatch_date: dispatch.dispatch_date,
    remarks: dispatch.remarks ?? '',
  })
  const set = (name: keyof typeof form, value: string) => setForm((old) => ({ ...old, [name]: value }))
  const save = useMutation({
    mutationFn: () => updateDispatch(dispatch.id, { version: dispatch.version, ...form }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ['admin'] })
      onClose()
    },
    onError: () => client.invalidateQueries({ queryKey: ['admin'] }),
  })

  return (
    <Modal
      title={`Dispatch Details – ${dispatch.dispatch_no}`}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Close</button>
          <button type="button" className="btn btn-primary" disabled={!form.dispatch_date || save.isPending} onClick={() => save.mutate()}>
            Save Dispatch Details
          </button>
        </>
      }
    >
      {save.error && <div className="notice warn" role="alert">{save.error.message}</div>}
      <div className="form-grid">
        <div className="field">
          <label htmlFor="dMode">Dispatch Mode</label>
          <select id="dMode" value={form.mode} onChange={(e) => set('mode', e.target.value as DispatchMode)}>
            {Object.entries(MODE_NAMES).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="dCourier">Courier / Messenger Name</label>
          <input id="dCourier" maxLength={100} value={form.courier_name} onChange={(e) => set('courier_name', e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="dTracking">Tracking Number</label>
          <input id="dTracking" maxLength={100} value={form.tracking_no} onChange={(e) => set('tracking_no', e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="dDate">Dispatch Date</label>
          <input id="dDate" type="date" value={form.dispatch_date} onChange={(e) => set('dispatch_date', e.target.value)} />
        </div>
        <div className="field full">
          <label htmlFor="dRemarks">Remarks</label>
          <textarea id="dRemarks" maxLength={500} value={form.remarks} onChange={(e) => set('remarks', e.target.value)} />
        </div>
      </div>
    </Modal>
  )
}

function Handover({ dispatch, onClose }: { dispatch: Dispatch; onClose: () => void }) {
  const client = useQueryClient()
  const send = useMutation({
    mutationFn: () => markDispatched(dispatch.id, dispatch.version),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ['admin'] })
      onClose()
    },
    onError: () => client.invalidateQueries({ queryKey: ['admin'] }),
  })

  return (
    <Modal
      title="Confirm Dispatch Handover"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button type="button" className="btn btn-success" disabled={send.isPending} onClick={() => send.mutate()}>
            Confirm Dispatched
          </button>
        </>
      }
    >
      {send.error && <div className="notice warn" role="alert">{send.error.message}</div>}
      <div className="notice warn">
        Confirm that the listed cheque books have been physically handed to the courier / messenger. After
        handover, the branch can confirm receipt and the details cannot be changed.
      </div>
      <div className="detail-item">
        <div className="detail-label">Dispatch</div>
        <div className="detail-value">{dispatch.dispatch_no} to {dispatch.branch_name}</div>
      </div>
      <div className="detail-item" style={{ marginTop: 8 }}>
        <div className="detail-label">Items</div>
        <div className="detail-value">{dispatch.total_books} cheque book(s)</div>
      </div>
    </Modal>
  )
}

export function DispatchManagementPage({ title, subtitle }: { title: string; subtitle: string }) {
  const client = useQueryClient()
  const books = useQuery({ queryKey: ['admin', 'dispatchable'], queryFn: fetchAvailableBooks })
  const dispatches = useQuery({ queryKey: ['admin', 'dispatches'], queryFn: fetchDispatches })
  const [selected, setSelected] = useState<number[]>([])
  const [editing, setEditing] = useState<Dispatch>()
  const [handing, setHanding] = useState<Dispatch>()

  const chosen = (books.data ?? []).filter((book) => selected.includes(book.request_id))
  const mixed = new Set(chosen.map((book) => book.branch_code)).size > 1
  // A request's books travel together, so ticking one book ticks them all.
  const toggle = (id: number) =>
    setSelected((old) => (old.includes(id) ? old.filter((x) => x !== id) : [...old, id]))

  const create = useMutation({
    mutationFn: () => createDispatch([...new Set(chosen.map((book) => book.request_id))]),
    onSuccess: async (dispatch) => {
      setSelected([])
      setEditing(dispatch)
      await client.invalidateQueries({ queryKey: ['admin'] })
    },
    onError: () => client.invalidateQueries({ queryKey: ['admin'] }),
  })

  const prepared = (dispatches.data ?? []).filter((d) => d.status === 'PREPARED')
  const disputed = (dispatches.data ?? []).filter((d) => d.status === 'DISPATCHED' && d.discrepancy_note)
  const error = books.error ?? dispatches.error ?? create.error

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      {disputed.map((d) => (
        <div className="notice warn" key={d.id}>
          <b>Discrepancy on {d.dispatch_no}</b> ({d.branch_name}): {d.discrepancy_note}{' '}
          <Link to={slipPath(d)}>View Slip</Link>
        </div>
      ))}
      <div className="grid-2">
        <section className="card card-pad">
          <h2 className="section-title">Available Cheque Books</h2>
          <div className="section-desc">
            Only printed and verified books that have not been dispatched. All books of a request go together.
          </div>
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table className="data-table">
              <thead>
                <tr><th /><th>Request</th><th>Customer</th><th>Product</th><th>Serial Range</th><th>Branch</th></tr>
              </thead>
              <tbody>
                {books.data?.map((book) => (
                  <tr key={`${book.request_id}-${book.book_sequence}`}>
                    <td>
                      <input
                        type="checkbox"
                        aria-label={`Select ${book.request_no} book ${book.book_sequence}`}
                        checked={selected.includes(book.request_id)}
                        onChange={() => toggle(book.request_id)}
                      />
                    </td>
                    <td>{book.request_no}</td>
                    <td>{book.customer_name}</td>
                    <td>{book.account_type}</td>
                    <td>{book.serial_start}–{book.serial_end}</td>
                    <td>{book.branch_code}</td>
                  </tr>
                ))}
                {books.data?.length === 0 && (
                  <tr><td colSpan={6}><div className="empty">No approved books available for dispatch.</div></td></tr>
                )}
              </tbody>
            </table>
          </div>
          {mixed && <div className="small-note">All books in one dispatch must be for the same branch.</div>}
          <button
            type="button"
            className="btn btn-primary"
            style={{ marginTop: 12 }}
            disabled={chosen.length === 0 || mixed || create.isPending}
            onClick={() => create.mutate()}
          >
            ＋ Create Dispatch from Selected
          </button>
        </section>
        <section className="card card-pad">
          <h2 className="section-title">Prepared Dispatches</h2>
          <div className="section-desc">Dispatches awaiting handover to courier / messenger.</div>
          <div style={{ marginTop: 12 }}>
            {prepared.map((d) => (
              <div className="detail-item" style={{ marginBottom: 8 }} key={d.id}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <b>{d.dispatch_no}</b>
                  <StatusBadge status={d.status} />
                </div>
                <div className="small-note" style={{ margin: '5px 0' }}>
                  {d.branch_code} · {d.total_books} book(s) · {d.courier_name ?? MODE_NAMES[d.mode]}
                </div>
                <button type="button" className="btn btn-success btn-small" onClick={() => setHanding(d)}>Mark as Dispatched</button>{' '}
                <button type="button" className="btn btn-secondary btn-small" onClick={() => setEditing(d)}>Edit Details</button>{' '}
                <Link className="btn btn-secondary btn-small" to={slipPath(d)}>View Slip</Link>
              </div>
            ))}
            {dispatches.data && prepared.length === 0 && <div className="empty">No prepared dispatches.</div>}
          </div>
        </section>
      </div>
      {editing && <DetailsEditor dispatch={editing} onClose={() => setEditing(undefined)} />}
      {handing && <Handover dispatch={handing} onClose={() => setHanding(undefined)} />}
    </>
  )
}
