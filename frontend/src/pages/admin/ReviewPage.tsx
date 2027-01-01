import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { AdminRequestModal } from '../../components/AdminRequestModal'
import { PageHead } from '../../components/PageHead'
import { RequestTable } from '../../components/RequestTable'
import { fetchAllRequests, startReview } from '../../services/adminApi'

export function ReviewPage({ title, subtitle }: { title: string; subtitle: string }) {
  const client = useQueryClient()
  const { data, error } = useQuery({
    queryKey: ['admin', 'requests', 'pending'],
    queryFn: () => fetchAllRequests({ pending_review: true }),
  })
  const [reviewing, setReviewing] = useState<number | null>(null)
  const [done, setDone] = useState('')

  const open = useMutation({
    mutationFn: startReview,
    onSuccess: async (request) => {
      client.setQueryData(['admin', 'request', request.id], request)
      setReviewing(request.id)
      await client.invalidateQueries({ queryKey: ['admin', 'requests'] })
    },
    onError: () => client.invalidateQueries({ queryKey: ['admin', 'requests'] }),
  })
  const failure = error ?? open.error

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {done && <div className="notice success" role="status">{done}</div>}
      {failure && <div className="notice warn" role="alert">{failure.message}</div>}
      <section className="card card-pad">
        <div className="toolbar" style={{ marginTop: 0 }}>
          <div>
            <h2 className="section-title">Submitted Requests</h2>
            <div className="section-desc">{data?.length ?? '–'} request(s) awaiting review</div>
          </div>
          <span className="tag">Global access</span>
        </div>
        {data && (
          <RequestTable
            requests={data}
            dateHeading="Submitted"
            branchOf={(r) => `${r.branch_code} – ${r.branch_name}`}
            viewLabel="Review"
            emptyText="No submitted requests pending review."
            onView={(id) => {
              setDone('')
              open.mutate(id)
            }}
          />
        )}
      </section>
      {reviewing !== null && (
        <AdminRequestModal
          id={reviewing}
          startInReview
          onClose={() => setReviewing(null)}
          onDecided={(message) => {
            setReviewing(null)
            setDone(message)
          }}
        />
      )}
    </>
  )
}
