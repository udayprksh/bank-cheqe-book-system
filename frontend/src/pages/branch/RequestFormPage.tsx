import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate, useParams } from 'react-router'

import { statusText } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { RequestForm } from '../../components/RequestForm'
import { useCurrentUser } from '../../hooks/useAuth'
import {
  fetchProducts,
  fetchRequest,
  resubmitRequest,
  submitRequest,
  type RequestDetail,
  type RequestInput,
} from '../../services/branchApi'

export interface SubmittedState {
  requestNo: string
  duplicate: boolean
}

function useSend(send: (input: RequestInput) => Promise<RequestDetail>) {
  const client = useQueryClient()
  const navigate = useNavigate()
  return useMutation({
    mutationFn: send,
    onSuccess: async (saved) => {
      await client.invalidateQueries({ queryKey: ['branch'] })
      const state: SubmittedState = { requestNo: saved.request_no, duplicate: saved.possible_duplicate }
      navigate('/branch/history', { state })
    },
  })
}

function useBranchLabel() {
  const { data: user } = useCurrentUser()
  return user?.branch ? `${user.branch.code} – ${user.branch.name}` : ''
}

export function NewRequestPage({ title, subtitle }: { title: string; subtitle: string }) {
  const products = useQuery({ queryKey: ['branch', 'products'], queryFn: fetchProducts })
  const send = useSend(submitRequest)
  const branchLabel = useBranchLabel()

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {products.error && <div className="notice warn" role="alert">{products.error.message}</div>}
      {products.data && (
        <RequestForm
          products={products.data}
          branchLabel={branchLabel}
          submitting={send.isPending}
          error={send.error?.message}
          onSubmit={send.mutate}
        />
      )}
    </>
  )
}

export function EditRequestPage() {
  const id = Number(useParams().id)
  const products = useQuery({ queryKey: ['branch', 'products'], queryFn: fetchProducts })
  const request = useQuery({ queryKey: ['branch', 'request', id], queryFn: () => fetchRequest(id) })
  const send = useSend((input) => resubmitRequest(id, request.data!.version, input))
  const branchLabel = useBranchLabel()
  const error = products.error ?? request.error
  const existing = request.data
  const reason = existing?.history.findLast((h) => h.to_status === 'RETURNED')?.reason

  return (
    <>
      <PageHead
        title="Correct Returned Request"
        subtitle={existing ? `${existing.request_no} · ${statusText(existing.status)}` : ''}
      />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      {reason && <div className="notice warn">Returned by Head Office: {reason}</div>}
      {existing && existing.status !== 'RETURNED' && !send.isPending && (
        <div className="notice">Only a returned request can be corrected.</div>
      )}
      {existing?.status === 'RETURNED' && products.data && (
        <RequestForm
          products={products.data}
          branchLabel={branchLabel}
          existing={existing}
          submitting={send.isPending}
          error={send.error?.message}
          onSubmit={send.mutate}
        />
      )}
    </>
  )
}
