import { MutationCache, QueryCache, QueryClient, type DefaultOptions } from '@tanstack/react-query'

import { clearSession } from '../hooks/useAuth'
import { ApiError } from '../services/apiClient'

export function createQueryClient(defaultOptions?: DefaultOptions): QueryClient {
  // A 401 from any call means the session ended: drop the user and everything they loaded.
  const onError = (error: Error) => {
    if (error instanceof ApiError && error.status === 401) clearSession(client)
  }
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: defaultOptions ?? {
      queries: {
        // Client errors will not succeed on a second attempt.
        retry: (count, error) => count < 1 && !(error instanceof ApiError && error.status < 500),
        refetchOnWindowFocus: false,
      },
    },
  })
  return client
}
