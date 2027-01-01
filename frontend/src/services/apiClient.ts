export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly requestId?: string,
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers: {
      Accept: 'application/json',
      // Required by the API on anything that changes state (CSRF protection).
      'X-Requested-With': 'cheque-app',
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    // A proxy failure has no JSON body, so fall back to a generic message.
    const error = await response.json().catch(() => null)
    throw new ApiError(
      response.status,
      error?.error?.message ?? 'The server could not be reached',
      error?.error?.request_id,
    )
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

export const apiGet = <T>(path: string) => request<T>('GET', path)
export const apiPut = <T>(path: string, body: unknown) => request<T>('PUT', path, body)
export const apiPost = <T>(path: string, body?: unknown) => request<T>('POST', path, body)
