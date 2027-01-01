import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { fetchRequest } from '../services/branchApi'
import { Modal } from './Modal'
import { RequestFacts } from './RequestFacts'

export function RequestDetailModal({ id, onClose }: { id: number; onClose: () => void }) {
  const { data: r, error } = useQuery({ queryKey: ['branch', 'request', id], queryFn: () => fetchRequest(id) })

  return (
    <Modal
      title={r ? `Request Details – ${r.request_no}` : 'Request Details'}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose}>Close</button>
          {r?.status === 'RETURNED' && (
            <Link className="btn btn-primary" to={`/branch/requests/${r.id}/edit`}>Correct and resubmit</Link>
          )}
        </>
      }
    >
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      {!r && !error && <p role="status">Loading…</p>}
      {r && (
        <>
          {r.possible_duplicate && (
            <div className="notice warn">
              Another open request exists for this account and product. Head Office will check it.
            </div>
          )}
          <RequestFacts request={r} />
        </>
      )}
    </Modal>
  )
}
