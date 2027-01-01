import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { printOnce, type JobDetails } from '../services/printApi'
import { Modal } from './Modal'

/* Assigning serials cannot be undone, so it asks for an explicit confirmation first. */
export function PrintOnceButton({ job }: { job: JobDetails }) {
  const client = useQueryClient()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [understood, setUnderstood] = useState(false)
  const send = useMutation({
    mutationFn: () => printOnce(job.id, job.version),
    onSuccess: async () => {
      navigate(`/admin/verify/${job.id}`)
      await client.invalidateQueries({ queryKey: ['admin'] })
    },
    onError: () => client.invalidateQueries({ queryKey: ['admin'] }),
  })

  return (
    <>
      <div className="form-actions">
        {job.print_once_blocker && (
          <span className="small-note" style={{ marginRight: 'auto' }}>{job.print_once_blocker}</span>
        )}
        <button
          type="button"
          className="btn btn-primary"
          disabled={Boolean(job.print_once_blocker)}
          onClick={() => {
            send.reset()
            setUnderstood(false)
            setOpen(true)
          }}
        >
          Print
        </button>
      </div>
      {open && (
        <Modal
          title={`Print – ${job.request_no}`}
          onClose={() => setOpen(false)}
          footer={
            <>
              <button type="button" className="btn btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
              <button
                type="button"
                className="btn btn-danger"
                disabled={!understood || send.isPending || send.isSuccess}
                onClick={() => send.mutate()}
              >
                Confirm Print
              </button>
            </>
          }
        >
          {send.error && <div className="notice warn" role="alert">{send.error.message}</div>}
          <div className="notice warn">
            This assigns {job.book_count} serial range(s) from {job.sequence_group}, starting at{' '}
            {job.next_serial}, and reserves them for this request. This cannot be undone. Reprints use the
            same numbers until you pass or cancel.
          </div>
          <label className="small-note">
            <input type="checkbox" style={{ marginRight: 8 }} checked={understood} onChange={(e) => setUnderstood(e.target.checked)} />
            The stationery and printer are ready, and I understand the numbers cannot be given back.
          </label>
        </Modal>
      )}
    </>
  )
}
